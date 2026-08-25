# Resultado empírico da recuperação (Partes 1–8)

Gerado em 24/08/2026. Todos os números vêm de consultas diretas a
`data/fiscalizanatel.duckdb` ou de execuções reais registradas em `data/logs/`.
Nenhum valor foi extraído de fixture, estimado ou inventado. O detalhamento
estruturado está em `data/metadata/recovery_evidence_report.json`.

## 1. M-Lab foi realmente consultado?

**Sim, com sucesso.** O diagnóstico inicial bloqueou em
`mlab_group_access_required` (evidência:
`data/logs/mlab_mlab_diagnose_20260824T222224Z_ced777f9.json`, SHA-256
`2ea9ec620c1a3d3b8b02f239e5a2b8cc5223f7a62f404ae57f75be9fd376db8d`). Após o
usuário entrar no grupo M-Lab Discuss com a conta `luanapiovin@gmail.com`, o
mesmo dataset ficou acessível em minutos.

No processo, foi encontrado e corrigido um bug real herdado do script
original (`scripts/probe_operational_presence.py`): o filtro usava
`client.Geo.region`, campo **nulo** neste schema. O campo correto é
`client.Geo.Subdivision1Name`. Corrigido em
`src/fiscalizanatel/observability/mlab.py` e no script.

Com o filtro corrigido, a consulta de 30 dias (dry-run antes, depois
execução real, ambos no projeto `measurement-lab` — gratuito para membros do
grupo) retornou:

- **15.217 medições reais**, **100 ASNs distintos**, **93 acima do limiar**
  (≥5 medições, ≥3 dias distintos)
- Rio de Janeiro: 14.108 medições em 88 ASNs · Nova Iguaçu: 1.109 medições
  em 12 ASNs
- Bytes processados reais: 1.436.970.517.304 (faturados ao projeto
  `measurement-lab`, sem custo para o usuário)
- 90 dias não foi necessário — 93% dos ASNs já superaram o limiar com 30 dias
- Evidência: `data/metadata/operational_presence_probe.json`
  (CSV de origem, SHA-256 `e7d45f985a6ca0e95ebb08dd5d74b2962daf78af7710d3d8ae73eef1a4ebc305`)

**Identidade ASN↔CNPJ continua não resolvida.** A tabela `internet_resource`
está vazia (0 linhas) — a mesma decisão de licença NIC.br já documentada no
projeto (`docs/fontes/analise-termos-nicbr.md`) segue impedindo o
enriquecimento determinístico. Não foi feita correspondência por nome de
organização RDAP, pois isso violaria a regra de só aceitar CNPJ ou
identificador jurídico inequívoco. Por isso: identidades exatas,
correspondências Anatel e divergências municipais continuam em **0** — não
por falta de dado, mas por falta de uma chave jurídica para ligá-lo.

## 2. SIMET possui identidade de prestador?

**Não.** Classificação **B — viável somente para território**. A tabela
exportável (CSV/XLS) do Mapa de Qualidade da Internet
(qualidadedainternet.nic.br) foi aberta em navegador real e inspecionada
diretamente. Colunas reais: `TERRITÓRIO`, `CODIGO_IBGE`, `NRO. ASN`
(contagem agregada, não identificador), medianas de latência, perda,
download, upload e jitter, e `% medições em v6`. Não há nome de prestadora
nem ASN individual em nenhuma exportação documentada. Nenhuma raspagem de
API interna foi tentada.

## 3. Infraestrutura pública foi localizada?

**Sim, localizada, baixada e cruzada.** Dataset real: **"Outorga e
Licenciamento - Estações Licenciadas"** (Anatel, base Mosaico), licença
**Creative Commons Attribution**. O link direto de download
(`https://www.anatel.gov.br/dadosabertos/paineis_de_dados/outorga_e_licenciamento/estacoes_licenciadas.zip`,
222.145.423 bytes, SHA-256 `78cd99f19a00c6ccc4fccd3ee4299bfed60b6ab7540b4c097a7ea2e05d80b6cb`)
foi obtido lendo a API pública que alimenta o catálogo dados.gov.br
(`/api/publico/conjuntos-dados/...`), já que a página HTML não expõe o link
diretamente. A página `gov.br/anatel/.../infraestrutura` citada no manual
está vazia.

O zip contém 13 arquivos por serviço (alguns com 5+ GB); só
`Estacoes_Banda_Larga_Fixa.csv` (7.491 linhas, Brasil todo) interessa ao SCM.
Filtrado para Rio de Janeiro (93) e Nova Iguaçu (4): **97 estações, 69 CNPJs
únicos**. Cruzamento por CNPJ exato via
`scripts/cross_reference_estacoes_licenciadas.py`:

| Resultado | Estações | CNPJs únicos |
|---|---|---|
| `historical_or_inconclusive` (licença "Vencido") | 87 | 67 |
| `infrastructure_and_access_declared` | 8 | 1 |
| `infrastructure_without_municipal_access` | 2 | 1 |
| `infrastructure_entity_not_found` / `ambiguous_identity` | 0 | 0 |

87 de 97 estações têm licença **expirada** no snapshot Mosaico consultado —
isso não é irregularidade, é o próprio status documental da fonte. Das 10
estações com licença **ativa**, ambos os CNPJs foram localizados na SCM:

- **Telexperts Telecomunicações S.A.** (`07625852000113`) — infraestrutura
  ativa e acesso declarado convergem no Rio de Janeiro.
- **JF Soluções Informática LTDA** (`07260812000115`) — infraestrutura ativa
  e CNPJ na SCM, mas sem acesso declarado nesse município (não é
  irregularidade; merece revisão humana).

Artefatos: `data/processed/anatel_estacoes_licenciadas_rj_cruzamento.csv`,
`data/metadata/estacoes_licenciadas_cruzamento_report.json`,
`data/metadata/sources/anatel_estacoes_licenciadas.yaml`.

Um cruzamento equivalente **já existia** no projeto para outra fonte de
infraestrutura (Postes): dos 9.546 registros de `pole_contract`, o campo
`territorial_status` está 100% `not_determined` — mesma conclusão de que
infraestrutura física não comprova cliente, prestação atual nem cobertura
municipal.

## 4. Quantos ASNs do IX.br foram processados?

**0 — proposta futura, não bloqueio de código.** `https://ix.br/particip/rj`
está inacessível desta rede, confirmado em **duas tentativas** (início e
fim desta sessão), por **dois clientes diferentes** (`curl` e navegador
real): DNS resolve normalmente, mas a conexão TCP expira sempre. Nenhum
contorno via API não documentada foi tentado. Assim que houver acesso de
rede (outra rede, VPN, ou execução fora deste ambiente), o mesmo fluxo já
descrito no relatório (extrair participantes → RDAP/RIPEstat, já
funcionais → excluir CDN/governo/educação/cloud → exigir CNPJ exato) pode
rodar sem nenhuma mudança de código.

## 5. Quantos titulares RDAP foram identificados?

**0** consultados intencionalmente. O M-Lab devolveu 100 ASNs reais (item 1),
mas não foram enviados ao RDAP: o cliente
(`src/fiscalizanatel/connectors/rdap/client.py`) sanitiza e descarta o campo
`entities`, então o retorno nunca traria CNPJ — só nome de organização, que a
Parte 6 do pedido proíbe usar como correspondência. Consultar 100 ASNs só
para descartar o resultado não teria acrescentado descoberta real. IX.br
segue sem lista própria de ASNs (item 4). Há uma consulta de exemplo
pré-existente cacheada (AS22548, NIC.br) usada só para validar a integração.

## 6. Quantos CNPJs exatos foram resolvidos?

Não há novos ASNs a resolver nesta sessão. No radar administrativo já
existente (PNCP + Compras.gov + Postes): de **6.329** candidatos brutos
(**6.290** CNPJs únicos), **4.682** têm identidade confirmada por CNPJ
completo; 1.553 não localizados; 57 ambíguos; 37 com dados insuficientes.

## 7. Quantos foram cruzados com a Anatel?

**4.682** candidatos administrativos têm correspondência SCM por CNPJ
completo (`regulatory_status`). Nenhum ASN de IX.br foi cruzado (ver item 4).

## 8. Quantas divergências municipais foram encontradas?

**0.** Agora há 15.217 observações operacionais reais (item 1), mas sem
identidade ASN↔CNPJ (bloqueada por licença, não por acesso) não é possível
comparar por prestador — só por município, que já era o recorte da própria
consulta. Nenhuma divergência foi inferida ou inventada.

## 9. Quantos casos possuem duas fontes independentes?

**2, confirmado.** A definição correta é `canonical_candidate_link`: quantos
`canonical_entity_id` (um por CNPJ válido) têm mais de um `candidate_id`
vinculado — ou seja, candidatos criados **independentemente** por conectores
diferentes que convergiram deterministicamente para o mesmo CNPJ. (Minha
primeira tentativa usou `candidate_link` × `external_observation`, que mede
outra coisa — observações dentro de um único candidato — e por isso deu 0;
essa definição não é a que o relatório usa.)

Os dois casos reais:
- **GMAES TELECOM LTDA -ME** (CNPJ `15644251000186`) — candidatos PNCP e
  Anatel/Postes.
- **ALGAR TELECOM S/A** (CNPJ `71208516000174`) — candidatos Compras.gov e
  Anatel/Postes. Já investigado a fundo em
  `docs/diagnostico_multifonte_algar.md`: 5 registros brutos, 2 famílias
  externas independentes, 36 declarações de acesso localizadas. Um bug de
  exibição no Dossiê (não na camada canônica) já foi corrigido antes desta
  sessão.

Ambos seguem `pending_review` — convergência determinística por CNPJ não é
confirmação humana.

## 10. Quantos resultados são inconclusivos?

- Radar administrativo: 1.647 não confirmados (1.553 não localizados + 57
  ambíguos + 37 insuficientes).
- Postes: 3.676 não confirmados (1.259 não localizados + 74 ambíguos + 2.343
  insuficientes).
- **Revisão humana real**: dos 6.329 candidatos, **100% seguem
  `pending_review`**. Das 8.190 decisões de vínculo já tomadas, **8.188
  foram automáticas (pipeline)** e **apenas 2 foram humanas**. Nenhum desses
  candidatos deve ser chamado de "confirmado" ou "suspeito" fora deste
  contexto técnico interno.

## 11. Quais bloqueios permanecem?

1. M-Lab: **resolvido** — grupo ingressado, consulta real executada.
   Identidade ASN↔CNPJ segue bloqueada pela licença NIC.br, não pelo acesso.
2. IX.br/RJ: inacessível desta rede (timeout de conexão).
3. Estações Licenciadas (Anatel): **resolvido** — baixado e cruzado por CNPJ
   exato (ver item 3 acima).
4. SIMET: limite estrutural da fonte (sem identidade), não é bloqueio técnico.
5. Revisão humana: amostra cega (110), Postes (100) e estudo pareado (20)
   seguem vazias — ver `app/app_pages/validation.py`, aba "Artefatos".

## 12. Qual fonte efetivamente acrescentou capacidade de descoberta?

**Duas fontes.** (1) **M-Lab**: 15.217 medições reais em 100 ASNs distintos
no recorte Rio de Janeiro/Nova Iguaçu, 93 acima do limiar de robustez —
presença de rede observada, não identidade jurídica (ASN↔CNPJ segue
bloqueado por licença NIC.br). (2) **Estações Licenciadas**: 97 estações/69
CNPJs cruzados por CNPJ exato; 2 CNPJs com licença ativa localizados na SCM
(1 com acesso declarado convergente, 1 sem) — infraestrutura real cruzada
com identidade jurídica real, sem inferência por nome. SIMET e IX.br
permanecem em classificação/bloqueio, sem dado novo. A capacidade de
descoberta administrativa (PNCP + Compras.gov + Postes) segue com 4.682
candidatos com identidade CNPJ confirmada, dos quais apenas 2 decisões foram
humanas.
