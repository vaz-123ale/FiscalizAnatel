from fiscalizanatel.radar.schema import RADAR_TABLES, SCHEMA_VERSION, validate_contracts


def test_radar_contracts_are_unique_and_have_required_keys() -> None:
    validate_contracts()
    assert SCHEMA_VERSION == "radar-0.1.0"
    assert {table.name for table in RADAR_TABLES} == {
        "external_observation",
        "candidate_entity",
        "candidate_link",
        "network_resource",
        "candidate_network_link",
        "evidence_item",
        "pipeline_run",
    }


def test_observation_contract_marks_minimized_network_fields_sensitive() -> None:
    observation = next(table for table in RADAR_TABLES if table.name == "external_observation")
    assert "phone_hash" in observation.sensitive
    assert "ip_prefix_masked" in observation.sensitive
    assert "is_synthetic" in observation.required
