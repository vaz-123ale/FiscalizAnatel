"""Contrato de autenticação substituível para implantação futura."""

from .provider import DisabledAuthProvider, Role, require_role

__all__ = ["DisabledAuthProvider", "Role", "require_role"]
