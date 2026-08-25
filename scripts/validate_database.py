"""Audita chaves, contagens e proveniência do banco mínimo."""

from pathlib import Path

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE = PROJECT_ROOT / "data/fiscalizanatel.duckdb"
TABLES = (
    "source_snapshot",
    "legal_entity",
    "authorization",
    "declared_access",
    "internet_resource",
    "identity_edge",
    "identity_candidate",
    "rule_result",
    "assessment",
    "external_observation",
    "candidate_entity",
    "candidate_link",
    "network_resource",
    "candidate_network_link",
    "evidence_item",
    "pipeline_run",
)


if __name__ == "__main__":
    with duckdb.connect(str(DATABASE), read_only=True) as connection:
        actual_tables = {row[0] for row in connection.execute("SHOW TABLES").fetchall()}
        if actual_tables != set(TABLES):
            raise RuntimeError(f"Tabelas divergentes: {sorted(actual_tables)}")
        for table in TABLES:
            count = connection.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
            print(f"{table}: {count}")
        for table in (
            "legal_entity",
            "authorization",
            "declared_access",
            "identity_edge",
            "identity_candidate",
            "rule_result",
            "assessment",
        ):
            missing = connection.execute(
                f'SELECT count(*) FROM "{table}" WHERE source_id IS NULL OR evidence_id IS NULL'
            ).fetchone()[0]
            if missing:
                raise RuntimeError(f"{table} possui {missing} linhas sem proveniência")
        unmatched = connection.execute(
            "SELECT count(DISTINCT d.cnpj) FROM declared_access d "
            "LEFT JOIN legal_entity l USING (cnpj) WHERE l.cnpj IS NULL"
        ).fetchone()[0]
        edge_counts = connection.execute(
            "SELECT relation, count(*) FROM identity_edge GROUP BY relation ORDER BY relation"
        ).fetchall()
        rule_states = connection.execute(
            "SELECT rule_id, state, count(*) FROM rule_result "
            "GROUP BY rule_id, state ORDER BY rule_id, state"
        ).fetchall()
        assessment_classes = connection.execute(
            "SELECT class, count(*) FROM assessment GROUP BY class ORDER BY class"
        ).fetchall()
        print(f"cnpjs_de_acessos_sem_entidade_scm: {unmatched}")
        print(f"vinculos: {edge_counts}")
        print(f"estados_regras: {rule_states}")
        print(f"classes_avaliacao: {assessment_classes}")
        print("PROVENIENCIA OK")
