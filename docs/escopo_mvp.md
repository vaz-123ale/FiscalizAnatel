# FiscalizAnatel — Escopo do MVP

> Evolução aprovada para desenho: o Radar Externo passa a anteceder o cruzamento
> regulatório. Neste bloco, somente arquitetura e contratos foram definidos; nenhuma
> fonte externa nova foi coletada. Consulte `plano_radar_externo.md`.

## 1. Pergunta que o MVP responde

> Dada uma pessoa jurídica que aparenta prestar Serviço de Comunicação Multimídia (SCM) em um dos municípios do recorte, quais evidências públicas estão disponíveis no período de referência e qual encaminhamento de triagem elas sustentam?

O MVP não decide se uma empresa cometeu infração. Ele organiza dados públicos, aplica regras transparentes e apresenta evidências para análise humana.

## 2. Unidade de análise

- **Entidade principal:** pessoa jurídica/prestadora, identificada prioritariamente pelo CNPJ.
- **Dimensão espacial:** município em que há evidência de oferta ou operação.
- **Dimensão temporal:** período de referência explicitamente selecionado e registrado em cada análise.
- **Registro de resultado:** combinação `CNPJ + município + período de referência`.

Uma mesma pessoa jurídica poderá, portanto, ter resultados distintos por município ou período.

## 3. Recorte inicial

| Município | Código IBGE |
|---|---:|
| Rio de Janeiro (município) | 3304557 |
| Nova Iguaçu | 3303500 |

O código `3304557` identifica o **município do Rio de Janeiro**, e não todo o estado. A expansão para outros municípios ou para todo o estado é posterior ao MVP.

## 4. Entradas mínimas

- CNPJ ou outro identificador que permita chegar ao CNPJ;
- nome empresarial e nome fantasia, quando disponíveis;
- município associado à evidência;
- período/data de referência;
- situação cadastral e regulatória disponível em fonte pública;
- evidências públicas utilizadas pela regra de triagem;
- identificação da fonte, data de coleta e data de atualização declarada pela fonte.

O conjunto definitivo de fontes e campos será registrado na etapa de inventário de dados. A ausência de um dado não será interpretada automaticamente como irregularidade.

## 5. Saídas do MVP

### 5.1 Conformidade aparente

As evidências públicas consultadas são compatíveis com regularidade no escopo analisado. Não equivale a certidão de regularidade nem impede a existência de pendências não observáveis.

### 5.2 Requer regularização

Há pendência, inconsistência ou obrigação aparentemente sanável, e o sistema apresenta o motivo e a orientação disponível. A categoria não presume clandestinidade.

### 5.3 Alto risco para verificação

Há combinação de indícios que justifica priorização de análise humana. O resultado deve mostrar regras acionadas, fontes, datas e limitações. Não constitui acusação, autuação ou sanção.

### 5.4 Inconclusivo

As evidências são ausentes, insuficientes, conflitantes ou desatualizadas para sustentar outra saída.

## 6. Regras obrigatórias de produto

- toda classificação deve ser explicável e rastreável;
- toda evidência deve manter fonte e referência temporal;
- ausência de dado deve ser distinguida de evidência negativa;
- conflitos entre fontes devem ser exibidos, não ocultados;
- o usuário deve conseguir revisar os fatores que produziram a saída;
- dados sintéticos devem ser marcados explicitamente;
- a interface deve evitar linguagem acusatória;
- o resultado é sempre triagem para decisão humana.

## 7. O que entra no MVP

- recorte nos dois municípios definidos;
- análise centrada em pessoa jurídica/CNPJ;
- ingestão e normalização de um conjunto mínimo de fontes públicas;
- armazenamento local em Parquet e consulta com DuckDB;
- regras determinísticas e explicáveis;
- quatro saídas de triagem;
- exibição das evidências e de sua proveniência;
- interface Streamlit com ao menos um fluxo completo;
- caso demonstrativo real, quando juridicamente e tecnicamente seguro, e casos sintéticos identificados;
- inspeção simples de vínculos em grafo quando ela agregar evidência ao caso;
- exportação de um resumo da triagem, se couber no prazo do MVP.

## 8. O que fica para depois

- cobertura de todo o estado ou do país;
- PostgreSQL, autenticação e múltiplos usuários;
- FastAPI ou API pública;
- coleta contínua e orquestração automática;
- aprendizado de máquina treinado com histórico de fiscalizações;
- agente de IA autônomo para pesquisa na web;
- resolução avançada de entidades e grafos em grande escala;
- alertas, notificações e acompanhamento contínuo;
- integração com sistemas internos da Anatel;
- portal completo de regularização assistida;
- auditoria externa de segurança, desempenho e acessibilidade.

## 9. O que fica fora

- declarar definitivamente que uma prestadora é clandestina ou infratora;
- aplicar sanção, bloquear serviço ou iniciar fiscalização automaticamente;
- substituir análise jurídica, regulatória ou fiscalizatória humana;
- coletar dados mediante quebra de controles de acesso, login indevido ou violação de termos de uso;
- expor dados pessoais sem necessidade e base jurídica;
- usar reconhecimento facial, vigilância de indivíduos ou perfis pessoais;
- produzir pontuação opaca sem regras e evidências verificáveis;
- apresentar dado sintético como real ou integração simulada como operacional.

## 10. Regra de classificação de novas funcionalidades

Uma funcionalidade proposta será classificada nesta ordem:

1. **Fora:** viola as exclusões jurídicas, éticas ou técnicas da seção 9.
2. **MVP:** é necessária para responder à pergunta central, funciona no recorte inicial, pode ser implementada e testada no prazo e mantém explicabilidade/proveniência.
3. **Depois:** é útil, mas amplia escala, automação, integração, complexidade ou operação sem ser indispensável ao primeiro fluxo ponta a ponta.

Se houver dúvida entre “MVP” e “depois”, a funcionalidade fica em “depois” até demonstrar que é necessária ao teste ponta a ponta.

## 11. Teste de aceite da Parte 0.1

A Parte 0.1 é aceita quando qualquer funcionalidade proposta puder receber uma das três etiquetas — **MVP**, **depois** ou **fora** — com justificativa baseada neste documento.

### Exemplos de aplicação

| Funcionalidade | Classificação | Justificativa |
|---|---|---|
| Consultar evidências de um CNPJ em Nova Iguaçu | MVP | Responde diretamente à pergunta central |
| Mostrar as regras que geraram a saída | MVP | Necessário para explicabilidade e revisão humana |
| Cobrir todos os municípios brasileiros | Depois | Ampliação de escala não necessária à PoC |
| Criar uma API FastAPI no primeiro fluxo | Depois | Duplica a superfície técnica antes de validar o produto |
| Autuar automaticamente uma empresa | Fora | Viola a regra jurídica do produto |
| Classificar ausência de dados como infração | Fora | Confunde desconhecimento com evidência negativa |
