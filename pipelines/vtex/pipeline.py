"""Orquestracao do pipeline: descobrir -> coletar -> extrair -> normalizar -> carregar."""

from __future__ import annotations

import dataclasses
import json
import logging
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from pipelines.vtex.armazenamento import agora
from pipelines.vtex.coleta import AcessoBloqueado, ErroColeta, Fetcher, SiteVtex
from pipelines.vtex.extracao import extrair_produto
from pipelines.vtex.modelos import ProdutoColetado, ResumoCiclo
from pipelines.vtex.repositorio import Repositorio
from pipelines.vtex.sitemap import descobrir
from pipelines.vtex.termos import Filtro

logger = logging.getLogger(__name__)

Extrator = Callable[[str, str], ProdutoColetado]
"""Funcao ``(html, url) -> ProdutoColetado``; cada loja pode ter a sua."""


def executar_ciclo(
    fetcher: Fetcher,
    banco: Repositorio,
    site: SiteVtex,
    *,
    shards: int | None = 1,
    limite: int | None = None,
    ttl_horas: float = 24.0,
    workers: int = 4,
    extrator: Extrator = extrair_produto,
    filtro: Filtro | None = None,
) -> ResumoCiclo:
    """Roda um ciclo completo e devolve os contadores.

    ``extrator`` converte o HTML de uma pagina em produto (padrao: JSON-LD).
    A taxa de requisicoes e controlada pelo proprio ``fetcher``; ``workers`` apenas
    sobrepoe a espera de rede. Se o site bloquear o acesso, o ciclo termina cedo.
    """
    inicio = agora()
    resumo = ResumoCiclo()
    try:
        urls = descobrir(fetcher, site, shards=shards, limite=limite, filtro=filtro)
    except AcessoBloqueado as exc:
        resumo.abortado = str(exc)
        _fechar(banco, inicio, resumo)
        return resumo
    except ErroColeta as exc:
        resumo.abortado = f"falha na descoberta: {exc}"
        _fechar(banco, inicio, resumo)
        return resumo

    resumo.urls_descobertas = len(urls)
    recentes = banco.urls_recentes(ttl_horas)
    pendentes = [url for url in urls if url not in recentes]
    resumo.urls_ignoradas_recentes = len(urls) - len(pendentes)
    logger.info("%d URLs descobertas, %d a coletar", len(urls), len(pendentes))

    bloqueio: list[str] = []
    trava = threading.Lock()

    def tratar(url: str) -> None:
        if bloqueio:
            return
        try:
            produto = extrator(fetcher.baixar(url), url)
            novo = banco.salvar_produto(produto)
            with trava:
                resumo.paginas_ok += 1
                resumo.precos_novos += int(novo)
        except AcessoBloqueado as exc:
            bloqueio.append(str(exc))
        except ErroColeta as exc:
            with trava:
                resumo.paginas_com_erro += 1
            banco.registrar_erro(url, str(exc))

    with ThreadPoolExecutor(max_workers=max(1, workers)) as executor:
        list(executor.map(tratar, pendentes))

    if bloqueio:
        resumo.abortado = bloqueio[0]
    _fechar(banco, inicio, resumo)
    return resumo


def _fechar(banco: Repositorio, inicio: str, resumo: ResumoCiclo) -> None:
    banco.registrar_ciclo(inicio, json.dumps(dataclasses.asdict(resumo), ensure_ascii=False))
