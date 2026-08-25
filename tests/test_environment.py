"""Testes da configuração mínima do projeto."""

import struct
import sys

import duckdb
import networkx as nx
import pandas as pd
import pyarrow as pa


def test_python_de_referencia_e_64_bits() -> None:
    assert sys.version_info[:2] == (3, 12)
    assert struct.calcsize("P") * 8 == 64


def test_stack_processa_exemplo_minimo() -> None:
    municipios = pd.DataFrame(
        {
            "municipio": ["Rio de Janeiro", "Nova Iguaçu"],
            "codigo_ibge": [3304557, 3303500],
        }
    )

    total = duckdb.sql("SELECT COUNT(*) FROM municipios WHERE codigo_ibge IS NOT NULL").fetchone()
    tabela = pa.Table.from_pandas(municipios)
    grafo = nx.from_pandas_edgelist(pd.DataFrame({"source": ["CNPJ"], "target": ["município"]}))

    assert total == (2,)
    assert tabela.num_rows == 2
    assert grafo.has_edge("CNPJ", "município")
