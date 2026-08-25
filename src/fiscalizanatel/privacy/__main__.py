"""CLI de relatório e simulação de retenção; nenhuma exclusão neste MVP."""

from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path


def report(database: Path) -> dict:
    result = {"database": str(database), "expired_observations": 0, "mode": "report-only"}
    if database.exists():
        with sqlite3.connect(database) as connection:
            result["expired_observations"] = connection.execute(
                "SELECT count(*) FROM citizen_observation WHERE retention_until < ?",
                (datetime.now(UTC).isoformat(),),
            ).fetchone()[0]
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["retention-report", "apply-retention"])
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--database", type=Path, default=Path("data/citizen_observations.sqlite3"))
    args = parser.parse_args()
    if args.command == "apply-retention" and not args.dry_run:
        parser.error("apply-retention exige --dry-run neste protótipo")
    payload = report(args.database)
    payload["command"] = args.command
    payload["deleted"] = 0
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
