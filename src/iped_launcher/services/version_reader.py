"""Read IPED and Lucene versions from jars and case folders."""
import re
import struct
import zipfile
from pathlib import Path
from typing import Optional

from ..domain.versions import CaseRuntime, VersionInfo
from .case_discovery import MODULE_DIR

_IPED_JAR = re.compile(r"iped-(?:engine|api|utils|parsers)-(\d[\w.\-]*?)\.jar", re.IGNORECASE)
_LUCENE_JAR = re.compile(r"lucene-core-(\d[\w.\-]*?)\.jar", re.IGNORECASE)
_CODEC_MAGIC = 0x3FD76C17
JAR_NAME = "iped-webapi.jar"


def _manifest_class_path(jar: Path) -> str:
    try:
        with zipfile.ZipFile(jar) as archive:
            text = archive.read("META-INF/MANIFEST.MF").decode("utf-8", "replace")
    except (OSError, KeyError, zipfile.BadZipFile):
        return ""
    unfolded = re.sub(r"\r?\n ", "", text)
    match = re.search(r"^Class-Path:\s*(.*)$", unfolded, re.MULTILINE)
    return match.group(1) if match else ""


def _lib_listing(folder: Path) -> str:
    try:
        return " ".join(p.name for p in folder.iterdir())
    except OSError:
        return ""


def _search(pattern: re.Pattern, *texts: str) -> Optional[str]:
    for text in texts:
        match = pattern.search(text)
        if match:
            return match.group(1)
    return None


def read_jar_versions(jar: Path) -> VersionInfo:
    """Read versions from the jar manifest, else from its lib folder."""
    jar = Path(jar)
    manifest = _manifest_class_path(jar)
    listing = _lib_listing(jar.parent)
    return VersionInfo(_search(_IPED_JAR, manifest, listing), _search(_LUCENE_JAR, manifest, listing))


def _latest_segments_file(index_dir: Path) -> Optional[Path]:
    def generation(path: Path) -> int:
        suffix = path.name[len("segments_"):]
        return int(suffix, 36) if suffix.isalnum() else -1
    try:
        files = [p for p in index_dir.iterdir() if p.name.startswith("segments_")]
    except OSError:
        return None
    return max(files, key=generation) if files else None


def _read_vint(data: bytes, pos: int) -> tuple:
    value, shift = 0, 0
    while True:
        byte = data[pos]
        pos += 1
        value |= (byte & 0x7F) << shift
        if byte < 0x80:
            return value, pos
        shift += 7


def parse_segments_version(data: bytes) -> Optional[str]:
    """Parse the Lucene version that wrote a segments_N file (Lucene 6+)."""
    try:
        if struct.unpack(">I", data[:4])[0] != _CODEC_MAGIC:
            return None
        name_len, pos = _read_vint(data, 4)
        pos += name_len + 4 + 16
        pos += 1 + data[pos]
        major, pos = _read_vint(data, pos)
        minor, pos = _read_vint(data, pos)
        bugfix, _ = _read_vint(data, pos)
    except (IndexError, struct.error):
        return None
    return f"{major}.{minor}.{bugfix}" if 0 < major < 100 else None


def read_index_lucene_version(index_dir: Path) -> Optional[str]:
    """Return the Lucene version of an index folder, if readable."""
    segments = _latest_segments_file(Path(index_dir))
    if segments is None:
        return None
    try:
        return parse_segments_version(segments.read_bytes()[:256])
    except OSError:
        return None


def _existing(path: Path) -> Optional[str]:
    return str(path) if path.is_file() else None


def _case_java(module: Path) -> Optional[str]:
    return _existing(module / "jre" / "bin" / "java.exe") or _existing(module / "jre" / "bin" / "java")


def inspect_case(case_path: str) -> CaseRuntime:
    """Collect versions, own jar and own JRE of a case folder."""
    module = Path(case_path) / MODULE_DIR
    own_jar = _existing(module / "lib" / JAR_NAME)
    jar_versions = read_jar_versions(Path(own_jar)) if own_jar else VersionInfo()
    lucene = read_index_lucene_version(module / "index") or jar_versions.lucene
    return CaseRuntime(VersionInfo(jar_versions.iped, lucene), own_jar, _case_java(module))
