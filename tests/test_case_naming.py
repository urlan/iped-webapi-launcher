"""Tests for case id suggestion and validation (CAS-02, CAS-03, CAS-04)."""
from iped_launcher.domain.case_naming import (
    is_valid_case_id,
    make_unique_id,
    slugify,
    suggest_case_id,
)


class TestSlugify:
    def test_removes_accents_and_lowercases(self):
        assert slugify("Operação Ação 2024") == "operacao-acao-2024"

    def test_collapses_invalid_chars(self):
        assert slugify("  Caso  ##  Celular (1) ") == "caso-celular-1"

    def test_keeps_underscore_dash_and_dot(self):
        assert slugify("caso_01-a") == "caso_01-a"
        assert slugify("daniel.silva_2026-03-30.11-24-58") == "daniel.silva_2026-03-30.11-24-58"

    def test_empty_result_falls_back(self):
        assert slugify("###") == "caso"
        assert slugify("") == "caso"


class TestUniqueId:
    def test_returns_base_when_free(self):
        assert make_unique_id("caso", set()) == "caso"

    def test_adds_suffix_when_taken(self):
        assert make_unique_id("caso", {"caso"}) == "caso-2"
        assert make_unique_id("caso", {"caso", "caso-2"}) == "caso-3"


class TestSuggestCaseId:
    def test_uses_folder_name(self):
        assert suggest_case_id(r"C:\casos\Celular João", set()) == "celular-joao"

    def test_posix_path(self):
        assert suggest_case_id("/data/casos/Nuvem 01/", set()) == "nuvem-01"

    def test_unique_against_existing(self):
        assert suggest_case_id("/x/Caso", {"caso"}) == "caso-2"


class TestIsValidCaseId:
    def test_valid(self):
        assert is_valid_case_id("caso-01_a")
        assert is_valid_case_id("daniel.silva_2026-03-30.11-24-58")

    def test_invalid(self):
        for bad in ["", "Caso", "caso 1", "caso/1", "ç", "-caso", ".caso"]:
            assert not is_valid_case_id(bad), bad
