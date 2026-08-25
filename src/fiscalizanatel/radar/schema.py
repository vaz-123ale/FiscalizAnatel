"""Esquema declarativo do Radar, sem efeitos no banco atual."""

from dataclasses import dataclass

SCHEMA_VERSION = "radar-0.1.0"


@dataclass(frozen=True, slots=True)
class TableContract:
    name: str
    primary_key: tuple[str, ...]
    required: tuple[str, ...]
    sensitive: tuple[str, ...] = ()


RADAR_TABLES = (
    TableContract(
        "external_observation",
        ("observation_id",),
        (
            "observation_id",
            "source_id",
            "observed_at",
            "collected_at",
            "observation_type",
            "raw_reference",
            "content_hash",
            "municipality_code",
            "is_synthetic",
            "personal_data_present",
            "retention_until",
            "parser_version",
            "source_snapshot_id",
        ),
        ("phone_hash", "ip_prefix_masked"),
    ),
    TableContract(
        "candidate_entity",
        ("candidate_id",),
        (
            "candidate_id",
            "canonical_name",
            "candidate_status",
            "identity_confidence",
            "identity_method",
            "first_seen",
            "last_seen",
            "real_or_demo",
            "created_by",
            "model_version",
        ),
    ),
    TableContract(
        "candidate_link",
        ("link_id",),
        (
            "link_id",
            "candidate_id",
            "observation_id",
            "link_type",
            "match_method",
            "supporting_fields",
            "contradicting_fields",
            "decision",
            "version",
        ),
    ),
    TableContract(
        "network_resource",
        ("resource_id",),
        (
            "resource_id",
            "type",
            "value",
            "source",
            "observed_at",
            "query_timestamp",
            "raw_hash",
            "limitations",
        ),
    ),
    TableContract(
        "candidate_network_link",
        ("candidate_id", "resource_id", "relationship_type"),
        ("candidate_id", "resource_id", "relationship_type", "confidence", "basis", "limitations"),
    ),
    TableContract(
        "evidence_item",
        ("evidence_id",),
        (
            "evidence_id",
            "candidate_id",
            "evidence_class",
            "claim_supported",
            "provenance",
            "observed_at",
            "collected_at",
            "independence_group",
            "reliability_level",
            "temporal_relevance",
            "geographic_relevance",
            "identity_relevance",
            "limitations",
            "is_synthetic",
        ),
    ),
    TableContract(
        "pipeline_run",
        ("run_id",),
        (
            "run_id",
            "connector",
            "started_at",
            "status",
            "rows_received",
            "rows_accepted",
            "rows_rejected",
            "new_candidates",
            "changed_candidates",
            "schema_version",
            "source_cutoff",
        ),
    ),
)


def validate_contracts() -> None:
    names = [table.name for table in RADAR_TABLES]
    if len(names) != len(set(names)):
        raise ValueError("Nomes de tabelas duplicados no Radar.")
    for table in RADAR_TABLES:
        missing_keys = set(table.primary_key).difference(table.required)
        if missing_keys:
            raise ValueError(f"Chave não obrigatória em {table.name}: {sorted(missing_keys)}")
