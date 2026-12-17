"""Tests for Java version parsing and candidate ranking (JAVA-02, JAVA-03)."""
from iped_launcher.domain.java_version import (
    JavaCandidate,
    JavaOrigin,
    choose_best,
    parse_java_major,
)


class TestParse:
    def test_openjdk_11(self):
        out = 'openjdk version "11.0.13" 2021-10-19\nOpenJDK Runtime Environment'
        assert parse_java_major(out) == 11

    def test_java_8_legacy_format(self):
        assert parse_java_major('java version "1.8.0_281"') == 8

    def test_java_17(self):
        assert parse_java_major('openjdk version "17" 2021-09-14') == 17

    def test_java_21_ea(self):
        assert parse_java_major('openjdk version "21-ea" 2023') == 21

    def test_garbage(self):
        assert parse_java_major("not java") is None
        assert parse_java_major("") is None


def _cand(version, origin=JavaOrigin.SYSTEM, path="java"):
    return JavaCandidate(path=path, major=version, origin=origin)


class TestChooseBest:
    def test_none_when_empty(self):
        assert choose_best([]) is None

    def test_none_when_all_too_old(self):
        assert choose_best([_cand(8)]) is None

    def test_prefers_iped_jre(self):
        best = choose_best([_cand(11), _cand(11, JavaOrigin.IPED, "iped")])
        assert best.path == "iped"

    def test_prefers_11_over_newer(self):
        best = choose_best([_cand(17, path="a"), _cand(11, path="b")])
        assert best.path == "b"

    def test_highest_when_no_11(self):
        best = choose_best([_cand(17, path="a"), _cand(21, path="b")])
        assert best.path == "b"

    def test_ignores_unknown_version(self):
        assert choose_best([_cand(None)]) is None

    def test_is_supported(self):
        assert _cand(11).is_supported
        assert not _cand(8).is_supported
        assert not _cand(None).is_supported
