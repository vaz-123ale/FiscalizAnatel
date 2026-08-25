# FiscalizAnatel — pergunta, ideia e metodologia consolidada

## Pergunta de pesquisa

Como integrar evidências públicas regulatórias, territoriais, contratuais e técnicas para priorizar a revisão humana de prestadores de SCM, preservando proveniência, incerteza e alternativas, sem transformar ausência de dados ou semelhança nominal em acusação?

## Ideia central

O FiscalizAnatel é um sistema de apoio à triagem, não um decisor sancionatório. Ele coleta snapshots reproduzíveis, normaliza chaves, separa identidade jurídica de sinais externos, executa regras versionadas e apresenta um dossiê auditável. O resultado orienta a fila humana; não determina culpa, cobertura física nem infração.

## Dados reunidos

- Anatel: prestadoras/outorgas SCM e acessos de banda larga fixa declarados.
- IBGE: códigos oficiais de municípios e malha municipal de 2025.
- PNCP, Compras.gov.br e Anatel/Postes: sinais externos públicos, mantidos como candidatos até resolução de identidade.
- Observação cidadã: canal separado, minimizado e moderado antes de qualquer encaminhamento.
- NIC.br/ASN: modelado, mas não incorporado ao MVP real enquanto acesso e licença não estiverem suficientemente documentados.
- Cenários A–D: fixtures fictícias isoladas para demonstrar conformidade aparente, pendência corrigível, combinação de sinais e ambiguidade.

Cada snapshot preserva fonte, URL, instante UTC, arquivo, SHA-256, esquema, contagens, modo de execução e limitações. Dados brutos não são editados; o DuckDB é reconstruível a partir dos Parquets tratados.

## Método

1. Coleta atômica com timeout, repetição limitada, identificação do cliente e registro append-only.
2. Validação de HTTP, payload, esquema, contagens, hash e snapshot antes de declarar sucesso.
3. Normalização de CNPJ, código IBGE, datas, ASN e prefixos sem preenchimento inventado.
4. Resolução de identidade hierárquica: CNPJ determinístico; documento explícito; vínculo corroborado sujeito a revisão; nome isolado apenas como candidato.
5. Regras R01–R16 retornam estado, severidade, evidências, explicação, dados ausentes e alternativas.
6. A prioridade combina força, independência, atualidade, identidade, território, materialidade, conflitos, lacunas e capacidade de ação. Ela ordena trabalho; não estima culpa.
7. Revisões humanas são registradas como eventos auditáveis. Observações cidadãs e mudanças temporais mantêm trilhas próprias.
8. Interface separa rigorosamente Dados públicos reais e Demonstração sintética.

## Interpretação

Os estados mínimos são PASS, ALERT, UNKNOWN, CONFLICT e NOT_APPLICABLE. As classes são conformidade aparente, requer regularização, alto risco para verificação e inconclusivo. Completude insuficiente, conflito de identidade ou alternativa relevante não resolvida levam a inconclusivo. ASN indica titularidade de recurso numérico, não cobertura municipal; município relatado por terceiro não equivale a território confirmado; teste de rede não equivale a cliente.

## Avaliação e reprodutibilidade

A validação combina testes unitários, schema, falhas dos conectores, quatro casos sintéticos ponta a ponta, integridade do banco, diagnóstico Streamlit e auditoria Chromium em duas resoluções e dois ambientes. O inventário de páginas vem de `config/page_registry.json`; a quantidade não é codificada manualmente. Tempos visuais são medições locais, sem compromisso de SLA.

## Atualização com dados reais

Uma nova coleta entra primeiro como snapshot. Só após validação de hash, esquema e contagens ela alimenta Parquets e o banco reconstruível. Comparações temporais exigem dois snapshots válidos e comparáveis. Mudança de cabeçalho, encoding, licença incerta, ausência de chave essencial ou arquivo corrompido interrompe a promoção e gera diagnóstico.

## Limitações atuais

- O recorte real depende das datas dos snapshots locais e não é tempo real.
- NIC.br/ASN permanece como implementação futura por acesso/licença ainda não encerrados; isso reduz evidência técnica, mas não inviabiliza o núcleo regulatório.
- BGP e M-Lab são extensões posteriores e não localizam cobertura municipal de forma determinística.
- O sistema não mede falsos positivos evitados sem uma sequência auditável de decisão automática e decisão humana divergente.
- Dados da Receita Federal, aprendizado supervisionado e detecção de anomalias ficam adiados até haver histórico e governança suficientes.

## Referências oficiais consultadas

- Anatel, Dados Abertos: https://www.gov.br/anatel/pt-br/dados/dados-abertos
- Anatel, Coletas de Dados de Acessos: https://www.gov.br/anatel/pt-br/regulado/universalizacao/coletas-de-dados-de-acessos
- Catálogo federal, Acessos — Banda Larga Fixa: https://dados.gov.br/dados/conjuntos-dados/acessos---banda-larga-fixa
- IBGE, API de Localidades: https://servicodados.ibge.gov.br/api/docs/localidades
- IBGE, Malhas Territoriais: https://www.ibge.gov.br/geociencias/organizacao-do-territorio/malhas-territoriais/15774-malhas.html
- PNCP, consulta de contratos: https://pncp.gov.br/manual/pt-br/latest/contrato_empenho/consultar_contrato_ou_empenho.html

