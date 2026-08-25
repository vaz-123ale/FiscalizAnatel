# ADR-006 — Primeiro MVP em Streamlit

- **Status:** aceito
- **Data:** 24 de agosto de 2026

## Arquitetura

`app/Home.py` é o ponto de entrada e usa `st.navigation` com sete scripts em `app/app_pages/`. As páginas contêm somente apresentação e interação; consultas parametrizadas, revisão e reconstrução do contexto ficam em `fiscalizanatel.ui.service`.

Consultas custosas são armazenadas com `st.cache_data`, usando a data de modificação do DuckDB como parte da chave. Busca e revisão usam formulários para evitar execução a cada alteração de widget. O estado da seleção do caso pertence à sessão do usuário.

## Classificação única

A tela Classificação chama `assess_case_from_database()`, que reconstrói um `CaseContext`, executa `evaluate_rules()` e chama exatamente a mesma função `assess_case()` coberta pelos testes. Nenhum widget contém cópia de regra ou altera pesos.

## Escritas e separação

O DuckDB principal é aberto somente para leitura. Aceitar, ajustar ou recusar exige justificativa e é gravado de forma versionada em `data/fiscalizanatel_reviews.sqlite3`, arquivo local separado e ignorado pelo Git. Uma revisão humana não modifica evidências nem resultados reproduzíveis.

## Limitações visíveis

Todas as telas relevantes informam que o sistema realiza triagem, não decisão sancionatória. ASN aparece como não avaliado; a interface não converte fonte indisponível em ausência de ASN. A jornada de regularização fica oculta quando não existe pendência oficial objetiva mapeada.
