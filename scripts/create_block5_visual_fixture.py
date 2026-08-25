"""Cria, de forma idempotente, o cenário visual sintético solicitado no Bloco 5."""

from datetime import date
from pathlib import Path

from fiscalizanatel.citizen.service import CitizenObservationService

ROOT = Path(__file__).resolve().parents[1]
service = CitizenObservationService(
    ROOT / "data/citizen_observations.sqlite3",
    radar_database=ROOT / "data/fiscalizanatel.duckdb",
)
result = service.submit(
    {
        "municipality_code": "3303500",
        "municipality_basis": "código IBGE selecionado",
        "brand_name": "Fibra Exemplo B",
        "observation_type": "atendimento comercial",
        "observation_date": date.today().isoformat(),
        "factual_description": (
            "Oferta sintética de internet por fibra apresentada em atendimento comercial."
        ),
        "good_faith": True,
        "not_proof": True,
        "processing_consent": True,
    },
    idempotency_token="block5-visual-fibra-exemplo-b-v1",
    is_synthetic=True,
)
observation_id = result["observation_id"]
row = next(
    item
    for item in service.list_observations(synthetic=True)
    if item["observation_id"] == observation_id
)
if row["moderation_status"] == "aguardando validação":
    service.moderate(
        observation_id,
        "validar fato",
        "Validação automatizada do fixture",
        "Evento sintético separado para comprovar a validação factual no roteiro visual.",
    )
    service.moderate(
        observation_id,
        "encaminhar à triagem",
        "Validação automatizada do fixture",
        "Segundo evento sintético separado para comprovar o encaminhamento após validação.",
    )
print(observation_id)
