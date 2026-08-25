# Processamento dos acessos SCM municipais

- **Implementação:** Passo 4.3
- **Fonte:** ZIP de acessos de banda larga fixa da Anatel
- **Período do MVP:** janeiro de 2025 a junho de 2026

Os CSVs longos anuais de 2025 e 2026 são lidos diretamente do ZIP em blocos. O filtro usa exclusivamente os códigos `3304557` e `3303500`; o fallback nome+UF existe no contrato, mas não foi necessário nesta coleta.

Ano e mês formam `reference_date`, sempre no primeiro dia do mês. CNPJ original e normalizado, prestadora, município, tecnologia e acessos são preservados. A agregação ocorre somente dentro da mesma combinação de mês, município, CNPJ, prestadora e tecnologia. Meses diferentes nunca são somados como assinantes únicos.

A execução real examinou 12.310.143 linhas, selecionou 97.606 e produziu 11.615 grupos em 18 meses. A soma independente do recorte bruto e a soma tratada foram idênticas: 35.185.460 acessos-mês. Não houve acessos negativos. O último mês é junho de 2026, com 596 grupos e 1.953.194 acessos declarados nos dois municípios.

Esses valores descrevem acessos declarados no período. Não representam pessoas únicas, cobertura territorial ou conclusão de regularidade.
