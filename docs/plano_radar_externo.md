# Plano de migração — Radar Externo

## Estado diagnosticado

O banco atual é reconstruído atomicamente a partir de Parquets tratados. As 752 avaliações
nascem do agrupamento `CNPJ + município` em `declared_access`; logo, o produto audita o
universo conhecido nas bases Anatel, mas ainda não descobre candidatos externos.

O motor R01–R08 recebe `CaseContext` e permanece reutilizável como camada regulatória.
A prioridade é separada, versionada e não representa probabilidade de culpa. O DuckDB é
reconstruível; revisões humanas ficam em SQLite append-only; demonstração fica isolada em
`data/demo`.

Baseline em 24/08/2026: 89 testes aprovados, Ruff aprovado, smoke test aprovado, 6.016
resultados de regras, 752 avaliações e proveniência válida. Existem mudanças locais não
versionadas em todo o projeto; nenhuma foi apagada.

## Reaproveitamento

- download atômico, timeout, retry, hash e registro de coleta;
- snapshots e proveniência;
- normalização territorial IBGE;
- resolução de identidade existente, ampliada sem mesclar ambiguidades;
- R01–R08 como verificação regulatória posterior à descoberta;
- prioridade, fila, dossiê, relatório e revisão append-only;
- separação real/demonstração e testes AppTest.

## Mudanças planejadas

1. Persistir observações externas e execuções antes de criar casos.
2. Resolver observação → candidato → entidade regulatória com decisão explícita.
3. Separar evidência, vínculo, hipótese e ausência.
4. Fazer PNCP ser o primeiro conector real, somente após autorização do próximo bloco.
5. Consultar RDAP/RIPEstat apenas sob demanda e nunca converter BGP em prova comercial.
6. Expor Radar e Automação somente quando houver registros reais ou fixtures marcadas.

## Entrega deste bloco

- correções estruturais da interface já diagnosticadas;
- plano e ADR;
- contratos de esquema do Radar em Python, sem criar tabelas no banco real;
- documentação do modelo e critérios de materialização.

Não implementado neste bloco: PNCP, postes, RDAP, RIPEstat, nova coleta, tarefa agendada,
upload ou agente de IA.

## Bloco 2 — resultado

Em 24/08/2026 foi consultada a documentação oficial PNCP v2.5. Ela confirma que o portal
de consultas é público, a base de serviços de produção é `https://pncp.gov.br/api/pncp`
e o padrão CNPJ alfanumérico passou a integrar a versão 2.5. O Swagger de consulta
apresentou timeout no acesso documental. Duas tentativas controladas ao endpoint de
consulta `/api/consulta/v1/contratos`, janela 25/07/2026–24/08/2026, página 1 e município
3304557, não produziram corpo ou status observável no ambiente de execução. O cliente,
pipeline, importação, Radar e Dossiê foram implementados. O diagnóstico confirmou DNS,
TCP e TLS, mas documentação/OpenAPI expiraram e a consulta mínima terminou em falha de
conexão. A tentativa final de um dia terminou em `PncpTimeoutError` e foi registrada em
`pipeline_run`. Nenhum candidato real foi criado. A fixture isolada produziu dois
candidatos técnicos, um pertinente e um ambíguo.

## Riscos jurídicos e controles

- termos/robots/licença devem ser registrados antes de qualquer coleta;
- contratos públicos podem selecionar empresas de TI sem prestação SCM;
- ausência em snapshot não prova ausência jurídica atual;
- dado de rede não prova contrato, varejo, município ou cobertura;
- CNPJ e dado empresarial público não autorizam coleta de CPF, endereço residencial ou
  documento privado;
- observações cidadãs exigirão consentimento, minimização, retenção e proteção de IP.

## Critérios de aceite antes do PNCP

- esquema validado e versionado;
- fixture totalmente sintética isolada;
- persistência idempotente e rollback testados;
- catálogo de termos positivo/negativo versionado;
- termos de uso e API PNCP documentados;
- nenhuma alteração no último snapshot válido em caso de falha.

## Sequência de commits sugerida

1. `docs: registrar arquitetura e limites do radar externo`
2. `refactor: adicionar contratos persistentes do radar`
3. `test: validar esquema, privacidade e isolamento demo`
4. `feat: implementar conector pncp offline e idempotente`
5. `feat: materializar candidatos e resolução de identidade`
6. `feat: integrar radar, fila e dossiê`
