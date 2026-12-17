"""Tests for version reading and grouping (Lucene version mismatch)."""
from helpers import make_case, make_jar, segments_bytes

from iped_launcher.domain.models import CaseSource, normalize_path
from iped_launcher.domain.versions import (
    CaseRuntime,
    VersionInfo,
    are_compatible,
    group_by_version,
    incompatible_cases,
)
from iped_launcher.services.version_reader import (
    inspect_case,
    parse_segments_version,
    read_index_lucene_version,
    read_jar_versions,
)


class TestReader:
    def test_jar_manifest(self, tmp_path):
        jar = make_jar(tmp_path / "lib" / "iped-webapi.jar", "4.1.4", "9.2.0")
        assert read_jar_versions(jar) == VersionInfo("4.1.4", "9.2.0")

    def test_jar_without_manifest_uses_lib_listing(self, tmp_path):
        lib = tmp_path / "lib"
        lib.mkdir()
        (lib / "iped-webapi.jar").write_bytes(b"not a zip")
        (lib / "iped-engine-4.0.6.jar").write_bytes(b"")
        (lib / "lucene-core-8.11.1.jar").write_bytes(b"")
        assert read_jar_versions(lib / "iped-webapi.jar") == VersionInfo("4.0.6", "8.11.1")

    def test_unknown_jar(self, tmp_path):
        assert read_jar_versions(tmp_path / "missing.jar") == VersionInfo()

    def test_segments(self):
        assert parse_segments_version(segments_bytes("9.2.0")) == "9.2.0"
        assert parse_segments_version(b"garbage") is None
        assert parse_segments_version(b"") is None

    def test_latest_segments_file_wins(self, tmp_path):
        (tmp_path / "segments_1").write_bytes(segments_bytes("8.11.1"))
        (tmp_path / "segments_a").write_bytes(segments_bytes("9.2.0"))
        assert read_index_lucene_version(tmp_path) == "9.2.0"

    def test_no_index(self, tmp_path):
        assert read_index_lucene_version(tmp_path / "x") is None

    def test_inspect_case(self, tmp_path):
        case = make_case(tmp_path, "c1", "4.1.4", "8.11.1", with_jre=True)
        runtime = inspect_case(str(case))
        assert runtime.versions == VersionInfo("4.1.4", "8.11.1")
        assert runtime.own_jar.endswith("iped-webapi.jar")
        assert runtime.own_java.endswith("java.exe")

    def test_inspect_plain_case(self, tmp_path):
        runtime = inspect_case(str(make_case(tmp_path, "c2")))
        assert runtime == CaseRuntime()


class TestCompatibility:
    def test_same_iped(self):
        assert are_compatible(VersionInfo("4.2.0"), VersionInfo("4.2.0"))

    def test_different_iped(self):
        assert not are_compatible(VersionInfo("4.1.4"), VersionInfo("4.2.0"))

    def test_patch_release_same_lucene_is_compatible(self):
        assert are_compatible(VersionInfo("4.3.0", "9.2.0"), VersionInfo("4.3.1", "9.2.0"))
        assert are_compatible(VersionInfo("4.3.0"), VersionInfo("4.3.1"))

    def test_lucene_majors(self):
        assert not are_compatible(VersionInfo(None, "8.11.1"), VersionInfo(None, "9.2.0"))
        assert are_compatible(VersionInfo(None, "9.1.0"), VersionInfo("4.2.0", "9.2.0"))

    def test_unknown_is_compatible(self):
        assert are_compatible(VersionInfo(), VersionInfo("4.2.0", "9.2.0"))

    def test_label_and_key(self):
        assert VersionInfo("4.2.0", "9.2.0").label() == "IPED 4.2.0 · Lucene 9.2.0"
        assert VersionInfo().label() == "Versão desconhecida"
        assert VersionInfo(None, "8.11.1").key() == "Lucene 8"


def test_grouping_and_incompatible():
    a, b, c = CaseSource("a", "/a"), CaseSource("b", "/b"), CaseSource("c", "/c")
    runtimes = {
        normalize_path("/a"): CaseRuntime(VersionInfo("4.1.4", "8.11.1")),
        normalize_path("/b"): CaseRuntime(VersionInfo("4.2.0", "9.2.0")),
        normalize_path("/c"): CaseRuntime(VersionInfo("4.1.4", "8.11.1")),
    }
    groups = group_by_version([a, b, c], runtimes)
    assert groups == [("IPED 4.1.4", [a, c]), ("IPED 4.2.0", [b])]
    assert incompatible_cases([a, b, c], runtimes, VersionInfo("4.2.0", "9.2.0")) == [a, c]
