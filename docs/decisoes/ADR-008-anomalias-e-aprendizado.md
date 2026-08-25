# ADR-008 — Anomalias e aprendizado supervisionado

## Estado

Aceita em 2026-08-24. Contratos e bloqueios implementados; modelos não treinados.

## Isolation Forest

Somente poderá ser habilitado após existir painel consistente de `provedor × mês`, com
pelo menos 12 meses, chave sem duplicação, features numéricas com ausência controlada e
`evidence_ids`. Features: variação relativa de acessos, meses sem declaração, municípios,
mudanças de prefixo, persistência BGP, confiança da identidade e completude.

O resultado será apenas `anomaly_score` e posição na fila. Não cria nem altera classe,
não constitui evidência independente e nunca substitui R01–R08 ou revisão humana.

## Aprendizado após revisão humana

Regressão logística, árvore, Random Forest e LightGBM só serão comparados após existirem,
por padrão, ao menos 200 revisões e 20 exemplos por classe. O teste será posterior ao
treino, e grupos econômicos presentes no teste serão removidos do treino.

Métricas obrigatórias: precisão/recall por classe, macro-F1, falsos positivos de alto risco,
calibração, cobertura e desempenho por porte e município. Falsos positivos de alto risco
são critério de segurança prioritário, não apenas macro-F1.

## Situação atual e ação manual

Ainda não há painel técnico histórico nem revisões suficientes. Instalar ou treinar
scikit-learn/LightGBM agora seria metodologicamente incorreto. Não há ação manual nesta
etapa; o próximo gatilho é acumular snapshots e revisões reais com proveniência.
