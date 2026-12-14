# ruff: noqa: D103, RUF001  (funcoes de conteudo sem docstring, e o sinal de multiplicacao e do texto)
"""Gera o relatorio experimental do Trabalho 2 em PDF (entregaveis/relatorio-experimental.pdf).

    uv run --with reportlab python scripts/gerar_relatorio_pdf.py

Os numeros vem da execucao contra os dois servidores (resultados/trabalho2-remoto/).
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image as Imagem
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    CondPageBreak,
    Flowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

RAIZ = Path(__file__).resolve().parent.parent
GRAFICOS = RAIZ / "resultados" / "trabalho2-remoto" / "graficos"
SAIDA = RAIZ / "entregaveis" / "relatorio-experimental.pdf"

AUTORES = ["Anthony Quaresma", "Daniel Mendes", "Gabriel Rodrigues", "Isaque Nahalã", "Luan Assis"]
TITULO = "Relatório experimental do Trabalho 2"

# --- Fontes e estilos (os mesmos do relatorio de auditoria do grupo) -------------------------
FONTES = {
    "Serif": "/usr/share/fonts/liberation/LiberationSerif-Regular.ttf",
    "Serif-Bold": "/usr/share/fonts/liberation/LiberationSerif-Bold.ttf",
    "Serif-Italic": "/usr/share/fonts/liberation/LiberationSerif-Italic.ttf",
    "Serif-BoldItalic": "/usr/share/fonts/liberation/LiberationSerif-BoldItalic.ttf",
    "Titulo": "/usr/share/fonts/TTF/DejaVuSerif-Bold.ttf",
    "Mono": "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
}
for nome, caminho in FONTES.items():
    pdfmetrics.registerFont(TTFont(nome, caminho))
pdfmetrics.registerFontFamily(
    "Serif", normal="Serif", bold="Serif-Bold", italic="Serif-Italic", boldItalic="Serif-BoldItalic"
)

AZUL = colors.HexColor("#1b2340")
LISTRA = colors.HexColor("#f1f3f7")
GRADE = colors.HexColor("#c9ced8")
CINZA = colors.HexColor("#4a5878")

corpo = ParagraphStyle(
    "corpo",
    fontName="Serif",
    fontSize=12,
    leading=18,
    alignment=TA_JUSTIFY,
    firstLineIndent=1.25 * cm,
    spaceAfter=0,
)
corpo_sem_recuo = ParagraphStyle("corpo_sem_recuo", parent=corpo, firstLineIndent=0, leading=15)
resumo = ParagraphStyle(
    "resumo", parent=corpo, fontSize=11, leading=14, firstLineIndent=0, spaceAfter=6
)
secao = ParagraphStyle(
    "secao",
    fontName="Titulo",
    fontSize=14,
    leading=18,
    spaceBefore=14,
    spaceAfter=6,
    alignment=TA_LEFT,
)
subsecao = ParagraphStyle(
    "subsecao", parent=secao, fontSize=12, leading=15, spaceBefore=10, spaceAfter=4
)
legenda = ParagraphStyle(
    "legenda", fontName="Serif", fontSize=10, leading=12, spaceBefore=8, spaceAfter=3
)
fonte = ParagraphStyle(
    "fonte", fontName="Serif", fontSize=8.5, leading=10, textColor=CINZA, spaceBefore=3
)
celula = ParagraphStyle("celula", fontName="Serif", fontSize=9, leading=10.5)
cabecalho = ParagraphStyle(
    "cabecalho", parent=celula, fontName="Serif-Bold", textColor=colors.white
)
referencia = ParagraphStyle("referencia", fontName="Serif", fontSize=10, leading=12, spaceAfter=6)
capa = ParagraphStyle("capa", fontName="Serif-Bold", fontSize=12, leading=16, alignment=TA_CENTER)
capa_italico = ParagraphStyle("capa_italico", parent=capa, fontName="Serif-Italic", fontSize=11)

LARGURA = A4[0] - 3 * cm - 2 * cm
FONTE_PADRAO = "Fonte: elaborado pelos autores com base nos experimentos de 13 de dezembro de 2026."


def c(texto: str, tamanho: float = 10.5) -> str:
    """Identificador de codigo dentro do texto."""
    return f'<font name="Mono" size="{tamanho}">{texto}</font>'


def p(texto: str, estilo: ParagraphStyle = corpo) -> Paragraph:
    return Paragraph(texto, estilo)


def tabela(
    tipo: str,
    numero: int,
    titulo: str,
    linhas: list[list[str]],
    larguras: list[float],
    nota: str = FONTE_PADRAO,
) -> KeepTogether:
    """Quadro ou tabela no padrao do grupo: titulo acima, cabecalho azul e fonte abaixo."""
    dados = [[Paragraph(x, cabecalho) for x in linhas[0]]] + [
        [Paragraph(x, celula) for x in linha] for linha in linhas[1:]
    ]
    soma = sum(larguras)
    t = Table(dados, colWidths=[LARGURA * w / soma for w in larguras], repeatRows=1)
    estilo = [
        ("BACKGROUND", (0, 0), (-1, 0), AZUL),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, GRADE),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    estilo += [("BACKGROUND", (0, i), (-1, i), LISTRA) for i in range(2, len(dados), 2)]
    t.setStyle(TableStyle(estilo))
    return KeepTogether([p(f"{tipo} {numero}: {titulo}", legenda), t, p(nota, fonte), Spacer(1, 6)])


def figura(numero: int, titulo: str, arquivo: str, largura_cm: float = 15.5) -> KeepTogether:
    caminho = GRAFICOS / arquivo
    w, h = Imagem.open(caminho).size
    largura = largura_cm * cm
    imagem = Image(str(caminho), width=largura, height=largura * h / w)
    return KeepTogether(
        [p(f"Figura {numero}: {titulo}", legenda), imagem, p(FONTE_PADRAO, fonte), Spacer(1, 6)]
    )


def rodape(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Serif", 9)
    canvas.drawCentredString(A4[0] / 2, 1.3 * cm, str(doc.page))
    canvas.restoreState()


# --- Conteudo --------------------------------------------------------------------------------
def capa_do_trabalho() -> list[Flowable]:
    instituicao = (
        "UNIVERSIDADE FEDERAL DO SUL E SUDESTE DO PARÁ<br/>"
        "INSTITUTO DE GEOCIÊNCIAS E ENGENHARIAS<br/>"
        "FACULDADE DE SISTEMAS DE INFORMAÇÃO<br/>"
        "CURSO DE BACHARELADO EM SISTEMAS DE INFORMAÇÃO"
    )
    return [
        Spacer(1, 0.6 * cm),
        p(instituicao, capa),
        Spacer(1, 2.2 * cm),
        p("<br/>".join(a.upper() for a in AUTORES), capa),
        Spacer(1, 3.2 * cm),
        p(
            "RELATÓRIO EXPERIMENTAL:<br/>TOLERÂNCIA A FALHAS EM UMA APLICAÇÃO WEB DISTRIBUÍDA "
            "DE COMPARAÇÃO DE PREÇOS DE FARMÁCIAS",
            capa,
        ),
        Spacer(1, 0.4 * cm),
        p(
            "(Trabalho 2 de Sistemas Distribuídos, Tema 5, Grupo V. "
            "Professor Gleison de Oliveira Medeiros)",
            capa_italico,
        ),
        Spacer(1, 4.2 * cm),
        p("Marabá-PA<br/>2026", capa),
        PageBreak(),
    ]


def abertura() -> list[Flowable]:
    nomes = ", ".join(AUTORES[:-1]) + f" e {AUTORES[-1]}."
    return [
        p(f"<b>Integrantes:</b> {nomes}", resumo),
        p(
            "<b>Resumo:</b> Este relatório apresenta os experimentos realizados na aplicação Web "
            "distribuída de comparação de preços de farmácias desenvolvida no Trabalho 2 da "
            "disciplina de Sistemas Distribuídos. A aplicação reúne um frontend em React, um backend "
            "em FastAPI e quatro serviços independentes de farmácias, integrados por REST/JSON e "
            "implantados em duas máquinas de provedores diferentes. Executaram-se os seis "
            "experimentos exigidos pelo enunciado, a partir de um cliente externo aos servidores, "
            "para medir o funcionamento normal, o efeito da latência, a indisponibilidade de um "
            "serviço, o Circuit Breaker, a carga simultânea e a recuperação após uma queda real. Com "
            "todas as farmácias disponíveis, a busca levou 229 ms, e a consulta paralela custou o "
            "tempo da farmácia mais lenta, e não a soma das quatro. Acima do timeout de 2 s, a busca "
            "terminou em 6,7 s com resultado parcial. O Circuit Breaker bloqueou 43 das 47 buscas "
            "feitas durante uma falha recorrente, que passaram de 6,7 s para 264 ms. Nenhuma das "
            "1.230 buscas com até 25 clientes simultâneos ficou incompleta. Após a parada real de "
            "uma das máquinas, o backend voltou a consultar o serviço 20,3 s depois de religado, sem "
            "ser reiniciado. Os experimentos também revelaram um defeito na classificação de erros, "
            "corrigido antes da execução final.",
            resumo,
        ),
        p(
            "<b>Palavras-chave:</b> sistemas distribuídos. tolerância a falhas. circuit breaker. "
            "latência. REST.",
            resumo,
        ),
    ]


def introducao() -> list[Flowable]:
    return [
        p("1 INTRODUÇÃO", secao),
        p(
            "A aplicação desenvolvida pelo grupo permite que o usuário pesquise um medicamento em "
            "uma página Web e receba os preços de quatro farmácias, Pague Menos, Extrafarma, "
            "Drogarias Pacheco e Drogaria Venancio, agrupados por produto e com o menor preço em "
            "destaque. Ela é a evolução do Trabalho 1, em que um agregador consultava serviços por "
            "sockets TCP. No Trabalho 2, o usuário acessa um frontend em React, que chama um backend "
            "em FastAPI, e o backend consulta em paralelo quatro serviços independentes por REST com "
            "JSON. Cada serviço mantém o próprio catálogo, coletado dos sites das farmácias, e "
            "permite simular atrasos e indisponibilidade."
        ),
        p(
            "A distribuição dos componentes traz os problemas típicos de um sistema distribuído: "
            "serviços lentos, serviços fora do ar e conexões interrompidas (COULOURIS et al., 2013). "
            "Para que a falha de uma farmácia não comprometa a busca inteira, o backend aplica "
            "timeout, novas tentativas (retry), Circuit Breaker (NYGARD, 2018, FOWLER, 2014), "
            "resultados parciais e registro de falhas. Este relatório corresponde ao entregável 4 "
            "do enunciado (MEDEIROS, 2026) e descreve os experimentos, as tabelas, os gráficos e a "
            "análise dos resultados. A arquitetura, os endpoints e os formatos de mensagem estão na "
            "documentação técnica do grupo."
        ),
    ]


def objetivos() -> list[Flowable]:
    return [
        p("2 OBJETIVOS", secao),
        p(
            "O objetivo é avaliar, com medidas obtidas na aplicação publicada, se os mecanismos de "
            "tolerância a falhas mantêm a aplicação funcionando quando parte dos serviços falha, e "
            "qual o custo de cada mecanismo no tempo de resposta. Seis questões orientam o "
            "trabalho, uma por experimento obrigatório: (Q1) qual o tempo de resposta em "
            "funcionamento normal e quanto a consulta paralela economiza? (Q2) como os atrasos nos "
            "serviços afetam a busca, e o timeout impede a espera indefinida? (Q3) a falha de um "
            "serviço preserva os demais, gera resultado parcial e fica registrada? (Q4) o Circuit "
            "Breaker abre, bloqueia, testa e fecha como projetado? (Q5) como o backend se comporta "
            "com vários clientes simultâneos? (Q6) a aplicação volta a consultar um serviço "
            "restabelecido sem ser reiniciada?"
        ),
    ]


def metodologia() -> list[Flowable]:
    return [
        p("3 AMBIENTE E METODOLOGIA", secao),
        p("3.1 Ambiente de execução", subsecao),
        p(
            "A aplicação foi implantada com o Dokploy em duas máquinas de provedores diferentes, "
            "conforme o Quadro 1. Cada máquina tem o próprio PostgreSQL e o próprio Redis, e as duas "
            "só se comunicam pelas chamadas HTTPS do backend."
        ),
        tabela(
            "Quadro",
            1,
            "Ambiente dos experimentos",
            [
                ["Item", "Descrição"],
                ["Máquina 1 (Hostinger, VPS)", "frontend, backend, Pague Menos e Extrafarma"],
                [
                    "Máquina 2 (Microsoft Azure, VM B2ats v2, 2 vCPUs, 1 GB)",
                    "Drogarias Pacheco e Drogaria Venancio",
                ],
                [
                    "Cliente",
                    "computador de um integrante do grupo, fora das duas máquinas, acessando "
                    "https://agregador.blipe.cloud pela Internet",
                ],
                ["Data", "13 de dezembro de 2026"],
                [
                    "Dados",
                    "catálogos coletados dos sites das farmácias e gravados nos bancos de cada máquina",
                ],
            ],
            [2, 3],
        ),
        p(
            "O backend acessa as farmácias da máquina 1 pela rede interna e as da máquina 2 por "
            "HTTPS, pela Internet. Essa diferença aparece em todos os resultados: as farmácias "
            "locais respondem em cerca de 5 ms e as remotas em cerca de 190 ms."
        ),
        p("3.2 Política de tolerância a falhas", subsecao),
        p(
            "Todos os experimentos usaram a mesma política no backend, apresentada no Quadro 2. As "
            "novas tentativas só ocorrem em falhas que podem passar sozinhas, isto é, timeout, erro "
            "de conexão e respostas HTTP 5xx ou 429. Um serviço que nunca responde prende a busca "
            "por no máximo 3 × 2 s + 0,2 s + 0,4 s = 6,6 s."
        ),
        tabela(
            "Quadro",
            2,
            "Parâmetros de tolerância a falhas",
            [
                ["Parâmetro", "Valor", "Justificativa"],
                [
                    "Timeout por tentativa",
                    "2 s",
                    "dez vezes o tempo de rede até a máquina 2, sem prender o usuário",
                ],
                [
                    "Tentativas por farmácia",
                    "até 3, só em falhas temporárias",
                    "absorve falhas passageiras sem tentativas infinitas",
                ],
                [
                    "Intervalo entre tentativas",
                    "0,2 s e depois 0,4 s",
                    "espera crescente entre as tentativas",
                ],
                [
                    "Abertura do circuito",
                    "5 falhas seguidas",
                    "cada tentativa conta, então abre na segunda busca a um serviço fora do ar",
                ],
                [
                    "Tempo com o circuito aberto",
                    "15 s, depois uma chamada de teste",
                    "equilibra a carga sobre o serviço em falha e a demora para voltar a usá-lo",
                ],
            ],
            [2.2, 2, 3.6],
            "Fonte: elaborado pelos autores com base na configuração do backend.",
        ),
        p("3.3 Procedimento e medidas", subsecao),
        p(
            f"Os experimentos foram executados pelo roteiro {c('experimentos/remoto.py')}, que usa "
            "a aplicação como um cliente qualquer. Ele faz as buscas pela API pública, ativa e "
            "desativa as falhas simuladas pela API de administração dos serviços e lê o estado dos "
            "circuitos e o registro de falhas pelos endpoints do backend. As falhas foram simuladas "
            "pelos próprios serviços, exceto no experimento 6, em que o contêiner foi de fato "
            "parado. Durante a execução ninguém usou a aplicação, para não alterar o estado dos "
            "circuitos. Nos experimentos 2 a 6, a farmácia que sofreu a falha foi a Drogaria "
            "Venancio, da máquina 2, e o termo pesquisado foi dorflex. O Quadro 3 descreve as "
            "medidas coletadas em cada busca."
        ),
        tabela(
            "Quadro",
            3,
            "Medidas coletadas em cada busca",
            [
                ["Medida", "Onde é medida"],
                ["Tempo do cliente", "do envio da requisição à resposta completa, no cliente"],
                [
                    "Tempo do backend",
                    "da chegada da busca à resposta consolidada, informado pelo backend",
                ],
                [
                    "Tempo de cada farmácia",
                    "duração da chamada do backend ao serviço, com as tentativas",
                ],
                [
                    "Situação de cada farmácia",
                    "sucesso, timeout, erro de conexão, erro HTTP ou circuito aberto",
                ],
                ["Tentativas e estado do circuito", "por farmácia, em cada busca"],
                ["Produtos", "total de produtos e produtos encontrados em duas ou mais farmácias"],
            ],
            [2, 3.5],
        ),
        p(
            "As tabelas apresentam a média, o intervalo de confiança de 95% da média (IC 95%), a "
            "mediana, o percentil 95 (P95) e o desvio-padrão. Os dados brutos, as tabelas completas "
            f"e os gráficos estão em {c('resultados/trabalho2-remoto/')} no repositório do grupo."
        ),
    ]


def experimento_1() -> list[Flowable]:
    return [
        p("4 RESULTADOS DOS EXPERIMENTOS", secao),
        p("4.1 Experimento 1: funcionamento normal", subsecao),
        p(
            "Foram feitas 40 buscas seguidas com as quatro farmácias disponíveis, alternando os nove "
            "termos que as farmácias coletam. Depois, mais 5 buscas com 6 s de pausa entre elas. "
            "Essa pausa é maior que o tempo em que o backend mantém uma conexão ociosa (5 s), de "
            "modo que cada uma dessas buscas abre conexões novas. As 40 buscas foram completas. A "
            "Tabela 1 e a Figura 1 mostram os tempos, e a Tabela 2 mostra o custo de abrir uma "
            "conexão nova."
        ),
        tabela(
            "Tabela",
            1,
            "Tempos em funcionamento normal (40 buscas)",
            [
                ["Medida", "Média (ms)", "IC 95%", "Mediana", "P95", "Produtos por busca"],
                ["Pague Menos (máquina 1)", "5,7", "0,4", "5,4", "8,0", "13,3"],
                ["Extrafarma (máquina 1)", "5,1", "0,3", "5,0", "6,6", "12,5"],
                ["Drogarias Pacheco (máquina 2)", "188,8", "0,3", "188,8", "190,4", "17,9"],
                ["Drogaria Venancio (máquina 2)", "189,2", "0,3", "189,1", "191,0", "10,1"],
                [
                    "<b>Soma dos serviços</b> (consulta em sequência)",
                    "388,8",
                    "0,9",
                    "388,7",
                    "394,4",
                    "",
                ],
                [
                    "<b>Backend</b> (consulta paralela e consolidação)",
                    "191,7",
                    "0,4",
                    "191,6",
                    "193,9",
                    "",
                ],
                ["<b>Cliente</b> (ponta a ponta)", "228,8", "2,2", "226,9", "232,5", ""],
            ],
            [3.4, 1.1, 0.9, 1, 1, 1.3],
        ),
        figura(1, "Tempo de cada serviço e da consulta completa", "exp1_tempos.png", 14),
        tabela(
            "Tabela",
            2,
            "Tempo por farmácia com conexão reaproveitada e com conexão nova",
            [
                ["Farmácia", "Conexão reaproveitada (ms)", "Conexão nova (ms)"],
                ["Pague Menos", "5,7", "16,2"],
                ["Extrafarma", "5,1", "13,9"],
                ["Drogarias Pacheco", "188,8", "582,9"],
                ["Drogaria Venancio", "189,2", "582,9"],
            ],
            [2, 2, 2],
        ),
        p(
            "O tempo das farmácias é dominado pela rede, e não pelo processamento. Os quatro "
            "serviços usam o mesmo código e respondem a partir do próprio banco, mas as farmácias "
            "da máquina 2 levam mais de 30 vezes mais que as da máquina 1, porque a chamada "
            "atravessa a Internet. A diferença de 37 ms entre o tempo do cliente e o do backend "
            "corresponde ao trajeto do cliente até a máquina 1."
        ),
        p(
            "O backend levou 192 ms, praticamente o tempo da farmácia mais lenta (189 ms), e a "
            "consolidação custou cerca de 3 ms. Se as quatro consultas fossem feitas em sequência, "
            "somariam 389 ms. O ganho da consulta paralela foi de duas vezes neste ambiente e seria "
            "maior se as quatro farmácias estivessem igualmente distantes. Abrir uma conexão HTTPS "
            "nova com a máquina 2 custou 583 ms, cerca de três idas e voltas na rede, por causa do "
            "estabelecimento da conexão TCP e da negociação TLS. Reaproveitar as conexões entre "
            "buscas economiza quase 400 ms por farmácia remota."
        ),
        p(
            "Quanto à quantidade de resultados, as buscas retornaram de 8 produtos (loratadina "
            "10mg) a 36 produtos (omeprazol 20mg). A maior parte deles foi encontrada em mais de uma "
            "farmácia, o que permite comparar os preços. Na busca por dipirona 500mg, por exemplo, "
            "26 dos 35 produtos apareceram em duas ou mais farmácias."
        ),
    ]


def experimento_2() -> list[Flowable]:
    linhas = [
        [
            "Atraso em",
            "Atraso (ms)",
            "Tempo médio (ms)",
            "IC 95%",
            "P95",
            "Completas, parciais, indisponíveis",
            "Tentativas",
            "Produtos",
        ],
        ["um serviço", "0", "237,3", "15,9", "259,4", "5, 0, 0", "1", "33"],
        ["um serviço", "200", "462,3", "5,1", "469,4", "5, 0, 0", "1", "33"],
        ["um serviço", "500", "764,0", "7,7", "773,7", "5, 0, 0", "1", "33"],
        ["um serviço", "1.000", "1.260,8", "4,2", "1.266,6", "5, 0, 0", "1", "33"],
        ["um serviço", "1.500", "1.786,0", "55,8", "1.865,4", "5, 0, 0", "1", "33"],
        ["um serviço", "2.500", "6.679,7", "4,2", "6.684,8", "0, 5, 0", "3", "30"],
        ["todos", "0", "243,3", "26,6", "274,1", "5, 0, 0", "1", "33"],
        ["todos", "200", "472,7", "33,1", "520,4", "5, 0, 0", "1", "33"],
        ["todos", "500", "764,8", "5,9", "772,3", "5, 0, 0", "1", "33"],
        ["todos", "1.000", "1.283,5", "40,2", "1.335,2", "5, 0, 0", "1", "33"],
        ["todos", "1.500", "1.783,3", "40,7", "1.830,7", "5, 0, 0", "1", "33"],
        ["todos", "2.500", "6.654,2", "20,2", "6.682,7", "0, 0, 5", "3", "0"],
    ]
    return [
        p("4.2 Experimento 2: latência da rede", subsecao),
        p(
            "Aplicaram-se atrasos de 0, 200, 500, 1.000, 1.500 e 2.500 ms, primeiro só na Drogaria "
            "Venancio e depois nas quatro farmácias ao mesmo tempo, com 5 buscas por combinação. A "
            "contagem do circuito foi zerada antes de cada busca, para isolar o efeito do timeout "
            "e do retry. A coluna de tentativas se refere à Drogaria Venancio. Os resultados estão "
            "na Tabela 3 e na Figura 2."
        ),
        tabela(
            "Tabela",
            3,
            "Efeito do atraso artificial no tempo da busca (5 buscas por linha)",
            linhas,
            [1.4, 1, 1.2, 0.8, 1, 1.7, 1, 0.9],
        ),
        figura(2, "Efeito da latência no tempo de resposta", "exp2_latencia.png", 14),
        p(
            "Abaixo do timeout, o tempo da busca cresceu na mesma medida do atraso. Com 1.000 ms de "
            "atraso, a busca levou 1.024 ms a mais que sem atraso. Atrasar uma farmácia ou as "
            "quatro resultou praticamente no mesmo tempo, porque as consultas são paralelas e a "
            "busca espera apenas a mais lenta. Em sequência, o atraso de todas se somaria quatro "
            "vezes, como mostra a linha tracejada da Figura 2, e com 500 ms a busca já passaria de "
            "2 s. O atraso simulado se soma aos 190 ms de rede da máquina 2, de modo que as "
            "farmácias remotas suportam até cerca de 1,8 s de atraso antes de estourar o timeout."
        ),
        p(
            "Acima do timeout, com 2.500 ms de atraso, o backend não esperou indefinidamente. Ele "
            "fez as três tentativas e desistiu em 6,7 s, o que corresponde a 3 × 2 s mais 0,6 s de "
            "intervalos. A busca chegou ao usuário com as outras três farmácias (30 dos 33 "
            "produtos), e a página informou que a Drogaria Venancio não respondeu. Com as quatro "
            "farmácias acima do timeout, a busca terminou como indisponível, sem produtos, e a "
            "página exibiu uma mensagem em vez de continuar carregando. O experimento também mostra "
            "o custo do retry: repetir uma chamada que estourou o timeout triplica a espera. Isso "
            "compensa quando o serviço volta a responder, mas não adianta contra um serviço apenas "
            "lento. O Circuit Breaker, avaliado no experimento 4, limita esse custo às primeiras "
            "buscas."
        ),
    ]


def experimento_3() -> list[Flowable]:
    return [
        p("4.3 Experimento 3: serviço indisponível", subsecao),
        p(
            "Foram feitas 5 buscas com todas as farmácias disponíveis e 5 com a Drogaria Venancio "
            "respondendo HTTP 503, que representa a indisponibilidade simulada. Ao final, o registro "
            "de falhas do backend foi consultado para verificar se cada falha foi registrada. Os "
            "resultados estão na Tabela 4 e na Figura 3."
        ),
        tabela(
            "Tabela",
            4,
            "Busca com um serviço indisponível",
            [
                [
                    "Situação da Venancio",
                    "Buscas",
                    "Parciais",
                    "Outras farmácias com sucesso (de 3)",
                    "Tempo médio (ms)",
                    "IC 95%",
                    "Tentativas",
                    "Falha registrada",
                ],
                ["todas disponíveis", "5", "0 de 5", "3,00", "249,2", "29,6", "1", "0 de 5"],
                ["indisponível (HTTP 503)", "5", "5 de 5", "3,00", "1.235,6", "6,4", "3", "5 de 5"],
            ],
            [1.9, 0.8, 0.9, 1.5, 1.1, 0.8, 1, 1],
        ),
        figura(3, "Busca com um serviço indisponível", "exp3_indisponibilidade.png", 14),
        p(
            "A aplicação continuou funcionando em todas as buscas. Os usuários receberam os preços "
            "das outras três farmácias, que responderam normalmente, e a falha de um serviço não "
            f"interrompeu a busca. O backend classificou o 503 como {c('erro_http')}, uma falha "
            "temporária, e por isso fez três tentativas. A busca levou 1,2 s porque o 503 chega "
            "rápido: são três idas à máquina 2, de cerca de 190 ms cada, mais 0,6 s de intervalos. "
            "Esse tempo é bem menor que os 6,7 s de um serviço que não responde, e o usuário fica "
            "sabendo qual farmácia faltou. As 5 falhas apareceram no registro do backend, com a "
            "farmácia, o horário, o tempo, a situação, o número de tentativas e o estado do "
            "circuito."
        ),
    ]


def experimento_4() -> list[Flowable]:
    return [
        p("4.4 Experimento 4: falhas recorrentes e Circuit Breaker", subsecao),
        p(
            "O roteiro fez uma busca a cada 0,5 s durante 65 s, sempre esperando a anterior "
            "terminar. Entre 5 s e 40 s, a Drogaria Venancio passou a responder com 6 s de atraso, "
            "o triplo do timeout. A Tabela 5 resume o experimento, a Tabela 6 lista as transições "
            "do circuito e a Figura 4 mostra o tempo de cada busca."
        ),
        tabela(
            "Tabela",
            5,
            "Resumo do experimento com falhas recorrentes",
            [
                ["Medida", "Valor"],
                ["Buscas no experimento", "107"],
                ["Buscas na fase de falha", "47"],
                ["Buscas em que o circuito bloqueou a chamada", "43"],
                ["Chamadas HTTP à Venancio durante a falha", "7"],
                [
                    "Tempo das buscas na falha: média, mediana e pior caso",
                    "544 ms, 264 ms e 6.686 ms",
                ],
                ["Abertura do circuito", "11,7 s após o início da falha"],
                ["Fechamento do circuito", "9,6 s após o fim da falha"],
            ],
            [3, 2],
        ),
        tabela(
            "Tabela",
            6,
            "Transições do circuito da Drogaria Venancio",
            [
                ["Instante (s)", "Transição", "Motivo"],
                ["16,7", "fechado para aberto", "5 falhas seguidas"],
                ["31,8", "aberto para meio aberto", "15 s se passaram"],
                ["33,8", "meio aberto para aberto", "a chamada de teste estourou o timeout"],
                ["49,0", "aberto para meio aberto", "15 s se passaram"],
                ["49,6", "meio aberto para fechado", "a Venancio voltou a responder"],
            ],
            [1, 2, 3],
            "Fonte: elaborado pelos autores com base no registro de falhas do backend.",
        ),
        figura(
            4, "Tempo das buscas e estados do circuito durante a falha", "exp4_circuit_breaker.png"
        ),
        p(
            "A primeira busca da fase de falha levou 6,7 s, com três timeouts. A segunda fez mais "
            "duas tentativas e, com a quinta falha seguida, o circuito abriu no meio dela, que "
            "levou 4,3 s. A abertura ocorreu 11,7 s após o início da falha porque o circuito conta "
            "chamadas, e não buscas, e o roteiro fazia uma busca de cada vez. Com mais usuários "
            "buscando ao mesmo tempo, as cinco falhas aconteceriam antes."
        ),
        p(
            "Com o circuito aberto, o backend deixou de chamar a Venancio, e as 43 buscas seguintes "
            "responderam em cerca de 260 ms com as outras três farmácias. Durante os 35 s de falha, "
            "o serviço recebeu apenas 7 chamadas. Sem o circuito, cada busca faria três chamadas e "
            "levaria 6,7 s, como no experimento 2. A cada 15 s, o circuito passou a meio aberto e "
            "liberou uma única chamada de teste. Em 31,8 s a falha ainda estava ativa, o teste "
            "estourou o timeout, aquela busca levou 2,1 s e o circuito voltou a abrir. A falha "
            "terminou em 40 s e o teste seguinte, em 49,0 s, teve sucesso. O circuito fechou e as "
            "buscas voltaram a ser completas. Os 9,6 s entre o fim da falha e o fechamento são a "
            "espera pelo próximo teste, que pode chegar a 15 s e é o preço de não insistir em um "
            "serviço que está falhando."
        ),
    ]


def experimento_5() -> list[Flowable]:
    linhas = [
        [
            "Série",
            "Clientes",
            "Buscas",
            "Vazão (buscas/s)",
            "Latência média (ms)",
            "P95 (ms)",
            "Máximo (ms)",
            "Incompletas",
        ],
        ["normais", "1", "15", "4,2 ± 0,3", "238,4", "316,8", "316,8", "0"],
        ["normais", "5", "75", "18,0 ± 10,4", "263,1", "452,4", "949,6", "0"],
        ["normais", "10", "150", "36,3 ± 18,1", "255,4", "285,0", "811,0", "0"],
        ["normais", "25", "375", "74,2 ± 33,1", "302,7", "464,3", "1.120,0", "0"],
        ["um lento", "1", "15", "1,2 ± 0,1", "806,6", "917,7", "917,7", "0"],
        ["um lento", "5", "75", "5,8 ± 0,3", "815,1", "1.247,3", "1.304,2", "0"],
        ["um lento", "10", "150", "11,4 ± 1,7", "810,6", "1.131,5", "1.293,6", "0"],
        ["um lento", "25", "375", "26,4 ± 7,1", "886,4", "1.434,1", "2.082,4", "0"],
    ]
    return [
        p("4.5 Experimento 5: múltiplas requisições simultâneas", subsecao),
        p(
            "Grupos de 1, 5, 10 e 25 clientes começaram juntos, e cada cliente fez 5 buscas em "
            "sequência. Cada nível foi repetido em 3 rodadas, em duas séries: com as farmácias "
            "normais e com a Drogaria Venancio 500 ms mais lenta. O máximo foi de 25 clientes "
            "porque a máquina 1 também hospeda outras aplicações. Os resultados estão na Tabela 7 "
            "e na Figura 5. A vazão é a média entre rodadas, com o IC 95%."
        ),
        tabela(
            "Tabela",
            7,
            "Busca com clientes simultâneos",
            linhas,
            [1.1, 0.9, 0.8, 1.4, 1.2, 1, 1.1, 1.1],
        ),
        figura(5, "Vazão e latência com clientes simultâneos", "exp5_concorrencia.png"),
        p(
            "Nenhuma das 1.230 buscas ficou incompleta. De 1 para 25 clientes, a vazão subiu de 4,2 "
            "para 74,2 buscas/s, enquanto a latência média subiu apenas 27%, de 238 para 303 ms. "
            "Como cada cliente espera uma busca terminar antes de fazer a próxima, a vazão máxima é "
            "o número de clientes dividido pela latência, conforme a lei de Little (LITTLE, 1961). "
            "Com 25 clientes e 303 ms, isso dá 82 buscas/s, perto das 74 medidas. Com o serviço "
            "lento, dá 25 ÷ 0,886 s = 28 buscas/s, perto das 26,4 medidas. Portanto, a vazão foi "
            "limitada pela latência das buscas, e o backend não chegou a saturar com 25 clientes."
        ),
        p(
            "Com a Venancio 500 ms mais lenta, a latência de todas as buscas subiu cerca de 570 ms "
            "e a vazão caiu para um terço. Cada busca espera a farmácia mais lenta, e 500 ms está "
            "abaixo do timeout, então nenhum mecanismo de falha atua. É o caso em que a degradação "
            "é aceita em troca de mostrar os preços de todas as farmácias. Os intervalos de "
            "confiança da vazão são largos porque há só 3 rodadas por nível e o cliente acessa a "
            "aplicação pela Internet, mas as médias seguem a tendência prevista pela lei de Little."
        ),
    ]


def experimento_6() -> list[Flowable]:
    return [
        p("4.6 Experimento 6: recuperação do serviço", subsecao),
        p(
            "O roteiro fez uma busca a cada 0,5 s durante todo o experimento. Com as buscas em "
            f"andamento, um integrante parou no Dokploy o contêiner {c('farmacias-azure')}, que "
            "executa as duas farmácias da máquina 2, Drogarias Pacheco e Drogaria Venancio. Cerca "
            "de 90 s depois, o mesmo integrante religou o contêiner. O backend e as farmácias da "
            "máquina 1 não foram tocados. A Tabela 8 apresenta os marcos da queda e da recuperação, "
            "a Tabela 9 as medidas durante a queda e a Figura 6 o tempo de cada busca."
        ),
        tabela(
            "Tabela",
            8,
            "Marcos da queda e da recuperação",
            [
                ["Marco", "Instante"],
                ["Contêiner parado (primeira busca com falha)", "12,5 s"],
                ["Circuito abriu", "14,5 s"],
                ["Contêiner religado", "105,0 s"],
                ["Primeira resposta da Venancio", "125,4 s"],
                ["Circuito fechou", "126,2 s"],
                ["<b>Recuperação após religar</b>", "<b>20,3 s</b>"],
            ],
            [3, 1.5],
        ),
        tabela(
            "Tabela",
            9,
            "Comportamento da aplicação durante a queda",
            [
                ["Medida", "Valor"],
                [
                    "Buscas durante a queda",
                    "176, todas parciais (21 produtos, contra 33 com tudo no ar)",
                ],
                ["Pague Menos e Extrafarma durante a queda", "sucesso nas 176 buscas"],
                ["Tempo médio das buscas com o circuito aberto", "103 ms"],
                ["Chamadas de teste com falha", "6, uma a cada 15 s"],
                ["Backend reiniciado", "não"],
            ],
            [2.5, 3],
        ),
        figura(
            6,
            "Queda e recuperação do serviço sem reiniciar o backend",
            "exp6_recuperacao.png",
            14.5,
        ),
        p(
            "Esta foi a única falha real dos experimentos. Com o contêiner parado, o proxy da "
            "máquina 2 responde HTTP 404 no lugar do serviço, e o backend classifica esse 404 como "
            "serviço fora do ar, porque a resposta não vem da farmácia. O circuito abriu 2 s depois "
            "da queda. Durante a queda, as buscas ficaram mais rápidas que o normal, 103 ms contra "
            "cerca de 260 ms, porque, com os circuitos das duas farmácias remotas abertos, o "
            "backend respondeu só com as da máquina 1, sem esperar a rede até a máquina 2. A página "
            "mostrou os preços da Pague Menos e da Extrafarma e avisou que as outras duas não "
            "responderam. A cada 15 s, uma única chamada de teste custou cerca de 0,7 s a uma "
            "busca, o que aparece como picos na Figura 6."
        ),
        p(
            "O contêiner foi religado em 105,0 s. O teste de 109,5 s ainda falhou, porque o serviço "
            "estava subindo, e o de 125,5 s teve sucesso, fechando o circuito em 126,2 s. Os 20,3 s "
            "de recuperação somam, portanto, o tempo de subida do contêiner e a espera até o "
            "próximo teste. O backend voltou a consultar o serviço sozinho, sem reinício e sem "
            "intervenção, o que atende ao objetivo do experimento."
        ),
        p(
            "Na primeira execução deste experimento, o circuito nunca abriu. Nas 837 buscas feitas "
            "com o contêiner parado, o backend chamou a Venancio todas as vezes, porque tratava o "
            "404 do proxy como recusa do próprio serviço, um tipo de falha que não conta para o "
            "circuito. O backend passou a diferenciar os dois casos pelo corpo da resposta, e o "
            "experimento foi repetido. Os resultados apresentados são da segunda execução. A falha "
            "simulada pela API não revelava esse defeito, que só apareceu com a parada real do "
            "contêiner."
        ),
    ]


def comparacao() -> list[Flowable]:
    return [
        p("5 COMPARAÇÃO DOS TEMPOS DE RESPOSTA", secao),
        p(
            "A Tabela 10 reúne os tempos de resposta medidos nas diferentes situações dos seis "
            "experimentos."
        ),
        tabela(
            "Tabela",
            10,
            "Tempo da busca em cada situação",
            [
                ["Situação", "Tempo da busca", "Resultado", "Exp."],
                ["Todas as farmácias disponíveis", "229 ms", "completo", "1"],
                [
                    "Mesmas consultas feitas em sequência, no backend",
                    "389 ms, contra 192 ms em paralelo",
                    "completo",
                    "1",
                ],
                [
                    "Primeira busca após 5 s sem uso (conexão nova com a máquina 2)",
                    "394 ms a mais por farmácia remota",
                    "completo",
                    "1",
                ],
                ["Uma farmácia 500 ms mais lenta", "764 ms", "completo", "2"],
                ["Uma farmácia 1,5 s mais lenta", "1.786 ms", "completo", "2"],
                ["Uma farmácia acima do timeout", "6.680 ms", "parcial", "2"],
                ["Todas as farmácias acima do timeout", "6.654 ms", "indisponível", "2"],
                ["Uma farmácia respondendo HTTP 503", "1.236 ms", "parcial", "3"],
                ["Farmácia em falha com o circuito aberto", "264 ms (mediana)", "parcial", "4"],
                ["Máquina 2 fora do ar, circuitos abertos", "103 ms", "parcial", "6"],
                ["25 clientes simultâneos", "303 ms", "completo", "5"],
                ["25 clientes, uma farmácia 500 ms mais lenta", "886 ms", "completo", "5"],
            ],
            [3.6, 2.4, 1.2, 0.6],
        ),
        p(
            "O tempo de uma busca é o tempo da farmácia mais lenta que o backend espera. O timeout "
            "limita essa espera a 6,6 s, e o circuito aberto a elimina. Os piores tempos ocorrem "
            "com serviços que não respondem enquanto o circuito ainda está fechado. Os melhores "
            "ocorrem com o circuito aberto, porque a farmácia com problema deixa de ser consultada."
        ),
    ]


def situacoes_de_falha() -> list[Flowable]:
    return [
        p("6 ANÁLISE DAS SITUAÇÕES DE FALHA", secao),
        p(
            "O Quadro 4 relaciona cada situação de falha observada com a forma como o backend a "
            "detecta, se há nova tentativa, se ela conta para o circuito, o que o usuário vê na "
            "página e o tempo da busca."
        ),
        tabela(
            "Quadro",
            4,
            "Tratamento de cada situação de falha",
            [
                [
                    "Situação",
                    "Detecção",
                    "Nova tentativa",
                    "Conta para o circuito",
                    "O que o usuário vê",
                    "Tempo da busca",
                ],
                [
                    "Serviço lento, abaixo do timeout",
                    "não é falha",
                    "não",
                    "não",
                    "resultado completo, mais lento",
                    "atraso mais o tempo normal",
                ],
                [
                    "Serviço lento, acima do timeout",
                    c("timeout", 8),
                    "sim, até 3",
                    "sim",
                    '"Resultado parcial" e a farmácia com "tempo esgotado"',
                    "até 6,6 s",
                ],
                [
                    "Serviço responde 5xx",
                    c("erro_http", 8),
                    "sim, até 3",
                    "sim",
                    '"Resultado parcial" e a farmácia com "erro no serviço"',
                    "cerca de 1,2 s",
                ],
                [
                    "Contêiner parado (proxy responde 404)",
                    c("erro_http", 8),
                    "sim, até 3",
                    "sim",
                    '"Resultado parcial" e a farmácia com "erro no serviço"',
                    "cerca de 1,3 s",
                ],
                [
                    "Falhas seguidas",
                    "5 falhas seguidas",
                    "não, o serviço não é chamado",
                    "não se aplica",
                    '"Resultado parcial" e a farmácia com "chamadas suspensas (circuito aberto)"',
                    "normal ou menor",
                ],
                [
                    "Todas as farmácias falham",
                    "nenhuma resposta",
                    "sim, até 3",
                    "sim",
                    '"Nenhuma farmácia respondeu. Tente novamente em instantes."',
                    "até 6,6 s",
                ],
            ],
            [1.9, 1.3, 1.2, 1.1, 2.4, 1.2],
            "Fonte: elaborado pelos autores com base nos experimentos e nas mensagens da página.",
        ),
        p(
            "Em nenhum experimento a falha de uma farmácia impediu as outras de responder. A busca "
            "retornou os dados disponíveis e indicou qual farmácia faltou e por quê. Todas as falhas "
            "ficaram no registro do backend, com a farmácia, o horário, o tempo, o tipo de erro, as "
            "tentativas e o estado do circuito."
        ),
    ]


def discussao() -> list[Flowable]:
    return [
        p("7 DISCUSSÃO DOS MECANISMOS DE RECUPERAÇÃO", secao),
        p(
            "O timeout é o mecanismo que garante que a busca termina. O valor de 2 s deixa uma "
            "folga de dez vezes sobre os 190 ms de rede até a máquina 2 e ainda tolera atrasos de "
            "até 1,8 s, como mostrou o experimento 2. Um timeout menor tornaria o pior caso mais "
            "rápido, mas descartaria respostas apenas lentas. Um timeout maior aumentaria a espera "
            "do usuário quando o serviço não responde."
        ),
        p(
            "O retry resolve falhas passageiras, como uma conexão perdida ou um erro isolado, sem "
            "que o usuário perceba. Contra uma falha que persiste, porém, repetir custa tempo: a "
            "espera por um serviço lento triplicou (6,7 s) e o erro 503 ganhou cerca de 1 s. Esse "
            "custo foi limitado de três formas. O retry vale só para as falhas que podem passar "
            "sozinhas, há no máximo três tentativas com intervalo crescente, e os erros do próprio "
            "serviço, como uma requisição inválida, não são repetidos."
        ),
        p(
            "O Circuit Breaker complementa o retry. Depois de 5 falhas seguidas, o backend para de "
            "chamar o serviço, as buscas voltam a ser rápidas e o serviço com problema deixa de "
            "receber carga. Nos experimentos 4 e 6, as buscas com o circuito aberto foram tão "
            "rápidas quanto as normais, ou mais. A recuperação é automática: a cada 15 s, uma única "
            "chamada de teste verifica se o serviço voltou. O custo desse intervalo é que um "
            "serviço restabelecido pode esperar até 15 s para voltar a ser consultado, como os "
            "9,6 s observados no experimento 4. Um intervalo menor recuperaria mais rápido, mas "
            "testaria mais vezes um serviço ainda fora do ar."
        ),
        p(
            "Os resultados parciais são a parte da tolerância a falhas que o usuário percebe. Em "
            "vez de um erro, ele recebe os preços que foi possível obter e a indicação clara do que "
            "faltou. Quando todas as farmácias falham, recebe uma mensagem de indisponibilidade em "
            "vez de uma página que não termina de carregar. Por fim, o registro de falhas permitiu "
            "reconstruir as transições do circuito em cada experimento e diagnosticar o defeito do "
            "404 do proxy no experimento 6, já que os eventos mostravam a falha classificada como "
            "recusa e o circuito sempre fechado."
        ),
    ]


def consideracoes() -> list[Flowable]:
    return [
        p("8 CONSIDERAÇÕES FINAIS", secao),
        p(
            "Os experimentos mostraram que a distribuição tem custo e que a rede domina o tempo de "
            "resposta. As farmácias da máquina remota levam 190 ms, contra 5 ms das locais, com o "
            "mesmo código. Consultar em paralelo e reaproveitar conexões foram as decisões que mais "
            "pesaram no tempo normal da busca, que ficou em 229 ms para o usuário."
        ),
        p(
            "A falha de um componente não derrubou a aplicação. Em todos os experimentos, as "
            "farmácias saudáveis continuaram respondendo e o usuário recebeu os dados disponíveis, "
            "com a indicação do que faltou. Cada mecanismo resolve uma parte do problema. O timeout "
            "garante que a busca termina, o retry absorve falhas passageiras e o Circuit Breaker "
            "evita insistir em um serviço que já está falhando e detecta sozinho quando ele volta. "
            "Sozinho, o retry pioraria as falhas longas, mas, com o circuito, o custo fica restrito "
            "às primeiras buscas. Depois de uma queda real de cerca de 90 s, o backend voltou a "
            "consultar o serviço 20,3 s após ele ser religado, sem reinício."
        ),
        p(
            "Testar com falhas reais revelou um problema que a simulação escondia: o proxy da "
            "máquina parada respondia no lugar do serviço, e esse caso impedia o circuito de abrir. "
            "Os experimentos também deixaram claro que a tolerância a falhas envolve escolher entre "
            "rapidez e completude. Um serviço lento abaixo do timeout atrasa todas as buscas, e um "
            "serviço que volta espera até 15 s para ser usado de novo. Os valores adotados priorizam "
            "mostrar os preços de todas as farmácias sempre que possível, com espera máxima de 6,6 s."
        ),
        p(
            "Como limitações, o gerador de carga rodou em uma única máquina, ligada à aplicação "
            "pela Internet, e as variações dessa rede aparecem nos tempos do cliente e nos "
            "intervalos largos do experimento 5. A carga parou em 25 clientes, o que mostra que o "
            "backend não saturou nesse nível, mas não indica onde está o limite. Só o experimento 6 "
            "usou uma falha real, e as falhas simuladas não reproduzem perdas de pacotes nem "
            "conexões presas no meio do caminho. Os experimentos 2 e 3 usaram 5 buscas por "
            "condição, suficientes para os efeitos medidos, que foram grandes e estáveis, mas não "
            "para detectar diferenças pequenas. Testes com mais clientes, com falhas de rede reais "
            "e com mais repetições complementariam este trabalho."
        ),
    ]


def referencias() -> list[Flowable]:
    itens = [
        "COULOURIS, George et al. <b>Sistemas distribuídos</b>: conceitos e projeto. 5. ed. Porto "
        "Alegre: Bookman, 2013.",
        "FIELDING, Roy Thomas. <b>Architectural styles and the design of network-based software "
        "architectures</b>. 2000. Tese (Doutorado em Ciência da Informação e Computação), "
        "University of California, Irvine, 2000.",
        "FOWLER, Martin. <b>CircuitBreaker</b>. 6 mar. 2014. Disponível em: "
        "https://martinfowler.com/bliki/CircuitBreaker.html. Acesso em: 13 dez. 2026.",
        "LITTLE, John D. C. A proof for the queuing formula: L = λW. <b>Operations Research</b>, "
        "v. 9, n. 3, p. 383-387, 1961.",
        "MEDEIROS, Gleison de Oliveira. <b>Trabalho 2: Sistemas Distribuídos</b>. Desenvolvimento "
        "de uma aplicação Web distribuída com integração de serviços e tolerância a falhas. "
        "Marabá: UNIFESSPA, 2026.",
        "NYGARD, Michael T. <b>Release it!</b>: design and deploy production-ready software. 2. "
        "ed. Raleigh: Pragmatic Bookshelf, 2018.",
    ]
    return [CondPageBreak(4 * cm), p("REFERÊNCIAS", secao)] + [p(x, referencia) for x in itens]


def main() -> None:
    doc = SimpleDocTemplate(
        str(SAIDA),
        pagesize=A4,
        leftMargin=3 * cm,
        rightMargin=2 * cm,
        topMargin=2.5 * cm,
        bottomMargin=2.2 * cm,
        title=TITULO,
        author=", ".join(AUTORES),
        subject="Sistemas Distribuídos, UNIFESSPA",
    )
    historia: list[Flowable] = []
    for parte in (
        capa_do_trabalho,
        abertura,
        introducao,
        objetivos,
        metodologia,
        experimento_1,
        experimento_2,
        experimento_3,
        experimento_4,
        experimento_5,
        experimento_6,
        comparacao,
        situacoes_de_falha,
        discussao,
        consideracoes,
        referencias,
    ):
        historia += parte()
    doc.build(historia, onFirstPage=rodape, onLaterPages=rodape)
    print(SAIDA)


if __name__ == "__main__":
    main()
