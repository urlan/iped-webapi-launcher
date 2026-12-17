"""Tests for the checks before start and the server plans (SPEC PRE-01..10)."""
from pathlib import Path

from helpers import make_case, make_jar

from iped_launcher.domain.issues import FixKind
from iped_launcher.domain.java_version import JavaCandidate, JavaOrigin
from iped_launcher.domain.models import AppConfig, CaseSource, NetworkSettings
from iped_launcher.services.preflight import Preflight, PreflightDeps

JAVA11 = JavaCandidate("java11", 11, JavaOrigin.IPED, "11.0.13")


def deps(java=JAVA11, probed=None, port_free=True, host_local=True):
    return PreflightDeps(
        java_finder=lambda root, cases: (java, probed if probed is not None else ([java] if java else [])),
        port_free=lambda host, port: port_free if isinstance(port_free, bool) else port in port_free,
        host_local=lambda host: host_local)


def setup(tmp_path, *cases, jar_version="4.2.0", lucene="9.2.0", **config_kwargs):
    jar = make_jar(tmp_path / "iped" / "lib" / "iped-webapi.jar", jar_version, lucene)
    return AppConfig(cases=list(cases), jar_path=str(jar), **config_kwargs)


def codes(result):
    return [i.code for i in result.issues]


def test_happy_path(tmp_path):
    case = make_case(tmp_path, "c1", "4.2.0", "9.2.0")
    result = Preflight(deps()).run(setup(tmp_path, CaseSource("c1", str(case))))
    assert result.ok
    plan = result.plans[0]
    assert (plan.host, plan.port) == ("0.0.0.0", 8080)
    assert plan.java == JAVA11
    assert plan.working_dir == str(tmp_path / "iped")


def test_no_cases(tmp_path):
    result = Preflight(deps()).run(setup(tmp_path))
    assert codes(result) == ["PRE-01"]
    assert result.issues[0].fix is FixKind.ADD_CASES


def test_missing_and_invalid_case(tmp_path):
    (tmp_path / "notcase").mkdir()
    config = setup(tmp_path, CaseSource("a", str(tmp_path / "gone")), CaseSource("b", str(tmp_path / "notcase")))
    result = Preflight(deps()).run(config)
    assert codes(result) == ["PRE-02", "PRE-02"]
    assert all(i.fix is FixKind.REMOVE_CASE for i in result.issues)
    assert "iped\\index" in result.issues[1].cause


def test_duplicate_ids(tmp_path):
    case = make_case(tmp_path, "c1")
    result = Preflight(deps()).run(setup(tmp_path, CaseSource("x", str(case)), CaseSource("x", str(case))))
    assert "PRE-03" in codes(result)


def test_jar_missing_auto_and_manual(tmp_path):
    case = make_case(tmp_path, "c1")
    config = AppConfig(cases=[CaseSource("c", str(case))], jar_path=str(tmp_path / "nope.jar"))
    assert Preflight(deps()).run(config).issues[0].fix is FixKind.SEARCH_JAR
    config.jar_manual = True
    assert Preflight(deps()).run(config).issues[0].fix is FixKind.SELECT_JAR


def test_java_missing_and_old(tmp_path):
    case = make_case(tmp_path, "c1")
    config = setup(tmp_path, CaseSource("c", str(case)))
    missing = Preflight(deps(java=None, probed=[])).run(config)
    assert codes(missing) == ["PRE-05"] and missing.issues[0].fix is FixKind.INSTALL_JAVA
    old = Preflight(deps(java=None, probed=[JavaCandidate("j8", 8, version_text="1.8.0_281")])).run(config)
    assert codes(old) == ["PRE-06"] and "1.8.0_281" in old.issues[0].cause
    assert not old.ok


def test_port_busy(tmp_path):
    case = make_case(tmp_path, "c1")
    result = Preflight(deps(port_free=False)).run(setup(tmp_path, CaseSource("c", str(case))))
    assert codes(result) == ["PRE-08"]
    assert result.issues[0].fix is FixKind.CHANGE_PORT


def test_bad_host(tmp_path):
    case = make_case(tmp_path, "c1")
    config = setup(tmp_path, CaseSource("c", str(case)), network=NetworkSettings(False, "999.1.1.1", 8080))
    assert Preflight(deps()).run(config).issues[0].fix is FixKind.USE_ANY_HOST
    config.network = NetworkSettings(False, "10.9.9.9", 8080)
    result = Preflight(deps(host_local=False)).run(config)
    assert result.issues[0].title == "IP não pertence a esta máquina"


def test_version_mismatch_and_per_version_plans(tmp_path):
    new = make_case(tmp_path, "new", "4.2.0", "9.2.0")
    old = make_case(tmp_path, "old", "4.1.4", "8.11.1", with_jre=True)
    config = setup(tmp_path, CaseSource("new", str(new)), CaseSource("old", str(old)))
    mismatch = Preflight(deps()).run(config)
    assert codes(mismatch) == ["PRE-09"]
    assert mismatch.issues[0].fix is FixKind.PER_VERSION_SERVERS
    assert "old (IPED 4.1.4 · Lucene 8.11.1)" in mismatch.issues[0].cause

    config.per_version_servers = True
    seen_case_javas = []
    d = deps()
    d.java_finder = lambda root, case_javas: (seen_case_javas.append(case_javas) or JAVA11, [JAVA11])
    result = Preflight(d).run(config)
    assert result.ok
    assert [(p.label, p.port, [c.id for c in p.cases]) for p in result.plans] == [
        ("IPED 4.2.0", 8080, ["new"]), ("IPED 4.1.4", 8081, ["old"])]
    assert result.plans[1].jar == str(Path(old) / "iped" / "lib" / "iped-webapi.jar")
    assert seen_case_javas[1][0].endswith("java.exe")


def test_per_version_without_own_jar(tmp_path):
    old = make_case(tmp_path, "old", lucene="8.11.1")
    config = setup(tmp_path, CaseSource("old", str(old)), per_version_servers=True)
    result = Preflight(deps()).run(config)
    assert codes(result) == ["PRE-10"]


def test_second_port_busy_in_per_version(tmp_path):
    new = make_case(tmp_path, "new", "4.2.0", "9.2.0")
    old = make_case(tmp_path, "old", "4.1.4", "8.11.1")
    config = setup(tmp_path, CaseSource("new", str(new)), CaseSource("old", str(old)), per_version_servers=True)
    result = Preflight(deps(port_free={8080})).run(config)
    assert codes(result) == ["PRE-08"]
    assert "8081" in result.issues[0].title
