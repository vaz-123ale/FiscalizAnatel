"""Portao objetivo para fontes tecnicas experimentais."""

from dataclasses import dataclass

from fiscalizanatel.observability.config import ObservabilitySettings

EXPERIMENT_FLAGS = {
    "stations": "stations_enabled",
    "peeringdb": "peeringdb_enabled",
    "caida": "caida_enabled",
    "simet": "simet_enabled",
}


@dataclass(frozen=True, slots=True)
class ExperimentImpact:
    source: str
    reduced_inconclusives: int = 0
    improved_explanations: int = 0
    confirmed_identities: int = 0

    @property
    def eligible_for_prize(self) -> bool:
        return any(
            value > 0
            for value in (
                self.reduced_inconclusives,
                self.improved_explanations,
                self.confirmed_identities,
            )
        )


def experiment_enabled(source: str, settings: ObservabilitySettings) -> bool:
    try:
        flag = EXPERIMENT_FLAGS[source.lower()]
    except KeyError as error:
        raise ValueError(f"Fonte experimental desconhecida: {source}") from error
    return bool(getattr(settings, flag))
