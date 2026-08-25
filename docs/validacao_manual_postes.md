# Validação manual — registros públicos de postes

Data da revisão: 24/08/2026. Fonte: listagem granular pública da Anatel. Amostra descritiva:
dez registros com CNPJ, selecionados de forma determinística por `REGISTRO_ID` crescente após a
normalização. A amostra não estima precisão nacional.

## Resultado da amostra

| Registro | Ano | Identidade | Território | Decisão |
|---:|---:|---|---|---|
| 10000 | 2025 | CNPJ exato no snapshot SCM | ausente | vínculo documental; revisar atualidade |
| 10005 | 2025 | CNPJ exato no snapshot SCM | ausente | vínculo documental; revisar atualidade |
| 10007 | 2025 | CNPJ exato no snapshot SCM | ausente | vínculo documental; revisar atualidade |
| 10009 | 2025 | CNPJ exato no snapshot SCM | ausente | vínculo documental; revisar atualidade |
| 10010 | 2025 | não localizado no snapshot | ausente | requer revisão; não inferir irregularidade |
| 10012 | 2025 | CNPJ exato no snapshot SCM | ausente | vínculo documental; revisar atualidade |
| 10015 | 2025 | CNPJ exato no snapshot SCM | ausente | vínculo documental; revisar atualidade |
| 10017 | 2025 | CNPJ exato no snapshot SCM | ausente | vínculo documental; revisar atualidade |
| 10018 | 2025 | CNPJ exato no snapshot SCM | ausente | vínculo documental; revisar atualidade |
| 10020 | 2025 | CNPJ exato no snapshot SCM | ausente | vínculo documental; revisar atualidade |

Revisões executadas: CNPJ normalizado, presença na tabela `legal_entity`, ano do processo,
ausência territorial e consistência entre solicitante e detentora. Não houve falso positivo de
junção na amostra: os nove vínculos aceitos usam CNPJ completo; o décimo permaneceu explicitamente
`not_located`. Isso não valida a situação material do contrato.

## Métricas do snapshot completo

- 9.546 registros aceitos;
- 5.804 CNPJs únicos de solicitantes;
- 4.675 CNPJs únicos localizados exatamente no snapshot SCM;
- 1.072 não localizados e 57 ambíguos por raiz de CNPJ;
- 1 CNPJ único também localizado no snapshot real do Compras.gov.br (4 linhas contratuais);
- 9.546 registros sem território;
- 8.967 referências com ano de processo anterior a 2025, marcadas como históricas apenas no
  sentido da referência processual.
