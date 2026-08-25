"""Gera os artefatos SCM da base bruta de prestadoras da Anatel."""

from pathlib import Path

from fiscalizanatel.connectors.anatel_providers import process_providers

PROJECT_ROOT = Path(__file__).resolve().parents[1]


if __name__ == "__main__":
    artifacts = process_providers(
        PROJECT_ROOT / "data/raw/anatel/prestadoras_servicos_telecomunicacoes.zip",
        PROJECT_ROOT / "data/processed",
    )
    print(f"Parquet: {artifacts.parquet}")
    print(f"Qualidade: {artifacts.quality_report}")
    print(f"Amostra: {artifacts.audit_sample}")
