"""Erros específicos, preservando a causa técnica."""


class PncpError(RuntimeError):
    pass


class PncpTimeoutError(PncpError):
    pass


class PncpConnectionError(PncpError):
    pass


class PncpHttpError(PncpError):
    pass


class PncpEmptyResponseError(PncpError):
    pass


class PncpInvalidContentTypeError(PncpError):
    pass


class PncpInvalidJsonError(PncpError):
    pass


class PncpSchemaDriftError(PncpError):
    pass


class PncpRateLimitError(PncpError):
    pass
