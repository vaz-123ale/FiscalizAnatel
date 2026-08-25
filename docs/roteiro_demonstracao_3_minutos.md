# Roteiro de demonstração — 3 minutos

## Fluxo PNCP robusto

1. Execute `python -m fiscalizanatel.pipeline diagnose --connector pncp --verbose` e mostre
   categoria, identificador e log, sem traceback.
2. Execute duas vezes `python -m fiscalizanatel.pipeline run --connector pncp --offline-fixture`;
   na segunda, destaque `Candidatos criados: 0` e os duplicados.
3. No **Radar externo**, selecione **Fixture técnica** e mantenha visível o banner de simulação.
4. Mostre descoberta, identidade determinística, evidência, lacunas e próxima ação.
5. Abra o Dossiê e confirme o mesmo fornecedor/CNPJ e o banner de origem PNCP.
6. Mostre como foi descoberto, comparação com a Anatel e o que falta verificar.
7. Em **Evidências**, mostre o resumo, o hash abreviado e a cópia do hash completo.
8. Registre uma revisão, volte ao Radar e mostre o estado alterado do mesmo candidato.
9. Gere o relatório e mostre a origem PNCP e o identificador do candidato.
10. Em **Registros oficiais**, mostre o estado vazio explicado, sem fixture misturada.
11. Encerre: “Triagem explicável para revisão humana; não constitui decisão sancionatória.”

## Fluxo vencedor com dado real do Compras.gov.br

1. Execute `python -m fiscalizanatel.pipeline run --connector compras-gov --latest` e mostre
   953 linhas, 6 pertinentes, 943 descartadas, 4 ambíguas, 3 fornecedores e idempotência.
2. Abra **Radar externo** em **Dados reais**. Mostre Compras.gov.br disponível e PNCP
   temporariamente indisponível, com contagens separadas das fixtures.
3. Filtre a fonte **Compras.gov.br – Dados Abertos** e abra o caso Algar Telecom.
4. No Dossiê, mostre arquivo, linha, hash abreviado, objeto de banda larga, fornecedor/CNPJ,
   órgão/unidade e a base territorial de baixa confiança.
5. Mostre a correspondência exata com a Anatel, deixando claro que ela não é conclusão de
   regularidade nem prova de local de execução.
6. Volte ao Radar e abra o caso JusBrasil: explique por que “Internet” no nome gerou ambiguidade
   e como a revisão manual o identifica como falso positivo de conectividade.
7. Registre uma revisão, retorne ao Radar e mostre o estado alterado do mesmo `candidate_id`.
8. Gere o relatório HTML e mostre a origem correta **Compras.gov.br – Dados Abertos**.
9. Encerre com as métricas preliminares e a separação rigorosa entre fato, inferência e lacuna.

0. Execute `python -m fiscalizanatel.pipeline run --connector pncp --offline-fixture`.
   Avise que é uma simulação técnica, não resultado real do PNCP.
1. Abra **Radar externo**, escolha **Fixture técnica** e mostre origem, objeto e território.
2. Selecione o candidato de link dedicado e abra o Dossiê.
3. Mostre identidade, confronto com o snapshot, força, evidência e limitações.
4. Registre revisão humana e gere o relatório com origem PNCP.

1. Na barra lateral, selecione **Demonstração** e mostre o aviso de separação (20 s).
2. Na Central, explique fluxo, contadores e diferença entre classificação e prioridade (35 s).
3. Abra a Fila e escolha o caso C, ordenado por risco operacional (30 s).
4. No Dossiê, percorra Síntese, Evidências, Regras e Hipóteses (60 s).
5. Em Revisão, registre uma decisão justificada e mostre o histórico append-only (25 s).
6. Baixe o relatório HTML e abra a jornada somente quando mapeada (20 s).
7. Volte ao modo real e destaque que a mesma interface recebe novos snapshots (10 s).

Frase final: “O diferencial não é acusar automaticamente; é transformar dados públicos
fragmentados em uma fila explicável, auditável e segura para decisão humana.”
