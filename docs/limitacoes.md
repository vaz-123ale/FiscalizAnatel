# Limitações atuais

## PNCP — estado verificado em 24/08/2026

- A rota oficial de contratos foi confirmada no manual do PNCP, mas o ambiente de teste
  apresentou tanto `ReadTimeout` quanto encerramento remoto da conexão antes de uma resposta HTTP.
- A falha não invalida o último snapshot local nem mistura fixture com registros oficiais.
- O modo oficial do Radar permanece vazio e explicado enquanto não houver coleta válida ou
  importação manual explicitamente confirmada.
- O comando `diagnose --verbose` registra URL preparada, parâmetros, cabeçalhos, timeouts,
  tentativas e comandos equivalentes para `curl.exe` e `Invoke-WebRequest`.
- Sem o navegador integrado, `AppTest` valida renderização, navegação e estado, mas não substitui
  inspeção visual pixel a pixel em 1366×768 e 1920×1080.

### Confirmação externa no PowerShell

O teste manual realizado no computador do usuário confirmou que a mesma indisponibilidade ocorre
fora do cliente Python:

- DNS e conexão TCP/443 funcionaram;
- a requisição HTTP/1.1 foi completamente enviada;
- após renegociação TLS, o servidor encerrou abruptamente a conexão sem `close_notify`;
- o `curl.exe` terminou com código 56;
- `Invoke-WebRequest` atingiu o timeout sem criar `data/inbox/pncp/pncp_manual.json`;
- nenhum corpo JSON foi recebido e nenhum dado oficial foi importado.

Registro estruturado: `data/logs/pncp_manual_external_test_20260824.json`.

- A API PNCP não respondeu neste ambiente; não há candidato PNCP real salvo.
- A fixture prova funcionamento técnico, não integração real.
- Município da unidade compradora não é local de execução nem cobertura.
- Um registro PNCP não comprova que o serviço começou ou foi instalado.
- Correspondência por CNPJ é cadastral; não é conclusão regulatória.
- Identidade sem CNPJ permanece insuficiente e exige revisão.
- RDAP, RIPEstat, postes, colaboração cidadã e IA não estão ativos.
- Testes AppTest cobrem execução de páginas, mas não medem truncamento por pixels.
