from pathlib import Path

import pandas as pd
import pytest

from scripts.probe_operational_presence import FORBIDDEN, QUERY, validate_aggregated


def test_probe_query_is_aggregated_and_does_not_select_individual_identifiers() -> None:
    lowered = QUERY.casefold()
    assert "group by municipality, asn" in lowered
    assert "client.network.asnumber" in lowered
    assert not any(f" {field}," in lowered for field in FORBIDDEN)


def test_probe_threshold_is_configurable_processing_not_legal_rule() -> None:
    frame = pd.DataFrame(
        [
            {
                "municipality": "Rio de Janeiro",
                "asn": 22548,
                "measurement_count": 5,
                "distinct_days": 3,
            },
            {
                "municipality": "Nova Iguaçu",
                "asn": 12345,
                "measurement_count": 4,
                "distinct_days": 3,
            },
        ]
    )
    result = validate_aggregated(frame)
    assert result["passes_exploratory_threshold"].tolist() == [True, False]


def test_probe_rejects_personal_or_individual_fields() -> None:
    frame = pd.DataFrame(
        [
            {
                "municipality": "Rio de Janeiro",
                "asn": 1,
                "measurement_count": 5,
                "distinct_days": 3,
                "ip": "192.0.2.1",
            }
        ]
    )
    with pytest.raises(ValueError, match="sensíveis"):
        validate_aggregated(frame)


def test_current_probe_is_truthful_and_never_fabricates_numbers() -> None:
    path = Path(__file__).resolve().parents[1] / "data/metadata/operational_presence_probe.json"
    if not path.exists():
        pytest.skip("Prova ainda não executada")
    import json

    payload = json.loads(path.read_text(encoding="utf-8"))
    # "privacy.forbidden_persistence" documenta os campos proibidos por nome; o
    # que não pode existir são esses campos como CHAVES de dado real medido/inferido.
    measured_and_inferred = json.dumps(
        {**payload.get("measured", {}), **payload.get("inferred", {})}
    ).casefold()
    assert not any(f'"{field}"' in measured_and_inferred for field in FORBIDDEN)
    if payload["status"] == "NAO_EXECUTADA":
        assert payload["measured"]["measurements_received"] == 0
        assert payload["measured"]["exact_identities"] == 0
    else:
        # Sucesso só é aceito com hash do arquivo agregado de origem: nunca um
        # número de medições "solto" sem proveniência verificável.
        assert payload.get("source_sha256")
        assert payload["measured"]["aggregated_rows"] > 0
