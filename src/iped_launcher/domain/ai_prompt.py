"""Builds a ready-to-paste prompt so the user can ask an AI for the exact fix."""
from dataclasses import dataclass, field
from typing import List

from .issues import Issue

MAX_LOG_LINES = 80


@dataclass
class DiagnosticContext:
    """Everything an AI needs to understand the failure."""

    issues: List[Issue] = field(default_factory=list)
    log_lines: List[str] = field(default_factory=list)
    os_info: str = ""
    java_info: str = ""
    jar_info: str = ""
    command: str = ""
    cases: List[str] = field(default_factory=list)
    is_admin: bool = False


_INSTRUCTIONS = (
    "Você é especialista em IPED (Indexador e Processador de Evidências Digitais, da Polícia Federal), "
    "Java e Windows. Eu tento iniciar o servidor iped-webapi.jar e ocorre o erro abaixo.\n"
    "Responda SOMENTE com a solução exata, sem rodeios e sem teoria:\n"
    "1. Uma frase com a causa.\n"
    "2. Passos numerados para corrigir, com os comandos prontos para copiar e colar no Windows "
    "(PowerShell ou Prompt de Comando).\n"
    "3. Como confirmar que o problema foi resolvido.\n"
    "Se faltar informação, diga exatamente qual comando eu devo executar para obtê-la."
)


def _section(title: str, lines: List[str]) -> str:
    body = "\n".join(lines) if lines else "(sem informação)"
    return f"## {title}\n{body}"


def _issue_lines(issues: List[Issue]) -> List[str]:
    result = []
    for issue in issues:
        result.append(f"- [{issue.code}] {issue.title}: {issue.cause}")
        if issue.evidence:
            result.append(f"  Linha do log: {issue.evidence}")
    return result


def build_ai_prompt(ctx: DiagnosticContext) -> str:
    """Return the full prompt text in Portuguese."""
    environment = [
        f"- Sistema: {ctx.os_info or 'desconhecido'}",
        f"- Ferramenta executada como administrador: {'sim' if ctx.is_admin else 'não'}",
        f"- Java: {ctx.java_info or 'não encontrado'}",
        f"- iped-webapi.jar: {ctx.jar_info or 'não definido'}",
        f"- Comando executado: {ctx.command or '(o servidor não chegou a ser executado)'}",
    ]
    log_tail = ctx.log_lines[-MAX_LOG_LINES:]
    parts = [
        _INSTRUCTIONS,
        _section("Ambiente", environment),
        _section("Casos (id | pasta | versão)", [f"- {c}" for c in ctx.cases]),
        _section("Problemas detectados pela ferramenta", _issue_lines(ctx.issues)),
        f"## Últimas {len(log_tail)} linhas do log\n```\n" + "\n".join(log_tail) + "\n```",
    ]
    return "\n\n".join(parts) + "\n"
