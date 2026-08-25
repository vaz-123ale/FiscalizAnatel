# Estado final da demonstração

Este documento é atualizado pelo congelamento final. A versão demonstrável separa Dados públicos reais de Demonstração sintética, exige seleção explícita no Radar, preserva revisão humana e não emite decisão sancionatória.

O ambiente real usa snapshots locais validados. O ambiente de demonstração usa exclusivamente os quatro cenários fictícios A–D, observações sintéticas e uma mudança temporal sintética T0→T1. O PNCP é apresentado pelo serviço central de saúde, derivado da última execução e do último snapshot válido.

Arquivos de verificação: `data/metadata/demo_manifest.json`, `data/metadata/site_diagnostic.json`, `data/metadata/performance_report.json` e `outputs/visual_qa/report.json`.

Congelamento de 24/08/2026: 160 testes aprovados; Ruff, smoke test, validação da demo e
integridade do pipeline aprovados. O banco contém 19 tabelas, sem evidência órfã, fonte desconhecida
ou mistura real/sintética. O último snapshot válido do PNCP contém 978 registros aceitos em modo
`live_query`, com circuito fechado; a interface deriva esse estado do serviço central de saúde.
