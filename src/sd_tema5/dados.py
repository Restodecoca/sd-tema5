"""Catalogo simulado e configuracao das quatro farmacias do Tema 5.

Os dados sao deterministicos: a mesma configuracao gera sempre os mesmos
precos, o que torna os experimentos e os testes reproduziveis.  Cada farmacia
tem uma pequena variacao de preco por produto, de modo que nenhuma domine
todas as comparacoes.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from sd_tema5.banco import ProdutoSeed, criar_banco
from sd_tema5.normalizacao import normalizar


@dataclass(frozen=True, slots=True)
class ProdutoBase:
    """Produto canonico usado para gerar os catalogos das farmacias."""

    chave: str
    nome: str
    categoria: str
    preco_base_centavos: int
    estoque_base: int
    extra: bool = False
    """Item do catalogo ampliado: cada farmacia pode nao ter e pode estar sem estoque."""


@dataclass(frozen=True, slots=True)
class FarmaciaSeed:
    """Configuracao de uma farmacia simulada e seus produtos ausentes."""

    identificador: str
    nome: str
    fator_preco_percentual: int
    produtos_ausentes: tuple[str, ...] = ()


CATALOGO: tuple[ProdutoBase, ...] = (
    ProdutoBase("dipirona", "Dipirona Monoidratada 500mg 20cp", "medicamentos", 499, 40),
    ProdutoBase("paracetamol", "Paracetamol 750mg 20cp", "medicamentos", 899, 26),
    ProdutoBase("ibuprofeno", "Ibuprofeno 400mg 10cp", "medicamentos", 799, 21),
    ProdutoBase("omeprazol", "Omeprazol 20mg 28cp", "medicamentos", 1290, 22),
    ProdutoBase("loratadina", "Loratadina 10mg 12cp", "medicamentos", 1190, 19),
    ProdutoBase("vitamina_c", "Vitamina C 1g Efervescente 10cp", "saude", 1490, 14),
    ProdutoBase("soro", "Soro Fisiológico 0,9% 500ml", "saude", 690, 25),
    ProdutoBase("curativo", "Curativo Adesivo Transparente 40un", "saude", 790, 17),
    ProdutoBase("termometro", "Termômetro Digital", "saude", 2599, 6),
    ProdutoBase("alcool", "Álcool Etílico 70% 500ml", "higiene", 599, 17),
    ProdutoBase("sabonete", "Sabonete Glicerinado 90g", "higiene", 299, 35),
    ProdutoBase("shampoo", "Shampoo Anticaspa 400ml", "higiene", 1599, 9),
    ProdutoBase("pasta_dental", "Creme Dental 90g", "higiene", 399, 28),
    ProdutoBase("escova_dental", "Escova Dental Macia", "higiene", 790, 30),
    ProdutoBase("desodorante", "Desodorante Aerosol 150ml", "higiene", 1490, 23),
    ProdutoBase("protetor_solar", "Protetor Solar FPS 50 200ml", "higiene", 3990, 12),
    ProdutoBase("fralda", "Fralda Descartável Tam. M 30un", "higiene", 4999, 8),
)

# Catalogo ampliado: 100 itens x 10 marcas = 1000 produtos distintos, para que cada
# farmacia tenha cerca de mil registros. Nenhum nome comeca com um termo usado na demo,
# nos testes ou nos experimentos (dipirona, soro, protetor...), de modo que essas
# buscas continuam devolvendo exatamente os mesmos resultados do catalogo basico.
_ITENS_EXTRA: tuple[tuple[str, str, int, int], ...] = (
    # (nome, categoria, preco base em centavos, estoque base)
    ("Amoxicilina 500mg 21cp", "medicamentos", 2890, 12),
    ("Azitromicina 500mg 3cp", "medicamentos", 2490, 10),
    ("Cefalexina 500mg 8cp", "medicamentos", 2190, 9),
    ("Ciprofloxacino 500mg 14cp", "medicamentos", 2390, 8),
    ("Levofloxacino 500mg 7cp", "medicamentos", 3490, 6),
    ("Metronidazol 250mg 20cp", "medicamentos", 1090, 14),
    ("Fluconazol 150mg 2cp", "medicamentos", 1190, 12),
    ("Nistatina Suspensão Oral 50ml", "medicamentos", 1490, 8),
    ("Ivermectina 6mg 4cp", "medicamentos", 1590, 15),
    ("Albendazol 400mg 2cp", "medicamentos", 990, 18),
    ("Mebendazol 100mg 6cp", "medicamentos", 890, 16),
    ("Cetirizina 10mg 12cp", "medicamentos", 1390, 17),
    ("Desloratadina 5mg 10cp", "medicamentos", 2190, 11),
    ("Fexofenadina 120mg 10cp", "medicamentos", 2590, 9),
    ("Dexametasona 4mg 10cp", "medicamentos", 1290, 13),
    ("Prednisona 20mg 10cp", "medicamentos", 1190, 12),
    ("Prednisolona Solução 3mg/ml 60ml", "medicamentos", 2190, 7),
    ("Diclofenaco 50mg 20cp", "medicamentos", 1090, 20),
    ("Naproxeno 500mg 14cp", "medicamentos", 1890, 11),
    ("Cetoprofeno 100mg 20cp", "medicamentos", 1990, 8),
    ("Nimesulida 100mg 12cp", "medicamentos", 1290, 14),
    ("Loperamida 2mg 12cp", "medicamentos", 1090, 15),
    ("Simeticona 125mg 10cp", "medicamentos", 990, 22),
    ("Pantoprazol 40mg 14cp", "medicamentos", 1690, 10),
    ("Esomeprazol 40mg 14cp", "medicamentos", 2290, 9),
    ("Metformina 850mg 30cp", "medicamentos", 1190, 21),
    ("Glibenclamida 5mg 30cp", "medicamentos", 890, 14),
    ("Losartana 50mg 30cp", "medicamentos", 1290, 19),
    ("Enalapril 10mg 30cp", "medicamentos", 790, 17),
    ("Captopril 25mg 30cp", "medicamentos", 690, 16),
    ("Atenolol 50mg 30cp", "medicamentos", 990, 18),
    ("Propranolol 40mg 30cp", "medicamentos", 890, 15),
    ("Anlodipino 5mg 30cp", "medicamentos", 1090, 19),
    ("Hidroclorotiazida 25mg 30cp", "medicamentos", 590, 20),
    ("Furosemida 40mg 20cp", "medicamentos", 690, 17),
    ("Espironolactona 25mg 30cp", "medicamentos", 1490, 9),
    ("Sinvastatina 20mg 30cp", "medicamentos", 1190, 18),
    ("Atorvastatina 20mg 30cp", "medicamentos", 2490, 12),
    ("Fluoxetina 20mg 30cp", "medicamentos", 1490, 13),
    ("Sertralina 50mg 30cp", "medicamentos", 1990, 11),
    ("Amitriptilina 25mg 30cp", "medicamentos", 1290, 10),
    ("Clonazepam 2mg 30cp", "medicamentos", 1590, 6),
    ("Diazepam 10mg 30cp", "medicamentos", 1390, 6),
    ("Ambroxol Xarope 15mg/5ml 120ml", "medicamentos", 1790, 14),
    ("Acetilcisteína 600mg 16cp", "medicamentos", 2990, 7),
    ("Máscara Descartável Tripla 50un", "saude", 2990, 25),
    ("Luva de Procedimento Látex M 100un", "saude", 4990, 14),
    ("Seringa Descartável 5ml 10un", "saude", 1290, 20),
    ("Agulha Descartável 25x7 100un", "saude", 3490, 9),
    ("Gaze Estéril 13 Fios 10un", "saude", 590, 40),
    ("Atadura de Crepe 10cm", "saude", 390, 35),
    ("Esparadrapo Impermeável 10cm x 4,5m", "saude", 790, 30),
    ("Algodão Hidrófilo 500g", "saude", 1590, 18),
    ("Compressa Fria Gel Reutilizável", "saude", 1990, 10),
    ("Bolsa Térmica Água Quente", "saude", 2490, 8),
    ("Aparelho de Pressão Digital de Pulso", "saude", 14990, 4),
    ("Medidor de Glicose Kit", "saude", 12990, 5),
    ("Fitas para Glicemia 50un", "saude", 8990, 6),
    ("Lancetas Estéreis 100un", "saude", 3990, 10),
    ("Inalador Nebulizador Portátil", "saude", 18990, 3),
    ("Oxímetro de Dedo Digital", "saude", 9990, 4),
    ("Colágeno Hidrolisado 60cp", "saude", 4990, 9),
    ("Ômega 3 1000mg 60cps", "saude", 5490, 8),
    ("Multivitamínico A-Z 60cp", "saude", 4290, 11),
    ("Probiótico 10 Sachês", "saude", 7990, 6),
    ("Cálcio com D3 60cp", "saude", 3490, 10),
    ("Magnésio Dimalato 60cp", "saude", 3990, 8),
    ("Zinco Quelado 60cp", "saude", 2990, 12),
    ("Ferro Quelato 60cp", "saude", 3590, 9),
    ("Melatonina 0,21mg 60cp", "saude", 2490, 10),
    ("Condicionador Hidratante 400ml", "higiene", 1599, 12),
    ("Gel de Banho Neutro 250ml", "higiene", 1290, 15),
    ("Loção Hidratante Corporal 200ml", "higiene", 1990, 14),
    ("Fio Dental Encerado 50m", "higiene", 590, 32),
    ("Enxaguante Bucal Menta 500ml", "higiene", 1590, 16),
    ("Absorvente Noturno Abas 16un", "higiene", 1290, 22),
    ("Absorvente Diário Sem Abas 40un", "higiene", 890, 26),
    ("Lenço Umedecido Adulto 50un", "higiene", 1190, 18),
    ("Hastes Flexíveis de Algodão 150un", "higiene", 690, 30),
    ("Lâmina de Barbear Descartável 2un", "higiene", 590, 28),
    ("Espuma de Barbear 200ml", "higiene", 1690, 13),
    ("Pomada para Assaduras 45g", "higiene", 1890, 12),
    ("Papel Higiênico Folha Dupla 12un", "higiene", 2490, 20),
    ("Lenço de Papel Facial 100un", "higiene", 390, 34),
    ("Hidratante Labial 4g", "higiene", 890, 24),
    ("Repelente de Insetos Spray 100ml", "higiene", 2290, 11),
    ("Antisséptico Bucal Clorexidina 250ml", "higiene", 1190, 14),
    ("Pente Fino Antipiolho", "higiene", 1490, 9),
    ("Talco Antisséptico 100g", "higiene", 990, 17),
    ("Água Oxigenada 10 Volumes 100ml", "higiene", 490, 27),
    ("Lenço Umedecido Infantil 100un", "higiene", 1790, 15),
    ("Absorvente Interno Médio 8un", "higiene", 990, 19),
    ("Coletor Menstrual Tipo 2", "higiene", 4990, 6),
    ("Esponja de Banho Macia", "higiene", 690, 23),
    ("Touca Descartável 100un", "higiene", 1290, 12),
    ("Limpador de Língua Inox", "higiene", 1490, 10),
    ("Aparelho de Barbear 3 Lâminas 2un", "higiene", 1890, 14),
    ("Gel Fixador Forte 300g", "higiene", 1490, 12),
    ("Solução Nasal Hipertônica 30ml", "higiene", 2190, 11),
    ("Vaselina Sólida 30g", "higiene", 790, 19),
)

# Marcas ficticias e o ajuste percentual de preco de cada uma sobre o preco base.
_MARCAS: tuple[tuple[str, int], ...] = (
    ("Vitalis", 100),
    ("Pharmex", 108),
    ("Biosana", 92),
    ("Curaflex", 115),
    ("Medifar", 96),
    ("Sanavita", 104),
    ("Lumina", 120),
    ("Alvorada", 88),
    ("Prisma", 110),
    ("Nativa", 98),
)

CATALOGO_EXTRA: tuple[ProdutoBase, ...] = tuple(
    ProdutoBase(
        chave=f"x{indice:03d}_{marca.lower()}",
        nome=f"{nome} {marca}",
        categoria=categoria,
        preco_base_centavos=preco * ajuste // 100,
        estoque_base=estoque,
        extra=True,
    )
    for indice, (nome, categoria, preco, estoque) in enumerate(_ITENS_EXTRA)
    for marca, ajuste in _MARCAS
)

CATALOGO_COMPLETO: tuple[ProdutoBase, ...] = CATALOGO + CATALOGO_EXTRA
"""Catalogo basico (demo e testes) mais os mil itens extras: base dos bancos gerados."""

FARMACIAS: tuple[FarmaciaSeed, ...] = (
    FarmaciaSeed("a", "Farmácia Saúde", 100, ("shampoo", "termometro")),
    FarmaciaSeed("b", "Drogaria Popular", 97, ("curativo", "fralda")),
    FarmaciaSeed("c", "Farmácia Central", 103, ("sabonete", "ibuprofeno")),
    FarmaciaSeed("d", "Drogaria Bem-Estar", 99, ("desodorante", "pasta_dental")),
)

# Cesta usada na demonstracao e nos exemplos: termos de busca presentes nas
# quatro farmacias (nenhum deles consta em ``produtos_ausentes``).
CESTA_DEMO: tuple[str, ...] = ("dipirona", "paracetamol", "protetor", "escova")


def farmacia_por_identificador(identificador: str) -> FarmaciaSeed | None:
    """Busca uma farmacia pelo identificador curto (``a``..``d``)."""
    alvo = identificador.strip().casefold()
    return next((f for f in FARMACIAS if f.identificador == alvo), None)


def farmacia_por_nome(nome: str) -> FarmaciaSeed | None:
    """Busca uma farmacia pelo nome exibido, ignorando caixa e acentos."""
    alvo = normalizar(nome)
    return next(
        (
            farmacia
            for farmacia in FARMACIAS
            if normalizar(farmacia.nome) == alvo or farmacia.identificador == alvo
        ),
        None,
    )


def produtos_da_farmacia(farmacia: FarmaciaSeed) -> list[ProdutoSeed]:
    """Gera o catalogo deterministico de uma farmacia (cerca de mil produtos)."""
    indice_farmacia = FARMACIAS.index(farmacia)
    produtos: list[ProdutoSeed] = []
    for indice_produto, produto in enumerate(CATALOGO_COMPLETO):
        if produto.chave in farmacia.produtos_ausentes:
            continue
        # Cada farmacia deixa de vender cerca de 2% dos itens extras, sempre os mesmos.
        if produto.extra and (indice_produto * 7 + indice_farmacia * 13) % 50 == 0:
            continue
        # Variacao percentual de -12% a +12%, especifica por produto/farmacia.
        variacao = ((indice_produto * 17 + indice_farmacia * 29) % 25) - 12
        percentual = farmacia.fator_preco_percentual + variacao
        preco = max(50, produto.preco_base_centavos * percentual // 100)
        preco = preco // 10 * 10  # preco "de vitrine", multiplo de 10 centavos
        estoque = max(
            0,
            produto.estoque_base + ((indice_produto * 7 + indice_farmacia * 5) % 11) - 5,
        )
        # Cerca de 6% dos itens extras estao esgotados (testa o filtro de estoque).
        if produto.extra and (indice_produto * 11 + indice_farmacia * 3) % 17 == 0:
            estoque = 0
        produtos.append(
            ProdutoSeed(
                nome=produto.nome,
                categoria=produto.categoria,
                preco_centavos=preco,
                estoque=estoque,
            )
        )
    return produtos


def gerar_bancos(diretorio: Path, *, recriar: bool = True) -> dict[str, Path]:
    """Cria um banco SQLite para cada farmacia e devolve os caminhos por id."""
    diretorio.mkdir(parents=True, exist_ok=True)
    caminhos: dict[str, Path] = {}
    for farmacia in FARMACIAS:
        caminho = diretorio / f"farmacia_{farmacia.identificador}.db"
        criar_banco(
            caminho,
            produtos_da_farmacia(farmacia),
            farmacia_nome=farmacia.nome,
            recriar=recriar,
        )
        caminhos[farmacia.identificador] = caminho
    return caminhos


def produtos_por_chave() -> dict[str, ProdutoBase]:
    """Devolve o catalogo indexado pela chave curta do produto."""
    return {produto.chave: produto for produto in CATALOGO_COMPLETO}


def chaves_ausentes(farmacia: FarmaciaSeed) -> Sequence[str]:
    """Lista as chaves de produtos que a farmacia nao possui."""
    return farmacia.produtos_ausentes
