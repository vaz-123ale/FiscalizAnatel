# Primeiro grafo de identidade

O grafo é uma visão reconstruível das tabelas canônicas, não um banco paralelo. Ele contém somente nós `legal_entity`, `authorization` e `autonomous_system`, ligados por `HAS_AUTHORIZATION` e `HOLDS_ASN`. Prefixos não entram nesta primeira visualização.

No MVP atual, a fonte real de ASN não está disponível para uso derivado. Por isso, o grafo registra `not_assessed_source_unavailable`; afirmar “sem ASN próprio localizado” exigiria que a fonte tivesse sido efetivamente consultada. Quando isso ocorrer, entidades sem correspondência receberão `no_own_asn_located`, sempre com `asn_absence_is_anomaly=false`.

Terceirização, trânsito IP e uso de infraestrutura de outra organização são situações normais. A falta de ASN próprio não impede análise pelo núcleo regulatório da Anatel nem reduz automaticamente confiança, prioridade ou regularidade.

Para reconstruir a visão:

```powershell
$env:PYTHONPATH = "src"
python scripts/build_identity_graph.py
```

O GraphML e o resumo JSON são gravados em `outputs/graph/` e permanecem fora do Git.
