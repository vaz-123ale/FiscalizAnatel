# Processamento territorial do IBGE

- **Implementação:** Passo 4.5
- **Localidades:** API do IBGE preservada em JSON
- **Malha:** Malha Municipal Digital 2025 do Rio de Janeiro

A dimensão `municipality.parquet` preserva código e nome oficiais, UF e hash do JSON. Os códigos `3304557` (Rio de Janeiro) e `3303500` (Nova Iguaçu) devem ocorrer exatamente uma vez; duplicidade ou divergência interrompe o processamento.

A malha é lida diretamente do ZIP oficial e gravada como GeoParquet em `municipalities_rj_2025.parquet`. O processamento exige EPSG:4674, códigos municipais únicos e geometrias presentes, não vazias e válidas. O campo `mesh_year=2025` impede mistura silenciosa de edições.

A geometria serve apenas para mapa e contexto estatístico. Não representa cobertura de rede, área de operação, propriedade ou demarcação legal.
