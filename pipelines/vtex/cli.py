"""Linha de comando: ``coletar`` (um ciclo), ``servir`` (daemon + TCP) e ``consultar``."""

from __future__ import annotations

import argparse
import dataclasses
import json
import logging
import os
import signal
import socket
from collections.abc import Sequence
from functools import partial
from pathlib import Path
from types import FrameType

from pipelines.vtex.coleta import HttpFetcher, SiteVtex
from pipelines.vtex.extracao import extrair_produto
from pipelines.vtex.fabrica import criar_repositorio
from pipelines.vtex.modelos import ResumoCiclo
from pipelines.vtex.pipeline import Extrator, executar_ciclo
from pipelines.vtex.repositorio import Repositorio, fechando
from pipelines.vtex.servidor import Agendador, ServidorPipeline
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

    servir = sub.add_parser("servir", help="roda ciclos periodicos e atende consultas TCP")
    opcoes_coleta(servir)
    servir.add_argument("--host", default="127.0.0.1")
    servir.add_argument("--porta", type=int, default=site.porta_padrao)
    servir.add_argument("--ciclo-min", type=float, default=360.0, help="minutos entre ciclos")

    consultar = sub.add_parser("consultar", help="consulta um servidor em execucao")
    consultar.add_argument("--host", default="127.0.0.1")
    consultar.add_argument("--porta", type=int, default=site.porta_padrao)
    consultar.add_argument("--termo")
    consultar.add_argument("--sku")
    consultar.add_argument("--limite", type=int, default=10)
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


def _consultar(args: argparse.Namespace) -> int:
    if args.sku:
        pedido: dict[str, object] = {"op": "historico", "sku": args.sku}
    elif args.termo:
        pedido = {"op": "consultar", "termo": args.termo, "limite": args.limite}
    else:
        pedido = {"op": "status"}
    with socket.create_connection((args.host, args.porta), timeout=10) as conexao:
        conexao.sendall(json.dumps(pedido).encode() + b"\n")
        with conexao.makefile("rb") as arquivo:
            print(json.dumps(json.loads(arquivo.readline()), ensure_ascii=False, indent=2))
    return 0


def _ao_receber_sigterm(_sinal: int, _quadro: FrameType | None) -> None:
    """``docker stop`` envia SIGTERM: tratamos como Ctrl+C para encerrar com limpeza."""
    raise KeyboardInterrupt


def _servir(site: SiteVtex, extrator: Extrator, args: argparse.Namespace) -> int:
    signal.signal(signal.SIGTERM, _ao_receber_sigterm)
    with fechando(_repositorio(site, args)) as banco:
        agendador = Agendador(
            partial(_ciclo, site, extrator, banco, args), intervalo_s=args.ciclo_min * 60
        )
        with ServidorPipeline((args.host, args.porta), banco, agendador) as servidor:
            logging.info("servidor em %s:%d", args.host, args.porta)
            agendador.iniciar()
            try:
                servidor.serve_forever()
            except KeyboardInterrupt:
                logging.info("encerrando")
            finally:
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
    return _consultar(args)
