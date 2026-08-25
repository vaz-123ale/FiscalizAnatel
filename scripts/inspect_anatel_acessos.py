"""Inspeciona o arquivo atual de acessos da Anatel sem extrair o ZIP."""

import argparse
import csv
import io
import json
import zipfile
from collections import defaultdict
from pathlib import Path

DEFAULT_MEMBER = "Acessos_Banda_Larga_Fixa_2026.csv"
MVP_CODES = {"3303500", "3304557"}


def inspect(zip_path: Path, member: str) -> dict[str, object]:
    cnjps: set[str] = set()
    months: set[int] = set()
    rows = 0
    accesses = 0
    municipalities: dict[str, dict[str, object]] = defaultdict(
        lambda: {"rows": 0, "accesses": 0, "cnpjs": set(), "name": ""}
    )

    with zipfile.ZipFile(zip_path) as archive, archive.open(member) as raw_file:
        text_file = io.TextIOWrapper(raw_file, encoding="utf-8-sig", newline="")
        reader = csv.DictReader(text_file, delimiter=";")
        fieldnames = reader.fieldnames or []

        for row in reader:
            rows += 1
            cnpj = row["CNPJ"]
            code = row["Código IBGE Município"]
            value = int(row["Acessos"])
            cnjps.add(cnpj)
            months.add(int(row["Mês"]))
            accesses += value

            if code in MVP_CODES:
                item = municipalities[code]
                item["name"] = row["Município"]
                item["rows"] = int(item["rows"]) + 1
                item["accesses"] = int(item["accesses"]) + value
                cnpjs_for_item = item["cnpjs"]
                assert isinstance(cnpjs_for_item, set)
                cnpjs_for_item.add(cnpj)

    mvp = {
        code: {
            "name": item["name"],
            "rows": item["rows"],
            "accesses": item["accesses"],
            "unique_cnpjs": len(item["cnpjs"]),
        }
        for code, item in sorted(municipalities.items())
    }
    return {
        "member": member,
        "fieldnames": fieldnames,
        "rows": rows,
        "unique_cnpjs": len(cnjps),
        "months": sorted(months),
        "accesses": accesses,
        "mvp_municipalities": mvp,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip_path", type=Path)
    parser.add_argument("--member", default=DEFAULT_MEMBER)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = json.dumps(inspect(args.zip_path, args.member), ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(f"{output}\n", encoding="utf-8")
    else:
        print(output)


if __name__ == "__main__":
    main()
