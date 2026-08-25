"""Contexto tipado para impedir consultas ao repositório incompatível."""

from collections.abc import MutableMapping
from dataclasses import asdict, dataclass
from enum import StrEnum


class ObjectType(StrEnum):
    NONE = "none"
    REGULATORY_CASE = "regulatory_case"
    EXTERNAL_CANDIDATE = "external_candidate"
    CANONICAL_ENTITY = "canonical_entity"
    CITIZEN_OBSERVATION = "citizen_observation"
    SYNTHETIC_CASE = "synthetic_case"


@dataclass(frozen=True, slots=True)
class SelectionContext:
    environment: str = "real"
    object_type: ObjectType = ObjectType.NONE
    object_id: str | None = None
    candidate_id: str | None = None
    canonical_entity_id: str | None = None
    regulatory_case_id: str | None = None
    source_type: str | None = None

    @property
    def is_empty(self) -> bool:
        return self.object_type is ObjectType.NONE or not self.object_id

    def to_dict(self) -> dict[str, str | None]:
        payload = asdict(self)
        payload["object_type"] = self.object_type.value
        return payload


def read_context(state: MutableMapping, environment: str | None = None) -> SelectionContext:
    payload = state.get("selected_context")
    current_environment = environment or str(state.get("data_mode", "real"))
    if not isinstance(payload, dict):
        return SelectionContext(environment=current_environment)
    try:
        context = SelectionContext(
            environment=str(payload.get("environment", current_environment)),
            object_type=ObjectType(payload.get("object_type", "none")),
            object_id=payload.get("object_id"),
            candidate_id=payload.get("candidate_id"),
            canonical_entity_id=payload.get("canonical_entity_id"),
            regulatory_case_id=payload.get("regulatory_case_id"),
            source_type=payload.get("source_type"),
        )
    except (TypeError, ValueError):
        return SelectionContext(environment=current_environment)
    return (
        context
        if context.environment == current_environment
        else SelectionContext(environment=current_environment)
    )


def write_context(state: MutableMapping, context: SelectionContext) -> None:
    state["selected_context"] = context.to_dict()
    state["selected_case_id"] = context.object_id
    state["selected_case_mode"] = operational_mode(context)


def operational_mode(context: SelectionContext) -> str:
    """Traduz o contexto tipado para o adaptador operacional legado."""
    if context.object_type in {ObjectType.EXTERNAL_CANDIDATE, ObjectType.CITIZEN_OBSERVATION}:
        return "radar"
    if context.object_type is ObjectType.SYNTHETIC_CASE:
        return "demo"
    return context.environment


def clear_context(state: MutableMapping, environment: str | None = None) -> None:
    write_context(
        state, SelectionContext(environment=environment or str(state.get("data_mode", "real")))
    )
