"""Imprime registros reais do Compras.gov.br para validação manual auditável."""

from pathlib import Path

import duckdb

database = Path(__file__).resolve().parents[1] / "data/fiscalizanatel.duckdb"
with duckdb.connect(str(database), read_only=True) as connection:
    rows = connection.execute(
        "SELECT o.raw_reference, o.object_text, o.legal_name, o.cnpj_normalized, o.relevance, "
        "c.identity_status, c.regulatory_status, o.municipality_code, o.source_row_number "
        "FROM external_observation o JOIN candidate_link l USING(observation_id) "
        "JOIN candidate_entity c USING(candidate_id) "
        "WHERE o.source_type='compras_gov_open_data' "
        "ORDER BY relevance, raw_reference"
    ).df()
print(rows.to_json(orient="records", force_ascii=True))
