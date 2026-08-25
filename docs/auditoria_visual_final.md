# Auditoria visual final

A auditoria é executada por `python scripts/visual_qa.py`. O script descobre as páginas no registro central e testa cada uma nos ambientes Real e Demonstração, em 1366×768 e 1920×1080. Ele registra duração, screenshot, exceção, traceback, overflow horizontal, mistura de ambientes, erros do Chromium e presença de “View more”.

Os resultados finais ficam em `outputs/visual_qa/report.json` e as imagens em `outputs/visual_qa/screenshots/`. O critério de aprovação é zero crash, zero falha crítica, zero overflow, zero mistura Real/Demonstração e nenhuma função essencial escondida.

## Resultado congelado em 24/08/2026

- 17 páginas registradas: 15 de menu e 2 contextuais.
- 68 combinações: 17 páginas × 2 ambientes × 2 resoluções.
- 68 screenshots finais.
- 0 crashes, 0 exceções Streamlit, 0 erros Chromium e 0 overflow horizontal.
- 0 mistura Real/Demonstração e 0 ocorrência de “View more”.
- Tempos e quatro repetições por página registrados em `data/metadata/performance_report.json`.
