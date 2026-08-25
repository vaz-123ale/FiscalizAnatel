# Modelo de evidências do Radar

O contrato versionado está em `src/fiscalizanatel/radar/schema.py`. Neste bloco ele é
somente desenho executável: não altera o DuckDB nem cria dados externos.

## Fluxo e cardinalidade

`pipeline_run` registra cada execução. Um snapshot produz zero ou mais
`external_observation`. Observações podem sustentar vários candidatos por
`candidate_link`; somente decisão determinística ou humana confirma vínculo. Recursos de
rede são independentes e relacionados por `candidate_network_link`. `evidence_item`
representa a alegação, proveniência, relevância e grupo de independência.

## Regras de evidência

- repetição da mesma fonte não aumenta independência;
- ausência é estado de disponibilidade, não evidência negativa;
- identidade probabilística retorna correspondência, não correspondência, ambígua ou
  insuficiente;
- IP deve ser minimizado antes da persistência;
- todo registro informa `is_synthetic`, versão e referência temporal;
- observação externa não recebe classificação sancionatória.

## Materialização futura

As tabelas serão produzidas primeiro em Parquet de staging, validadas contra o contrato e
publicadas por troca atômica. O construtor do DuckDB somente apontará para um conjunto
completo e válido. Falha parcial registra `pipeline_run=failed` e preserva o banco anterior.

