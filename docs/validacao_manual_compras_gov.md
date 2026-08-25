# Validação manual preliminar — Compras.gov.br

## Escopo e fonte

Snapshot nominal de 26/01/2026, obtido do repositório oficial da SEGES. Foram combinados, somente
por `id_compra`/número de controle, o arquivo de compras e o arquivo de resultados por item.

Os dados representam sistemas federais integrados ao Compras.gov.br e não a totalidade do PNCP.
A validação é preliminar e não permite generalização estatística.

| Identificador | Objeto resumido | Automática | Manual | Concordância | Motivo | Identidade | Snapshot Anatel | Limitações |
|---|---|---|---|---|---|---|---|---|
| 17343260000162-1-000001/2026 | Internet banda larga por fibra | pertinente | pertinente | sim | prestação continuada explícita | CNPJ completo | correspondência confirmada | município é da unidade compradora |
| 28167864000111-1-000004/2026 | Plataforma JusBrasil/Jus IA | ambígua | não pertinente | revisão necessária | “Internet” integra o nome empresarial; objeto é plataforma digital | CNPJ completo | não localizado no snapshot | ausência no snapshot não implica irregularidade |
| 56889587000196-1-000003/2026 | Serviço de valor adicionado — internet | ambígua | ambígua | sim | descrição insuficiente para distinguir SVA de SCM | CNPJ completo | correspondência confirmada | exige documento contratual complementar |

## Métricas do snapshot

- Linhas de compras lidas: **953**.
- Pertinentes automaticamente: **6 (0,63%)**.
- Não pertinentes: **943 (98,95%)**.
- Ambíguas: **4 (0,42%)**.
- Resultados com fornecedor vinculados aos sinais pertinente/ambíguo: **3**.
- Fornecedores com CNPJ utilizável: **3/3 (100%)**.
- Correspondência exata na Anatel: **2/3 (66,67%)**.
- Não localizado no snapshot: **1/3 (33,33%)**.
- Duplicação na segunda execução: **3/3; zero candidato novo**.
- Tempo da primeira execução registrada: **1,739 s**; segunda: **1,328 s**.

A precisão aparente entre os casos com decisão manual definitiva foi **100% para o único caso
automaticamente pertinente revisado**. Esse número não é uma estimativa populacional: a amostra
manual tem somente três candidatos. O caso JusBrasil demonstra um falso positivo potencial que o
estado `ambiguous` corretamente impediu de promover automaticamente.

## Controle territorial

Os códigos 3106200, 3205309 e 3507803 identificam apenas o município da unidade compradora.
Todos receberam `territorial_basis=purchasing_unit_municipality`, confiança baixa e limitação
explícita. Nenhum foi apresentado como município efetivamente atendido.
