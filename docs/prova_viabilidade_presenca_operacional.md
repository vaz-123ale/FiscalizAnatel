# Prova de viabilidade de presença operacional

## Pergunta

Dados públicos agregados de medição permitem observar repetidamente um ASN em Rio de Janeiro ou Nova Iguaçu e compará-lo, por identidade jurídica determinística, com autorização e acessos SCM declarados?

## Resultado em 24/08/2026

**INVIÁVEL nesta execução por bloqueio de acesso, e não por insuficiência conceitual da fonte.** O Google Cloud SDK e uma conta ativa foram localizados, porém todos os `dry-run` do BigQuery terminaram com `ProjectId must be non-empty`, inclusive com o projeto configurado explicitamente. Nenhuma consulta de dados foi executada e nenhuma medição individual ou agregada foi recebida.

| Indicador | Resultado medido |
|---|---:|
| Medições recebidas | 0 |
| ASNs únicos | 0 |
| ASNs acima do limiar | 0 |
| Identidades exatas | 0 |
| Correspondências Anatel | 0 |
| Declarações municipais comparáveis | 0 |
| Divergências reais | 0 |

Não foi criada fixture para simular sucesso. RDAP, RIPEstat e IX.br não substituem a evidência municipal: identificam titularidade, roteamento ou participação em ponto de troca, mas não demonstram conexão observada no município.

## Consulta preservada e privacidade

O script `scripts/probe_operational_presence.py` contém a consulta agregada por ASN e município, limitada a Rio de Janeiro/Nova Iguaçu e 30 dias. Ela não seleciona IP, UUID, coordenada, identificador de usuário ou teste individual. O limiar exploratório é de cinco medições em três dias distintos e não possui natureza jurídica.

## Decisão

Configurar um projeto de faturamento aceito pelo BigQuery, executar primeiro `dry-run`, registrar bytes estimados e somente então consultar o agregado. Se houver identidade exata e comparação municipal real, a integração futura reutiliza `external_observation`, `evidence_item`, `candidate_network_link`, Radar e Dossiê. Até lá, a proposta central ainda não possui sustentação empírica operacional.
