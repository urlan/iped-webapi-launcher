"""Case id suggestion and validation (SPEC CAS-02, CAS-03, CAS-04)."""
import re
import unicodedata

_VALID_ID = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
_INVALID_CHARS = re.compile(r"[^a-z0-9._-]+")
FALLBACK_ID = "caso"


def slugify(name: str) -> str:
    """Convert free text into a safe case id."""
    ascii_text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = _INVALID_CHARS.sub("-", ascii_text.lower()).strip("-_.")
    slug = re.sub(r"-{2,}", "-", slug)
    return slug or FALLBACK_ID


def make_unique_id(base: str, existing: set) -> str:
    """Append -2, -3, ... until the id is not in use."""
    if base not in existing:
        return base
    counter = 2
    while f"{base}-{counter}" in existing:
        counter += 1
    return f"{base}-{counter}"


def folder_name(path: str) -> str:
    """Return the last segment of a Windows or POSIX path."""
    parts = [p for p in re.split(r"[\\/]", path.strip()) if p]
    return parts[-1] if parts else ""


def suggest_case_id(path: str, existing: set) -> str:
    """Suggest a unique id from the folder name."""
    return make_unique_id(slugify(folder_name(path)), existing)


def is_valid_case_id(case_id: str) -> bool:
    """Return True if the id has only a-z, 0-9, '.', '-' and '_'."""
    return bool(_VALID_ID.match(case_id or ""))
