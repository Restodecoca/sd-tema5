from __future__ import annotations

import json
import socket
import threading
from pathlib import Path
from typing import Any

from pipelines.vtex.armazenamento import Armazenamento
from pipelines.vtex.coleta import AcessoBloqueado, LimitadorDeTaxa
from pipelines.vtex.pipeline import executar_ciclo
from pipelines.vtex.servidor import ServidorPipeline
from pipelines.vtex.sitemap import descobrir
from pipelines.vtex.tests.apoio import (
    BASE,
    SITE,
    FetcherFalso,
    pagina_produto,
    sitemap_indice,
    sitemap_urls,
)


def _site(**extras: str | Exception) -> FetcherFalso:
    paginas: dict[str, str | Exception] = {
        f"{BASE}/sitemap.xml": sitemap_indice("brand-0", "product-1", "product-0"),
        f"{BASE}/sitemap/product-0.xml": sitemap_urls("a", "b"),
        f"{BASE}/sitemap/product-1.xml": sitemap_urls("c"),
        f"{BASE}/a/p": pagina_produto("Produto A", "A", 10.0),
        f"{BASE}/b/p": pagina_produto("Produto B", "B", 5.5),
        f"{BASE}/c/p": pagina_produto("Produto C", "C", 7.0),
    }
    paginas.update({f"{BASE}/{chave}": valor for chave, valor in extras.items()})
    return FetcherFalso(paginas)


def test_descobrir_respeita_shards_e_limite() -> None:
    assert descobrir(_site(), SITE, shards=1) == [f"{BASE}/a/p", f"{BASE}/b/p"]
    assert len(descobrir(_site(), SITE, shards=2)) == 3
    assert descobrir(_site(), SITE, shards=2, limite=1) == [f"{BASE}/a/p"]


def test_ciclo_completo_e_historico_so_quando_preco_muda(tmp_path: Path) -> None:
    banco = Armazenamento(tmp_path / "t.sqlite")
    resumo = executar_ciclo(_site(), banco, SITE, shards=1, ttl_horas=0, workers=2)
    assert (resumo.paginas_ok, resumo.precos_novos, resumo.paginas_com_erro) == (2, 2, 0)

    repetido = executar_ciclo(_site(), banco, SITE, shards=1, ttl_horas=0)
    assert repetido.precos_novos == 0

    mudou = executar_ciclo(
        _site(**{"a/p": pagina_produto("Produto A", "A", 8.0)}), banco, SITE, ttl_horas=0
    )
    assert mudou.precos_novos == 1
    assert [p["preco_centavos"] for p in banco.historico("A")] == [1000, 800]


def test_ttl_evita_recoletar(tmp_path: Path) -> None:
    banco = Armazenamento(tmp_path / "t.sqlite")
    executar_ciclo(_site(), banco, SITE, ttl_horas=24)
    fetcher = _site()
    resumo = executar_ciclo(fetcher, banco, SITE, ttl_horas=24)
    assert resumo.urls_ignoradas_recentes == 2
    assert f"{BASE}/a/p" not in fetcher.chamadas


def test_pagina_com_erro_nao_derruba_o_ciclo(tmp_path: Path) -> None:
    banco = Armazenamento(tmp_path / "t.sqlite")
    resumo = executar_ciclo(_site(**{"a/p": "<html>sem dados</html>"}), banco, SITE, ttl_horas=0)
    assert (resumo.paginas_ok, resumo.paginas_com_erro) == (1, 1)
    assert banco.contagens()["erros"] == 1


def test_bloqueio_aborta_o_ciclo(tmp_path: Path) -> None:
    banco = Armazenamento(tmp_path / "t.sqlite")
    resumo = executar_ciclo(
        _site(**{"a/p": AcessoBloqueado("403")}), banco, SITE, ttl_horas=0, workers=1
    )
    assert resumo.abortado == "403"
    assert resumo.paginas_ok == 0


def test_bloqueio_na_descoberta(tmp_path: Path) -> None:
    fetcher = FetcherFalso({f"{BASE}/sitemap.xml": AcessoBloqueado("403 no sitemap")})
    resumo = executar_ciclo(fetcher, Armazenamento(tmp_path / "t.sqlite"), SITE)
    assert resumo.abortado == "403 no sitemap"


def test_limitador_de_taxa_espaca_requisicoes() -> None:
    agora = [0.0]
    esperas: list[float] = []

    def dormir(segundos: float) -> None:
        esperas.append(segundos)
        agora[0] += segundos

    limitador = LimitadorDeTaxa(1.0, relogio=lambda: agora[0], dormir=dormir)
    for _ in range(3):
        limitador.aguardar()
    assert esperas == [1.0, 1.0]


def test_servidor_tcp_consulta_e_historico(tmp_path: Path) -> None:
    banco = Armazenamento(tmp_path / "t.sqlite")
    executar_ciclo(_site(), banco, SITE, shards=2, ttl_horas=0)
    with ServidorPipeline(("127.0.0.1", 0), banco) as servidor:
        porta = int(servidor.server_address[1])
        thread = threading.Thread(target=servidor.serve_forever, daemon=True)
        thread.start()
        try:

            def pedir(corpo: bytes) -> dict[str, Any]:
                with socket.create_connection(("127.0.0.1", porta), timeout=5) as c:
                    c.sendall(corpo + b"\n")
                    with c.makefile("rb") as arquivo:
                        resposta: dict[str, Any] = json.loads(arquivo.readline())
                        return resposta

            achados = pedir(b'{"op":"consultar","termo":"produto"}')
            assert [r["sku"] for r in achados["resultados"]] == ["B", "C", "A"]
            assert pedir(b'{"op":"historico","sku":"B"}')["status"] == "ok"
            assert pedir(b'{"op":"status"}')["produtos"] == 3
            assert pedir(b"nao e json")["status"] == "erro"
            assert pedir(b'{"op":"x"}')["status"] == "erro"
            assert pedir(b'{"op":"consultar","termo":" "}')["status"] == "erro"
        finally:
            servidor.shutdown()
            thread.join(timeout=5)
