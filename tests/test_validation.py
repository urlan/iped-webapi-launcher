"""Tests for network and case list validation (NET-03, CAS-04, PRE-03)."""
from iped_launcher.domain.models import CaseSource
from iped_launcher.domain.validation import (
    find_id_problems,
    is_valid_host,
    is_valid_port,
)


class TestHost:
    def test_valid_hosts(self):
        for host in ["0.0.0.0", "127.0.0.1", "192.168.10.5", "localhost", "srv-pf.local"]:
            assert is_valid_host(host), host

    def test_invalid_hosts(self):
        for host in ["", " ", "256.1.1.1", "1.2.3", "a b", "http://x", "-bad"]:
            assert not is_valid_host(host), host


class TestPort:
    def test_valid(self):
        assert is_valid_port(1)
        assert is_valid_port(8080)
        assert is_valid_port(65535)

    def test_invalid(self):
        for port in [0, -1, 65536, "8080", None, 80.5]:
            assert not is_valid_port(port), port


class TestIdProblems:
    def test_no_problems(self):
        cases = [CaseSource("a", "/a"), CaseSource("b", "/b")]
        assert find_id_problems(cases) == []

    def test_duplicate(self):
        cases = [CaseSource("a", "/a"), CaseSource("a", "/b")]
        problems = find_id_problems(cases)
        assert len(problems) == 1
        assert "a" in problems[0]

    def test_invalid(self):
        problems = find_id_problems([CaseSource("Caso X", "/a")])
        assert len(problems) == 1
