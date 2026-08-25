"""Validação server-side e minimização de entradas voluntárias."""

from __future__ import annotations

import html
import ipaddress
import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import urlsplit

CPF_RE = re.compile(r"(?<!\d)\d{3}[.\s]?\d{3}[.\s]?\d{3}[-\s]?\d{2}(?!\d)")
CARD_RE = re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")
PASSWORD_RE = re.compile(r"(?i)\b(?:senha|password|passcode)\s*[:=]\s*\S+")
HTML_RE = re.compile(r"<[^>]*>")
DOMAIN_RE = re.compile(
    r"(?=^.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
    r"[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?$",
    re.I,
)
ALNUM_CNPJ_RE = re.compile(r"^[A-Z0-9]{12}\d{2}$")


class ValidationError(ValueError):
    """Entrada recusada sem ecoar conteúdo sensível."""


@dataclass(frozen=True)
class SafeURL:
    value: str
    domain: str


def normalize_text(value: object, *, maximum: int, field: str) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).strip()
    text = HTML_RE.sub("", text)
    text = html.escape(text, quote=True)
    text = " ".join(text.split())
    if len(text) > maximum:
        raise ValidationError(f"{field}: limite de {maximum} caracteres excedido")
    return text


def prohibited_pattern(value: str) -> str | None:
    raw = html.unescape(value)
    if CPF_RE.search(raw):
        return "cpf"
    if PASSWORD_RE.search(raw):
        return "credencial"
    for match in CARD_RE.finditer(raw):
        digits = re.sub(r"\D", "", match.group())
        if 13 <= len(digits) <= 19 and _luhn(digits):
            return "cartao"
    return None


def _luhn(digits: str) -> bool:
    total = 0
    parity = len(digits) % 2
    for index, char in enumerate(digits):
        number = int(char)
        if index % 2 == parity:
            number *= 2
            if number > 9:
                number -= 9
        total += number
    return total % 10 == 0


def normalize_cnpj(value: str | None) -> tuple[str | None, str | None]:
    if not value:
        return None, None
    raw = normalize_text(value, maximum=32, field="CNPJ").upper()
    compact = re.sub(r"[^A-Z0-9]", "", html.unescape(raw))
    if len(compact) != 14 or not ALNUM_CNPJ_RE.fullmatch(compact):
        raise ValidationError("CNPJ inválido")
    if compact.isdigit() and not _valid_numeric_cnpj(compact):
        raise ValidationError("CNPJ numérico com dígitos verificadores inválidos")
    return raw, compact


def _valid_numeric_cnpj(value: str) -> bool:
    if value == value[0] * 14:
        return False

    def digit(base: str, weights: list[int]) -> str:
        remainder = sum(int(n) * w for n, w in zip(base, weights, strict=True)) % 11
        return str(0 if remainder < 2 else 11 - remainder)

    first = digit(value[:12], [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    second = digit(value[:12] + first, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    return value[-2:] == first + second


def validate_domain(value: str | None) -> str | None:
    if not value:
        return None
    domain = normalize_text(value, maximum=253, field="Domínio").lower().rstrip(".")
    if domain == "localhost" or not DOMAIN_RE.fullmatch(domain):
        raise ValidationError("Domínio inválido")
    try:
        address = ipaddress.ip_address(domain.strip("[]"))
    except ValueError:
        return domain
    if not address.is_global:
        raise ValidationError("Endereço interno ou não público bloqueado")
    return domain


def validate_url(value: str | None) -> SafeURL | None:
    if not value:
        return None
    normalized = unicodedata.normalize("NFKC", value).strip()
    if len(normalized) > 500:
        raise ValidationError("URL excede 500 caracteres")
    parsed = urlsplit(normalized)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
        raise ValidationError("Somente URLs HTTP/HTTPS são aceitas")
    if parsed.username or parsed.password:
        raise ValidationError("URL com credenciais não é aceita")
    host = parsed.hostname.lower().rstrip(".")
    if host == "localhost" or host.endswith(".localhost"):
        raise ValidationError("localhost bloqueado")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if not DOMAIN_RE.fullmatch(host):
            raise ValidationError("Host da URL inválido") from None
    else:
        if not address.is_global:
            raise ValidationError("Endereço interno ou não público bloqueado")
    return SafeURL(html.escape(normalized, quote=True), host)


def validate_ip(value: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
    try:
        address = ipaddress.ip_address(unicodedata.normalize("NFKC", value).strip())
    except ValueError as exc:
        raise ValidationError("IP inválido") from exc
    if not address.is_global:
        raise ValidationError("Somente IP público global pode ser consultado")
    return address


def validate_asn(value: str | int | None) -> int | None:
    if value in (None, ""):
        return None
    text = str(value).strip().upper().removeprefix("AS")
    if not text.isdigit() or not 1 <= int(text) <= 4_294_967_295:
        raise ValidationError("ASN inválido")
    return int(text)


def csv_safe(value: object) -> str:
    text = str(value or "")
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text
