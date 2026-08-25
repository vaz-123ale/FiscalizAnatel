# ADR-003 — Preservação e inspeção dos dados brutos

- **Status:** aceito com bloqueio parcial
- **Data:** 24 de agosto de 2026
- **Escopo:** coleta e inspeção anteriores aos conectores

## Decisão

Cada resposta obtida será preservada sem edição em uma pasta por mantenedor dentro de `data/raw/`. O manifesto `data/metadata/coletas.csv` registra URL, instante UTC, tamanho, SHA-256, resposta HTTP, tipo de conteúdo, modificação informada pelo servidor e versão observável.

As inspeções ficam em `data/interim/inspect/` e nunca substituem o bruto. ZIPs proporcionais foram expandidos nessa pasta. O ZIP de acessos da Anatel, com 1,03 GB compactado e vários gigabytes descompactados, teve todos os membros inventariados e apenas o arquivo anual necessário lido em fluxo. Essa adaptação evita cópia integral desnecessária sem reduzir a verificação do esquema.

Cada fonte baixada possui metadados em `data/metadata/sources/`. Os conectores futuros devem validar o contrato registrado antes de processar dados.

## Condições de parada

O trabalho de transformação para quando houver corrupção, divergência de esquema relevante, perda de identificadores essenciais, dano de encoding ou licença incerta. O bruto pode ser preservado para auditoria, mas não autoriza criação ou distribuição de derivados.

## Bloqueio vigente

O arquivo do NIC.br passou nas verificações técnicas e seu SHA-256 confere com o checksum publicado no mesmo diretório. O README oficial descreve o formato, porém não foi localizada nele nem na listagem consultada uma licença explícita de reutilização. Portanto, o conector e qualquer conjunto derivado dessa fonte permanecem bloqueados até confirmação formal dos termos aplicáveis.
