"""Testes exclusivamente sintéticos do parser futuro de ASN e prefixos."""

import pytest

from fiscalizanatel.identity.internet_resources import (
    parse_asn,
    parse_prefix,
    parse_synthetic_lines,
)


def test_asn_e_prefixos_ipv4_ipv6_multiplos() -> None:
    organizations, prefixes = parse_synthetic_lines(
        [
            "AS64496|Empresa Fictícia Alfa|00.000.000/0000-00|192.0.2.0/24|2001:db8::/32",
            "64497|Empresa Fictícia Beta|00.000.000/0000-00|198.51.100.0/24",
        ]
    )

    assert [organization.asn for organization in organizations] == [64496, 64497]
    assert len({organization.cnpj for organization in organizations}) == 1
    assert [(prefix.asn, prefix.prefix, prefix.ip_version) for prefix in prefixes] == [
        (64496, "192.0.2.0/24", 4),
        (64496, "2001:db8::/32", 6),
        (64497, "198.51.100.0/24", 4),
    ]


@pytest.mark.parametrize("value", ["ASX", "AS0", "4294967295", "-1"])
def test_asn_invalido_e_rejeitado(value: str) -> None:
    with pytest.raises(ValueError, match="ASN"):
        parse_asn(value)


@pytest.mark.parametrize("value", ["192.0.2.1/24", "2001:db8::1/32", "não-é-prefixo"])
def test_prefixo_nao_parseavel_e_rejeitado(value: str) -> None:
    with pytest.raises(ValueError, match="Prefixo inválido"):
        parse_prefix(value)
