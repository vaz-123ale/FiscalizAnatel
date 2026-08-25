# ADR-009 — Colaboração assistida

Decisão: usar SQLite local separado para recepção/moderação e manter o DuckDB analítico livre de relatos pendentes. Eventos de moderação são append-only. O formulário não captura IP automaticamente, não baixa URLs e não aceita upload. A interface pública é apenas um contrato futuro; a aplicação atual é uma demonstração interna.

Consequência: encaminhamento ao Radar exige ação humana e integração explícita, evitando que uma submissão pública altere indicadores investigativos automaticamente.

## Correção estrutural de 24/08/2026

A primeira integração continha três falhas: uma migração atribuía `pncp_fixture` a toda observação sintética; o rótulo do Radar usava PNCP como fallback; e o Dossiê presumia correspondência por CNPJ em qualquer candidato externo. A correção restringiu a migração PNCP ao tipo PNCP, criou os tipos `citizen_assisted_fixture` e `citizen_assisted_observation`, bloqueou fontes desconhecidas e tornou a narrativa de identidade dependente de CNPJ informado, consultado e localizado.

A moderação passou a usar máquina de estados. “Encaminhar à triagem” só existe após evento separado de “validar fato”. Município cidadão usa `citizen_reported_municipality` e confiança `reported_unverified`; nunca é unidade compradora ou cobertura confirmada.
