# Automação manual do PNCP

Instale o projeto uma vez: `python -m pip install -e .`.

```powershell
python -m fiscalizanatel.pipeline diagnose --connector pncp
python -m fiscalizanatel.pipeline run --connector pncp --offline-fixture
python -m fiscalizanatel.pipeline fetch --connector pncp --days 30 --output data/inbox/pncp
python -m fiscalizanatel.pipeline import --connector pncp --input data/inbox/pncp
python -m fiscalizanatel.pipeline run --connector pncp --days 30
```

O fetch limita a primeira coleta a duas páginas, usa cache e grava arquivo atomicamente.
Import e run são idempotentes por IDs derivados do número PNCP. Cada execução recebe um
`pipeline_run`. Falhas de consulta não alteram o último conjunto válido.

