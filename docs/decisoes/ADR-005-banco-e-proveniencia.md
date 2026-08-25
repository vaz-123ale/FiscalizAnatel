# ADR-005 — Banco reconstruível e proveniência obrigatória

- **Status:** aceito
- **Data:** 24 de agosto de 2026

## Decisão

`data/fiscalizanatel.duckdb` é um artefato local reconstruível e ignorado pelo Git. Sua construção ocorre em arquivo temporário e a versão anterior só é substituída após a carga e a criação das restrições. O banco lê exclusivamente os Parquets canônicos de `data/processed/`; arquivos brutos e CSVs de inspeção nunca são consultados pelo DuckDB.

Toda linha derivada não vazia possui `source_id` e `evidence_id`. IDs são SHA-256 estáveis com namespace, permitindo reproduzir vínculos sem expor uma interpretação como fato de origem.

## Temporalidade

Para entidades e autorizações, `valid_from` representa o instante do snapshot, não início jurídico de vigência. Para acessos e seus vínculos, representa o mês de referência. Datas de inclusão publicadas pela Anatel são conservadas separadamente e não são convertidas em vigência.

## Identidade

Vínculos entre entidade, registro SCM e acesso declarado usam apenas igualdade de CNPJ normalizado. A confiança metodológica da igualdade é `1.0` e o vínculo de identidade recebe `accepted_automatic`; isso não equivale a conclusão regulatória nem dispensa revisão humana de uma classificação posterior.

Na coleta atual, 37 CNPJs presentes no recorte de acessos não possuem correspondência na fotografia de prestadoras SCM. Eles permanecem em `declared_access` com sua proveniência, mas não recebem vínculo e não são automaticamente classificados como irregulares.

## Tabelas futuras vazias

`internet_resource` existe sem linhas porque o NIC.br está fora do MVP até esclarecimento da licença. `identity_candidate` separa sugestões C/D dos vínculos produtivos e começa vazia. `rule_result` e `assessment` também existem sem linhas porque regras e classificações ainda não foram aprovadas. Estrutura vazia não será confundida com ausência de ocorrências no mundo real.

## Reconstrução e auditoria

```powershell
$env:PYTHONPATH = "src"
python scripts/build_database.py
python scripts/validate_database.py
```

O segundo comando verifica tabelas, contagens, proveniência e CNPJs de acessos ainda não relacionados.
