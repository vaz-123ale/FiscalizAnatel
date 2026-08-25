"""Testes da hierarquia de identidade A–D."""

from fiscalizanatel.identity.resolver import (
    IdentityAction,
    IdentityEvidence,
    IdentityLevel,
    resolve_identity,
)


def test_nivel_a_aceita_apenas_cnpj_exato() -> None:
    decision = resolve_identity(
        IdentityEvidence(
            left_cnpj="11.222.333/0001-81",
            right_cnpj="11222333000181",
            left_name="Empresa Antiga",
            right_name="Nome Diferente",
        )
    )
    assert decision.level is IdentityLevel.DETERMINISTIC
    assert decision.action is IdentityAction.ACCEPT
    assert decision.productive_link
    assert decision.confidence == 1.0


def test_nivel_b_exige_referencia_documental() -> None:
    without_reference = resolve_identity(IdentityEvidence(documentary_cnpj_match=True))
    with_reference = resolve_identity(
        IdentityEvidence(
            documentary_cnpj_match=True,
            document_reference="rdap:https://example.test/entity/1",
        )
    )
    assert without_reference.level is IdentityLevel.WEAK
    assert with_reference.level is IdentityLevel.DOCUMENTARY
    assert with_reference.productive_link


def test_nivel_c_somente_sugere_revisao() -> None:
    decision = resolve_identity(
        IdentityEvidence(
            left_name="Conexão Carioca Telecom Ltda",
            right_name="Conexao Carioca Telecom LTDA",
            same_domain=True,
            same_address=True,
        )
    )
    assert decision.level is IdentityLevel.CORROBORATED
    assert decision.action is IdentityAction.HUMAN_REVIEW
    assert not decision.productive_link


def test_nivel_d_nome_parecido_nao_cria_vinculo() -> None:
    decision = resolve_identity(
        IdentityEvidence(left_name="Rede Exemplo Telecom", right_name="Rede Exemplo Telecom")
    )
    assert decision.level is IdentityLevel.WEAK
    assert decision.action is IdentityAction.STORE_CANDIDATE
    assert not decision.productive_link


def test_cnpjs_conflitantes_nao_sao_superados_pelo_nome() -> None:
    decision = resolve_identity(
        IdentityEvidence(
            left_cnpj="11222333000181",
            right_cnpj="11444777000161",
            left_name="Mesmo Nome Telecom",
            right_name="Mesmo Nome Telecom",
            documentary_cnpj_match=True,
            document_reference="rdap:https://example.test/entity/1",
        )
    )
    assert decision.level is IdentityLevel.WEAK
    assert not decision.productive_link
