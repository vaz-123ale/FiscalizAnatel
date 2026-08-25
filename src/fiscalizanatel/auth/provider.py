"""Papéis mínimos; autenticação permanece desativada no protótipo local."""

from dataclasses import dataclass
from enum import StrEnum


class Role(StrEnum):
    CONSULTA = "consulta"
    ANALISTA = "analista"
    REVISOR = "revisor"
    ADMINISTRADOR = "administrador"


ROLE_ORDER = {role: index for index, role in enumerate(Role)}


@dataclass(frozen=True, slots=True)
class DisabledAuthProvider:
    enabled: bool = False
    reason: str = "Autenticação não configurada; execução local demonstrativa."

    def current_role(self) -> Role:
        return Role.ADMINISTRADOR


def require_role(current: Role, required: Role) -> None:
    if ROLE_ORDER[current] < ROLE_ORDER[required]:
        raise PermissionError(f"A operação exige papel {required.value}.")
