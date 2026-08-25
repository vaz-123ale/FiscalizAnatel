# Diagnóstico e correção multifonte — Algar Telecom

Data: 24/08/2026. CNPJ determinístico: `71208516000174`.

## Causa

Compras.gov e Anatel/Postes calculavam o mesmo digest para o CNPJ, mas usavam namespaces de
`candidate_id` diferentes. O Radar calculava independência agrupando observações por CNPJ; o
Dossiê carregava somente os vínculos do `candidate_id` selecionado. Assim, o cartão indicava duas
fontes, mas a evidência e a infraestrutura da outra candidatura não eram carregadas.

## Estado preservado

- `comprasgov-candidate:b39a0631d6e30c0515e3ed49ed978a60f875a812bb27587dd6190125d3d985ed`
- `postes-candidate:b39a0631d6e30c0515e3ed49ed978a60f875a812bb27587dd6190125d3d985ed`

Nenhum candidato, observação, vínculo, evidência ou revisão foi apagado ou reescrito.

## Camada canônica

`canonical-entity:b39a0631d6e30c0515e3ed49ed978a60f875a812bb27587dd6190125d3d985ed`

A ligação usa exclusivamente CNPJ numérico completo com dígitos verificadores válidos. CNPJ
ausente ou inválido, identidade ambígua, mera raiz matriz/filial e nome semelhante não são
consolidados automaticamente.

## Reconciliação real

- 1 observação Compras.gov e 4 observações Anatel/Postes;
- 5 registros brutos externos relacionados;
- 2 famílias externas independentes: Compras.gov e Anatel/Postes;
- os quatro registros de postes formam uma família do mesmo snapshot, embora tenham processos
  diferentes;
- 3 detentoras registradas;
- 1 registro na camada de autorização SCM;
- 36 linhas de declarações de acesso localizadas;
- `3106200` é Belo Horizonte/MG, mas no arquivo Compras.gov representa o município da unidade
  compradora, não local de execução, prestação ou território de postes.
