from collections.abc import Iterator
from pathlib import Path

import pytest

from sd_tema5.banco import BancoFarmacia
from sd_tema5.dados import (
    CATALOGO,
    CESTA_DEMO,
    FARMACIAS,
    farmacia_por_identificador,
    farmacia_por_nome,
    gerar_bancos,
    produtos_da_farmacia,
)
from sd_tema5.normalizacao import normalizar

CATEGORIAS_DE_FARMACIA = {"medicamentos", "saude", "higiene"}


def test_quatro_farmacias_configuradas() -> None:
    assert len(FARMACIAS) == 4
    assert len({farmacia.identificador for farmacia in FARMACIAS}) == 4
    assert len({farmacia.nome for farmacia in FARMACIAS}) == 4


def test_catalogo_tem_produtos_suficientes() -> None:
    assert len(CATALOGO) >= 12
    assert len({produto.chave for produto in CATALOGO}) == len(CATALOGO)


def test_cada_farmacia_recebe_catalogo_proprio_sem_ausentes() -> None:
    for farmacia in FARMACIAS:
        produtos = produtos_da_farmacia(farmacia)
        nomes = {produto.nome for produto in produtos}
        assert len(produtos) >= 12
        assert len(nomes) == len(produtos)
        for chave in farmacia.produtos_ausentes:
            produto = next(item for item in CATALOGO if item.chave == chave)
            assert produto.nome not in nomes


def test_geracao_e_deterministica() -> None:
    for farmacia in FARMACIAS:
        assert produtos_da_farmacia(farmacia) == produtos_da_farmacia(farmacia)


def test_precos_variam_entre_farmacias() -> None:
    precos_por_produto: dict[str, set[int]] = {}
    for farmacia in FARMACIAS:
        for produto in produtos_da_farmacia(farmacia):
            precos_por_produto.setdefault(produto.nome, set()).add(produto.preco_centavos)
    assert any(len(precos) > 1 for precos in precos_por_produto.values())


def test_cada_farmacia_e_mais_barata_em_algum_produto() -> None:
    vencedoras: set[str] = set()
    for produto_base in CATALOGO:
        candidatos = [
            (produto.preco_centavos, farmacia.identificador)
            for farmacia in FARMACIAS
            for produto in produtos_da_farmacia(farmacia)
            if produto.nome == produto_base.nome
        ]
        if candidatos:
            vencedoras.add(min(candidatos)[1])
    assert vencedoras == {farmacia.identificador for farmacia in FARMACIAS}


def test_catalogo_contem_apenas_produtos_de_farmacia() -> None:
    assert {produto.categoria for produto in CATALOGO} <= CATEGORIAS_DE_FARMACIA
    assert {produto.categoria for produto in CATALOGO} == CATEGORIAS_DE_FARMACIA


def test_cesta_demo_encontra_produto_em_todas_as_farmacias() -> None:
    for farmacia in FARMACIAS:
        palavras = {
            palavra
            for produto in produtos_da_farmacia(farmacia)
            for palavra in normalizar(produto.nome).split()
        }
        for termo in CESTA_DEMO:
            assert any(palavra.startswith(normalizar(termo)) for palavra in palavras), (
                farmacia.nome,
                termo,
            )


def test_busca_farmacia_por_identificador() -> None:
    farmacia = farmacia_por_identificador("c")
    assert farmacia is not None
    assert farmacia.nome == "Farmácia Central"


def test_busca_farmacia_por_nome_ignora_caixa_e_acento() -> None:
    assert farmacia_por_nome("farmacia saude") is not None
    assert farmacia_por_nome("DROGARIA POPULAR") is not None
    assert farmacia_por_nome("inexistente") is None


@pytest.fixture
def bancos(tmp_path: Path) -> Iterator[dict[str, Path]]:
    caminhos = gerar_bancos(tmp_path, recriar=True)
    yield caminhos
    for caminho in caminhos.values():
        banco = BancoFarmacia(caminho)
        banco.fechar()


def test_gerar_bancos_cria_quatro_arquivos(bancos: dict[str, Path]) -> None:
    assert len(bancos) == 4
    for caminho in bancos.values():
        assert caminho.exists()


def test_bancos_gerados_tem_nome_e_produtos(bancos: dict[str, Path]) -> None:
    nomes: set[str] = set()
    for caminho in bancos.values():
        banco = BancoFarmacia(caminho)
        assert banco.contar() >= 12
        nomes.add(banco.nome_farmacia())
        banco.fechar()
    assert nomes == {farmacia.nome for farmacia in FARMACIAS}
