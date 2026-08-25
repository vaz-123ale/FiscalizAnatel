# Relatório de validação competitiva

## Estado atual

O protocolo foi congelado e os artefatos experimentais foram produzidos, mas as métricas de qualidade e economia de tempo ainda não são resultados medidos: dependem de revisão humana cega e cronometragem pareada.

O universo inicial contém 953 objetos do Compras.gov.br em 26/01/2026: 6 pertinentes, 4 ambíguos e 943 não pertinentes pela classificação congelada. A amostra cega contém os 6 pertinentes, os 4 ambíguos e 100 não pertinentes. O universo de Postes contém 1.072 CNPJs únicos não localizados; 100 foram amostrados. O estudo de tempo possui 20 casos.

## Resultados disponíveis

- Amostragem e reprodução: concluídas com semente fixa.
- Reconciliação: CNPJ completo é determinístico; raiz é ambígua; nome isolado não cria vínculo produtivo.
- Matriz de confusão, F1 e acurácia balanceada: pendentes da primeira revisão.
- Kappa: pendente de dois revisores completos.
- Tempo e completude: pendentes de execução humana cronometrada.
- Casos demonstrativos definitivos: pendentes dos critérios pré-registrados; nenhuma narrativa foi escolhida por gravidade.

## Reprodutibilidade e limitações

O manifesto registra código, banco, termos, versões, hashes, período e semente. A linha de base é de um dia, não 60; a cobertura do Compras.gov é parcial; Postes não contém território ou vigência; os snapshots não são simultâneos e não existe padrão-ouro oficial. Portanto, não há ainda base para declarar precisão, concordância ou horas economizadas.

