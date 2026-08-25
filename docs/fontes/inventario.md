# Inventário de fontes públicas

## Objetivo e método

Pesquisa de campo realizada em 24 de agosto de 2026. Para cada fonte foram verificados, quando tecnicamente proporcionais, o endereço institucional, a resposta HTTP, o arquivo bruto, o esquema, a cobertura e as limitações. Arquivos baixados foram preservados em `data/raw/`, fora do Git, e registrados por tamanho e SHA-256 em `data/metadata/coletas.csv`.

Esta etapa não implementa conectores, não aplica regras de triagem e não transforma disponibilidade de uma fonte em evidência sobre qualquer prestadora.

## Resultado executivo

| Ordem | Fonte | Situação após a pesquisa | Decisão para o MVP |
|---:|---|---|---|
| 1 | Prestadoras — Anatel | ZIP e CSV inspecionados | Primeira fonte regulatória |
| 2 | Acessos de banda larga fixa — Anatel | ZIP e CSVs inspecionados | Segunda fonte regulatória; ingestão anual em fluxo |
| 3 | ASN e blocos — NIC.br | TXT e checksum inspecionados; licença não esclarecida | Extensão futura; fora do caminho crítico da entrega |
| 4 | Localidades — IBGE | JSON inspecionado | Referência oficial de municípios |
| 5 | Malha municipal 2025 — IBGE | ZIP/SHP/DBF inspecionados | Base cartográfica do MVP |
| 6 | CNPJ público — Receita Federal | Página institucional validada | Adiado pelo volume nacional |
| 7 | BGP — RouteViews/RIPE RIS | Documentação da API validada | Complementar; não entra no primeiro cruzamento |
| 8 | M-Lab NDT | Documentação e formas de acesso validadas | Complementar; não entra no primeiro cruzamento |

## 1. Prestadoras de telecomunicações — Anatel

- URL: <https://www.anatel.gov.br/dadosabertos/paineis_de_dados/outorga_e_licenciamento/prestadoras_servicos_telecomunicacoes.zip>
- Resposta observada: ZIP, 14.642.455 bytes, `Last-Modified` de 23/08/2026 10:57:47 GMT.
- Conteúdo: `prestadoras_servicos_telecomunicacoes.csv`, UTF-8 com BOM, delimitador `;`, 78.738.009 bytes descompactado.
- Volume observado: 274.631 linhas e 24 colunas.
- SCM observado: 20.776 linhas em `Código e Nome do Serviço da Notificação` com valor `045 - Serviço de Comunicação Multimídia`.

Campos confirmados:

1. `Tipo de Identificação`
2. `CNPJ ou CPF`
3. `Nome Entidade Prestadora de Serviço`
4. `Nome Fantasia`
5. `Tipo de Entidade`
6. `Tipo de Outorga`
7. `Fistel da Outorga`
8. `Processo SEI da Outorga`
9. `Data Inclusão da Outorga`
10. `Serviço da Notificação`
11. `Código e Nome do Serviço da Notificação`
12. `Fistel da Notificação`
13. `Processo SEI da Notificação`
14. `Data Inclusão da Notificação`
15. `Logradouro do Endereço Sede`
16. `Número do Endereço Sede`
17. `Complemento do Endereço Sede`
18. `Bairro do Endereço Sede`
19. `CEP do Endereço Sede`
20. `Código IBGE do Município do Endereço Sede`
21. `Nome do Município do Endereço Sede`
22. `UF do Endereço Sede`
23. `Telefone Principal`
24. `Endereço Eletrônico`

Limitações e cuidados:

- não há coluna explícita chamada `situação`; qualquer semântica de vigência precisará ser confirmada antes de criar regra;
- uma linha representa informação de outorga/notificação, não necessariamente uma empresa única;
- município da sede não comprova oferta, presença ou cobertura naquele município;
- a base inclui CPF, endereço, telefone e e-mail; o processamento deve filtrar SCM, priorizar CNPJ e minimizar dados pessoais;
- datas de inclusão não devem ser interpretadas automaticamente como datas de início, término ou vigência;
- o arquivo é uma fotografia atual; histórico exige preservar cada coleta com data própria.

## 2. Acessos de banda larga fixa — Anatel

- URL: <https://www.anatel.gov.br/dadosabertos/paineis_de_dados/acessos/acessos_banda_larga_fixa.zip>
- Resposta observada: ZIP, 1.029.180.610 bytes, `Last-Modified` de 01/08/2026 10:32:27 GMT.
- Conteúdo confirmado: 27 itens, incluindo séries históricas de 2007 a 2026 em formato longo, versões em colunas, total consolidado, densidade e um PDF.
- Tamanho descompactado dos CSVs anuais: vários gigabytes; o bruto deve permanecer compactado e ser lido por arquivo/período em fluxo.

Esquema longo confirmado para 2007–2020, com 13 colunas:

`Ano`, `Mês`, `Grupo Econômico`, `Empresa`, `CNPJ`, `Porte da Prestadora`, `UF`, `Município`, `Código IBGE Município`, `Faixa de Velocidade`, `Tecnologia`, `Meio de Acesso` e `Acessos`.

A partir de 2021, o esquema passa a ter 16 colunas, acrescentando `Velocidade`, `Tipo de Pessoa` e `Tipo de Produto`. As versões `_Colunas.csv` usam meses como colunas e mudam a ordem das dimensões entre períodos; por isso, não devem ser misturadas com o formato longo.

Inspeção integral do arquivo longo de 2026:

- período presente no snapshot: janeiro a junho de 2026;
- 4.154.103 linhas, 11.744 CNPJs distintos e soma de 339.886.848 acessos ao longo dos seis meses;
- Nova Iguaçu: 5.582 linhas, 114 CNPJs distintos e soma temporal de 716.631 acessos;
- Rio de Janeiro: 26.535 linhas, 505 CNPJs distintos e soma temporal de 11.048.261 acessos.

As somas acima acumulam observações mensais e não representam estoque em uma única data. O resultado reproduzível está em `data/metadata/anatel_acessos_2026_inspection.json`.

O conector futuro deverá consumir somente arquivos longos, por ano e em lotes, preservando CNPJ e código IBGE como texto. Os registros são declarados pelas prestadoras; quantidade de acessos não prova, isoladamente, regularidade ou irregularidade e pode sofrer revisões ou defasagem. A mudança de esquema em 2021 exige contratos distintos ou campos opcionais explícitos.

## 3. ASN e blocos — NIC.br/Registro.br

- URL: <https://ftp.registro.br/pub/numeracao/origin/nicbr-asn-blk-latest.txt>
- Resposta observada: texto UTF-8, 861.949 bytes, `Last-Modified` de 22/08/2026 03:06:51 GMT.
- Estrutura confirmada: uma linha por ASN, delimitada por `|`, sem cabeçalho; os três primeiros valores são ASN, organização e CNPJ, seguidos por zero ou mais prefixos IPv4/IPv6.
- Volume observado: 9.112 linhas/ASNs, 8.841 CNPJs distintos e 21.922 prefixos, sendo 12.992 IPv4 e 8.930 IPv6.
- Exceções observadas: 128 CNPJs aparecem em mais de um ASN e 88 ASNs não têm prefixo listado.

O vínculo entre CNPJs normalizados nesta fonte e na Anatel é uma igualdade determinística de chave, sem comparação aproximada de nomes. Esse vínculo indica titularidade cadastral de recurso de numeração. Não demonstra anúncio BGP atual, operação efetiva, oferta de SCM ou cobertura municipal. CNPJs devem permanecer como texto de 14 dígitos, e a relação CNPJ↔ASN deve aceitar cardinalidade 1:N.

O `00README` e o checksum publicados no mesmo diretório foram preservados; o checksum oficial confere com o bruto. Esses materiais descrevem o formato, mas não apresentam uma licença explícita de reutilização. Em cumprimento ao critério de parada, nenhum conector ou produto derivado desta fonte será criado antes da confirmação formal dos termos aplicáveis.

A página geral do NIC.br menciona CC BY-SA 4.0 por padrão, enquanto seus Termos de Uso limitam o conteúdo do site a uso informativo e não comercial. Como não está inequívoco que essas regras cobrem o FTP e o derivado pretendido, foi preparada uma consulta à equipe oficial de numeração em `docs/fontes/consulta-licenca-nicbr.md`.

## 4. Localidades — IBGE

- URL: <https://servicodados.ibge.gov.br/api/v1/localidades/estados/RJ/municipios>
- Formato confirmado: JSON UTF-8 com 92 municípios do estado do Rio de Janeiro.
- Campos principais: `id`, `nome`, `microrregiao`, `mesorregiao`, `regiao-imediata`, `regiao-intermediaria`, UF e região.
- Chaves confirmadas: Nova Iguaçu `3303500`; município do Rio de Janeiro `3304557`.

A fonte deve ser usada como referência de código e nome, não como evidência regulatória. O payload contém hierarquias geográficas aninhadas; o conector futuro deve selecionar explicitamente os campos necessários e registrar a data da coleta.

## 5. Malha municipal 2025 — IBGE

- Diretório: <https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_municipais/municipio_2025/UFs/RJ/>
- Arquivo: `RJ_Municipios_2025.zip`, 4.959.687 bytes; listagem publicada com data de 26/02/2026.
- Conteúdo confirmado: SHP, SHX, DBF, PRJ, CPG, QMD e `LEIA-ME.txt`.
- Sistema de referência: SIRGAS 2000, coordenadas geográficas; codificação declarada UTF-8.
- DBF: 92 registros, com `CD_MUN`, `NM_MUN`, códigos/nomes de regiões, UF, região, concentração urbana e `AREA_KM2`.
- Nota metodológica: `Malha Municipal Digital e Áreas Territoriais 2025`, Notas metodológicas 01/2026, 49 páginas, disponível no [catálogo do IBGE](https://biblioteca.ibge.gov.br/index.php/biblioteca-catalogo?view=detalhes&id=2102268) e em [PDF oficial](https://biblioteca.ibge.gov.br/visualizacao/livros/liv102268.pdf).

A chave de junção prevista é `CD_MUN`, validada como texto de sete posições. A nota confirma formato Esri Shapefile, geometria Polygon/MultiPolygon, SIRGAS 2000 (EPSG:4674), coordenadas geográficas e UTF-8. A malha não possui escala definida; embora tenha origem em 1:250.000, recebe limites mais detalhados a cada edição.

Limitações obrigatórias confirmadas na nota:

- a MMD é uma referência para finalidades estatísticas e geoestatísticas do IBGE, não uma demarcação oficial;
- os limites devem ser entendidos como aproximados e podem divergir do entendimento de administrações estaduais ou municipais;
- não possui validade legal fora dos usos inerentes à missão do IBGE;
- não define posse ou subordinação de imóveis, antenas, dutos, usinas, aeroportos ou outras instalações;
- não deve ser usada para royalties, definição fundiária ou finalidade econômica/ambiental da linha de costa;
- generalizações ou outras transformações devem ser declaradas ao usuário final;
- a licença é compatível com Creative Commons BY 4.0 e exige atribuição dos créditos ao IBGE.

Para o FiscalizAnatel, a geometria poderá contextualizar o município identificado pelo código IBGE, mas nunca será apresentada como cobertura de rede, área de operação de uma prestadora ou prova de localização de infraestrutura. A edição incorpora atualizações comunicadas oficialmente ao IBGE entre 1º de maio de 2024 e 30 de abril de 2025.

## 6. CNPJ público — Receita Federal

- Página institucional: <https://www.gov.br/receitafederal/pt-br/acesso-a-informacao/dados-abertos/cadastros>
- Situação: catalogada e adiada; os arquivos nacionais não foram baixados.

A fonte é útil para empresa, estabelecimento, situação cadastral, CNAE e endereço, mas é distribuída em múltiplos arquivos volumosos e requer junções entre entidades. Antes de uso deverão ser verificados leiaute, competência, arquivos de domínio, licença/termos, volume total e estratégia incremental. Situação cadastral fiscal não equivale a situação regulatória perante a Anatel. Dados de sócios e outros dados pessoais não são necessários ao primeiro cruzamento e não devem ser ingeridos por padrão.

## 7. BGP — RouteViews/RIPE RIS

- Documentação validada: <https://api.routeviews.org/docs/>
- Documentação do RIPE RIS validada separadamente: <https://ris.ripe.net/docs/>.
- A API oferece consultas por ASN, prefixo, coletores, RIB e RPKI, mas cobre somente parte da infraestrutura RouteViews.
- Acesso como convidado é limitado, atualmente, a uma chamada por segundo; uso mais amplo requer chave.
- A própria documentação recomenda arquivos RIB/MRT para pesquisas históricas ou em massa.
- O RIPE RIS oferece acesso quase em tempo real pelo RIS Live e histórico em MRT; sua documentação informa dumps a cada oito horas e atualizações a cada cinco minutos.

BGP pode confirmar observação de anúncio e ASN de origem em coletor/tempo específicos. Não prova titularidade jurídica, autorização SCM, alcance ao usuário final ou cobertura municipal. Fica fora do primeiro cruzamento determinístico.

## 8. M-Lab NDT

- Documentação: <https://www.measurementlab.net/tests/ndt/>
- Acesso confirmado: BigQuery e dados/logs brutos no Google Cloud Storage.
- NDT mede capacidade de transporte em fluxo único e informa velocidades de upload/download e métricas de latência.
- Protocolos e períodos diferem: `web100` é histórico, `ndt5` existe desde 2019 e `ndt7` desde 2020.

Os resultados são testes voluntários e não formam amostra probabilística de assinantes ou municípios. Geolocalização e ASN são anotações sujeitas a erro e mudança; views brutas podem sofrer alterações incompatíveis. A fonte coleta IP junto ao resultado, impondo avaliação de privacidade e agregação. Serve apenas como evidência complementar de desempenho observado, nunca como prova de cobertura ou irregularidade.

## Cruzamento definido para o MVP

O cruzamento principal será entre registros SCM da base de prestadoras e o mês mais recente completo da base de acessos de banda larga fixa, ambas da Anatel, por CNPJ normalizado. O código IBGE permitirá validar e contextualizar o município. A saída será uma tabela de evidências com fontes, datas de coleta, valores originais/normalizados e limitações, sem produzir decisão sancionatória.

O vínculo CNPJ–ASN do NIC.br permanece uma extensão futura e não condiciona a entrega. Essa substituição está formalizada no ADR-004.

Pendências antes de programar:

1. definir a política de minimização dos campos pessoais da base de prestadoras;
2. formalizar contratos de esquema e regras de normalização sem alterar o arquivo bruto;
3. definir o mês de referência completo da base de acessos;
4. definir periodicidade de novas coletas e retenção de snapshots.

## Condições de reutilização verificadas

A página oficial de dados abertos da Anatel declara que os dados são disponibilizados sob licença aberta para livre utilização, consumo ou cruzamento, limitada à atribuição de autoria ou fonte. O projeto deverá exibir Anatel e IBGE como fontes e conservar os links e datas de coleta. A forma de atribuição e reutilização do NIC.br será definida somente após o esclarecimento formal de sua licença.

O PDF da Nota Metodológica 01/2026 foi preservado com o arquivo bruto, teve sua integridade registrada e foi lido integralmente. A licença da malha é compatível com Creative Commons BY 4.0, mediante atribuição ao IBGE e respeito às limitações técnicas e legais documentadas.
