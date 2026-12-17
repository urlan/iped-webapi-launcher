"""Tests for the 'copy question for an AI' prompt."""
from iped_launcher.domain.ai_prompt import MAX_LOG_LINES, DiagnosticContext, build_ai_prompt
from iped_launcher.domain.issues import Issue


def test_prompt_contains_everything():
    ctx = DiagnosticContext(
        issues=[Issue("ERR-03", "Porta ocupada", "Outra aplicação usa a porta.", "x",
                      evidence="java.net.BindException: Address already in use")],
        log_lines=["linha 1", "java.net.BindException: Address already in use"],
        os_info="Windows 11", java_info="Java 11.0.13", jar_info=r"C:\iped\lib\iped-webapi.jar",
        command="java -jar iped-webapi.jar", cases=["a | D:\\a | IPED 4.2.0"], is_admin=True)
    text = build_ai_prompt(ctx)
    for expected in ["sem rodeios", "Windows 11", "Java 11.0.13", "ERR-03", "Address already in use",
                     "a | D:\\a | IPED 4.2.0", "administrador: sim", "```"]:
        assert expected in text, expected


def test_log_is_truncated():
    lines = [f"l{i}" for i in range(500)]
    text = build_ai_prompt(DiagnosticContext(log_lines=lines))
    assert "l499" in text
    assert "l0\n" not in text
    assert f"Últimas {MAX_LOG_LINES} linhas" in text


def test_empty_context():
    text = build_ai_prompt(DiagnosticContext())
    assert "não encontrado" in text
    assert "(sem informação)" in text
