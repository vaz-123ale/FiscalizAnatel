"""Falhas esperadas e tratáveis do conector Anatel Postes."""


class AnatelPostesError(RuntimeError):
    """Erro base da fonte."""


class PostesSchemaDriftError(AnatelPostesError):
    """O arquivo público não corresponde ao esquema validado."""


class PostesDownloadError(AnatelPostesError):
    """O download não pôde ser concluído com integridade."""
