# ruff: noqa: D103  (funcoes curtas de montagem)
"""Gera a documentacao tecnica do Trabalho 2 em PDF a partir de docs/trabalho-2.md.

    uv run python scripts/gerar_diagramas.py
    uv run --with reportlab python scripts/gerar_documentacao_pdf.py

A primeira pagina depois da capa lista os entregaveis com os links.
"""

from __future__ import annotations

import re
from html import escape
from pathlib import Path

from gerar_relatorio_pdf import (
    AUTORES,
    AZUL,
    GRADE,
    LARGURA,
    LISTRA,
    cabecalho,
    capa,
    capa_italico,
    celula,
    corpo_sem_recuo,
    legenda,
    rodape,
    secao,
    subsecao,
)
from PIL import Image as Imagem
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import (
    Flowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

RAIZ = Path(__file__).resolve().parent.parent
FONTE_MD = RAIZ / "docs" / "trabalho-2.md"
SAIDA = RAIZ / "entregaveis" / "documentacao-tecnica.pdf"
SITE = "https://agregador.blipe.cloud"
REPOSITORIO = "https://github.com/Restodecoca/sd-tema5"
RAMO = f"{REPOSITORIO}/tree/trabalho-2"
ARQUIVOS = f"{REPOSITORIO}/blob/trabalho-2/docs"

# Os blocos Mermaid do Markdown, na ordem em que aparecem, e a figura que os substitui no PDF.
FIGURAS_MERMAID = (
    ("componentes-t2.png", "Componentes da aplicação"),
    ("sequencia-t2.png", "Sequência de uma busca com um serviço sem responder"),
    ("circuit-breaker-t2.png", "Estados do Circuit Breaker"),
)

texto = ParagraphStyle("texto", parent=corpo_sem_recuo, fontSize=11, leading=15, spaceAfter=6)
item = ParagraphStyle("item", parent=texto, leftIndent=18, bulletIndent=6, spaceAfter=3)
codigo = ParagraphStyle(
    "codigo",
    fontName="Mono",
    fontSize=8.5,
    leading=11,
    backColor=LISTRA,
    borderPadding=6,
    leftIndent=6,
    spaceBefore=6,
    spaceAfter=10,
)


# Titulos nunca ficam sozinhos no fim da pagina.
titulo_secao = ParagraphStyle("titulo_secao", parent=secao, keepWithNext=1)
titulo_subsecao = ParagraphStyle("titulo_subsecao", parent=subsecao, keepWithNext=1)


def marcacao(linha: str) -> str:
    """Converte negrito, italico, codigo e links do Markdown para a marcacao do ReportLab."""
    partes = re.split(r"(`[^`]+`)", linha)
    saida = []
    for parte in partes:
        if parte.startswith("`") and parte.endswith("`"):
            saida.append(f'<font name="Mono" size="8.5">{escape(parte[1:-1])}</font>')
            continue
        parte = escape(parte, quote=False)
        parte = re.sub(
            r"\[([^\]]+)\]\(([^)]+)\)",
            lambda m: link(m[1], m[2] if m[2].startswith("http") else f"{ARQUIVOS}/{m[2]}"),
            parte,
        )
        parte = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", parte)
        saida.append(re.sub(r"(?<![\w*])\*(?!\s)([^*]+?)\*(?![\w*])", r"<i>\1</i>", parte))
    return "".join(saida)


def link(rotulo: str, endereco: str) -> str:
    return f'<a href="{endereco}" color="#1d4ed8">{rotulo}</a>'


def larguras(linhas: list[list[str]]) -> list[float]:
    """Cada coluna comporta a sua maior palavra; a sobra segue o tamanho do conteudo."""
    minimos, pesos = [], []
    for i in range(len(linhas[0])):
        maior = 0.0
        for n, linha in enumerate(linhas):
            fonte = "Serif-Bold" if n == 0 else "Serif"
            limpo = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", linha[i]).replace("**", "")
            for trecho in re.split(r"(`[^`]+`)", limpo):
                mono = trecho.startswith("`")
                for palavra in trecho.strip("`").split():
                    medida = stringWidth(palavra, "Mono" if mono else fonte, 8.5 if mono else 9)
                    maior = max(maior, medida)
        minimos.append(min(maior + 13, LARGURA * 0.6))
        pesos.append(min(max(len(linha[i]) for linha in linhas), 60))
    sobra = max(LARGURA - sum(minimos), 0)
    escala = min(LARGURA / sum(minimos), 1)
    return [m * escala + sobra * w / sum(pesos) for m, w in zip(minimos, pesos, strict=True)]


def tabela(linhas: list[list[str]], colunas: list[float] | None = None) -> Table:
    """Tabela com cabecalho azul."""
    dados = [
        [Paragraph(marcacao(x), cabecalho if n == 0 else celula) for x in linha]
        for n, linha in enumerate(linhas)
    ]
    t = Table(dados, colWidths=colunas or larguras(linhas), repeatRows=1)
    estilo = [
        ("BACKGROUND", (0, 0), (-1, 0), AZUL),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, GRADE),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    estilo += [("BACKGROUND", (0, i), (-1, i), LISTRA) for i in range(2, len(dados), 2)]
    t.setStyle(TableStyle(estilo))
    t.spaceBefore, t.spaceAfter = 4, 10
    return t


def figura(numero: int, titulo: str, caminho: Path) -> KeepTogether:
    w, h = Imagem.open(caminho).size
    largura = min(LARGURA, 19 * cm * w / h)
    imagem = Image(str(caminho), width=largura, height=largura * h / w)
    return KeepTogether([Paragraph(f"Figura {numero}: {titulo}", legenda), imagem, Spacer(1, 8)])


def converter(markdown: str) -> list[Flowable]:
    """Converte o subconjunto de Markdown usado em docs/trabalho-2.md."""
    linhas = markdown[markdown.index("Este documento") :].splitlines()
    saida: list[Flowable] = []
    paragrafo: list[str] = []
    figuras = mermaid = 0
    i = 0

    def fechar() -> None:
        if paragrafo:
            saida.append(Paragraph(marcacao(" ".join(paragrafo)), texto))
            paragrafo.clear()

    while i < len(linhas):
        linha = linhas[i]
        if linha.startswith("```"):
            fechar()
            fim = next(j for j in range(i + 1, len(linhas)) if linhas[j].startswith("```"))
            if linha == "```mermaid":
                arquivo, titulo = FIGURAS_MERMAID[mermaid]
                mermaid += 1
                figuras += 1
                saida.append(figura(figuras, titulo, RAIZ / "docs" / "diagramas" / arquivo))
            else:
                saida.append(Preformatted("\n".join(linhas[i + 1 : fim]), codigo))
            i = fim + 1
            continue
        if linha.startswith("|"):
            fechar()
            bloco = []
            while i < len(linhas) and linhas[i].startswith("|"):
                celulas = [c.strip() for c in linhas[i].strip("|").split("|")]
                if not all(set(c) <= set("-: ") for c in celulas):
                    bloco.append(celulas)
                i += 1
            saida.append(tabela(bloco))
            continue
        if imagem := re.match(r"!\[([^\]]*)\]\(([^)]+)\)", linha):
            fechar()
            figuras += 1
            saida.append(figura(figuras, imagem[1], RAIZ / "docs" / imagem[2]))
        elif titulo_md := re.match(r"(##+) (.*)", linha):
            fechar()
            estilo = titulo_secao if titulo_md[1] == "##" else titulo_subsecao
            saida.append(Paragraph(marcacao(titulo_md[2]), estilo))
        elif lista := re.match(r"(-|\d+\.) (.*)", linha):
            fechar()
            corpo_item = [lista[2]]
            while i + 1 < len(linhas) and linhas[i + 1].startswith("  "):
                i += 1
                corpo_item.append(linhas[i].strip())
            marca = "•" if lista[1] == "-" else lista[1]
            saida.append(Paragraph(marcacao(" ".join(corpo_item)), item, bulletText=marca))
        elif linha.strip():
            paragrafo.append(linha.strip())
        else:
            fechar()
        i += 1
    fechar()
    if mermaid != len(FIGURAS_MERMAID):
        raise ValueError(f"esperados {len(FIGURAS_MERMAID)} blocos Mermaid, achei {mermaid}")
    return saida


def capa_do_documento() -> list[Flowable]:
    instituicao = (
        "UNIVERSIDADE FEDERAL DO SUL E SUDESTE DO PARÁ<br/>"
        "INSTITUTO DE GEOCIÊNCIAS E ENGENHARIAS<br/>"
        "FACULDADE DE SISTEMAS DE INFORMAÇÃO<br/>"
        "CURSO DE BACHARELADO EM SISTEMAS DE INFORMAÇÃO"
    )
    return [
        Spacer(1, 0.6 * cm),
        Paragraph(instituicao, capa),
        Spacer(1, 2.2 * cm),
        Paragraph("<br/>".join(a.upper() for a in AUTORES), capa),
        Spacer(1, 3.2 * cm),
        Paragraph(
            "DOCUMENTAÇÃO TÉCNICA:<br/>COMPARADOR DE PREÇOS DE FARMÁCIAS, APLICAÇÃO WEB "
            "DISTRIBUÍDA COM TOLERÂNCIA A FALHAS",
            capa,
        ),
        Spacer(1, 0.4 * cm),
        Paragraph(
            "(Trabalho 2 de Sistemas Distribuídos, Tema 5, Grupo V. "
            "Professor Gleison de Oliveira Medeiros)",
            capa_italico,
        ),
        Spacer(1, 4.2 * cm),
        Paragraph("Marabá-PA<br/>2026", capa),
        PageBreak(),
    ]


def entregaveis() -> list[Flowable]:
    relatorio = f"{REPOSITORIO}/blob/trabalho-2/entregaveis/relatorio-experimental.pdf"
    linhas = [
        ["Entregável (seção 11 do enunciado)", "Onde está"],
        ["1. Aplicação Web funcional", f"[{SITE}]({SITE})"],
        [
            "2. Código-fonte completo, com instruções de instalação e execução",
            f"[{RAMO}]({RAMO}) (ramo trabalho-2; instruções na seção 10 deste documento). "
            f"Cópia em [codigo-fonte.zip]({REPOSITORIO}/blob/trabalho-2/entregaveis/codigo-fonte.zip)",
        ],
        ["3. Documentação técnica", "Este documento"],
        [
            "4. Relatório experimental",
            f"[relatorio-experimental.pdf]({relatorio}), em arquivo à parte",
        ],
        [
            "5. Apresentação e demonstração prática",
            f"Slides em [apresentacao.pptx]({REPOSITORIO}/blob/trabalho-2/entregaveis/apresentacao.pptx); "
            "demonstração com a aplicação publicada",
        ],
    ]
    t = tabela(linhas, [LARGURA * 0.4, LARGURA * 0.6])
    return [Paragraph("Entregáveis", secao), t, PageBreak()]


def main() -> None:
    """Gera o PDF."""
    doc = SimpleDocTemplate(
        str(SAIDA),
        pagesize=A4,
        leftMargin=3 * cm,
        rightMargin=2 * cm,
        topMargin=3 * cm,
        bottomMargin=2 * cm,
        title="Documentação técnica do Trabalho 2",
        author="Grupo V",
    )
    historia = capa_do_documento() + entregaveis() + converter(FONTE_MD.read_text("utf-8"))
    doc.build(historia, onLaterPages=rodape)
    print(SAIDA)


if __name__ == "__main__":
    main()
