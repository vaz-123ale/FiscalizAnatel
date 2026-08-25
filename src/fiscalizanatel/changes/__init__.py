"""Detecção e reconhecimento de mudanças entre snapshots."""

from .service import ChangeService, compare_records

__all__ = ["ChangeService", "compare_records"]
