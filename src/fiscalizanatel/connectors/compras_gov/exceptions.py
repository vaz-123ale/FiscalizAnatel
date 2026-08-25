"""Falhas controladas do conector Compras.gov.br."""


class ComprasGovError(RuntimeError):
    pass


class DownloadSizeError(ComprasGovError):
    pass


class IncompleteDownloadError(ComprasGovError):
    pass


class CsvSchemaError(ComprasGovError):
    pass


class CsvFormatError(ComprasGovError):
    pass
