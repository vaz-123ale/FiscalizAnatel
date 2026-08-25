"""Conector da listagem pública de registros de compartilhamento de postes."""

from fiscalizanatel.connectors.anatel_postes.client import AnatelPostesClient
from fiscalizanatel.connectors.anatel_postes.processor import process_workbook

__all__ = ["AnatelPostesClient", "process_workbook"]
