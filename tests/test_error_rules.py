"""Tests for runtime log analysis (SPEC ERR-01..17, FIX-01)."""
import pytest

from iped_launcher.domain.error_rules import analyze_log, unknown_failure
from iped_launcher.domain.issues import FixKind


def codes(lines):
    return [issue.code for issue in analyze_log(lines)]


@pytest.mark.parametrize("line,code,fix", [
    ("Exception in thread \"main\" java.lang.UnsupportedClassVersionError: iped/engine/webapi/Main "
     "has been compiled by a more recent version of the Java Runtime", "ERR-01", FixKind.INSTALL_JAVA),
    ("Error: Unable to access jarfile C:\\x\\iped-webapi.jar", "ERR-02", FixKind.SELECT_JAR),
    ("java.net.BindException: Address already in use: bind", "ERR-03", FixKind.CHANGE_PORT),
    ("java.net.BindException: Cannot assign requested address", "ERR-04", FixKind.USE_ANY_HOST),
    ("Exception: Index not found: D:\\casos\\c1\\iped\\index", "ERR-05", FixKind.REMOVE_CASE),
    ("java.lang.RuntimeException: duplicated id: caso", "ERR-06", FixKind.RENAME_DUPLICATES),
    ("iped.exception.IPEDException: Image not found: E:\\img.E01", "ERR-07", FixKind.NONE),
    ("java.lang.OutOfMemoryError: Java heap space", "ERR-08", FixKind.INCREASE_MEMORY),
    ("org.apache.lucene.index.IndexFormatTooOldException: Format version is not supported",
     "ERR-09", FixKind.PER_VERSION_SERVERS),
    ("org.apache.lucene.store.LockObtainFailedException: Lock held by another program", "ERR-10", FixKind.NONE),
    ("Error: Could not find or load main class iped.engine.webapi.Main", "ERR-12", FixKind.SELECT_JAR),
    ("java.nio.file.AccessDeniedException: D:\\casos\\c1", "ERR-13", FixKind.RUN_AS_ADMIN),
    ("org.apache.lucene.index.CorruptIndexException: checksum failed", "ERR-15", FixKind.NONE),
    ("Invalid maximum heap size: -Xmx99999999m", "ERR-16", FixKind.RESET_MEMORY),
    ("java.lang.UnsatisfiedLinkError: no tsk_jni in java.library.path", "ERR-17", FixKind.NONE),
])
def test_known_errors(line, code, fix):
    issues = analyze_log(["some noise", line])
    match = [i for i in issues if i.code == code]
    assert match, issues
    assert match[0].fix is fix
    assert match[0].evidence == line.strip()


def test_bind_on_foreign_ip_is_not_a_busy_port():
    assert codes(["java.net.BindException: Cannot assign requested address"]) == ["ERR-04"]


def test_index_not_found_extracts_target():
    issue = analyze_log(["Index not found: D:\\casos\\c1\\iped\\index"])[0]
    assert issue.target == "D:\\casos\\c1\\iped\\index"


def test_no_errors_in_clean_log():
    assert analyze_log(["Jersey app started with WADL available at http://0.0.0.0:8080/"]) == []


def test_each_rule_reported_once():
    lines = ["OutOfMemoryError"] * 5
    assert codes(lines) == ["ERR-08"]


def test_unknown_failure_picks_exception_line():
    issue = unknown_failure(["a", "java.lang.IllegalStateException: boom", "at x.y"], 1)
    assert issue.code == "ERR-14"
    assert "IllegalStateException" in issue.evidence
    assert "1" in issue.cause


def test_unknown_failure_empty_log():
    assert unknown_failure([], 3).evidence == ""
