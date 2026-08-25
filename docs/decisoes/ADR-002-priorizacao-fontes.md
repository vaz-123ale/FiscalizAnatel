# ADR-002 — Priorização das fontes públicas

- **Status:** parcialmente substituído pelo ADR-004
- **Data:** 24 de agosto de 2026
- **Escopo:** fontes para o primeiro cruzamento do MVP

## Contexto

O projeto precisa validar um fluxo explicável com fontes proporcionais ao recorte, sem iniciar por downloads nacionais, BGP histórico ou medições massivas. A pesquisa de campo confirmou que o NIC.br publica CNPJ junto a ASN e blocos, permitindo vínculo por chave com a base de prestadoras da Anatel.

## Decisão

O cruzamento CNPJ–ASN abaixo permanece como extensão futura, após contrato de esquema e confirmação da licença de reutilização do arquivo do NIC.br:

1. filtrar registros de SCM na base de prestadoras da Anatel;
2. normalizar CNPJ sem comparação aproximada de nomes;
3. relacionar CNPJ a zero, um ou vários ASNs do NIC.br;
4. registrar cada resultado como evidência com fonte, coleta, chave original e chave normalizada;
5. usar localidades do IBGE para validar códigos municipais;
6. usar a malha do IBGE somente para visualização territorial.

A base de acessos da Anatel continua essencial. A inspeção confirmou séries longas por ano e mudança de esquema a partir de 2021; a ingestão futura deverá ocorrer por arquivo anual e em lotes, sem descompactar todo o conjunto de uma vez. Receita Federal, BGP e M-Lab ficam adiados ou complementares.

## Semântica obrigatória

- igualdade de CNPJ é vínculo cadastral determinístico entre registros, não conclusão regulatória;
- ASN/bloco indica titularidade de recurso de numeração, não cobertura municipal;
- endereço da sede não indica área de prestação;
- anúncio BGP observado não indica autorização de SCM;
- teste NDT não representa cobertura nem amostra estatística da população;
- ausência em qualquer fonte não será convertida automaticamente em evidência negativa.

## Consequências

O primeiro fluxo permanece pequeno, auditável e testável. Ele deverá suportar cardinalidade CNPJ↔ASN 1:N, preservar snapshots brutos e separar evidência de classificação. Nenhum conector ou regra de classificação é aprovado por este ADR. O conector do NIC.br e qualquer derivado permanecem bloqueados enquanto seus termos de reutilização não forem confirmados formalmente.
