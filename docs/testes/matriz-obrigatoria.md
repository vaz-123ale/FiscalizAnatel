# Matriz de testes obrigatórios

| Camada | Cobertura de comportamento |
|---|---|
| Download | timeout, indisponibilidade, três tentativas, HTTP transitório, conteúdo parcial, preservação do destino anterior, SHA-256, repetição e manifesto append-only |
| Schema | colunas ausentes, cabeçalho divergente, UTF-8/BOM, encoding inválido, datas tipadas, duplicata exata e mudança real de grafia em campo municipal |
| CNPJ | remoção de pontuação, zeros à esquerda, dígitos ausentes, sequências inválidas e nulos |
| Município | códigos 3304557/3303500, UF RJ, homônimo fora da UF, código não pertencente ao recorte e unicidade |
| ASN/prefixo | somente fixtures: intervalo de ASN, IPv4, IPv6, múltiplos prefixos, CNPJ compartilhado e valores não parseáveis |
| Identidade | A aceito, B documental, C somente revisão, D candidato, CNPJ conflitante não superado por nome |
| Regras | PASS, ALERT, UNKNOWN, CONFLICT, NOT_APPLICABLE, versão 1.0.0 e quatro classes decisórias |
| Ponta a ponta | quatro empresas fictícias, recursos reservados, hash SHA-256 congelado das fixtures e reconstrução repetida do DuckDB |
| Interface | renderização da Home sem exceção, busca parametrizada, paridade entre avaliação armazenada e `assess_case()`, revisão separada e versionada |

## Resultado em 24 de agosto de 2026

- 54 testes aprovados;
- cobertura total de 79%;
- motor de regras: 100%;
- resolução de identidade: 100%;
- parser sintético ASN/prefixo: 93%;
- leitor de prestadoras: 95%;
- download: 96%;
- Ruff: sem erros.

Os avisos observados vêm de uma conversão de `Timedelta` dentro do Streamlit 1.62 durante seu runtime de testes; não correspondem a falha do aplicativo. A cobertura não possui meta global artificial: os módulos de proveniência materializam grandes artefatos reais e são validados também pelos scripts de reconstrução/auditoria, enquanto os núcleos de decisão e identidade recebem cobertura integral.
