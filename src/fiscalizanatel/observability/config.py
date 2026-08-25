"""Feature flags e limites defensivos da observabilidade."""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class FeatureDisabled(RuntimeError):
    """Indica que uma integracao opcional nao foi habilitada."""


class ObservabilitySettings(BaseSettings):
    """Configuracao carregada de variaveis FISCALIZANATEL_OBS_*.

    Todas as fontes externas ficam desligadas por padrao para que indisponibilidade,
    credencial ou custo nunca quebrem o MVP regulatorio.
    """

    model_config = SettingsConfigDict(
        env_prefix="FISCALIZANATEL_OBS_", env_file=".env", extra="ignore"
    )

    routeviews_enabled: bool = False
    routeviews_api_key: str | None = None
    routeviews_max_asns: int = Field(default=10, ge=1, le=100)
    routeviews_max_prefixes_per_asn: int = Field(default=25, ge=1, le=1000)
    routeviews_guest_interval_seconds: float = Field(default=1.05, ge=1.0)

    mlab_enabled: bool = False
    mlab_max_days: int = Field(default=31, ge=1, le=366)
    mlab_max_bytes_billed: int = Field(default=1_000_000_000, ge=1)

    stations_enabled: bool = False
    peeringdb_enabled: bool = False
    caida_enabled: bool = False
    simet_enabled: bool = False
