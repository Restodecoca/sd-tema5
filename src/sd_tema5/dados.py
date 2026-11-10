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


@dataclass(frozen=True, slots=True)
class FarmaciaSeed:
    """Configuracao de uma farmacia simulada e seus produtos ausentes."""

    identificador: str
    nome: str
    fator_preco_percentual: int
    produtos_ausentes: tuple[str, ...] = ()


CATALOGO: tuple[ProdutoBase, ...] = (
    ProdutoBase("arroz", "Arroz Branco Tipo 1 5kg", "alimentos", 2490, 18),
    ProdutoBase("arroz_integral", "Arroz Integral 1kg", "alimentos", 890, 11),
    ProdutoBase("feijao", "Feijão Carioca 1kg", "alimentos", 799, 24),
    ProdutoBase("leite", "Leite Integral 1L", "alimentos", 549, 30),
    ProdutoBase("cafe", "Café Torrado e Moído 500g", "alimentos", 1899, 14),
    ProdutoBase("acucar", "Açúcar Refinado 1kg", "alimentos", 459, 27),
    ProdutoBase("oleo", "Óleo de Soja 900ml", "alimentos", 699, 19),
    ProdutoBase("macarrao", "Macarrão Espaguete 500g", "alimentos", 459, 22),
    ProdutoBase("sabonete", "Sabonete Glicerinado 90g", "higiene", 299, 35),
    ProdutoBase("shampoo", "Shampoo Anticaspa 400ml", "higiene", 1599, 9),
    ProdutoBase("pasta_dental", "Creme Dental 90g", "higiene", 399, 28),
    ProdutoBase("dipirona", "Dipirona Monoidratada 500mg 20cp", "medicamentos", 499, 40),
    ProdutoBase("paracetamol", "Paracetamol 750mg 20cp", "medicamentos", 899, 26),
    ProdutoBase("ibuprofeno", "Ibuprofeno 400mg 10cp", "medicamentos", 799, 21),
    ProdutoBase("alcool", "Álcool Etílico 70% 500ml", "higiene", 599, 17),
    ProdutoBase("fralda", "Fralda Descartável Tam. M 30un", "higiene", 4999, 8),
    ProdutoBase("termometro", "Termômetro Digital", "saude", 2599, 6),
)

FARMACIAS: tuple[FarmaciaSeed, ...] = (
    FarmaciaSeed("a", "Farmácia Saúde", 100, ("shampoo", "termometro")),
    FarmaciaSeed("b", "Drogaria Popular", 97, ("acucar", "fralda")),
    FarmaciaSeed("c", "Farmácia Central", 103, ("sabonete", "ibuprofeno")),
    FarmaciaSeed("d", "Drogaria Bem-Estar", 99, ("cafe", "pasta_dental")),
)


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
    """Gera o catalogo deterministico de uma farmacia."""
    indice_farmacia = FARMACIAS.index(farmacia)
    produtos: list[ProdutoSeed] = []
    for indice_produto, produto in enumerate(CATALOGO):
        if produto.chave in farmacia.produtos_ausentes:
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
    return {produto.chave: produto for produto in CATALOGO}


def chaves_ausentes(farmacia: FarmaciaSeed) -> Sequence[str]:
    """Lista as chaves de produtos que a farmacia nao possui."""
    return farmacia.produtos_ausentes
