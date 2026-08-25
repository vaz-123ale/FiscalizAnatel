"""Parser isolado para fixtures de ASN/prefixo; não coleta a fonte real."""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass

from fiscalizanatel.identity.resolver import normalize_identifier


@dataclass(frozen=True, slots=True)
class OrganizationResource:
    asn: int
    organization: str
    cnpj: str | None


@dataclass(frozen=True, slots=True)
class PrefixResource:
    asn: int
    prefix: str
    ip_version: int
    cnpj: str | None


def parse_asn(value: str) -> int:
    text = value.strip().upper().removeprefix("AS")
    if not text.isdigit():
        raise ValueError(f"ASN inválido: {value}")
    asn = int(text)
    if not 1 <= asn <= 4_294_967_294:
        raise ValueError(f"ASN fora do intervalo válido: {value}")
    return asn


def parse_prefix(value: str) -> tuple[str, int]:
    try:
        network = ipaddress.ip_network(value.strip(), strict=True)
    except ValueError as error:
        raise ValueError(f"Prefixo inválido: {value}") from error
    return network.with_prefixlen, network.version


def parse_synthetic_lines(
    lines: list[str],
) -> tuple[list[OrganizationResource], list[PrefixResource]]:
    """Interpreta linhas pipe de teste sem acessar ou produzir dados NIC.br reais."""

    organizations: list[OrganizationResource] = []
    prefixes: list[PrefixResource] = []
    for line_number, line in enumerate(lines, start=1):
        fields = line.rstrip("\r\n").split("|")
        if len(fields) < 3:
            raise ValueError(f"Linha {line_number} possui menos de três campos")
        asn = parse_asn(fields[0])
        organization = fields[1].strip()
        cnpj = normalize_identifier(fields[2])
        organizations.append(OrganizationResource(asn, organization, cnpj))
        for raw_prefix in fields[3:]:
            if not raw_prefix.strip():
                continue
            prefix, version = parse_prefix(raw_prefix)
            prefixes.append(PrefixResource(asn, prefix, version, cnpj))
    return organizations, prefixes
