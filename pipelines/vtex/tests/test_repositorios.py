"""Testes de contrato: SQLite e Postgres devem se comportar igual.

O Postgres roda quando ``TEST_DATABASE_URL`` esta definida (ver README, secao Docker).
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Generator
from dataclasses import replace
from pathlib import Path

import pytest

from pipelines.vtex.armazenamento import Armazenamento
from pipelines.vtex.modelos import ProdutoColetado
from pipelines.vtex.repositorio import Repositorio


def _produto(sku: str, nome: str, preco: int | None, disponivel: bool = True) -> ProdutoColetado:
    return ProdutoColetado(
        sku=sku,
        nome=nome,
        url=f"https://loja.exemplo.com.br/{sku}/p",
        marca="Marca X",
        preco_centavos=preco,
        disponivel=disponivel,
        vendedor="Loja",
    )


@pytest.fixture(params=["sqlite", "postgres"])
def repo(request: pytest.FixtureRequest, tmp_path: Path) -> Generator[Repositorio]:
    if request.param == "sqlite":
        yield Armazenamento(tmp_path / "t.sqlite")
        return
    dsn = os.environ.get("TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("defina TEST_DATABASE_URL para testar o Postgres")
    import psycopg
    from psycopg import sql

    from pipelines.vtex.postgres import ArmazenamentoPostgres

    schema = f"teste_{uuid.uuid4().hex[:10]}"
    banco = ArmazenamentoPostgres(dsn, schema, pool_maximo=4, espera_s=10)
    try:
        yield banco
    finally:
        banco.fechar()
        with psycopg.connect(dsn, autocommit=True) as conexao:
            conexao.execute(
                sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(schema))
            )


def test_historico_so_quando_muda(repo: Repositorio) -> None:
    assert repo.salvar_produto(_produto("1", "Dipirona 500mg", 1000)) is True
    assert repo.salvar_produto(_produto("1", "Dipirona 500mg", 1000)) is False
    assert repo.salvar_produto(_produto("1", "Dipirona 500mg", 800)) is True
    assert repo.salvar_produto(_produto("1", "Dipirona 500mg", 800, disponivel=False)) is True
    historico = repo.historico("1")
    assert [(h["preco_centavos"], h["disponivel"]) for h in historico] == [
        (1000, True),
        (800, True),
        (800, False),
    ]
    assert isinstance(historico[0]["coletado_em"], str)


def test_sku_que_muda_de_formato_na_mesma_url_e_o_mesmo_produto(repo: Repositorio) -> None:
    produto = _produto("43039", "Dorflex", 1000)
    repo.salvar_produto(produto)
    assert repo.salvar_produto(replace(produto, sku="00043039")) is False
    assert repo.contagens()["produtos"] == 1
    assert repo.historico("43039")


def test_buscar_ordena_por_preco_e_ignora_caixa(repo: Repositorio) -> None:
    repo.salvar_produto(_produto("1", "Dipirona 500mg caro", 1000))
    repo.salvar_produto(_produto("2", "Dipirona 1g barata", 500))
    repo.salvar_produto(_produto("3", "Dipirona sem preco", None, disponivel=False))
    repo.salvar_produto(_produto("4", "Shampoo", 300))
    achados = repo.buscar("DIPIRONA")
    assert [a["sku"] for a in achados] == ["2", "1", "3"]
    assert achados[0]["preco_centavos"] == 500
    assert achados[2]["preco_centavos"] is None
    assert len(repo.buscar("dipirona", limite=1)) == 1
    assert repo.buscar("marca x", limite=10)  # busca tambem pela marca


def test_buscar_por_palavras_sem_acento_e_com_dose_separada(repo: Repositorio) -> None:
    repo.salvar_produto(_produto("1", "Analgésico Dipirona Sódica 500 mg", 500))
    repo.salvar_produto(_produto("2", "Dipirona 1g", 900))
    for termo in ("dipirona 500mg", "500 MG dipirona", "analgesico sodica", "marca x sódica"):
        assert [a["sku"] for a in repo.buscar(termo)] == ["1"], termo
    assert repo.buscar("%") == []
    assert "gtin" in repo.buscar("dipirona")[0]


def test_urls_recentes(repo: Repositorio) -> None:
    repo.salvar_produto(_produto("1", "A", 100))
    assert repo.urls_recentes(24) == {"https://loja.exemplo.com.br/1/p"}
    assert repo.urls_recentes(0) == set()


def test_contagens_erros_e_ciclos(repo: Repositorio) -> None:
    assert repo.contagens() == {"produtos": 0, "precos": 0, "erros": 0, "ultimo_ciclo": None}
    repo.salvar_produto(_produto("1", "A", 100))
    repo.registrar_erro("https://loja.exemplo.com.br/x/p", "404")
    repo.registrar_ciclo("2026-11-30T10:00:00+00:00", '{"ok": 1}')
    dados = repo.contagens()
    assert (dados["produtos"], dados["precos"], dados["erros"]) == (1, 1, 1)
    assert dados["ultimo_ciclo"]["resumo"] == '{"ok": 1}'
    assert isinstance(dados["ultimo_ciclo"]["inicio"], str)


def test_schema_invalido_e_recusado() -> None:
    pytest.importorskip("psycopg")
    from pipelines.vtex.postgres import ArmazenamentoPostgres

    with pytest.raises(ValueError, match="schema"):
        ArmazenamentoPostgres("postgresql://x", 'a"; DROP SCHEMA public; --')
