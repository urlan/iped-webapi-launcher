"""Code quality rules from the specification (NFR-01, NFR-02)."""
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src" / "iped_launcher"
FILES = sorted(SRC.rglob("*.py"))
MAX_LINES = 1000
MAX_COMPLEXITY = 10


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_file_length(path):
    assert len(path.read_text(encoding="utf-8").splitlines()) <= MAX_LINES


def test_cyclomatic_complexity():
    radon = pytest.importorskip("radon.complexity")
    too_complex = []
    for path in FILES:
        for block in radon.cc_visit(path.read_text(encoding="utf-8")):
            if block.complexity > MAX_COMPLEXITY:
                too_complex.append(f"{path.name}:{block.name}={block.complexity}")
    assert too_complex == []
