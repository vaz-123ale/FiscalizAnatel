# Arquitetura operacional

O FiscalizAnatel separa quatro responsabilidades: dados tratados em Parquet/DuckDB,
classificação automática no motor de regras, prioridade operacional versionada em
`config/priority_rules.json` e decisão humana em eventos append-only no SQLite.

Os modos `real` e `demo` usam o mesmo contrato de caso e os mesmos serviços. A única
troca necessária para atualizar dados reais é reconstruir os Parquets e o DuckDB pelos
conectores existentes; nenhuma tela depende de nomes de empresas sintéticas. A base de
demonstração fica exclusivamente em `data/demo/cases.json`, usa IDs prefixados por
`demo:` e marca toda evidência com `is_synthetic: true`.

Fluxo: snapshot → normalização → regras → classificação → prioridade → fila → dossiê →
revisão humana → orientação/relatório. Prioridade nunca modifica a classificação.

