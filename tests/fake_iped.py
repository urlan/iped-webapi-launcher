"""Builds a fake IPED installation whose lib/iped-webapi.jar runs FakeWebApi."""
import shutil
import subprocess
import tempfile
from pathlib import Path

SOURCE = Path(__file__).parent / "fixtures" / "fakewebapi" / "FakeWebApi.java"
_CACHE = Path(tempfile.gettempdir()) / "fake_iped_webapi_jar"


def javac_available() -> bool:
    """True when a JDK is installed (needed to compile the fake jar)."""
    return bool(shutil.which("javac") and shutil.which("jar"))


def build_fake_jar(iped_version: str = "4.2.0", lucene: str = "9.2.0") -> Path:
    """Compile FakeWebApi into a jar with a realistic manifest (cached)."""
    target = _CACHE / f"{iped_version}_{lucene}" / "iped-webapi.jar"
    if target.is_file():
        return target
    work = target.parent
    classes = work / "classes"
    classes.mkdir(parents=True, exist_ok=True)
    subprocess.run(["javac", "--release", "11", "-d", str(classes), str(SOURCE)], check=True)
    manifest = work / "MANIFEST.MF"
    manifest.write_text("Main-Class: FakeWebApi\nClass-Path: iped-engine-" + iped_version
                        + ".jar\n  lucene-core-" + lucene + ".jar\n", encoding="utf-8")
    subprocess.run(["jar", "cfm", str(target), str(manifest), "-C", str(classes), "."], check=True)
    return target


def make_fake_install(root: Path, iped_version: str = "4.2.0", lucene: str = "9.2.0") -> Path:
    """Create <root>/iped-<v>/lib/iped-webapi.jar and return the jar path."""
    lib = root / f"iped-{iped_version}" / "lib"
    lib.mkdir(parents=True, exist_ok=True)
    jar = lib / "iped-webapi.jar"
    shutil.copy(build_fake_jar(iped_version, lucene), jar)
    return jar
