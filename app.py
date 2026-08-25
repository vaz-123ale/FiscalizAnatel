import platform
import sys

import duckdb
import networkx as nx
import pandas as pd
import pyarrow as pa
import streamlit as st

st.set_page_config(page_title="FiscalizAnatel", page_icon="🔎", layout="wide")

st.title("FiscalizAnatel — Ambiente pronto")
st.caption("Parte 0: validação do stack mínimo. Nenhum dado regulatório é processado nesta tela.")

st.info(
    "O FiscalizAnatel produzirá triagem e evidências para revisão humana; "
    "não emitirá decisão sancionatória."
)

versions = pd.DataFrame(
    [
        ("Python", platform.python_version()),
        ("pandas", pd.__version__),
        ("DuckDB", duckdb.__version__),
        ("PyArrow", pa.__version__),
        ("NetworkX", nx.__version__),
        ("Arquitetura", platform.machine()),
    ],
    columns=["Componente", "Versão"],
)

st.subheader("Verificação do ambiente")
st.dataframe(versions, hide_index=True, width="stretch")

if sys.version_info[:2] == (3, 12) and sys.maxsize > 2**32:
    st.success("Python 3.12 em 64 bits confirmado.")
else:
    st.warning("Use Python 3.12 em 64 bits para reproduzir o ambiente de referência.")

st.subheader("Recorte inicial")
st.write("Município do Rio de Janeiro (3304557) e Nova Iguaçu (3303500).")
