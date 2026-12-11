"""Linha de comando: ``coletar``, ``servir`` (API REST + coleta), ``consultar`` e ``falha``."""

from __future__ import annotations

import argparse
import dataclasses
import json
import logging
import os
import signal
import urllib.error
import urllib.request
from collections.abc import Sequence
from functools import partial
from pathlib import Path
from types import FrameType
from typing import get_args
from urllib.parse import quote, urlencode

import uvicorn

from pipelines.vtex.agendador import Agendador
from pipelines.vtex.api import criar_app
from pipelines.vtex.coleta import HttpFetcher, SiteVtex
from pipelines.vtex.extracao import extrair_produto
from pipelines.vtex.fabrica import criar_repositorio
from pipelines.vtex.falhas import Modo
from pipelines.vtex.modelos import ResumoCiclo
from pipelines.vtex.pipeline import Extrator, executar_ciclo
from pipelines.vtex.repositorio import Repositorio, fechando
from pipelines.vtex.termos import filtro_por_termos, ler_termos


def _parser(site: SiteVtex) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=site.nome, description=f"Pipeline de precos de {site.host}"
    )
    sub = parser.add_subparsers(dest="comando", required=True)

    def opcoes_coleta(p: argparse.ArgumentParser) -> None:
        p.add_argument("--banco", type=Path, default=Path(site.banco_padrao), help="arquivo SQLite")
        p.add_argument(
            "--database-url",
            default=os.environ.get("DATABASE_URL"),
            help="postgresql://... (usa Postgres, schema da loja; padrao: env DATABASE_URL)",
        )
        p.add_argument(
            "--redis-url",
            default=os.environ.get("REDIS_URL"),
            help="redis://... (liga o cache; padrao: env REDIS_URL)",
        )
        p.add_argument("--cache-ttl-s", type=int, default=300, help="validade do cache Redis")
        p.add_argument(
            "--shards", type=int, help="shards de sitemap a ler (padrao: 1; todos com termos)"
        )
        p.add_argument(
            "--limite", type=int, help="maximo de produtos por ciclo (padrao: 50; sem teto com termos)"
        )
        p.add_argument("--termos", nargs="+", default=[], help="coleta so produtos com estes nomes")
        p.add_argument("--termos-arquivo", type=Path, help="arquivo com um termo por linha")
        p.add_argument("--ttl-horas", type=float, default=24.0, help="nao recoleta antes disso")
        p.add_argument("--intervalo-s", type=float, default=1.0, help="espaco entre requisicoes")
        p.add_argument("--workers", type=int, default=4)

    coletar = sub.add_parser("coletar", help="roda um ciclo do pipeline e sai")
    opcoes_coleta(coletar)

    servir = sub.add_parser("servir", help="atende a API REST e coleta periodicamente")
    opcoes_coleta(servir)
    servir.add_argument("--host", default="127.0.0.1")
    servir.add_argument("--porta", type=int, default=site.porta_padrao)
    servir.add_argument("--ciclo-min", type=float, default=360.0, help="minutos entre ciclos")
    servir.add_argument("--sem-coleta", action="store_true", help="so atende, sem acessar o site")
    servir.add_argument(
        "--admin-token",
        default=os.environ.get("ADMIN_TOKEN"),
        help="exigido em /api/admin (padrao: env ADMIN_TOKEN; sem ele, so acesso local)",
    )

    consultar = sub.add_parser("consultar", help="consulta um servidor em execucao")
    consultar.add_argument("--host", default="127.0.0.1")
    consultar.add_argument("--porta", type=int, default=site.porta_padrao)
    consultar.add_argument("--termo")
    consultar.add_argument("--sku")
    consultar.add_argument("--limite", type=int, default=10)
    consultar.add_argument("--vivo", action="store_true", help="so verifica se o processo responde")

    falha = sub.add_parser("falha", help="simula uma falha em um servidor em execucao")
    falha.add_argument("modo", choices=get_args(Modo))
    falha.add_argument("--host", default="127.0.0.1")
    falha.add_argument("--porta", type=int, default=site.porta_padrao)
    falha.add_argument("--atraso-ms", type=float, default=0.0)
    falha.add_argument("--falhas", type=int, default=0, help="quantas requisicoes falham")
    falha.add_argument("--duracao-s", type=float, help="volta ao normal depois deste prazo")
    falha.add_argument("--admin-token", default=os.environ.get("ADMIN_TOKEN"))
    return parser


def _repositorio(site: SiteVtex, args: argparse.Namespace) -> Repositorio:
    return criar_repositorio(
        site,
        database_url=args.database_url,
        caminho_sqlite=args.banco,
        redis_url=args.redis_url,
        cache_ttl_s=args.cache_ttl_s,
    )


def _ciclo(
    site: SiteVtex, extrator: Extrator, banco: Repositorio, args: argparse.Namespace
) -> ResumoCiclo:
    fetcher = HttpFetcher(site, intervalo_s=args.intervalo_s)
    termos: list[str] = list(args.termos)
    if args.termos_arquivo is not None:
        termos += ler_termos(args.termos_arquivo)
    filtro = filtro_por_termos(termos)
    shards: int | None = args.shards
    limite: int | None = args.limite
    if filtro is None:
        shards = 1 if shards is None else shards
        limite = 50 if limite is None else limite
    return executar_ciclo(
        fetcher,
        banco,
        site,
        shards=shards,
        limite=limite,
        filtro=filtro,
        ttl_horas=args.ttl_horas,
        workers=args.workers,
        extrator=extrator,
    )


def _chamar(pedido: urllib.request.Request) -> int:
    """Faz a requisicao, imprime o JSON e devolve 0 so em caso de sucesso."""
    try:
        with urllib.request.urlopen(pedido, timeout=10) as resposta:
            corpo, codigo = resposta.read(), 0
    except urllib.error.HTTPError as exc:
        corpo, codigo = exc.read(), 1
    except OSError as exc:
        print(f"sem resposta de {pedido.full_url}: {exc}")
        return 1
    print(json.dumps(json.loads(corpo), ensure_ascii=False, indent=2))
    return codigo


def _consultar(args: argparse.Namespace) -> int:
    base = f"http://{args.host}:{args.porta}/api"
    if args.vivo:
        url = f"{base}/vivo"
    elif args.sku:
        url = f"{base}/produtos/{quote(args.sku, safe='')}/historico"
    elif args.termo:
        url = f"{base}/produtos?{urlencode({'nome': args.termo, 'limite': args.limite})}"
    else:
        url = f"{base}/saude"
    return _chamar(urllib.request.Request(url))


def _falha(args: argparse.Namespace) -> int:
    corpo = {
        "modo": args.modo,
        "atraso_ms": args.atraso_ms,
        "falhas": args.falhas,
        "duracao_s": args.duracao_s,
    }
    cabecalhos = {"Content-Type": "application/json"}
    if args.admin_token:
        cabecalhos["X-Admin-Token"] = args.admin_token
    url = f"http://{args.host}:{args.porta}/api/admin/falhas"
    dados = json.dumps(corpo).encode()
    return _chamar(urllib.request.Request(url, data=dados, headers=cabecalhos, method="PUT"))


def _ao_receber_sigterm(_sinal: int, _quadro: FrameType | None) -> None:
    """``docker stop`` envia SIGTERM: tratamos como Ctrl+C para encerrar com limpeza."""
    raise KeyboardInterrupt


def _servir(site: SiteVtex, extrator: Extrator, args: argparse.Namespace) -> int:
    signal.signal(signal.SIGTERM, _ao_receber_sigterm)
    with fechando(_repositorio(site, args)) as banco:
        agendador = None
        if not args.sem_coleta:
            agendador = Agendador(
                partial(_ciclo, site, extrator, banco, args), intervalo_s=args.ciclo_min * 60
            )
        app = criar_app(site.nome, banco, agendador=agendador, admin_token=args.admin_token)
        if agendador is not None:
            agendador.iniciar()
        try:
            uvicorn.run(
                app,
                host=args.host,
                port=args.porta,
                log_config=None,
                timeout_graceful_shutdown=3,
            )
        except KeyboardInterrupt:
            logging.info("encerrando")
        finally:
            if agendador is not None:
                agendador.parar()
    return 0


def main(
    site: SiteVtex,
    argv: Sequence[str] | None = None,
    extrator: Extrator = extrair_produto,
) -> int:
    """Ponto de entrada da CLI de uma loja."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = _parser(site).parse_args(argv)
    if args.comando == "coletar":
        with fechando(_repositorio(site, args)) as banco:
            resumo = _ciclo(site, extrator, banco, args)
        print(json.dumps(dataclasses.asdict(resumo), indent=2))
        return 1 if resumo.abortado else 0
    if args.comando == "servir":
        return _servir(site, extrator, args)
    if args.comando == "falha":
        return _falha(args)
    return _consultar(args)
