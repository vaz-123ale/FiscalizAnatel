# Compras.gov.br — Dados Abertos

- `source_type`: `compras_gov_open_data`
- `source_name`: `Compras.gov.br – Dados Abertos`
- Domínio: `repositorio.dados.gov.br`
- Snapshot validado: 26/01/2026
- Encoding observado: conteúdo misto recuperável por leitura Latin-1 seguida de reparo UTF-8
- Delimitador: vírgula
- Parser: `compras-gov-daily-2026.1`

## Arquivos

1. `comprasGOV-diario-VW_FT_PNCP_COMPRA-2026-01-26.csv`
   - 1.032.384 bytes
   - SHA-256: `617ebe3eb05bea2c5e4a64ab3508ed95810263ec742466ed88aae6c670a3a98b`
   - Contém compra, objeto, órgão, unidade, datas, processo e referência PNCP; não contém fornecedor.
2. `comprasGOV-diario-VW_DM_PNCP_ITEM_RESULTADO-2026-01-26.csv`
   - 2.739.268 bytes
   - SHA-256: `371279ab91ff0ad0adc0f069d2ac574d09f21c928681c3b58376b41b99da9f20`
   - Contém resultado, fornecedor, CNPJ e chaves determinísticas da compra.

Os dois arquivos são necessários. O candidato empresarial só é criado após vínculo por
`id_compra`; nome semelhante nunca substitui a chave.

## Limitação de cobertura

Os dados do Compras.gov.br representam contratações existentes nos sistemas federais integrados.
Não correspondem à totalidade das contratações estaduais e municipais publicadas no PNCP.

O município disponível é o da unidade compradora. Ele não comprova local de execução, cobertura
de telecomunicações ou município efetivamente atendido.
