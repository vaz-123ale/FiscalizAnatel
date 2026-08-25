# Motor determinístico R01–R08

O motor recebe `CaseContext` e retorna, para cada regra, `rule_id`, `version`, `state`, `severity`, `evidence_ids`, `explanation`, `missing_data` e `alternatives`. Não utiliza modelo de IA, prompt, similaridade semântica ou acesso à internet.

## Interpretação conservadora

- R01 não localizado gera alerta de triagem, não conclusão de irregularidade. Mudança de CNPJ, defasagem do snapshot e prestação por terceiro permanecem alternativas abertas.
- R02 aceita apenas CNPJ utilizável; conflito explícito bloqueia.
- R03 compara o último mês do caso ao último mês da própria fonte.
- R04 exige pelo menos 12 meses; histórico curto é `UNKNOWN`, não alerta.
- R05 fica `UNKNOWN` enquanto a fonte de ASN não puder ser usada.
- R06 fica `NOT_APPLICABLE` no núcleo regulatório; ausência de recurso próprio é neutra.
- R07 mede completude mínima de Anatel/identidade e bloqueia quando faltam dados essenciais.
- R08 bloqueia qualquer conclusão diante de conflito explícito de identidade.

## Tabela de decisão

`apparent_conformity` exige R01, R02 e R03 em `PASS`, completude mínima, nenhum conflito e nenhum alerta forte. A expressão significa conformidade aparente nas fontes e no período, não certificação jurídica.

`requires_regularization` exige identidade alta e uma pendência objetiva, corrigível e sustentada por fonte oficial. Ausência simples em um snapshot não atende a esse requisito.

`high_risk_for_verification` exige pelo menos dois alertas de severidade alta ou média e um registro explícito de dois sinais independentes e persistentes, além de completude suficiente e revisão humana obrigatória. Dois alertas da mesma série não satisfazem automaticamente esse requisito.

`inconclusive` prevalece diante de incompletude, conflito ou alternativa relevante não resolvida. O motor prefere essa classe a acusação fraca.

Cada caso corresponde a CNPJ e município efetivamente observados na base de acessos. Os resultados são materializados em Parquet antes de entrar no DuckDB, mantendo `source_id` e `evidence_id` em todas as linhas.
