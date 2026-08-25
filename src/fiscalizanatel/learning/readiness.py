"""Portoes de prontidao que impedem treinamento prematuro."""

from dataclasses import dataclass


class LearningNotReady(RuntimeError):
    """O conjunto ainda nao satisfaz os requisitos metodologicos."""


@dataclass(frozen=True, slots=True)
class ReadinessReport:
    ready: bool
    blockers: tuple[str, ...]

    def require_ready(self) -> None:
        if not self.ready:
            raise LearningNotReady("; ".join(self.blockers))
