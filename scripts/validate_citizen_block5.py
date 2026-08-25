"""Auditoria somente leitura das invariantes cidadãs no banco local."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb

from fiscalizanatel.reports.dossier import render_dossier_html
from fiscalizanatel.ui.operational import load_operational_case

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data/fiscalizanatel.duckdb"


def main() -> None:
    with duckdb.connect(str(DATABASE), read_only=True) as connection:
        rows = connection.execute(
            "SELECT c.candidate_id,c.canonical_cnpj,c.identity_status,c.identity_method,"
            "c.evidence_strength,o.source_type,o.source_name,o.territorial_basis,"
            "o.territorial_confidence,o.purchasing_unit,o.contracting_org "
            "FROM candidate_entity c JOIN candidate_link l USING(candidate_id) "
            "JOIN external_observation o USING(observation_id) "
            "WHERE c.created_by='citizen_moderation'"
        ).fetchdf()
    checks: list[dict[str, object]] = []
    for row in rows.to_dict("records"):
        assert str(row["source_type"]).startswith("citizen_assisted")
        assert row["purchasing_unit"] is None and row["contracting_org"] is None
        assert row["territorial_basis"] == "citizen_reported_municipality"
        if not row["canonical_cnpj"]:
            assert row["identity_status"] == "insufficient"
            assert row["identity_method"] == "none"
            case = load_operational_case(
                "radar",
                row["candidate_id"],
                database=DATABASE,
                demo_path=ROOT / "data/demo/cases.json",
                priority_config=ROOT / "config/priority_rules.json",
            )
            report = render_dossier_html(case, [])
            assert "Correspondência por CNPJ completo" not in report
            assert "PNCP" not in report
            assert "Unidade compradora" not in report
            assert "Identidade jurídica não resolvida" in report
        checks.append(row)
    print(json.dumps({"citizen_candidates": len(checks), "status": "ok"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
