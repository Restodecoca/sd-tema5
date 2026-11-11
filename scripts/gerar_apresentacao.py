"""Gera os slides da apresentacao do Tema 5 com python-pptx.

Uso:
    uv run python scripts/gerar_apresentacao.py

Saida: docs/apresentacao.pptx
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

RAIZ = Path(__file__).resolve().parents[1]
SAIDA = RAIZ / "docs" / "apresentacao.pptx"
GRAFICOS = RAIZ / "resultados" / "graficos"
DIAGRAMAS = RAIZ / "docs" / "diagramas"
DADOS: dict[str, Any] = json.loads(
    (RAIZ / "resultados" / "experimentos.json").read_text(encoding="utf-8")
)
TESTES = "152"  # uv run pytest -q


def br(valor: float, casas: int = 2) -> str:
    """Formata numero no padrao brasileiro (virgula decimal)."""
    return f"{valor:.{casas}f}".replace(".", ",")


def _latencia(ms: int) -> dict[str, Any]:
    return next(x for x in DADOS["latencias"] if int(x["latencia_ms"]) == ms)


def _clientes(n: int) -> dict[str, Any]:
    return next(x for x in DADOS["clientes"] if x["clientes"] == n)


SPEEDUP_MAX = max(x["speedup"] for x in DADOS["latencias"])

DARK = RGBColor(0x0B, 0x3B, 0x36)
DARK_2 = RGBColor(0x12, 0x4E, 0x47)
TEAL = RGBColor(0x2A, 0x9D, 0x8F)
TEAL_LIGHT = RGBColor(0xD8, 0xEF, 0xEA)
GOLD = RGBColor(0xE9, 0xC4, 0x6A)
CORAL = RGBColor(0xE7, 0x6F, 0x51)
CREAM = RGBColor(0xF7, 0xF4, 0xEC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
INK = RGBColor(0x1B, 0x2A, 0x27)
MUTED = RGBColor(0x5E, 0x6E, 0x69)
LINHA = RGBColor(0xD9, 0xD3, 0xC5)

TITULO = "Georgia"
CORPO = "Calibri"
MONO = "Consolas"

ACENTOS = {
    "Precos": "Preços",
    "precos": "preços",
    "Farmacias": "Farmácias",
    "farmacia": "farmácia",
    "Farmacia": "Farmácia",
    "farmacias": "farmácias",
    "FARMACIA": "FARMÁCIA",
    "FARMACIAS": "FARMÁCIAS",
    "Decisao": "Decisão",
    "Consolidacao": "Consolidação",
    "Restricoes": "Restrições",
    "multiplas": "múltiplas",
    "reproduziveis": "reproduzíveis",
    "estatica": "estática",
    "evolucao": "evolução",
    "saudaveis": "saudáveis",
    "Recuperacao": "Recuperação",
    "Entregaveis": "Entregáveis",
    "repositorio": "repositório",
    "opcao": "opção",
    "tres": "três",
    "Estatisticas": "Estatísticas",
    "estatisticas": "estatísticas",
    "mantem": "mantém",
    "proximo": "próximo",
    "DEMONSTRACAO": "DEMONSTRAÇÃO",
    "CONCLUSAO": "CONCLUSÃO",
    "CONCORRENCIA": "CONCORRÊNCIA",
    "REQUISICAO": "REQUISIÇÃO",
    "Usuario": "Usuário",
    "coordenacao": "coordenação",
    "medio": "médio",
    "reproduzivel": "reproduzível",
    "possiveis": "possíveis",
    "estrategias": "estratégias",
    "Reprodutivel": "Reprodutível",
    "saudavel": "saudável",
    "conclusao": "conclusão",
    "Validacao": "Validação",
    "Comunicacao": "Comunicação",
    "comunicacao": "comunicação",
    "Concorrencia": "Concorrência",
    "concorrencia": "concorrência",
    "Conexoes": "Conexões",
    "conexoes": "conexões",
    "conexao": "conexão",
    "usuario": "usuário",
    "usuarios": "usuários",
    "nao": "não",
    "sao": "são",
    "estrategia": "estratégia",
    "latencias": "latências",
    "latencia": "latência",
    "Latencia": "Latência",
    "servicos": "serviços",
    "servico": "serviço",
    "codigo": "código",
    "Codigo": "Código",
    "restricoes": "restrições",
    "simulacao": "simulação",
    "apresentacao": "apresentação",
    "instrucoes": "instruções",
    "demonstracao": "demonstração",
    "relatorio": "relatório",
    "Relatorio": "Relatório",
    "graficos": "gráficos",
    "documentacao": "documentação",
    "Documentacao": "Documentação",
    "modulos": "módulos",
    "media": "média",
    "Media": "Média",
    "vazao": "vazão",
    "Vazao": "Vazão",
    "simultaneos": "simultâneos",
    "multiplos": "múltiplos",
    "contencao": "contenção",
    "proprios": "próprios",
    "proprio": "próprio",
    "validacao": "validação",
    "requisicao": "requisição",
    "requisicoes": "requisições",
    "operacoes": "operações",
    "configuraveis": "configuráveis",
    "varias": "várias",
    "Varias": "Várias",
    "farmaceuticos": "farmacêuticos",
    "preco": "preço",
    "Preco": "Preço",
    "decisao": "decisão",
    "consolidacao": "consolidação",
    "tolerancia": "tolerância",
    "Tolerancia": "Tolerância",
    "evidencia": "evidência",
    "Evidencia": "Evidência",
    "rapido": "rápido",
    "rapida": "rápida",
    "teorico": "teórico",
    "cenario": "cenário",
    "Cenario": "Cenário",
    "numero": "número",
    "indice": "índice",
    "logica": "lógica",
    "analise": "análise",
    "minimo": "mínimo",
    "maximo": "máximo",
    "unico": "único",
    "pratica": "prática",
    "basico": "básico",
    "tecnico": "técnico",
    "referencia": "referência",
    "necessario": "necessário",
    "possivel": "possível",
    "disponivel": "disponível",
    "indisponivel": "indisponível",
    "Indisponivel": "Indisponível",
    "responsavel": "responsável",
    "nivel": "nível",
    "DISTRIBUIDOS": "DISTRIBUÍDOS",
    "distribuidos": "distribuídos",
}


def pt(texto: str) -> str:
    """Aplica acentuacao as palavras conhecidas do texto dos slides."""
    for antigo, novo in ACENTOS.items():
        texto = re.sub(rf"\b{re.escape(antigo)}\b", novo, texto)
    return texto


def caixa_texto(
    slide: object,
    texto: str,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    size: float = 16,
    bold: bool = False,
    color: RGBColor = INK,
    font: str = CORPO,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
    spacing: float = 1.0,
    acentuar: bool = True,
) -> object:
    """Adiciona uma caixa de texto simples com margens zeradas."""
    caixa = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))  # type: ignore[attr-defined]
    quadro = caixa.text_frame
    quadro.word_wrap = True
    quadro.margin_left = 0
    quadro.margin_right = 0
    quadro.margin_top = 0
    quadro.margin_bottom = 0
    quadro.vertical_anchor = valign
    paragrafo = quadro.paragraphs[0]
    paragrafo.alignment = align
    paragrafo.line_spacing = spacing
    trecho = paragrafo.add_run()
    trecho.text = pt(texto) if acentuar else texto
    trecho.font.size = Pt(size)
    trecho.font.bold = bold
    trecho.font.name = font
    trecho.font.color.rgb = color
    return caixa


def retangulo(
    slide: object,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    preenchimento: RGBColor = WHITE,
    linha: RGBColor | None = None,
    raio: bool = True,
) -> object:
    """Adiciona um retangulo (ou retangulo arredondado) sem sombra."""
    forma = slide.shapes.add_shape(  # type: ignore[attr-defined]
        MSO_SHAPE.ROUNDED_RECTANGLE if raio else MSO_SHAPE.RECTANGLE,
        Inches(x),
        Inches(y),
        Inches(w),
        Inches(h),
    )
    forma.fill.solid()
    forma.fill.fore_color.rgb = preenchimento
    if linha is None:
        forma.line.fill.background()
    else:
        forma.line.color.rgb = linha
        forma.line.width = Pt(0.75)
    forma.shadow.inherit = False
    return forma


def titulo_slide(slide: object, numero: str, etiqueta: str, titulo: str) -> None:
    """Desenha o cabecalho padrao dos slides de conteudo."""
    circulo = slide.shapes.add_shape(  # type: ignore[attr-defined]
        MSO_SHAPE.OVAL, Inches(0.55), Inches(0.48), Inches(0.42), Inches(0.42)
    )
    circulo.fill.solid()
    circulo.fill.fore_color.rgb = TEAL
    circulo.line.fill.background()
    circulo.shadow.inherit = False
    quadro = circulo.text_frame
    quadro.margin_left = 0
    quadro.margin_right = 0
    quadro.margin_top = 0
    quadro.margin_bottom = 0
    quadro.vertical_anchor = MSO_ANCHOR.MIDDLE
    paragrafo = quadro.paragraphs[0]
    paragrafo.alignment = PP_ALIGN.CENTER
    trecho = paragrafo.add_run()
    trecho.text = numero
    trecho.font.size = Pt(13)
    trecho.font.bold = True
    trecho.font.name = CORPO
    trecho.font.color.rgb = WHITE

    caixa_texto(slide, etiqueta.upper(), 1.12, 0.5, 7.5, 0.3, size=10, bold=True, color=TEAL)
    caixa_texto(slide, titulo, 0.55, 0.92, 11.9, 0.75, size=31, bold=True, color=INK, font=TITULO)


def rodape(slide: object, numero: int) -> None:
    """Adiciona o rodape discreto com identificacao e numero do slide."""
    caixa_texto(
        slide,
        "Tema 5 · Agregador de Precos de Farmacias · Grupo V",
        0.55,
        7.08,
        7.5,
        0.22,
        size=8,
        color=MUTED,
    )
    caixa_texto(
        slide,
        f"{numero:02d}",
        12.2,
        7.05,
        0.55,
        0.25,
        size=9,
        bold=True,
        color=TEAL,
        align=PP_ALIGN.RIGHT,
    )


def cartao(
    slide: object,
    x: float,
    y: float,
    w: float,
    h: float,
    titulo: str,
    corpo: str,
    *,
    destaque: RGBColor = TEAL,
    numero: str | None = None,
) -> None:
    """Desenha um cartao com faixa de destaque, titulo e descricao."""
    retangulo(slide, x, y, w, h, preenchimento=WHITE, linha=LINHA)
    faixa = slide.shapes.add_shape(  # type: ignore[attr-defined]
        MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(0.075), Inches(h)
    )
    faixa.fill.solid()
    faixa.fill.fore_color.rgb = destaque
    faixa.line.fill.background()
    faixa.shadow.inherit = False
    if numero is not None:
        caixa_texto(slide, numero, x + 0.24, y + 0.17, 0.5, 0.3, size=11, bold=True, color=destaque)
        caixa_texto(
            slide,
            titulo,
            x + 0.24,
            y + 0.47,
            w - 0.42,
            0.35,
            size=14,
            bold=True,
            color=INK,
        )
        caixa_texto(
            slide,
            corpo,
            x + 0.24,
            y + 0.84,
            w - 0.42,
            h - 0.98,
            size=10.5,
            color=MUTED,
            spacing=1.08,
        )
    else:
        caixa_texto(slide, titulo, x + 0.24, y + 0.2, w - 0.42, 0.35, size=14, bold=True, color=INK)
        caixa_texto(
            slide,
            corpo,
            x + 0.24,
            y + 0.62,
            w - 0.42,
            h - 0.76,
            size=10.5,
            color=MUTED,
            spacing=1.08,
        )


def tabela(
    slide: object,
    dados: list[list[str]],
    x: float,
    y: float,
    w: float,
    h: float,
    larguras: list[float] | None = None,
    *,
    tamanho: float = 10.5,
) -> None:
    """Desenha uma tabela com cabecalho escuro e linhas alternadas."""
    linhas = len(dados)
    colunas = len(dados[0])
    forma = slide.shapes.add_table(linhas, colunas, Inches(x), Inches(y), Inches(w), Inches(h))  # type: ignore[attr-defined]
    quadro = forma.table
    if larguras is not None:
        for indice, largura in enumerate(larguras):
            quadro.columns[indice].width = Inches(largura)
    for indice_linha, linha in enumerate(dados):
        for indice_coluna, valor in enumerate(linha):
            celula = quadro.cell(indice_linha, indice_coluna)
            celula.text = pt(valor)
            celula.margin_left = Inches(0.08)
            celula.margin_right = Inches(0.08)
            celula.margin_top = Inches(0.035)
            celula.margin_bottom = Inches(0.035)
            celula.vertical_anchor = MSO_ANCHOR.MIDDLE
            if indice_linha == 0:
                celula.fill.solid()
                celula.fill.fore_color.rgb = DARK
            elif indice_linha % 2 == 0:
                celula.fill.solid()
                celula.fill.fore_color.rgb = RGBColor(0xEE, 0xEA, 0xDF)
            else:
                celula.fill.solid()
                celula.fill.fore_color.rgb = WHITE
            for paragrafo in celula.text_frame.paragraphs:
                paragrafo.alignment = PP_ALIGN.LEFT
                for trecho in paragrafo.runs:
                    trecho.font.size = Pt(tamanho)
                    trecho.font.name = CORPO
                    trecho.font.bold = indice_linha == 0
                    trecho.font.color.rgb = WHITE if indice_linha == 0 else INK


def seta(slide: object, x1: float, y1: float, x2: float, y2: float, cor: RGBColor = TEAL) -> None:
    """Desenha uma seta reta entre dois pontos."""
    conector = slide.shapes.add_connector(  # type: ignore[attr-defined]
        MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2)
    )
    conector.line.color.rgb = cor
    conector.line.width = Pt(2.2)


def slide_titulo(prs: Presentation) -> None:
    """Slide 1 - capa."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = DARK

    bloco = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.14), Inches(7.5)
    )
    bloco.fill.solid()
    bloco.fill.fore_color.rgb = TEAL
    bloco.line.fill.background()
    bloco.shadow.inherit = False

    caixa_texto(
        slide,
        "SISTEMAS DISTRIBUIDOS · TEMA 5 · GRUPO V",
        0.8,
        0.8,
        7.2,
        0.3,
        size=11,
        bold=True,
        color=GOLD,
    )
    caixa_texto(
        slide,
        "Agregador de\nPrecos de Farmacias",
        0.8,
        1.55,
        7.4,
        1.8,
        size=44,
        bold=True,
        color=WHITE,
        font=TITULO,
        spacing=0.95,
    )
    caixa_texto(
        slide,
        "Comunicação TCP real\nConcorrência com threads e SQLite",
        0.8,
        3.65,
        6.6,
        0.9,
        size=16,
        color=TEAL_LIGHT,
    )
    caixa_texto(
        slide,
        "Integrantes: Gabriel Silva · Anthony · Luan · Daniel · Isaque\nFACSI/UNIFESSPA · 16/11/2026",
        0.8,
        5.75,
        6.4,
        0.8,
        size=13,
        color=RGBColor(0xC7, 0xD9, 0xD4),
        spacing=1.2,
    )

    # Motivo visual: agregador central conectado a quatro farmacias.
    retangulo(slide, 9.35, 2.65, 2.15, 1.05, preenchimento=WHITE, linha=None)
    caixa_texto(
        slide,
        "AGREGADOR",
        9.35,
        2.98,
        2.15,
        0.3,
        size=11,
        bold=True,
        color=DARK,
        align=PP_ALIGN.CENTER,
    )
    posicoes = [(8.55, 1.55), (11.55, 1.55), (8.55, 4.55), (11.55, 4.55)]
    nomes = ["A", "B", "C", "D"]
    for (px, py), nome in zip(posicoes, nomes, strict=True):
        destino_x = 9.35 if px < 10 else 11.5
        seta(slide, px + 0.36, py + 0.36, destino_x, 3.17, cor=TEAL)
        circulo = slide.shapes.add_shape(
            MSO_SHAPE.OVAL, Inches(px), Inches(py), Inches(0.72), Inches(0.72)
        )
        circulo.fill.solid()
        circulo.fill.fore_color.rgb = TEAL
        circulo.line.color.rgb = TEAL_LIGHT
        circulo.line.width = Pt(1.2)
        circulo.shadow.inherit = False
        quadro = circulo.text_frame
        quadro.margin_left = 0
        quadro.margin_right = 0
        quadro.margin_top = 0
        quadro.margin_bottom = 0
        quadro.vertical_anchor = MSO_ANCHOR.MIDDLE
        paragrafo = quadro.paragraphs[0]
        paragrafo.alignment = PP_ALIGN.CENTER
        trecho = paragrafo.add_run()
        trecho.text = f"F{nome}"
        trecho.font.size = Pt(10)
        trecho.font.bold = True
        trecho.font.name = CORPO
        trecho.font.color.rgb = WHITE

    caixa_texto(
        slide,
        "TCP/JSON",
        9.35,
        3.78,
        2.15,
        0.25,
        size=9,
        bold=True,
        color=WHITE,
        align=PP_ALIGN.CENTER,
    )
    slide.notes_slide.notes_text_frame.text = (
        "Apresentar o tema, o grupo e a ideia central: quatro farmacias independentes "
        "consultadas por um agregador via sockets TCP, com consolidacao e comparacao "
        "de estrategias sequencial e concorrente."
    )


def slide_problema(prs: Presentation) -> None:
    """Slide 2 - problema."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = CREAM
    titulo_slide(slide, "02", "Contexto", "Comparar preços hoje é lento e frágil")

    caixa_texto(
        slide,
        "O usuario abre varias farmacias, uma por vez, e ainda precisa comparar manualmente.",
        0.55,
        1.95,
        6.1,
        0.8,
        size=17,
        color=INK,
        spacing=1.15,
    )
    itens = [
        (
            "Latencia independente",
            "Cada fonte responde em um tempo diferente; consultas sequenciais somam essas latencias.",
        ),
        (
            "Falhas parciais",
            "Uma farmacia pode estar fora do ar ou lenta sem que as outras deixem de responder.",
        ),
        (
            "Decisao do usuario",
            "É preciso ordenar, identificar o menor preço e comparar uma cesta inteira.",
        ),
    ]
    for indice, (titulo, corpo) in enumerate(itens):
        y = 3.0 + indice * 1.2
        marcador = slide.shapes.add_shape(
            MSO_SHAPE.OVAL, Inches(0.55), Inches(y + 0.02), Inches(0.3), Inches(0.3)
        )
        marcador.fill.solid()
        marcador.fill.fore_color.rgb = CORAL
        marcador.line.fill.background()
        marcador.shadow.inherit = False
        caixa_texto(
            slide,
            str(indice + 1),
            0.55,
            y + 0.05,
            0.3,
            0.22,
            size=9,
            bold=True,
            color=WHITE,
            align=PP_ALIGN.CENTER,
        )
        caixa_texto(slide, titulo, 1.0, y, 5.2, 0.3, size=13, bold=True, color=INK)
        caixa_texto(slide, corpo, 1.0, y + 0.35, 5.1, 0.6, size=11, color=MUTED, spacing=1.08)

    cartao(
        slide,
        7.1,
        2.0,
        5.6,
        1.55,
        "A pergunta do trabalho",
        "Como consultar quatro fontes independentes, consolidar os precos e reduzir o tempo de resposta sem perder robustez?",
        destaque=TEAL,
    )
    cartao(
        slide,
        7.1,
        3.85,
        2.65,
        1.8,
        "4 fontes",
        "pelo menos quatro farmacias independentes, cada uma com banco proprio.",
        destaque=GOLD,
    )
    cartao(
        slide,
        10.05,
        3.85,
        2.65,
        1.8,
        "2 estrategias",
        "sequencial e concorrente com threads, medidas nos experimentos.",
        destaque=CORAL,
    )
    caixa_texto(
        slide,
        "O desafio não é só buscar: é coordenar, tolerar falhas e provar o ganho.",
        7.1,
        6.1,
        5.6,
        0.45,
        size=12,
        bold=True,
        color=DARK,
    )
    rodape(slide, 2)
    slide.notes_slide.notes_text_frame.text = (
        "Destacar os tres problemas: latencia, falhas parciais e a necessidade de "
        "consolidar e ordenar. A pergunta central orienta a arquitetura."
    )


def slide_objetivos(prs: Presentation) -> None:
    """Slide 3 - objetivos."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = CREAM
    titulo_slide(slide, "03", "Objetivos", "O que o sistema precisa entregar")

    cartoes = [
        (
            "01",
            "Sockets TCP reais",
            "Cliente, agregador e farmacias conversam por TCP, sem simular a comunicacao.",
        ),
        (
            "02",
            "Quatro farmacias",
            "Cada farmácia é um processo independente com porta e SQLite próprios.",
        ),
        (
            "03",
            "Concorrencia",
            "Consultas sequenciais e concorrentes com threads para comparar desempenho.",
        ),
        (
            "04",
            "Consolidacao",
            "Precos ordenados, menor preco, ranking de cesta e melhor por item.",
        ),
        (
            "05",
            "Tolerancia a falhas",
            "Timeout, fonte desligada e erros de protocolo tratados sem derrubar o servico.",
        ),
        ("06", "Evidencia", "Experimentos, tabelas, graficos, testes e documentacao reproduzivel."),
    ]
    for indice, (numero, titulo, corpo) in enumerate(cartoes):
        coluna = indice % 2
        linha = indice // 2
        cartao(
            slide,
            0.55 + coluna * 6.15,
            1.95 + linha * 1.62,
            5.85,
            1.42,
            titulo,
            corpo,
            destaque=TEAL if indice % 3 != 2 else CORAL,
            numero=numero,
        )
    rodape(slide, 3)
    slide.notes_slide.notes_text_frame.text = (
        "Percorrer os seis objetivos. Enfatizar que a entrega nao e so codigo: inclui "
        "experimentos, testes e documentacao."
    )


def slide_requisitos(prs: Presentation) -> None:
    """Slide 4 - requisitos."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = CREAM
    titulo_slide(slide, "04", "Requisitos", "Escopo funcional e nao funcional")

    dados = [
        ["Codigo", "Requisito funcional essencial"],
        ["RF01", "Pesquisar produtos farmaceuticos e de higiene"],
        ["RF02", "Consultar pelo menos quatro farmacias independentes"],
        ["RF03/04", "Executar consultas sequenciais e concorrentes"],
        ["RF05/06", "Consolidar e ordenar os resultados"],
        ["RF07", "Identificar o menor preco e a farmacia vencedora"],
        ["RF08/09", "Comparar cesta: ranking e melhor por item"],
        ["RF10", "Registrar tempos por fonte e total"],
        ["RF11", "Atender multiplos clientes simultaneamente"],
        ["RF12/13", "Tratar fonte indisponivel e aplicar timeout"],
        ["RF14", "Validar mensagens e responder erros padronizados"],
    ]
    tabela(slide, dados, 0.55, 1.95, 7.25, 4.55, [1.0, 6.25], tamanho=10.5)

    cartao(
        slide,
        8.15,
        1.95,
        4.55,
        2.0,
        "Requisitos nao funcionais",
        "TCP real; threads; multiplas conexoes; timeouts; experimentos reproduziveis; tipagem estatica e SQLite leve.",
        destaque=TEAL,
    )
    cartao(
        slide,
        8.15,
        4.15,
        4.55,
        1.35,
        "Restricoes",
        "Sem simulacao de sockets; quatro servicos independentes; dados podem ser simulados; apresentacao de 15 a 20 min.",
        destaque=CORAL,
    )
    caixa_texto(
        slide,
        "Matriz completa de rastreabilidade em docs/requisitos.md",
        8.15,
        5.85,
        4.55,
        0.4,
        size=10,
        color=MUTED,
    )
    rodape(slide, 4)
    slide.notes_slide.notes_text_frame.text = (
        "Nao ler a tabela inteira. Destacar RF01-RF08 e dizer que os requisitos nao "
        "funcionais e a rastreabilidade estao no documento."
    )


def slide_casos(prs: Presentation) -> None:
    """Slide 5 - casos de uso e fluxo."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = CREAM
    titulo_slide(slide, "05", "Casos de uso", "Do pedido do usuário à resposta consolidada")

    etapas = [
        ("UC01", "Consultar produto", "Usuario informa o termo e o modo."),
        ("UC02", "Comparar cesta", "Lista de produtos e ranking por farmacia."),
        ("UC03/04", "Modos de consulta", "Agregador escolhe a estrategia."),
        ("UC05/06", "Falha ou timeout", "Resposta parcial com falha registrada."),
    ]
    for indice, (codigo, titulo, corpo) in enumerate(etapas):
        y = 1.95 + indice * 1.12
        circulo = slide.shapes.add_shape(
            MSO_SHAPE.OVAL, Inches(0.55), Inches(y), Inches(0.85), Inches(0.65)
        )
        circulo.fill.solid()
        circulo.fill.fore_color.rgb = TEAL if indice < 2 else CORAL
        circulo.line.fill.background()
        circulo.shadow.inherit = False
        quadro = circulo.text_frame
        quadro.margin_left = 0
        quadro.margin_right = 0
        quadro.margin_top = 0
        quadro.margin_bottom = 0
        quadro.vertical_anchor = MSO_ANCHOR.MIDDLE
        paragrafo = quadro.paragraphs[0]
        paragrafo.alignment = PP_ALIGN.CENTER
        trecho = paragrafo.add_run()
        trecho.text = codigo
        trecho.font.size = Pt(9)
        trecho.font.bold = True
        trecho.font.name = CORPO
        trecho.font.color.rgb = WHITE
        caixa_texto(slide, titulo, 1.6, y - 0.02, 3.4, 0.3, size=12, bold=True, color=INK)
        caixa_texto(slide, corpo, 1.6, y + 0.3, 3.3, 0.45, size=10.5, color=MUTED)

    caixa_texto(
        slide, "Fluxo principal do UC01", 5.35, 1.95, 3.6, 0.35, size=13, bold=True, color=DARK
    )
    fluxo = [
        ("1", "Cliente envia JSON ao agregador"),
        ("2", "Pydantic valida a requisicao"),
        ("3", "Uma tarefa por farmacia"),
        ("4", "SQLite responde com precos"),
        ("5", "Agregador ordena e identifica o menor preço"),
        ("6", "Cliente exibe tabela e tempos"),
    ]
    for indice, (numero, texto) in enumerate(fluxo):
        y = 2.45 + indice * 0.63
        caixa_texto(slide, numero, 5.35, y, 0.28, 0.25, size=10, bold=True, color=TEAL)
        caixa_texto(slide, texto, 5.75, y - 0.02, 3.2, 0.3, size=10.5, color=INK)
        if indice < len(fluxo) - 1:
            traco = slide.shapes.add_shape(
                MSO_SHAPE.RECTANGLE,
                Inches(5.48),
                Inches(y + 0.24),
                Inches(0.02),
                Inches(0.22),
            )
            traco.fill.solid()
            traco.fill.fore_color.rgb = TEAL
            traco.line.fill.background()
            traco.shadow.inherit = False

    cartao(
        slide,
        9.35,
        1.95,
        3.35,
        1.95,
        "Fluxos alternativos",
        "Fonte desligada: falha de conexao.\nFonte lenta: timeout por fonte.\nProduto ausente: lista vazia, consulta continua.",
        destaque=CORAL,
    )
    cartao(
        slide,
        9.35,
        4.1,
        3.35,
        1.55,
        "Cesta (evolucao)",
        "Soma o menor preço de cada item por farmácia e ordena o custo total. Fonte incompleta é sinalizada.",
        destaque=GOLD,
    )
    rodape(slide, 5)
    slide.notes_slide.notes_text_frame.text = (
        "Mostrar o fluxo do UC01 e os fluxos alternativos. Explicar que a cesta e a "
        "evolucao sugerida pelo enunciado e ja esta implementada."
    )


def slide_diagrama_casos(prs: Presentation) -> None:
    """Slide 6 - diagrama UML de casos de uso."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = WHITE
    imagem = DIAGRAMAS / "casos-de-uso-slide.png"
    if imagem.exists():
        # A imagem ocupa quase o slide inteiro para o texto ficar legivel.
        altura = 6.85
        largura = altura * (2097 / 1170)
        slide.shapes.add_picture(
            str(imagem),
            Inches((13.333 - largura) / 2),
            Inches(0.1),
            width=Inches(largura),
            height=Inches(altura),
        )
    rodape(slide, 6)
    slide.notes_slide.notes_text_frame.text = (
        "Diagrama UML de casos de uso. Atores: Usuario e Apresentador/Administrador; "
        "o Servico de Farmacia e ator secundario. UC02 inclui UC01; modos de consulta, "
        "falha e timeout sao extensoes do UC01."
    )


def slide_arquitetura(prs: Presentation) -> None:
    """Slide 7 - arquitetura."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = CREAM
    titulo_slide(slide, "07", "Arquitetura", "Quatro serviços atrás de um agregador")

    retangulo(slide, 0.55, 2.55, 1.9, 1.1, preenchimento=DARK, linha=None)
    caixa_texto(
        slide,
        "CLIENTE",
        0.55,
        2.85,
        1.9,
        0.3,
        size=12,
        bold=True,
        color=WHITE,
        align=PP_ALIGN.CENTER,
    )
    caixa_texto(
        slide,
        "CLI / Streamlit",
        0.55,
        3.18,
        1.9,
        0.25,
        size=9,
        color=TEAL_LIGHT,
        align=PP_ALIGN.CENTER,
    )

    retangulo(slide, 3.1, 2.05, 3.15, 2.15, preenchimento=WHITE, linha=TEAL)
    caixa_texto(
        slide,
        "AGREGADOR",
        3.1,
        2.25,
        3.15,
        0.3,
        size=12,
        bold=True,
        color=DARK,
        align=PP_ALIGN.CENTER,
    )
    for indice, texto in enumerate(
        ["servidor multithread", "ThreadPoolExecutor", "pool de conexoes", "consolidacao + timeout"]
    ):
        caixa_texto(slide, texto, 3.32, 2.68 + indice * 0.33, 2.75, 0.25, size=9.5, color=MUTED)

    farmacias = [
        ("FARMACIA A", "SQLite A", 1.55),
        ("FARMACIA B", "SQLite B", 2.75),
        ("FARMACIA C", "SQLite C", 3.95),
        ("FARMACIA D", "SQLite D", 5.15),
    ]
    for nome, banco, y in farmacias:
        retangulo(slide, 7.2, y, 2.35, 0.9, preenchimento=WHITE, linha=LINHA)
        caixa_texto(slide, nome, 7.4, y + 0.13, 1.95, 0.25, size=10, bold=True, color=DARK)
        caixa_texto(slide, banco, 7.4, y + 0.42, 1.95, 0.22, size=8.5, color=MUTED)
        cilindro = slide.shapes.add_shape(
            MSO_SHAPE.CAN, Inches(9.75), Inches(y + 0.15), Inches(0.45), Inches(0.58)
        )
        cilindro.fill.solid()
        cilindro.fill.fore_color.rgb = TEAL_LIGHT
        cilindro.line.color.rgb = TEAL
        cilindro.line.width = Pt(0.75)
        cilindro.shadow.inherit = False
        seta(slide, 6.25, 3.12, 7.2, y + 0.45)

    seta(slide, 2.45, 3.1, 3.1, 3.1)
    retangulo(slide, 2.45, 2.68, 0.65, 0.26, preenchimento=CREAM, linha=None, raio=False)
    caixa_texto(
        slide,
        "TCP",
        2.46,
        2.71,
        0.63,
        0.2,
        size=8.5,
        bold=True,
        color=DARK,
        align=PP_ALIGN.CENTER,
    )

    caixa_texto(
        slide,
        "Cada farmácia é um processo separado, com porta TCP e banco SQLite próprios. "
        "O agregador mantem conexoes persistentes e coordena as consultas. "
        "Portas da demo: 9101 a 9104 e 9106.",
        0.55,
        6.25,
        11.7,
        0.55,
        size=10.5,
        color=MUTED,
    )
    rodape(slide, 7)
    slide.notes_slide.notes_text_frame.text = (
        "Percorrer o diagrama da esquerda para a direita: cliente, agregador "
        "multithread, quatro processos de farmacia e bancos SQLite."
    )


def slide_protocolo(prs: Presentation) -> None:
    """Slide 8 - protocolo."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = CREAM
    titulo_slide(slide, "08", "Protocolo", "JSON por linha, keep-alive e erros claros")

    regras = [
        ("Transporte", "TCP com mensagens JSON UTF-8 delimitadas por nova linha."),
        ("Keep-alive", "Varias mensagens por conexao; pool reduz handshake."),
        ("Validacao", "Pydantic na borda, campos desconhecidos rejeitados."),
        ("Limite", "1 MiB por mensagem; timeouts configuraveis por fonte."),
        ("Erros", "requisicao_invalida, protocolo e interno."),
    ]
    for indice, (titulo, corpo) in enumerate(regras):
        y = 1.95 + indice * 0.86
        caixa_texto(slide, titulo, 0.55, y, 1.35, 0.28, size=10.5, bold=True, color=TEAL)
        caixa_texto(slide, corpo, 1.95, y - 0.02, 3.55, 0.55, size=10.5, color=INK, spacing=1.05)

    retangulo(slide, 5.85, 1.95, 6.9, 3.65, preenchimento=DARK, linha=None)
    caixa_texto(slide, "REQUISICAO", 6.1, 2.15, 2.0, 0.25, size=9, bold=True, color=GOLD)
    caixa_texto(
        slide,
        '{"op":"consultar",\n "produto":"dipirona",\n "modo":"concorrente",\n "timeout_s":2.0}',
        6.1,
        2.45,
        6.4,
        1.2,
        size=10.5,
        color=RGBColor(0xD8, 0xEF, 0xEA),
        font=MONO,
        spacing=1.15,
    )
    caixa_texto(slide, "RESPOSTA (TRECHO)", 6.1, 3.65, 2.6, 0.25, size=9, bold=True, color=GOLD)
    caixa_texto(
        slide,
        '{"status":"ok","op":"consultar",\n'
        ' "produtos":["dipirona"],\n'
        ' "resultados":[{"fonte":"Farmácia Saúde",\n'
        '   "nome":"Dipirona 500mg",\n'
        '   "preco_centavos":490}],\n'
        ' "melhor":{"fonte":"Farmácia Saúde",\n'
        '   "preco_centavos":490},\n'
        ' "falhas":[], "tempos":{"total_ms":45.8}}',
        6.1,
        3.95,
        6.45,
        1.5,
        size=9.2,
        color=RGBColor(0xD8, 0xEF, 0xEA),
        font=MONO,
        spacing=1.1,
    )
    caixa_texto(
        slide,
        "O protocolo completo, com todas as operações e exemplos, está em docs/protocolo.md.",
        0.55,
        6.35,
        10.5,
        0.3,
        size=9.5,
        color=MUTED,
    )
    rodape(slide, 8)
    slide.notes_slide.notes_text_frame.text = (
        "Explicar o formato JSON por linha, o keep-alive e a validacao. Mostrar que a "
        "resposta ja traz tempos e falhas, nao apenas os precos."
    )


def slide_concorrencia(prs: Presentation) -> None:
    """Slide 9 - concorrencia e decisoes."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = CREAM
    titulo_slide(slide, "09", "Concorrencia", "Coordenar sem bloquear e sem duplicar custo")

    cartoes = [
        (
            "01",
            "Thread por cliente",
            "O servidor atende varias conexoes ao mesmo tempo; cada handler tem seu contexto.",
        ),
        (
            "02",
            "Executor compartilhado",
            "Um pool de threads consulta as fontes; nao se cria um pool por requisicao.",
        ),
        (
            "03",
            "Pool de conexoes",
            "Conexoes TCP persistentes por farmacia; conexoes quebradas sao recicladas.",
        ),
        (
            "04",
            "Timeout por fonte",
            "Uma fonte lenta gera falha e nao bloqueia as demais; o total fica perto do limite.",
        ),
    ]
    for indice, (numero, titulo, corpo) in enumerate(cartoes):
        coluna = indice % 2
        linha = indice // 2
        cartao(
            slide,
            0.55 + coluna * 6.15,
            1.95 + linha * 1.65,
            5.85,
            1.42,
            titulo,
            corpo,
            destaque=TEAL if indice % 3 != 2 else CORAL,
            numero=numero,
        )

    retangulo(slide, 0.55, 5.55, 12.2, 0.95, preenchimento=DARK, linha=None)
    caixa_texto(
        slide,
        "SQLite por farmacia: FTS5 + indice de preco + WAL na semeadura + leitura somente (mode=ro), sem cache de resultados.",
        0.85,
        5.78,
        11.6,
        0.5,
        size=11,
        color=WHITE,
    )
    caixa_texto(
        slide,
        "O ganho vem de sobrepor latencias, nao de fazer menos trabalho.",
        0.55,
        6.7,
        8.0,
        0.3,
        size=10.5,
        bold=True,
        color=TEAL,
    )
    rodape(slide, 9)
    slide.notes_slide.notes_text_frame.text = (
        "Explicar as quatro decisoes e a faixa de SQLite. Frase-chave: o ganho vem de "
        "sobrepor latencias, nao de fazer menos trabalho."
    )


def slide_demo(prs: Presentation) -> None:
    """Slide 10 - demonstracao."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = CREAM
    titulo_slide(slide, "10", "Demonstracao", "Quatro farmácias em processos reais")

    retangulo(slide, 0.55, 1.95, 6.85, 3.2, preenchimento=DARK, linha=None)
    caixa_texto(slide, "TERMINAL", 0.8, 2.15, 2.0, 0.25, size=9, bold=True, color=GOLD)
    caixa_texto(
        slide,
        "$ uv run sd-tema5 demo --manter\n\n"
        "$ uv run sd-tema5 cliente --porta 9106 \\\n"
        "    --produto dipirona --modo concorrente\n\n"
        "$ uv run sd-tema5 cliente --porta 9106 \\\n"
        "    --produto dipirona --modo sequencial\n\n"
        "$ uv run sd-tema5 cliente --porta 9106 \\\n"
        "    --produtos dipirona paracetamol protetor escova\n\n"
        "$ uv run sd-tema5 cliente --porta 9106 --stats",
        0.8,
        2.45,
        6.35,
        3.7,
        size=10.5,
        color=RGBColor(0xD8, 0xEF, 0xEA),
        font=MONO,
        spacing=1.18,
        acentuar=False,
    )

    caixa_texto(slide, "O que observar", 7.8, 1.95, 4.4, 0.35, size=15, bold=True, color=DARK)
    itens = [
        ("Tabela ordenada", "quatro farmacias e o menor preco destacado."),
        ("Tempos", "total, soma sequencial e ganho da concorrencia."),
        ("Cesta", "ranking por custo total e melhor por item."),
        ("Estatisticas", "pool criado/reutilizado, modos e falhas."),
        ("Falha", "se uma fonte cair, a resposta continua com tres resultados."),
    ]
    for indice, (titulo, corpo) in enumerate(itens):
        y = 2.45 + indice * 0.82
        caixa_texto(slide, f"{indice + 1:02d}", 7.8, y, 0.35, 0.25, size=9, bold=True, color=TEAL)
        caixa_texto(slide, titulo, 8.25, y - 0.02, 3.95, 0.25, size=10.5, bold=True, color=INK)
        caixa_texto(slide, corpo, 8.25, y + 0.24, 3.95, 0.4, size=9.5, color=MUTED)

    caixa_texto(
        slide,
        "Plano B: abrir docs/experimentos.md e os gráficos já gerados.",
        0.55,
        5.55,
        10.5,
        0.3,
        size=9.5,
        color=MUTED,
        acentuar=False,
    )
    rodape(slide, 10)
    slide.notes_slide.notes_text_frame.text = (
        "Executar a demo ao vivo. Se falhar, usar o plano B com os experimentos ja gerados. "
        "Pedir para observarem a tabela, os tempos e o ranking da cesta."
    )


def slide_baseline(prs: Presentation) -> None:
    """Slide 11 - experimentos 1 e 2."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = CREAM
    titulo_slide(slide, "11", "Experimentos 1 e 2", "Sequencial vs concorrente sem latencia")

    dados = [
        ["Modo", "n", "Media (ms)", "Mediana (ms)", "P95 (ms)"],
        [
            "Sequencial",
            "15",
            br(DADOS["baseline"]["sequencial"]["media_ms"]),
            br(DADOS["baseline"]["sequencial"]["mediana_ms"]),
            br(DADOS["baseline"]["sequencial"]["p95_ms"]),
        ],
        [
            "Concorrente",
            "15",
            br(DADOS["baseline"]["concorrente"]["media_ms"]),
            br(DADOS["baseline"]["concorrente"]["mediana_ms"]),
            br(DADOS["baseline"]["concorrente"]["p95_ms"]),
        ],
    ]
    tabela(slide, dados, 0.55, 2.0, 6.7, 2.55, [1.5, 0.8, 1.5, 1.5, 1.4], tamanho=11)

    cartao(
        slide,
        7.6,
        2.0,
        5.15,
        1.55,
        "Leitura",
        f"Sem latência, as consultas levam menos de 1 ms ({br(DADOS['baseline']['sequencial']['media_ms'])} ms vs {br(DADOS['baseline']['concorrente']['media_ms'])} ms): diferença desprezível. O ganho grande aparece com latência independente (experimento 3).",
        destaque=CORAL,
    )
    cartao(
        slide,
        7.6,
        3.8,
        5.15,
        1.55,
        "Quando a concorrencia compensa",
        "Quando as fontes têm latência independente, que é o caso realista de serviços externos. O experimento 3 mede isso.",
        destaque=TEAL,
    )
    caixa_texto(
        slide,
        "Concorrência não é gratuita: é um investimento para o cenário certo.",
        0.55,
        5.9,
        11.5,
        0.5,
        size=16,
        bold=True,
        color=DARK,
        font=TITULO,
    )
    rodape(slide, 11)
    slide.notes_slide.notes_text_frame.text = (
        f"Sem latencia as consultas levam menos de 1 ms ({br(DADOS['baseline']['sequencial']['media_ms'])} ms vs "
        f"{br(DADOS['baseline']['concorrente']['media_ms'])} ms). A diferenca e desprezivel; o ganho consistente "
        "aparece no experimento 3, com latencia independente."
    )


def slide_latencia(prs: Presentation) -> None:
    """Slide 12 - experimento 3."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = CREAM
    titulo_slide(slide, "12", "Experimento 3", "Concorrência no limite teórico de 4x")

    imagem = GRAFICOS / "tempo_vs_latencia.png"
    if imagem.exists():
        slide.shapes.add_picture(str(imagem), Inches(0.55), Inches(2.0), width=Inches(7.4))
    caixa_texto(
        slide,
        "Tempo medio por latencia artificial (0 a 200 ms por fonte).",
        0.55,
        6.45,
        8.1,
        0.3,
        size=9,
        color=MUTED,
    )

    caixa_texto(
        slide,
        f"{br(_latencia(200)['speedup'])}x",
        9.15,
        2.15,
        3.4,
        0.95,
        size=50,
        bold=True,
        color=TEAL,
        font=TITULO,
    )
    caixa_texto(
        slide,
        "de ganho com 200 ms por fonte",
        9.2,
        3.1,
        3.3,
        0.4,
        size=11,
        color=MUTED,
    )
    caixa_texto(
        slide,
        f"{br(_latencia(200)['sequencial']['media_ms'], 1)} ms",
        9.15,
        3.55,
        3.0,
        0.55,
        size=25,
        bold=True,
        color=CORAL,
        font=TITULO,
    )
    caixa_texto(slide, "sequencial", 9.2, 4.08, 2.5, 0.25, size=10, color=MUTED)
    caixa_texto(
        slide,
        f"{br(_latencia(200)['concorrente']['media_ms'], 1)} ms",
        9.15,
        4.55,
        3.0,
        0.55,
        size=25,
        bold=True,
        color=TEAL,
        font=TITULO,
    )
    caixa_texto(slide, "concorrente", 9.2, 5.08, 2.5, 0.25, size=10, color=MUTED)
    caixa_texto(
        slide,
        "O sequencial soma as quatro latencias; o concorrente fica proximo da fonte mais lenta.",
        9.15,
        5.65,
        3.5,
        0.7,
        size=9.5,
        color=MUTED,
        spacing=1.08,
    )
    rodape(slide, 12)
    slide.notes_slide.notes_text_frame.text = (
        "Apontar no grafico: as duas curvas crescem, mas a concorrente fica muito abaixo. "
        f"Com 200 ms, {br(_latencia(200)['sequencial']['media_ms'], 1)} ms vs "
        f"{br(_latencia(200)['concorrente']['media_ms'], 1)} ms, speedup "
        f"{br(_latencia(200)['speedup'])}x."
    )


def slide_clientes(prs: Presentation) -> None:
    """Slide 13 - experimento 4."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = CREAM
    maximo = max(x["throughput_qps"] for x in DADOS["clientes"])
    titulo_slide(
        slide,
        "13",
        "Experimento 4",
        f"Vazão sobe até 16 clientes e satura perto de {br(maximo, 0)} qps",
    )

    imagem = GRAFICOS / "throughput_clientes.png"
    if imagem.exists():
        slide.shapes.add_picture(str(imagem), Inches(0.55), Inches(2.0), width=Inches(7.4))

    dados = [["Clientes", "Vazao (± IC95)", "Latência"]] + [
        [
            str(n),
            f"{br(_clientes(n)['throughput_qps'], 0)} ± {br(_clientes(n)['throughput_ic95'], 0)} qps",
            f"{br(_clientes(n)['latencia']['media_ms'], 0)} ms",
        ]
        for n in (1, 4, 16, 32, 64)
    ]
    tabela(slide, dados, 8.3, 2.0, 4.45, 2.7, [1.1, 1.9, 1.45], tamanho=10.5)
    erros = sum(x["erros"] for x in DADOS["clientes"])
    consultas = _clientes(64)["consultas"]
    caixa_texto(
        slide, f"{erros} erros", 8.3, 4.95, 3.0, 0.65, size=30, bold=True, color=TEAL, font=TITULO
    )
    caixa_texto(
        slide,
        f"em {consultas} consultas por rodada com 64 clientes. Acima de 16 clientes o executor "
        "(64 threads ÷ 4 fontes) enfileira consultas: a vazão estabiliza e a latência sobe.",
        8.3,
        5.7,
        4.4,
        0.95,
        size=9.5,
        color=MUTED,
        spacing=1.08,
    )
    rodape(slide, 13)
    slide.notes_slide.notes_text_frame.text = (
        f"Vazao de {br(_clientes(1)['throughput_qps'], 1)} qps com 1 cliente ate "
        f"{br(_clientes(16)['throughput_qps'], 1)} com 16, sem erros; cada ponto e a media de "
        "3 rodadas, com IC95%. Depois de 16 clientes a vazao estabiliza: o executor tem 64 "
        "threads e cada consulta usa 4, entao so 16 consultas andam juntas - o experimento 8 "
        "isola isso. Cada servico e um processo; os clientes sao threads do gerador de carga."
    )


def slide_falhas(prs: Presentation) -> None:
    """Slide 14 - experimento 5."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = CREAM
    titulo_slide(
        slide, "14", "Experimento 5", "Falha parcial nao vira erro, mesmo com a fonte morta no meio"
    )

    rotulos = [
        "Fonte lenta (timeout 200 ms)",
        "Referência (4 fontes)",
        "D morta (kill -9) durante a consulta",
        "Nova consulta, D fora do ar",
        "D reiniciada",
    ]
    dados = [["Cenario", "Result.", "Falhas", "Detectada", "Total"]]
    for rotulo, item in zip(rotulos, DADOS["falhas"], strict=True):
        deteccao = item["deteccao_ms"]
        dados.append(
            [
                rotulo,
                str(item["resultados"]),
                str(item["falhas"]),
                "-" if deteccao is None else f"{br(deteccao, 0)} ms",
                f"{br(item['total_ms'], 0)} ms",
            ]
        )
    tabela(slide, dados, 0.55, 1.95, 8.0, 2.55, [3.5, 0.9, 0.8, 1.4, 1.4], tamanho=10.5)

    cartao(
        slide,
        0.55,
        4.65,
        3.85,
        1.55,
        "Resposta ok",
        "O agregador devolve as fontes saudaveis e registra a falha em vez de abortar.",
        destaque=TEAL,
    )
    cartao(
        slide,
        4.65,
        4.65,
        3.9,
        1.55,
        "Queda x lentidão",
        "Fonte morta: percebida em ~100 ms, quando o socket fecha. Fonte lenta: só no timeout (200 ms).",
        destaque=CORAL,
    )
    cartao(
        slide,
        8.85,
        1.95,
        3.9,
        2.0,
        "Recuperacao",
        "Com a farmácia D reiniciada na mesma porta, a consulta seguinte volta a ter 4 fontes, sem reiniciar o agregador.",
        destaque=GOLD,
    )
    caixa_texto(
        slide,
        "3 de 4 fontes",
        8.85,
        4.3,
        3.4,
        0.7,
        size=32,
        bold=True,
        color=DARK,
        font=TITULO,
    )
    caixa_texto(
        slide,
        "continuam atendendo quando uma falha.",
        8.85,
        5.05,
        3.7,
        0.45,
        size=10,
        color=MUTED,
    )
    rodape(slide, 14)
    slide.notes_slide.notes_text_frame.text = (
        "Explicar os cenarios. O processo da farmacia D e morto com SIGKILL aos 100 ms, "
        "com a consulta em andamento: a queda e percebida na hora, sem esperar timeout. "
        "A resposta nunca e erro: e sucesso parcial com a falha documentada."
    )


def slide_complementares(prs: Presentation) -> None:
    """Slide 15 - experimentos complementares 6 e 7."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = CREAM
    titulo_slide(
        slide, "15", "Experimentos 6 e 7", "Latências diferentes e o valor do pool de conexões"
    )
    het = DADOS["heterogeneo"]
    imagem = GRAFICOS / "latencias_heterogeneas.png"
    if imagem.exists():
        slide.shapes.add_picture(str(imagem), Inches(0.55), Inches(2.0), width=Inches(6.3))
    latencias = " · ".join(f"{br(v, 0)}" for v in het["latencias_ms"].values())
    caixa_texto(
        slide,
        f"Latências das farmácias: {latencias} ms (jitter de ± {br(het['jitter_ms'], 0)} ms)",
        0.55,
        5.75,
        6.3,
        0.4,
        size=9.5,
        color=MUTED,
    )
    com, sem = DADOS["pool"][0], DADOS["pool"][1]
    dados = [
        ["Pool", "Seq. (ms)", "Conc. (ms)", "Conexões"],
        [
            "Com",
            br(com["sequencial"]["media_ms"]),
            br(com["concorrente"]["media_ms"]),
            str(com["conexoes_abertas"]),
        ],
        [
            "Sem",
            br(sem["sequencial"]["media_ms"]),
            br(sem["concorrente"]["media_ms"]),
            str(sem["conexoes_abertas"]),
        ],
    ]
    tabela(slide, dados, 7.2, 2.0, 5.55, 1.35, [1.2, 1.4, 1.5, 1.45], tamanho=10.5)
    cartao(
        slide,
        7.2,
        3.65,
        5.55,
        1.35,
        "Soma vs máximo",
        f"Sequencial paga a soma ({br(het['soma_teorica_ms'], 0)} ms); concorrente, a maior "
        f"latência ({br(het['maximo_teorico_ms'], 0)} ms). Speedup {br(het['speedup'])}x, "
        f"teórico {br(het['speedup_teorico'])}x: aqui o limite não é 4x.",
        destaque=TEAL,
    )
    cartao(
        slide,
        7.2,
        5.15,
        5.55,
        1.35,
        "Pool de conexões",
        f"Sem pool o modo sequencial vai de {br(com['sequencial']['media_ms'])} para "
        f"{br(sem['sequencial']['media_ms'])} ms: {sem['conexoes_abertas']} conexões abertas "
        f"contra {com['conexoes_abertas']}. Intervalos de confiança separados.",
        destaque=CORAL,
    )
    rodape(slide, 15)
    slide.notes_slide.notes_text_frame.text = (
        "Experimento 6: com latencias diferentes o sequencial soma e o concorrente fica no "
        "maximo, por isso o ganho nao chega a 4x. Experimento 7: o mesmo agregador com --sem-pool; "
        "a diferenca existe e e estatisticamente separada. A causa provavel e o custo de abrir "
        "conexao (handshake, thread e conexao SQLite na farmacia), nao isolada por medicao."
    )


def slide_executor(prs: Presentation) -> None:
    """Slide 16 - experimento 8, saturacao do executor."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = CREAM
    titulo_slide(slide, "16", "Experimento 8", "O executor do agregador é o gargalo de capacidade")
    imagem = GRAFICOS / "saturacao_executor.png"
    if imagem.exists():
        slide.shapes.add_picture(str(imagem), Inches(0.55), Inches(2.0), width=Inches(7.4))
    dados = [["Threads", "Medido (qps)", "Limite (qps)"]] + [
        [
            str(item["max_workers"]),
            br(item["throughput_qps"], 1),
            br(item["teorico_qps"], 0),
        ]
        for item in DADOS["executor"]
    ]
    tabela(slide, dados, 8.3, 2.0, 4.45, 2.4, [1.2, 1.7, 1.55], tamanho=10.5)
    cartao(
        slide,
        8.3,
        4.65,
        4.45,
        1.75,
        "Por que escala linear",
        "Cada consulta ocupa uma thread por farmácia durante a espera: vazão ≤ threads ÷ "
        "(4 fontes x 50 ms). Dobrar as threads dobra a vazão, com 16 clientes em ciclo fechado.",
        destaque=GOLD,
    )
    rodape(slide, 16)
    slide.notes_slide.notes_text_frame.text = (
        "Fixamos 16 clientes e variamos max_workers do executor. A vazao acompanha o limite "
        "teorico threads/(4*50ms) ate 32 threads; com 64 fica perto do teto dos 16 clientes e "
        "o gerador de carga (threads com GIL) tambem passa a pesar. Justifica o default de 64."
    )


def slide_recursos(prs: Presentation) -> None:
    """Slide 17 - recursos alem do enunciado."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = CREAM
    titulo_slide(
        slide, "17", "Além do enunciado", "Consultas mais úteis e um agregador mais robusto"
    )
    cartoes = [
        (
            "Ordenação",
            "Por preço (padrão), nome ou estoque. O menor preço continua destacado em "
            "'melhor', qualquer que seja a ordem.",
            TEAL,
        ),
        (
            "Filtros",
            "Por categoria (medicamentos, saúde, higiene) e só com estoque. Aplicados no SQL "
            "da farmácia, antes do LIMIT.",
            GOLD,
        ),
        (
            "Cesta com quantidades",
            "dipirona:3 soro:2 pondera o total do ranking por unidades: preço x quantidade, "
            "somado por farmácia.",
            CORAL,
        ),
        (
            "Resposta parcial",
            "Prazo global por consulta: fonte presa vira timeout e as demais são devolvidas. "
            "O pool descarta conexões obsoletas após a fonte reiniciar.",
            DARK_2,
        ),
    ]
    for indice, (titulo, corpo, cor) in enumerate(cartoes):
        x = 0.55 + (indice % 2) * 6.2
        y = 2.0 + (indice // 2) * 1.95
        cartao(slide, x, y, 5.95, 1.7, titulo, corpo, destaque=cor)
    caixa_texto(
        slide,
        "uv run sd-tema5 cliente --produtos dipirona:3 soro:2 --categoria medicamentos\n"
        "uv run sd-tema5 cliente --produto protetor --ordenar estoque --em-estoque",
        0.55,
        6.0,
        12.2,
        0.6,
        size=10,
        color=INK,
        font=MONO,
        acentuar=False,
    )
    rodape(slide, 17)
    slide.notes_slide.notes_text_frame.text = (
        "Recursos opcionais alem do enunciado, todos cobertos por testes. O de resposta parcial "
        "e o do pool nasceram de um defeito real que reproduzimos: fonte reiniciada com varias "
        "conexoes ociosas gerava falha indevida."
    )


def slide_qualidade(prs: Presentation) -> None:
    """Slide 18 - qualidade e entregaveis."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = CREAM
    titulo_slide(slide, "18", "Qualidade", "Código, testes e documentação")

    numeros = [
        (TESTES, "testes automatizados"),
        ("0", "erros em mypy e pyright"),
        ("15", "modulos organizados"),
        ("7", "documentos entregues"),
    ]
    for indice, (numero, rotulo) in enumerate(numeros):
        x = 0.55 + indice * 3.1
        retangulo(slide, x, 1.95, 2.8, 1.35, preenchimento=WHITE, linha=LINHA)
        caixa_texto(
            slide, numero, x + 0.25, 2.05, 2.3, 0.65, size=30, bold=True, color=TEAL, font=TITULO
        )
        caixa_texto(slide, rotulo, x + 0.25, 2.7, 2.35, 0.35, size=9.5, color=MUTED, spacing=1.05)

    caixa_texto(slide, "Entregaveis", 0.55, 3.7, 3.0, 0.35, size=14, bold=True, color=DARK)
    entregaveis = [
        "Documento de requisitos",
        "Modelagem UML",
        "Codigo-fonte e instrucoes",
        "Relatorio tecnico",
        "Slides e demonstracao",
        "Experimentos e graficos",
    ]
    for indice, texto in enumerate(entregaveis):
        caixa_texto(
            slide,
            f"{indice + 1:02d}  {texto}",
            0.55,
            4.12 + indice * 0.4,
            5.6,
            0.32,
            size=11,
            color=INK,
        )

    cartao(
        slide,
        7.15,
        3.7,
        5.55,
        1.55,
        "Documentacao",
        "Requisitos, protocolo, modelagem, experimentos, relatorio e guia de apresentacao em docs/. Testes e tipos verificados no repositorio.",
        destaque=TEAL,
    )
    caixa_texto(
        slide,
        "Reprodutível: uv run sd-tema5 demo | experimentos | pytest | mypy | pyright | ruff",
        0.55,
        6.72,
        11.7,
        0.3,
        size=9,
        color=MUTED,
        font=MONO,
        acentuar=False,
    )
    rodape(slide, 18)
    slide.notes_slide.notes_text_frame.text = (
        "Mostrar os numeros de qualidade e listar os entregaveis. Reforcar que a "
        "documentacao e os testes fazem parte da entrega, nao sao extras."
    )


def slide_conclusao(prs: Presentation) -> None:
    """Slide 19 - conclusao."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = DARK

    bloco = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.14), Inches(7.5)
    )
    bloco.fill.solid()
    bloco.fill.fore_color.rgb = TEAL
    bloco.line.fill.background()
    bloco.shadow.inherit = False

    caixa_texto(slide, "CONCLUSAO", 0.8, 0.85, 5.0, 0.3, size=11, bold=True, color=GOLD)
    caixa_texto(
        slide,
        f"Quatro fontes, uma resposta\ne até {br(SPEEDUP_MAX)}x mais rápido",
        0.8,
        1.45,
        8.6,
        1.7,
        size=38,
        bold=True,
        color=WHITE,
        font=TITULO,
        spacing=0.98,
    )
    frases = [
        ("Arquitetura", "TCP real, quatro processos, agregador multithread."),
        ("Resultado", "Precos consolidados, ranking de cesta e melhor opcao."),
        ("Robustez", "Falha parcial e timeout sem derrubar a resposta."),
        ("Qualidade", f"{TESTES} testes; mypy e pyright strict."),
    ]
    for indice, (titulo, corpo) in enumerate(frases):
        x = 0.8 + (indice % 2) * 6.0
        y = 3.75 + (indice // 2) * 1.0
        caixa_texto(slide, titulo, x, y, 1.45, 0.3, size=11, bold=True, color=GOLD)
        caixa_texto(
            slide, corpo, x + 1.5, y - 0.02, 4.25, 0.65, size=10.5, color=RGBColor(0xD8, 0xEF, 0xEA)
        )

    caixa_texto(
        slide,
        "Limitações: dados simulados e latência controlada. Evolução: cache com invalidação, métricas e novos serviços.",
        0.8,
        5.55,
        11.6,
        0.35,
        size=9.5,
        color=RGBColor(0xC7, 0xD9, 0xD4),
    )
    caixa_texto(
        slide,
        "Obrigado. Perguntas?",
        0.8,
        6.2,
        6.5,
        0.6,
        size=24,
        bold=True,
        color=WHITE,
        font=TITULO,
    )
    caixa_texto(
        slide,
        "Gabriel Silva · Anthony · Luan · Daniel · Isaque",
        7.4,
        6.35,
        5.3,
        0.3,
        size=10,
        color=RGBColor(0xC7, 0xD9, 0xD4),
        align=PP_ALIGN.RIGHT,
    )
    slide.notes_slide.notes_text_frame.text = (
        "Fechar com as quatro mensagens e abrir para perguntas. Agradecer e apontar "
        "os documentos e o repositorio."
    )


def main() -> None:
    """Monta a apresentacao completa e grava o arquivo."""
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    slide_titulo(prs)
    slide_problema(prs)
    slide_objetivos(prs)
    slide_requisitos(prs)
    slide_casos(prs)
    slide_diagrama_casos(prs)
    slide_arquitetura(prs)
    slide_protocolo(prs)
    slide_concorrencia(prs)
    slide_demo(prs)
    slide_baseline(prs)
    slide_latencia(prs)
    slide_clientes(prs)
    slide_falhas(prs)
    slide_complementares(prs)
    slide_executor(prs)
    slide_recursos(prs)
    slide_qualidade(prs)
    slide_conclusao(prs)

    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    prs.save(SAIDA)
    print(f"Apresentacao gerada em {SAIDA}")


if __name__ == "__main__":
    main()
