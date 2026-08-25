import sys

import duckdb
import networkx as nx
import pandas as pd
import pyarrow as pa
import streamlit


def main() -> None:
    assert sys.version_info[:2] == (3, 12), "Use Python 3.12"
    assert sys.maxsize > 2**32, "Use Python 64 bits"

    frame = pd.DataFrame(
        {
            "municipio": ["Rio de Janeiro", "Nova Iguaçu"],
            "codigo_ibge": [3304557, 3303500],
        }
    )
    result = duckdb.sql(
        "SELECT COUNT(*) AS total FROM frame WHERE codigo_ibge IS NOT NULL"
    ).fetchone()
    assert result == (2,)

    table = pa.Table.from_pandas(frame)
    assert table.num_rows == 2

    graph = nx.from_pandas_edgelist(pd.DataFrame({"source": ["CNPJ"], "target": ["municipio"]}))
    assert graph.has_edge("CNPJ", "municipio")

    assert streamlit.__version__
    print("SMOKE TEST OK")


if __name__ == "__main__":
    main()
