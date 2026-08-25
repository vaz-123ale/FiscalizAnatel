# Hierarquia de resolução de identidade

## Regra produtiva

Somente os níveis A e B podem criar `identity_edge`. Níveis C e D pertencem exclusivamente a `identity_candidate`; portanto, não participam de regras ou avaliações antes de decisão humana documentada.

| Nível | Requisito | Ação | Confiança de referência |
|---|---|---|---:|
| A | CNPJ normalizado exatamente igual | aceitar vínculo | 1,00 |
| B | documento ou RDAP declara CNPJ, com referência preservada e sem CNPJ conflitante | aceitar após regra documental | 0,90 |
| C | nome com similaridade mínima de 90% e pelo menos dois corroboradores | sugerir revisão | 0,65 |
| D | nome, presença digital ou geolocalização sem corroboração suficiente | guardar candidato | até 0,25 |

Dois CNPJs explícitos divergentes encerram qualquer tentativa de aceitação automática, mesmo quando os nomes são idênticos. Nome aproximado nunca é usado para criar vínculo produtivo.

## Situação no MVP

Os vínculos reais atuais são de nível A entre registros da Anatel, por CNPJ exato. O exemplo Anatel–NIC.br também seria nível A, mas continua como implementação futura: o acesso público ao arquivo do NIC.br não esclarece automaticamente a autorização para transformação, cruzamento e publicação de derivados. Nenhum registro real do NIC.br entra no banco do MVP.
