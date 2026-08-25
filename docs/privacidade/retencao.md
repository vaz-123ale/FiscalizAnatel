# Retenção

A política executável está em `config/retention.json`. Observações aceitas usam inicialmente 365 dias; IP completo tem retenção zero; logs técnicos não recebem texto livre; consentimento conserva versão e horário; moderação é append-only. Não existe exclusão automática neste MVP.

Use `python -m fiscalizanatel.privacy retention-report` ou `python -m fiscalizanatel.privacy apply-retention --dry-run`. Aplicação sem `--dry-run` é recusada.
