"""Gera o relatório final consolidado em Word."""
# ruff: noqa: E501

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import duckdb
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/FiscalizAnatel_relatorio_final.docx"
BLUE = "0B3B75"
MID_BLUE = "245EA8"
LIGHT = "EAF1FA"
GRAY = "5F6B7A"
WHITE = "FFFFFF"


def set_cell_shading(cell, fill: str) -> None:
    properties = cell._tc.get_or_add_tcPr()
    shading = properties.find(qn("w:shd"))
    if shading is None:
        shading = OxmlElement("w:shd")
        properties.append(shading)
    shading.set(qn("w:fill"), fill)


def set_cell_width(cell, dxa: int) -> None:
    properties = cell._tc.get_or_add_tcPr()
    width = properties.find(qn("w:tcW"))
    if width is None:
        width = OxmlElement("w:tcW")
        properties.append(width)
    width.set(qn("w:w"), str(dxa))
    width.set(qn("w:type"), "dxa")


def set_table_geometry(table, widths: list[int]) -> None:
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    properties = table._tbl.tblPr
    table_width = properties.find(qn("w:tblW"))
    if table_width is None:
        table_width = OxmlElement("w:tblW")
        properties.append(table_width)
    table_width.set(qn("w:w"), str(sum(widths)))
    table_width.set(qn("w:type"), "dxa")
    indent = properties.find(qn("w:tblInd"))
    if indent is None:
        indent = OxmlElement("w:tblInd")
        properties.append(indent)
    indent.set(qn("w:w"), "120")
    indent.set(qn("w:type"), "dxa")
    grid = table._tbl.tblGrid
    for child in list(grid):
        grid.remove(child)
    for width_value in widths:
        column = OxmlElement("w:gridCol")
        column.set(qn("w:w"), str(width_value))
        grid.append(column)
    for row in table.rows:
        for cell, width_value in zip(row.cells, widths, strict=True):
            set_cell_width(cell, width_value)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            margins = cell._tc.get_or_add_tcPr()
            cell_margins = margins.find(qn("w:tcMar"))
            if cell_margins is None:
                cell_margins = OxmlElement("w:tcMar")
                margins.append(cell_margins)
            for side, value in (("top", 80), ("bottom", 80), ("start", 120), ("end", 120)):
                node = cell_margins.find(qn(f"w:{side}"))
                if node is None:
                    node = OxmlElement(f"w:{side}")
                    cell_margins.append(node)
                node.set(qn("w:w"), str(value))
                node.set(qn("w:type"), "dxa")


def add_table(document, headers: list[str], rows: list[list[object]], widths: list[int]):
    table = document.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    for index, header in enumerate(headers):
        cell = table.rows[0].cells[index]
        cell.text = header
        set_cell_shading(cell, BLUE)
        for run in cell.paragraphs[0].runs:
            run.font.color.rgb = RGBColor.from_string(WHITE)
            run.bold = True
            run.font.size = Pt(9)
    for row in rows:
        cells = table.add_row().cells
        for index, value in enumerate(row):
            cells[index].text = str(value)
            for paragraph in cells[index].paragraphs:
                paragraph.paragraph_format.space_after = Pt(0)
                for run in paragraph.runs:
                    run.font.name = "Calibri"
                    run.font.size = Pt(9)
    set_table_geometry(table, widths)
    document.add_paragraph().paragraph_format.space_after = Pt(0)
    return table


def add_bullet(document, text: str) -> None:
    paragraph = document.add_paragraph(text, style="List Bullet")
    paragraph.paragraph_format.space_after = Pt(4)


def add_callout(document, title: str, text: str) -> None:
    table = document.add_table(rows=1, cols=1)
    cell = table.cell(0, 0)
    set_cell_shading(cell, LIGHT)
    paragraph = cell.paragraphs[0]
    run = paragraph.add_run(title + "\n")
    run.bold = True
    run.font.color.rgb = RGBColor.from_string(BLUE)
    paragraph.add_run(text)
    set_table_geometry(table, [9360])
    document.add_paragraph().paragraph_format.space_after = Pt(0)


def add_page_number(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run("Página ")
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    run._r.addnext(field)


def load_metrics() -> tuple[dict, dict, dict]:
    validation = json.loads((ROOT / "data/validation/experiment_manifest.json").read_text("utf-8"))
    probe = json.loads((ROOT / "data/metadata/operational_presence_probe.json").read_text("utf-8"))
    with duckdb.connect(str(ROOT / "data/fiscalizanatel.duckdb"), read_only=True) as connection:
        database = {
            "tables": len(connection.execute("SHOW TABLES").fetchall()),
            "assessments": connection.execute("SELECT count(*) FROM assessment").fetchone()[0],
            "evidence": connection.execute("SELECT count(*) FROM evidence_item").fetchone()[0],
            "candidates": connection.execute(
                "SELECT count(*) FROM candidate_entity WHERE real_or_demo='real'"
            ).fetchone()[0],
            "sources": connection.execute(
                "SELECT count(DISTINCT source_id) FROM source_snapshot"
            ).fetchone()[0],
            "snapshots": connection.execute("SELECT count(*) FROM source_snapshot").fetchone()[0],
            "multisource": connection.execute(
                "SELECT count(*) FROM (SELECT cnpj_normalized FROM external_observation "
                "WHERE is_synthetic=false GROUP BY 1 HAVING count(DISTINCT source_type)>=2)"
            ).fetchone()[0],
        }
    return validation, probe, database


def build() -> Path:
    validation, probe, database = load_metrics()
    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    section.header_distance = Inches(0.492)
    section.footer_distance = Inches(0.492)
    styles = document.styles
    normal = styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(8)
    normal.paragraph_format.line_spacing = 1.25
    for name, size, before, after, color in (
        ("Heading 1", 16, 18, 10, MID_BLUE),
        ("Heading 2", 13, 12, 6, MID_BLUE),
        ("Heading 3", 12, 8, 4, BLUE),
    ):
        style = styles[name]
        style.font.name = "Calibri"
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(color)
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
    for name in ("List Bullet", "List Number"):
        styles[name].font.name = "Calibri"
        styles[name].font.size = Pt(11)
        styles[name].paragraph_format.left_indent = Inches(0.375)
        styles[name].paragraph_format.first_line_indent = Inches(-0.194)
        styles[name].paragraph_format.space_after = Pt(4)
        styles[name].paragraph_format.line_spacing = 1.208

    header = section.header.paragraphs[0]
    header.text = "FiscalizAnatel | Relatório final consolidado"
    header.runs[0].font.size = Pt(9)
    header.runs[0].font.color.rgb = RGBColor.from_string(GRAY)
    add_page_number(section.footer.paragraphs[0])

    document.add_paragraph().paragraph_format.space_after = Pt(80)
    kicker = document.add_paragraph("INTELIGÊNCIA REGULATÓRIA PARA SCM")
    kicker.alignment = WD_ALIGN_PARAGRAPH.CENTER
    kicker.runs[0].bold = True
    kicker.runs[0].font.color.rgb = RGBColor.from_string(MID_BLUE)
    kicker.runs[0].font.size = Pt(10)
    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_after = Pt(10)
    title_run = title.add_run("FiscalizAnatel")
    title_run.bold = True
    title_run.font.size = Pt(30)
    title_run.font.color.rgb = RGBColor.from_string(BLUE)
    subtitle = document.add_paragraph(
        "Triagem explicável, identidade jurídica e prova de viabilidade de presença operacional"
    )
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    subtitle.runs[0].font.size = Pt(15)
    subtitle.runs[0].font.color.rgb = RGBColor.from_string(GRAY)
    document.add_paragraph().paragraph_format.space_after = Pt(50)
    metadata = document.add_paragraph(
        f"Relatório técnico final | {date.today().strftime('%d/%m/%Y')}\n"
        "Recorte territorial: Rio de Janeiro e Nova Iguaçu\n"
        "Natureza: apoio à decisão, sem efeito sancionatório"
    )
    metadata.alignment = WD_ALIGN_PARAGRAPH.CENTER
    metadata.runs[0].font.size = Pt(10.5)
    add_callout(
        document,
        "Resultado executivo",
        "O núcleo administrativo está funcional e auditado. A hipótese de presença operacional "
        "municipal é tecnicamente coerente, mas ainda não ganhou sustentação empírica porque o "
        "acesso BigQuery ao agregado M-Lab foi bloqueado antes da consulta.",
    )
    document.add_page_break()

    document.add_heading("1. Pergunta de pesquisa", level=1)
    document.add_paragraph(
        "Como integrar evidências públicas regulatórias, administrativas e técnicas para priorizar "
        "a revisão humana de prestadores de SCM e, adicionalmente, verificar se redes observadas "
        "operacionalmente em um município possuem correspondência aparente com autorização e "
        "declarações de acessos, preservando proveniência, privacidade, incerteza e alternativas?"
    )
    document.add_heading("1.1 Hipótese", level=2)
    document.add_paragraph(
        "A combinação de identidade determinística por CNPJ, snapshots Anatel e observações "
        "agregadas ASN×município×período pode reduzir trabalho manual e revelar divergências "
        "documentais que merecem verificação, sem afirmar cobertura, clientes ou irregularidade."
    )
    document.add_heading("1.2 Delimitação", level=2)
    add_bullet(document, "Triagem, não fiscalização sancionatória automatizada.")
    add_bullet(
        document, "Ausência em snapshot significa somente não localizado no recorte consultado."
    )
    add_bullet(
        document, "ASN, titular do recurso e prestador varejista podem ser entidades distintas."
    )
    add_bullet(document, "Geolocalização pode refletir CGNAT, VPN, trânsito ou erro de anotação.")

    document.add_heading("2. Inovação e diferencial", level=1)
    document.add_paragraph(
        "O diferencial não é uma nova base isolada nem uma IA acusatória. É o contrato de evidência: "
        "cada achado mantém fonte, hash, período, método de identidade, limitações, explicações e "
        "revisão humana. O produto reúne em um único fluxo o que normalmente fica fragmentado entre "
        "planilhas regulatórias, compras públicas, registros de infraestrutura, consultas de rede e "
        "análise manual."
    )
    add_table(
        document,
        ["Abordagem comum", "FiscalizAnatel"],
        [
            ["Busca manual em bases separadas", "Grafo e Dossiê com proveniência comum"],
            ["Correspondência por nome", "CNPJ exato; nomes ambíguos vão para revisão"],
            ["Ausência tratada como suspeita", "UNKNOWN/inconclusivo com alternativas"],
            ["Indicador técnico isolado", "Separação entre ASN, BGP, titular e varejo"],
            ["Resultado sem trilha", "Regras versionadas e eventos humanos auditáveis"],
        ],
        [3600, 5760],
    )

    document.add_heading("3. O que foi construído", level=1)
    for text in (
        "Coleta reproduzível, hashes SHA-256, snapshots e banco DuckDB reconstruível.",
        "Leitores Anatel SCM/acessos, IBGE, Compras.gov, PNCP e Postes.",
        "Entidade canônica, hierarquia de identidade e grafo de vínculos.",
        "Motor R01–R16, prioridade separada da classificação e revisão append-only.",
        "Radar, Dossiê, Copiloto determinístico, relatórios, colaboração e moderação.",
        "Ambientes reais e sintéticos isolados e auditados visualmente.",
        "Validação competitiva com amostra cega, auditoria de Postes e estudo pareado.",
        "Prova de presença operacional com consulta agregada e salvaguardas de privacidade.",
    ):
        add_bullet(document, text)

    document.add_heading("4. Inventário de dados e resultados", level=1)
    add_table(
        document,
        ["Indicador", "Valor", "Interpretação"],
        [
            ["Tabelas DuckDB", database["tables"], "Modelo integrado e reconstruível"],
            ["Fontes registradas", database["sources"], "Snapshots com proveniência"],
            ["Snapshots", database["snapshots"], "Datas de corte preservadas"],
            ["Avaliações automáticas", database["assessments"], "Não equivalem a fila humana"],
            ["Evidências", database["evidence"], "Itens com origem e limitações"],
            ["Candidatos externos reais", database["candidates"], "Sinais para revisão"],
            ["CNPJs multifonte", database["multisource"], "Fontes externas independentes"],
            [
                "Objetos Compras.gov",
                validation["compras_gov"]["universe"],
                "Snapshot de 26/01/2026",
            ],
            ["Amostra cega", validation["compras_gov"]["sample"], "110 itens reproduzíveis"],
            ["Postes não localizados", validation["postes"]["universe"], "Não são suspeitos"],
            ["Amostra de Postes", validation["postes"]["sample"], "Consulta documental pendente"],
        ],
        [2800, 1500, 5060],
    )

    document.add_heading("5. Metodologia", level=1)
    steps = [
        "Preservar o bruto, registrar URL, horário UTC, hash, schema e limitações.",
        "Normalizar chaves sem preencher valores desconhecidos.",
        "Resolver identidade por CNPJ completo; raiz e nome permanecem ambíguos.",
        "Aplicar regras versionadas com PASS, ALERT, UNKNOWN, CONFLICT e NOT_APPLICABLE.",
        "Ordenar a revisão por força, independência, atualidade, território e lacunas.",
        "Registrar a decisão humana como evento, preservando o resultado automático.",
    ]
    for step in steps:
        paragraph = document.add_paragraph(step, style="List Number")
        paragraph.paragraph_format.space_after = Pt(4)
    document.add_heading("5.1 Hierarquia de evidência", level=2)
    add_table(
        document,
        ["Camada", "Evidência", "Uso permitido"],
        [
            ["Identidade A", "Mesmo CNPJ oficial", "Vínculo automático de alta confiança"],
            ["Identidade B", "Documento inequívoco", "Aceite por regra documentada"],
            ["Identidade C", "Nome + corroboração", "Sugestão para revisão"],
            ["Identidade D", "Nome isolado", "Candidato; nunca vínculo produtivo"],
            ["Operacional", "M-Lab repetido", "Presença observada sujeita a geolocalização"],
            ["Roteamento", "RIPEstat/BGP", "Atividade de rede, não cobertura municipal"],
            ["Interconexão", "IX.br/RJ", "Participação no ponto, não varejo municipal"],
        ],
        [1600, 3100, 4660],
    )

    document.add_heading("6. Validação competitiva", level=1)
    classes = validation["compras_gov"]["class_universe"]
    document.add_paragraph(
        f"O universo inicial possui {validation['compras_gov']['universe']} objetos: "
        f"{classes.get('pertinent', 0)} pertinentes, {classes.get('ambiguous', 0)} ambíguos e "
        f"{classes.get('not_pertinent', 0)} não pertinentes pelo classificador congelado. "
        "A amostra cega inclui todos os estratos minoritários e 100 não pertinentes."
    )
    add_callout(
        document,
        "Métricas ainda não disponíveis",
        "Precisão, recall, F1, kappa e economia de tempo dependem de revisão humana cega e "
        "cronometragem pareada. Não foram estimados ou inventados.",
    )
    document.add_heading("6.1 Auditoria de Postes", level=2)
    document.add_paragraph(
        "Foram amostrados 100 de 1.072 CNPJs não localizados no snapshot SCM. A categoria "
        "preliminar é consulta oficial adicional necessária. A fonte não informa território, "
        "vigência ou ocupação atual."
    )

    document.add_heading("7. Prova de presença operacional", level=1)
    document.add_paragraph(
        "A documentação M-Lab confirma que as views unificadas fornecem cidade, código postal, "
        "ASN, throughput, RTT e perda. A consulta foi desenhada para agregar no BigQuery e não "
        "selecionar IP, UUID ou coordenada individual."
    )
    measured = probe["measured"]
    add_table(
        document,
        ["Pergunta", "Resultado real"],
        [
            ["Consulta funcionou?", "Não; bloqueada antes da execução"],
            ["Medições recebidas", measured["measurements_received"]],
            ["ASNs únicos", measured["unique_asns"]],
            ["ASNs acima do limiar", measured["asns_above_threshold"]],
            ["Identidades exatas", measured["exact_identities"]],
            ["Correspondências Anatel", measured["anatel_matches"]],
            ["Declarações municipais", measured["municipal_declarations"]],
            ["Divergências reais", measured["observed_divergences"]],
        ],
        [4900, 4460],
    )
    add_callout(
        document,
        "Porta de decisão: INVIÁVEL nesta execução",
        f"Bloqueio: {probe['blocking_error']}. Isso não refuta a fonte; significa que a hipótese "
        "operacional ainda não foi testada com dados reais. A próxima ação é configurar um projeto "
        "de faturamento aceito e repetir primeiro o dry-run.",
    )

    document.add_heading("8. Funcionamento do produto", level=1)
    document.add_paragraph(
        "O fluxo é fonte → snapshot → normalização → identidade → regras → prioridade → Dossiê → "
        "revisão humana → orientação. O Radar recebe candidatos administrativos reais. O Dossiê "
        "expõe fatos, ausências, hipóteses e proveniência. O grafo visualiza relações sem substituir "
        "as tabelas. O Copiloto é determinístico e somente leitura."
    )
    document.add_heading("8.1 Atualização", level=2)
    document.add_paragraph(
        "Não é tempo real. A atualização é incremental conforme disponibilidade das fontes. Uma "
        "execução só é considerada sucesso após payload válido, esquema, contagens, hash e snapshot."
    )
    document.add_heading("8.2 O que pode ser testado", level=2)
    for text in (
        "Busca, Radar, seleção explícita e Dossiê de candidatos reais.",
        "Cenários A–D inteiramente fictícios no ambiente Demonstração.",
        "Moderação cidadã antes do encaminhamento à triagem.",
        "Amostras cegas e estudo de tempo no painel Validação.",
        "Reprodução dos testes, integridade e auditoria visual Playwright.",
    ):
        add_bullet(document, text)

    document.add_heading("9. Limitações e ameaças à validade", level=1)
    for text in (
        "Cobertura parcial do Compras.gov e snapshot inicial de apenas um dia.",
        "Postes sem município, vigência ou ocupação física atual.",
        "Ausência de padrão-ouro oficial para o classificador.",
        "Revisões cegas e tempos humanos ainda pendentes.",
        "Snapshots de fontes diferentes não são simultâneos.",
        "M-Lab bloqueado nesta execução; zero observação operacional recebida.",
        "Geolocalização pode representar CGNAT, VPN, trânsito ou erro.",
        "RDAP/RIPEstat/IX.br não comprovam prestação varejista municipal.",
        "NIC.br/ASN por CNPJ permanece condicionado a acesso/licença documentados.",
    ):
        add_bullet(document, text)

    document.add_heading("10. Próximas ações objetivas", level=1)
    actions = [
        "Configurar projeto BigQuery válido e registrar bytes do dry-run.",
        "Executar a consulta agregada de 30 dias; ampliar somente para 90 se insuficiente.",
        "Resolver ASN↔CNPJ apenas por identificador jurídico inequívoco.",
        "Comparar somente identidades exatas com autorização e acessos municipais.",
        "Preencher as duas revisões cegas e adjudicar divergências.",
        "Cronometrar os 20 casos pareados sem automatizar o método manual.",
        "Atualizar este relatório somente com resultados efetivamente medidos.",
    ]
    for action in actions:
        paragraph = document.add_paragraph(action, style="List Number")
        paragraph.paragraph_format.space_after = Pt(4)

    document.add_heading("11. Conclusão", level=1)
    document.add_paragraph(
        "O FiscalizAnatel já demonstra valor como infraestrutura de triagem auditável: integra "
        "fontes, impede vínculos frágeis, explicita incerteza e preserva decisão humana. Sua inovação "
        "mais forte é a governança da evidência, não a quantidade de conectores. A extensão de "
        "presença operacional é a hipótese que pode elevar a solução de integração administrativa "
        "para detecção independente de divergências municipais. Nesta data, porém, essa extensão "
        "permanece não validada porque nenhum agregado M-Lab foi obtido."
    )

    document.add_heading("Referências oficiais", level=1)
    sources = [
        "M-Lab — dados e NDT Unified Views: https://www.measurementlab.net/tests/ndt/views/examples/",
        "M-Lab — esquema BigQuery: https://www.measurementlab.net/data/docs/bq/schema/",
        "IX.br — participantes RJ: https://ix.br/particip/rj",
        "RIPEstat Data API: https://stat.ripe.net/docs/data-api/",
        "Registro.br RDAP: https://registro.br/rdap/",
        "Anatel Dados Abertos: https://www.gov.br/anatel/pt-br/dados/dados-abertos",
        "Anatel — Coleta SCM: https://www.gov.br/anatel/pt-br/regulado/universalizacao/coletas-de-dados-de-acessos",
        "IBGE Localidades: https://servicodados.ibge.gov.br/api/docs/localidades",
    ]
    for source in sources:
        add_bullet(document, source)

    for section_item in document.sections:
        section_item.start_type = WD_SECTION.NEW_PAGE
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    document.save(OUTPUT)
    return OUTPUT


if __name__ == "__main__":
    print(build())
