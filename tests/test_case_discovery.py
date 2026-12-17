"""Tests for case folder detection (SPEC CAS-05, CAS-06)."""
from helpers import make_case

from iped_launcher.services.case_discovery import find_cases, is_case_folder, missing_parts


def test_valid_case(tmp_path):
    assert is_case_folder(make_case(tmp_path, "c1"))


def test_incomplete_case(tmp_path):
    (tmp_path / "x" / "iped" / "index").mkdir(parents=True)
    assert not is_case_folder(tmp_path / "x")
    assert missing_parts(tmp_path / "x") == ["iped\\lib", "iped\\data"]


def test_find_cases_in_root(tmp_path):
    make_case(tmp_path, "b")
    make_case(tmp_path / "sub", "a")
    (tmp_path / "other").mkdir()
    found = [p.name for p in find_cases(tmp_path)]
    assert found == ["b", "a"]


def test_root_is_case(tmp_path):
    case = make_case(tmp_path, "c")
    assert find_cases(case) == [case]


def test_depth_limit(tmp_path):
    make_case(tmp_path / "1" / "2" / "3", "deep")
    assert find_cases(tmp_path, max_depth=3) == []
    assert len(find_cases(tmp_path, max_depth=4)) == 1


def test_does_not_enter_case(tmp_path):
    case = make_case(tmp_path, "c")
    make_case(case / "inner", "nested")
    assert find_cases(tmp_path) == [case]


def test_missing_root(tmp_path):
    assert find_cases(tmp_path / "nope") == []
