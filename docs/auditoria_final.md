# Auditoria final integrada

Data de referência: 24/08/2026.

## Escopo e limites

O FiscalizAnatel é um protótipo local de apoio à triagem humana. Não decide, acusa,
envia denúncia, executa regularização nem representa operação em tempo real. Ausência
de registro significa apenas “não localizado nas fontes e snapshots consultados”.

## Controles verificados

- Coleta configurada por fonte, trava de execução, retentativas e circuit breaker do PNCP.
- Arquivos brutos preservados, hashes e snapshots rastreáveis; banco reconstruível.
- Separação entre dados reais, demonstração sintética e observação cidadã moderada.
- Mudanças entre snapshots registradas com ações humanas append-only.
- Regras R01–R16 versionadas, prioridade explicável e revisão humana obrigatória.
- Copiloto determinístico somente leitura; LLM e captura pública desativados por padrão.
- Papéis de consulta, analista, revisor e administrador preparados para autenticação futura.
- Verificação automática de órfãos, fontes desconhecidas, mistura real/sintética, datas e hashes.

## Evidências reproduzíveis

Execute na raiz do projeto:

```powershell
python -m fiscalizanatel.pipeline status
python -m fiscalizanatel.pipeline verify
python scripts\validate_demo.py
python scripts\measure_performance.py
pytest -q
ruff check .
```

Os resultados de integridade e desempenho ficam em `data/metadata/`. As medições são
da máquina local de desenvolvimento e não constituem teste de carga ou SLA.

## Pendências para produção

Autenticação real, gestão de segredos, autorização centralizada, monitoramento externo,
backup, recuperação, política institucional de retenção, homologação jurídica, testes de
carga e implantação segura permanecem fora do protótipo.
