# ADR-007 — Observabilidade técnica opcional

## Estado

Aceita em 2026-08-24. Implementação estrutural concluída; integrações reais desligadas.

## Decisão

A observabilidade é evidência complementar e não altera o núcleo regulatório. Todas as
fontes começam desativadas por feature flag. Indisponibilidade, credenciais ou custo
resultam em dado ausente, nunca em falha do MVP.

### RouteViews/BGP

- usar apenas a API atual `/asn/{asn}` e `/prefix/{prefix}?strict-match=yes`;
- limitar ASNs e prefixos e respeitar 1 chamada/segundo sem chave;
- formar histórico somente com snapshots locais sucessivos;
- nunca baixar MRT em massa;
- medir prefixos, primeiro/último instante, meses, mudanças de origem e coletores;
- nunca inferir município, área de cobertura ou clientes a partir do BGP.

A API representa somente o subconjunto de coletores disponibilizado pelo RouteViews.
Ausência de observação não prova ausência de anúncio global.

### M-Lab

- consultar `measurement-lab.ndt.ndt7` por BigQuery;
- filtrar partição de data e ASN, com período e bytes faturáveis limitados;
- retornar somente agregados mensais, sem selecionar IP ou baixar dados brutos;
- chamar `test_count` de testes/amostra, jamais de clientes;
- tratar geolocalização como qualidade amostral, não cobertura municipal.

O plano SQL existe e é testado, mas a execução permanece desabilitada. Antes de executar,
é obrigatório fazer dry run e confirmar o custo estimado.

### Estações, PeeringDB, CAIDA e SIMET

Permanecem experimentais. Só entram na versão do prêmio se avaliação congelada demonstrar
ao menos um ganho: reduzir inconclusivos, melhorar explicações ou confirmar identidades.

## Proveniência e ações manuais futuras

Toda observação produtiva deverá carregar `source_id` e instante UTC. Nenhuma ação manual
é necessária para o MVP atual. Para RouteViews em volume maior será preciso obter chave e
guardá-la fora do Git. Para M-Lab será preciso obter acesso BigQuery, configurar credenciais,
fazer dry run e aprovar o teto de bytes. Não habilitar enquanto não houver ASN oficialmente
vinculado ao CNPJ e uma hipótese de ganho previamente definida.
