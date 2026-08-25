# FiscalizAnatel

> A interface Streamlit é um protótipo local de pesquisa. Executá-la não cria um portal público
> seguro. Publicação futura exige autenticação administrativa, rate limit, antiabuso, política de
> privacidade, canal do titular, governança de retenção e segurança de implantação.

O projeto está preparando o **Radar Externo de Mercado e Infraestrutura**: sinais públicos
serão descobertos antes do cruzamento com a Anatel. A etapa atual contém somente o plano,
o ADR e contratos de dados; não há nova coleta externa ativa. Veja
[`docs/plano_radar_externo.md`](docs/plano_radar_externo.md).

O Radar PNCP agora possui pipeline offline, importação de payload oficial e consulta
controlada. A fixture é sempre identificada como simulação. Para habilitar os comandos:

```powershell
python -m pip install -e .
python -m fiscalizanatel.pipeline run --connector pncp --offline-fixture
python -m streamlit run app\Home.py
```

## Descoberta externa real — Compras.gov.br

```powershell
python -m fiscalizanatel.pipeline diagnose --connector compras-gov
python -m fiscalizanatel.pipeline fetch --connector compras-gov --latest
python -m fiscalizanatel.pipeline run --connector compras-gov --latest --chunk-size 10000
python -m fiscalizanatel.pipeline import --connector compras-gov `
  --input data\raw\compras_gov --chunk-size 10000
```

Para uma execução controlada, acrescente `--max-rows 953`. A opção `--offline-fixture`
usa somente arquivos fictícios claramente separados. O snapshot real validado combina compra e
resultado por chave determinística para obter objeto, fornecedor e CNPJ.

Compras.gov.br não é apresentado como cobertura completa do PNCP. A API PNCP permanece marcada
como temporariamente indisponível nesta etapa.

Protótipo de inteligência regulatória para triagem explicável de evidências públicas relacionadas à prestação de SCM.

## Estado atual

Partes 0 a 12 estão concluídas. O passo 4.4 está fora do MVP por licença não esclarecida. O MVP usa vínculos nível A entre Anatel Prestadoras–Acessos por CNPJ exato; sugestões por nome ficam separadas e nunca são aceitas automaticamente. O motor R01–R08 prefere resultado inconclusivo a acusação fraca, e a interface chama a mesma função de avaliação coberta pelos testes. BGP, M-Lab e conectores experimentais estão isolados por feature flags e desligados por padrão. Anomalias apenas ordenam a fila; modelos de aprendizado ficam bloqueados até haver histórico e revisões suficientes.

## Executar no Windows

Abra o terminal integrado do VS Code na pasta do projeto:

```powershell
py -3.12 -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python smoke_test.py
python -m streamlit run app/Home.py
```

O ajuste de política acima vale somente para a sessão atual do PowerShell. Depois da ativação, o terminal deve exibir `(.venv)` no início da linha.

## Qualidade do código

```powershell
python -m pytest
python -m ruff check .
```

## Reconstruir o banco local

```powershell
$env:PYTHONPATH = "src"
python scripts/build_database.py
python scripts/validate_database.py
```

O DuckDB é criado somente a partir dos Parquets tratados e não entra no Git.

## Estrutura

- `config/`: configurações versionadas do projeto;
- `data/`: dados brutos, intermediários, processados, metadados e catálogo;
- `docs/`: decisões, fontes e regras documentadas;
- `src/fiscalizanatel/`: código de domínio separado por responsabilidade;
- `app/`: componentes futuros da interface;
- `tests/`: testes automatizados e fixtures sintéticas;
- `outputs/dossiers/`: relatórios demonstrativos gerados localmente.

Dados brutos, intermediários, credenciais e artefatos gerados não devem ser enviados ao Git.

O inventário da pesquisa de fontes está em `docs/fontes/inventario.md`. O catálogo legível por máquina e o manifesto das coletas ficam em `data/metadata/`, que deve permanecer versionado.

## Documentação

- `docs/escopo_mvp.md`: pergunta central, entradas, saídas e fronteiras do MVP.
- `docs/decisoes/ADR-001-stack.md`: stack escolhido, alternativas e gatilhos de revisão.
- `docs/decisoes/ADR-003-preservacao-e-inspecao-dos-brutos.md`: cadeia de custódia, inspeção e bloqueios.
- `docs/decisoes/ADR-004-cruzamento-mvp-sem-dependencia-externa.md`: cruzamento principal e semântica da entrega.
- `docs/decisoes/ADR-005-banco-e-proveniencia.md`: banco reconstruível, identidade e origem obrigatória.
- `docs/decisoes/ADR-007-observabilidade-tecnica-opcional.md`: limites de BGP, M-Lab e fontes experimentais.
- `docs/decisoes/ADR-008-anomalias-e-aprendizado.md`: prontidão, prevenção de vazamento e métricas de ML.
