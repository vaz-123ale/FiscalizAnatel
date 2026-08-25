# ADR-002 — Radar Externo de Mercado e Infraestrutura

- **Status:** proposto; implementação externa não autorizada neste bloco
- **Data:** 24 de agosto de 2026
- **Observação:** o repositório já contém `ADR-002-priorizacao-fontes.md`; este nome é
  mantido por requisito, sem substituir retroativamente a decisão anterior.

## Contexto

O fluxo atual parte de acessos declarados à Anatel. Isso permite auditoria regulatória,
mas não revela sinais públicos que ainda não estejam vinculados ao universo conhecido.

## Decisão

Adicionar uma camada anterior às regras: observação externa → candidato → resolução de
identidade → cruzamento regulatório → força da evidência → prioridade → revisão humana.
Anatel passa a ser também camada de verificação. Observações e candidatos não recebem
automaticamente uma das quatro classes finais enquanto identidade e completude forem
insuficientes.

PNCP será a primeira fonte externa real. Postes terá somente adaptador caso não exista
arquivo público utilizável. RDAP/RIPEstat serão sob demanda. Não haverá raspagem de busca,
rede social, login, CAPTCHA ou varredura indiscriminada.

## Consequências

- casos passam a registrar origem da descoberta;
- identidade ambígua nunca é mesclada automaticamente;
- força da evidência considera independência das fontes;
- prioridade permanece distinta de classificação;
- falha externa preserva o último snapshot válido;
- dados reais e sintéticos continuam fisicamente e visualmente separados.

## Linguagem obrigatória

Usar observado, declarado, vinculado, provável, hipótese, não localizado no snapshot,
requer verificação e fonte indisponível. Nunca usar “culpa”, “clandestino” ou “irregular”
como conclusão automática.

