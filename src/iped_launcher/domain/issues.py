"""Problems found before or during the server start (SPEC PRE, ERR, FIX)."""
from dataclasses import dataclass
from enum import Enum


class Severity(Enum):
    """How serious an issue is."""

    ERROR = "erro"
    WARNING = "aviso"


class FixKind(Enum):
    """Automatic corrections the launcher knows how to apply."""

    NONE = ""
    INSTALL_JAVA = "Instalar o Java 11"
    CHANGE_PORT = "Usar a próxima porta livre"
    USE_ANY_HOST = "Usar o IP 0.0.0.0"
    SELECT_JAR = "Escolher o iped-webapi.jar"
    SEARCH_JAR = "Procurar o jar nos discos"
    REMOVE_CASE = "Remover o caso da lista"
    RENAME_DUPLICATES = "Corrigir os nomes"
    INCREASE_MEMORY = "Aumentar a memória do Java"
    RESET_MEMORY = "Usar a memória padrão"
    RUN_AS_ADMIN = "Reiniciar como administrador"
    PER_VERSION_SERVERS = "Iniciar um servidor por versão"
    ADD_CASES = "Adicionar uma pasta de caso"


@dataclass(frozen=True)
class Issue:
    """One problem with cause, solution and an optional automatic fix."""

    code: str
    title: str
    cause: str
    solution: str
    severity: Severity = Severity.ERROR
    fix: FixKind = FixKind.NONE
    evidence: str = ""
    target: str = ""

    @property
    def is_error(self) -> bool:
        """True if the issue blocks the server start."""
        return self.severity is Severity.ERROR

    @property
    def has_fix(self) -> bool:
        """True if the launcher can correct it automatically."""
        return self.fix is not FixKind.NONE
