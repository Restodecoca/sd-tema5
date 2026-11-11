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
