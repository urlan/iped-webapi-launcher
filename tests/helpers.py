"""Shared helpers to build fake IPED folders for tests."""
import struct
import zipfile
from pathlib import Path


def make_case(root: Path, name: str, iped_version: str = "", lucene: str = "",
              with_jre: bool = False) -> Path:
    """Create a minimal valid case folder, optionally with its own jar."""
    case = root / name
    for sub in ("index", "lib", "data"):
        (case / "iped" / sub).mkdir(parents=True, exist_ok=True)
    if iped_version:
        make_jar(case / "iped" / "lib" / "iped-webapi.jar", iped_version, lucene or "9.2.0")
    if lucene:
        (case / "iped" / "index" / "segments_2").write_bytes(segments_bytes(lucene))
    if with_jre:
        java = case / "iped" / "jre" / "bin" / "java.exe"
        java.parent.mkdir(parents=True)
        java.write_text("")
    return case


def make_jar(path: Path, iped_version: str = "4.2.0", lucene: str = "9.2.0") -> Path:
    """Create a jar whose manifest lists versioned dependencies."""
    path.parent.mkdir(parents=True, exist_ok=True)
    class_path = (f"iped-api-{iped_version}.jar iped-engine-{iped_version}.jar "
                  f"lucene-core-{lucene}.jar commons-io-2.11.0.jar")
    lines = ["Manifest-Version: 1.0", "Main-Class: iped.engine.webapi.Main"]
    header = "Class-Path: " + class_path
    lines.append(header[:70])
    rest = header[70:]
    while rest:
        lines.append(" " + rest[:69])
        rest = rest[69:]
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("META-INF/MANIFEST.MF", "\r\n".join(lines) + "\r\n")
    return path


def _vint(value: int) -> bytes:
    out = bytearray()
    while value >= 0x80:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    out.append(value)
    return bytes(out)


def segments_bytes(lucene: str) -> bytes:
    """Build the header of a Lucene segments_N file."""
    major, minor, bugfix = (int(x) for x in lucene.split("."))
    name = b"segments"
    return (struct.pack(">I", 0x3FD76C17) + _vint(len(name)) + name + struct.pack(">I", 10)
            + bytes(16) + bytes([1]) + b"2" + _vint(major) + _vint(minor) + _vint(bugfix) + _vint(major))
