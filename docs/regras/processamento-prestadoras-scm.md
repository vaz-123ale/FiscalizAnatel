# Processamento das prestadoras SCM

- **Implementação:** Passo 4.2
- **Fonte bruta:** `data/raw/anatel/prestadoras_servicos_telecomunicacoes.zip`
- **Saída principal:** `data/processed/prestadoras_scm.parquet`

## Contrato observado

O nome do CSV é descoberto no ZIP e a execução exige exatamente um membro CSV. Antes da leitura, o conector valida as colunas registradas na inspeção. A fonte escreve `Munícipio` nos dois campos da sede; essa grafia real faz parte do contrato e é convertida apenas no nome padronizado da saída.

## Seleção

São selecionadas as linhas cujo valor em `Código e Nome do Serviço da Notificação` começa pelo código oficial `045`. Em seguida, somente registros identificados como CNPJ e aprovados pelos dois dígitos verificadores entram no Parquet. Todas as exclusões são contadas no relatório.

O valor original do CNPJ é preservado em `cnpj_original`; `cnpj` contém somente dígitos e 14 posições. Não há associação por nome.

## Ausências e minimização

A fonte não possui colunas explícitas de situação ou ato. A saída mantém `situation_original` e `act_original` nulos e cria as flags correspondentes. Campos opcionais exportados também recebem flags de ausência. Endereço, CEP, telefone e e-mail não são exportados.

## Duplicatas e auditoria

Somente linhas idênticas em todos os campos regulatórios padronizados e de proveniência são removidas. Registros do mesmo CNPJ com outorga, notificação, processo ou data diferentes são preservados. Cada linha final recebe `record_id` SHA-256 e conserva número da linha de origem, nome do membro ZIP e hash do ZIP.

O relatório JSON apresenta as contagens antes e depois de cada regra. A amostra CSV contém as primeiras linhas após ordenação determinística por CNPJ e identificador do registro.

## Semântica

A presença no arquivo demonstra um registro publicado pela Anatel relacionado ao SCM. Como não há situação explícita, o resultado não afirma que uma outorga esteja vigente. O município da sede não representa cobertura nem área de prestação.
