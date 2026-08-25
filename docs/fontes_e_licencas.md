# Fontes e licenças — Radar Externo

## PNCP

- Fonte: Portal Nacional de Contratações Públicas.
- Consulta pública oficial: `https://pncp.gov.br/api/consulta/v1/contratos`. O endpoint
  `/v1/contratos`, método GET, e os parâmetros foram confirmados no Manual oficial da API
  de Consultas; o OpenAPI publicado não respondeu neste ambiente.
- Parâmetros implementados: `dataInicial`, `dataFinal` (`yyyyMMdd`) e `pagina`.
- Paginação: `totalPaginas`, `numeroPagina`, `paginasRestantes`.
- Manual consultado: versão 2.5, publicada em 11/06/2026.
- Uso: observar fornecedor mencionado em registro contratual público.
- Limite epistemológico: não comprova instalação, execução, cobertura ou irregularidade.
- Território: o município da unidade compradora é guardado como `buying_unit`; não é
  convertido em local de prestação.

Em 24/08/2026, DNS, TCP e TLS funcionaram, mas documentação, OpenAPI e consulta tiveram
timeout/falha de conexão no ambiente. O relatório sanitizado está em `data/logs`.
