# ADR-001 — Stack mínimo do FiscalizAnatel

- **Status:** aceito
- **Data:** 24 de agosto de 2026
- **Escopo:** protótipo/MVP executável por uma pessoa no Windows e no VS Code

## Contexto

O FiscalizAnatel precisa chegar rapidamente a um fluxo ponta a ponta: carregar evidências, normalizar dados, aplicar regras explicáveis e apresentar uma triagem navegável. Introduzir API, servidor de banco de dados, contêineres ou dois front-ends antes desse fluxo aumentaria instalação, manutenção e depuração sem validar a hipótese principal.

## Decisão

| Camada | Tecnologia escolhida | Uso no MVP |
|---|---|---|
| Linguagem | Python 3.12, 64 bits | Única linguagem de aplicação e processamento |
| Transformação | pandas | Limpeza, junção e preparação inicial |
| Consulta analítica | DuckDB | Consultas locais sobre tabelas e Parquet |
| Persistência | Parquet | Dados normalizados e tabelas de evidências/arestas |
| Interface | Streamlit | Aplicação única do MVP |
| Grafo | NetworkX | Inspeção e algoritmos locais; não é a persistência oficial |
| Testes | pytest | Testes unitários e de regras nas próximas etapas |

As tabelas de nós e arestas persistidas em Parquet serão a fonte de verdade do grafo. Objetos NetworkX serão reconstruídos a partir dessas tabelas quando necessários.

## Dependências iniciais

As versões são limitadas a uma faixa compatível, em vez de fixadas em uma versão exata. Isso reduz quebras futuras sem transformar o primeiro protótipo em um processo pesado de manutenção.

```text
streamlit>=1.40,<2
pandas>=2.2,<3
duckdb>=1.1,<2
pyarrow>=17,<24
networkx>=3.3,<4
pytest>=8,<10
```

Depois da primeira instalação validada no computador de desenvolvimento, poderá ser produzido um arquivo de versões exatas para reprodutibilidade da submissão.

## Alternativas consideradas

### Polars no lugar de pandas

Não adotado inicialmente. pandas atende ao recorte reduzido e tem menor custo cognitivo para o protótipo. Polars só será introduzido se uma medição reproduzível demonstrar gargalo relevante de memória ou tempo.

### PostgreSQL no lugar de DuckDB + Parquet

Não adotado no MVP. PostgreSQL passa a ser justificável quando houver escrita concorrente, múltiplos usuários, controle transacional ou implantação persistente multiusuário.

### FastAPI desde o início

Não adotado. Streamlit concentrará interface e lógica de apresentação no primeiro fluxo. FastAPI será considerada quando houver consumidor externo, separação necessária entre frontend e backend ou contrato estável de API.

### Docker como requisito

Não adotado. A instalação de referência deve funcionar no Windows sem Docker. Um contêiner poderá ser criado posteriormente para implantação reprodutível, sem virar pré-requisito de desenvolvimento.

### Banco de grafos

Não adotado. NetworkX é suficiente para inspeção local no recorte inicial. Um banco de grafos só será avaliado mediante requisito de escala ou consulta que DuckDB e tabelas de arestas não atendam adequadamente.

## Consequências

### Positivas

- uma única aplicação para instalar e depurar;
- execução local sem serviços externos obrigatórios;
- arquivos Parquet portáveis e auditáveis;
- regras e transformações testáveis em Python;
- caminho simples até uma PoC online em Streamlit.

### Limitações aceitas

- Streamlit não é a arquitetura final para todos os cenários;
- DuckDB não atende escrita concorrente multiusuário;
- NetworkX pode não escalar para grafos nacionais densos;
- a separação entre interface e domínio deverá ser preservada para evitar lógica regulatória presa às telas.

## Gatilhos para rever esta decisão

- mais de um usuário precisa gravar simultaneamente;
- surge consumidor externo que exige API;
- medições revelam gargalo real em pandas ou NetworkX;
- implantação exige autenticação, filas, tarefas assíncronas ou alta disponibilidade;
- requisitos de segurança ou governança exigem serviço de banco gerenciado.

## Teste de aceite da Parte 0.2

Em Windows 64 bits, com Python 3.12:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

O teste é aceito quando:

1. a instalação termina sem Docker;
2. o Streamlit abre a página inicial;
3. a página mostra “FiscalizAnatel — Ambiente pronto”;
4. as verificações de Python, pandas, DuckDB, PyArrow e NetworkX aparecem como disponíveis;
5. `python smoke_test.py` termina com a mensagem `SMOKE TEST OK`.

