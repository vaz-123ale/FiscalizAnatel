"""Cruza Estações Licenciadas (Anatel/Mosaico, Banda Larga Fixa) com SCM por CNPJ exato.

Fonte: https://www.anatel.gov.br/dadosabertos/paineis_de_dados/outorga_e_licenciamento/estacoes_licenciadas.zip
Metadados: data/metadata/sources/anatel_estacoes_licenciadas.yaml

Infraestrutura não comprova cliente, prestação atual de serviço ou irregularidade.
Nenhuma correspondência é feita por nome; apenas CNPJ completo exato.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from zipfile import ZipFile

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data/fiscalizanatel.duckdb"
OUTPUT_CSV = ROOT / "data/processed/anatel_estacoes_licenciadas_rj_cruzamento.csv"
OUTPUT_REPORT = ROOT / "data/metadata/estacoes_licenciadas_cruzamento_report.json"
RELEVANT_MEMBER = "Estacoes_Banda_Larga_Fixa.csv"
TARGET_MUNICIPALITIES = {"3304557": "Rio de Janeiro", "3303500": "Nova Iguaçu"}
RECENT_CUTOFF = pd.Timestamp("2025-06-01")


def load_stations(zip_path: Path) -> pd.DataFrame:
    with ZipFile(zip_path) as archive, archive.open(RELEVANT_MEMBER) as handle:
        frame = pd.read_csv(handle, sep=";", encoding="utf-8-sig", dtype=str)
    frame = frame[frame["Código IBGE do Município"].isin(TARGET_MUNICIPALITIES)].copy()
    frame["cnpj"] = frame["CNPJ ou CPF"].str.replace(r"\D", "", regex=True)
    frame["municipality_code"] = frame["Código IBGE do Município"]
    frame["license_active"] = frame["Status da Validade da Estação"].str.strip().eq("Ativo")
    return frame


def cross_reference(stations: pd.DataFrame, database: Path) -> pd.DataFrame:
    with duckdb.connect(str(database), read_only=True) as connection:
        legal_entity = connection.execute("SELECT cnpj, legal_name FROM legal_entity").df()
        access = connection.execute(
            "SELECT cnpj, municipality_code, MAX(reference_date) AS last_access "
            "FROM declared_access GROUP BY cnpj, municipality_code"
        ).df()
    access["municipality_code"] = access["municipality_code"].astype(str)
    duplicated_names = legal_entity.groupby("cnpj")["legal_name"].nunique()
    access_by_key = access.set_index(["cnpj", "municipality_code"])["last_access"]
    known_cnpjs = set(legal_entity["cnpj"])

    def classify(row: pd.Series) -> str:
        if not row["license_active"]:
            return "historical_or_inconclusive"
        if duplicated_names.get(row["cnpj"], 0) > 1:
            return "ambiguous_identity"
        if row["cnpj"] not in known_cnpjs:
            return "infrastructure_entity_not_found"
        key = (row["cnpj"], row["municipality_code"])
        if key in access_by_key.index:
            last_access = pd.Timestamp(access_by_key.loc[key])
            if last_access >= RECENT_CUTOFF:
                return "infrastructure_and_access_declared"
            return "infrastructure_without_recent_access"
        return "infrastructure_without_municipal_access"

    result = stations.copy()
    result["result"] = result.apply(classify, axis=1)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip-path", type=Path, required=True, help="Zip baixado do link oficial")
    args = parser.parse_args()

    zip_hash = hashlib.sha256(args.zip_path.read_bytes()).hexdigest()
    stations = load_stations(args.zip_path)
    result = cross_reference(stations, DATABASE)

    columns = [
        "cnpj",
        "Nome Entidade",
        "municipality_code",
        "Número da Estação",
        "Serviço",
        "Data do Último Licenciamento",
        "Status da Validade da Estação",
        "Latitude (graus)",
        "Longitude (graus)",
        "result",
    ]
    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    result[columns].to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")

    by_row = result["result"].value_counts().to_dict()
    by_cnpj = result.drop_duplicates("cnpj")["result"].value_counts().to_dict()
    report = {
        "generated_at": datetime.now(UTC).isoformat(),
        "source_zip_sha256": zip_hash,
        "scope": list(TARGET_MUNICIPALITIES.values()),
        "recent_cutoff": str(RECENT_CUTOFF.date()),
        "stations_in_scope": len(result),
        "unique_cnpjs_in_scope": int(result["cnpj"].nunique()),
        "by_row": by_row,
        "by_unique_cnpj": by_cnpj,
        "output_csv": str(OUTPUT_CSV.relative_to(ROOT)),
        "limitation": (
            "Infraestrutura não comprova cliente, prestação atual de serviço ou "
            "irregularidade. Correspondência somente por CNPJ completo exato."
        ),
    }
    OUTPUT_REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
