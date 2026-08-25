# Protocolo experimental pré-registrado

**Congelado em 24/08/2026, antes da revisão humana.** O protocolo testa descoberta externa, classificação textual, reconciliação por CNPJ, utilidade do Dossiê e tempo de triagem. Não altera termos, regras ou critérios após observar os rótulos humanos.

## Linha de base e período

A meta pré-registrada é uma janela incremental de 60 dias do Compras.gov.br. A linha de base disponível contém 953 objetos publicados em 26/01/2026. A expansão só será declarada depois de downloads oficiais válidos, hashes, pares compra–resultado e execução idempotente. O classificador congelado é `connectivity-terms-2.0.0`; a semente é `20260824`.

## Classificador

A amostra é estratificada em até 50 pertinentes, 50 ambíguos e 100 não pertinentes próximos ao universo lexical. Quando o estrato é menor, entram todos. O arquivo do revisor não contém a decisão automática; a chave permanece separada. Ambíguo é terceira classe. Após revisão calculam-se matriz de confusão, precisão, revocação, F1, acurácia balanceada, taxa de ambiguidade, falsos positivos e falsos negativos.

Dois revisores trabalham independentemente. Concordância e Cohen’s kappa só são calculados quando ambas as colunas estiverem completas. Divergências exigem adjudicação registrada.

## Postes

O universo é de 1.072 CNPJs únicos não localizados no snapshot SCM. A amostra determinística de 100 distribui ano, detentora, frequência, matriz/filial, qualidade cadastral e presença em outra fonte. “Não localizado” nunca significa suspeito ou irregular. Sem fonte cadastral pública definida, a decisão preliminar é “consulta oficial adicional necessária”.

## Estudo pareado de tempo

Vinte casos foram pré-selecionados. A mesma pessoa executa o método manual e o FiscalizAnatel, registrando cronômetro real, ações, fontes, campos, evidências, lacunas, erros e retrabalho. A ordem deve ser alternada para reduzir aprendizagem. A análise informa média, mediana, extremos, IQR, diferença absoluta/percentual e bootstrap pareado. Não extrapola horas fora da amostra.

## Completude

Quatorze itens são avaliados: identidade, CNPJ, fonte, data, autorização, território, temporalidade, evidências, limitações, hipóteses, próxima ação, proveniência, revisão e relatório. Valores permitidos: `present`, `justified_absence` e `unexplained_absence`. Ausência justificada melhora rastreabilidade, mas não vale como informação presente.

## Critérios de seleção dos casos demonstrativos

1. Confirmação multifonte: maior diversidade de fontes, identidade por CNPJ e limitações explícitas; Algar somente se continuar satisfazendo os critérios.
2. Falso positivo potencial: divergência humana auditável; JusBrasil somente depois da revisão cega.
3. Não localizado: escolhido da amostra por diversidade documental e capacidade de orientar próxima consulta, nunca por aparente gravidade.

## Ameaças à validade

Cobertura parcial do Compras.gov.br; Postes sem território/vigência; revisão humana pendente; amostra pequena; mudança cadastral; snapshots não simultâneos; ausência de padrão-ouro oficial; viés de seleção e generalização limitada.

