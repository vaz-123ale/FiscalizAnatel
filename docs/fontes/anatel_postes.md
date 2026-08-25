# Anatel — registros públicos relacionados ao uso de postes

## Porta de viabilidade

Classificação: **parcial e processável**. A listagem granular é pública e foi processada, mas
não contém município, UF, identificador contratual ou datas de vigência. Ela sustenta somente a
presença documental de uma pessoa jurídica em um registro conhecido pela Anatel.

Página institucional: https://www.gov.br/anatel/pt-br/dados/infraestrutura/coleta-de-dados-contratos-de-uso-de-postes

Arquivos verificados em 24/08/2026:

- listagem granular XLSX: `Tabela_Contratos_Atualizacao_SCM (1).xlsx`, 553.826 bytes, SHA-256
  `b680e7393788583a3ebb8fe94a5685e25f31b6ac9590bfe709b451603dd575fb`;
- modelo de coleta XLSX: `Contratos_de_Uso_de_Postes_MODELO (1).xlsx`, 11.507 bytes, SHA-256
  `190b51befa31df014531472dd9ff2b90f9c49c97458a4014c01af48b62c4a88d`;
- cadastro positivo: o link publicado retornou HTTP 400 nesta coleta e não foi integrado.

A página declara licença Creative Commons Atribuição-SemDerivações 3.0 Não Adaptada. O bruto é
preservado sem alteração. As tabelas tratadas são uma representação técnica com proveniência,
sem republicar uma versão modificada como se fosse o original.

## Esquema observado

A aba `Contratos Conhecidos` tem 9.546 linhas e seis colunas: `REGISTRO_ID`, `PROCESSO_ANATEL`,
`RAZAO_SOCIAL_DETENTORA`, `DETENTORA_CNPJ`, `RAZAO_SOCIAL_SOLICITANTE` e `SOLICITANTE_CNPJ`.
Há 7.203 linhas com CNPJ de solicitante e 5.804 CNPJs únicos.

O arquivo contém caracteres de substituição em alguns nomes. Como o caractere original já não
está presente no XLSX, o sistema não inventa a grafia correta; o CNPJ é a chave de identidade.

## Semântica e limitações

- `PROCESSO_ANATEL` identifica um processo; não é número do contrato.
- O ano extraído do processo serve somente para assinalar uma referência antiga; não é data de
  assinatura, vigência ou expiração.
- Ausência de município/UF é preservada como `not_determined`.
- Existência do registro não comprova ocupação atual, prestação de SCM, cobertura, clientes,
  regularidade integral ou clandestinidade.
- Linhas do mesmo processo pertencem à mesma família de independência e não multiplicam força.
