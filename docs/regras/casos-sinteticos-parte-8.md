# Casos sintéticos anteriores à interface

Os quatro casos em `tests/fixtures/rule_cases.json` são exclusivamente didáticos. Nomes contêm explicitamente “Fictícia”, CNPJs são inválidos e marcados como tal, e os recursos técnicos usam ASNs e prefixos reservados para documentação. Eles não entram nos Parquets reais, no DuckDB ou nas estatísticas do MVP.

| Caso | Cenário | Resultado esperado |
|---|---|---|
| A | SCM, identidade e declaração recente coerentes; ASN opcional | conformidade aparente |
| B | SCM/identidade confirmados e declaração objetivamente defasada | requer regularização |
| C | ausência regulatória com alternativas resolvidas e sinal técnico independente/persistente simulado | alto risco para verificação, com revisão obrigatória |
| D | identidade insuficiente, ASN de terceiro e dados territoriais ausentes | inconclusivo |

O caso C demonstra a capacidade do motor, não uma conclusão obtida nos dados reais. O caso B usa defasagem objetiva, não simples ausência de declaração, porque ausência isolada mantém explicações alternativas e deve resultar em inconclusivo.

As fixtures são executadas antes da interface para impedir que mudanças visuais alterem silenciosamente a semântica das regras.
