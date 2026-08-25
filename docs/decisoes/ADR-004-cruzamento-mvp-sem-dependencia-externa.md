# ADR-004 — Cruzamento do MVP sem dependência externa

- **Status:** aceito
- **Data:** 24 de agosto de 2026
- **Substitui no caminho crítico:** cruzamento Anatel–NIC.br previsto no ADR-002

## Contexto

A licença específica do arquivo de ASN e blocos do NIC.br ainda depende de confirmação. A entrega do MVP não pode depender de uma resposta externa nem assumir permissão de reutilização.

As duas bases da Anatel já coletadas possuem CNPJ e são disponibilizadas como dados abertos para livre utilização, consumo e cruzamento com atribuição da fonte. A base de acessos também possui código IBGE do município, permitindo validação contra localidades e malha do IBGE.

## Decisão

O cruzamento principal do MVP será:

1. filtrar registros de SCM na base de prestadoras da Anatel;
2. minimizar os campos pessoais e conservar apenas os necessários à análise;
3. normalizar CNPJ como texto de 14 dígitos, sem alterar os valores brutos;
4. selecionar o mês de referência mais recente e completo da base de acessos;
5. relacionar prestadoras SCM e acessos por igualdade exata de CNPJ;
6. validar o código municipal na API de localidades do IBGE;
7. usar a malha do IBGE apenas para contextualização cartográfica;
8. registrar correspondências, ausências e conflitos como evidências revisáveis, nunca como decisão sancionatória.

## Saída mínima

Para cada combinação CNPJ–município no período selecionado, a saída apresentará identificação da prestadora, código e nome do município, total de acessos, tecnologias observadas, datas das fontes, regra de junção e qualidade do vínculo.

## Semântica obrigatória

- presença na base de acessos indica acessos declarados pela prestadora no período, não cobertura geográfica integral;
- ausência de correspondência não prova clandestinidade ou irregularidade;
- a base de prestadoras não possui coluna explícita de situação, portanto o MVP não afirmará vigência da outorga;
- sede da prestadora não será usada como evidência de área de operação;
- somas de meses diferentes não serão apresentadas como estoque de acessos;
- todo resultado será triagem para revisão humana.

## Consequência

O NIC.br deixa de ser dependência da entrega e passa a extensão opcional futura. Sua coleta permanece preservada para auditoria, mas nenhum dado real será transformado, cruzado ou publicado enquanto a licença não for esclarecida.
