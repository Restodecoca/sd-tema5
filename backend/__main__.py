"""Linha de comando do backend: ``python -m backend servir``."""

from __future__ import annotations

import argparse
import logging
import os
import urllib.request
from pathlib import Path

import uvicorn

from backend.api import criar_app
from backend.config import SERVICOS_PADRAO, Politica, ler_servicos
from backend.registro import Registro

PORTA_PADRAO = 8000


def _argumentos(argumentos: list[str] | None) -> argparse.Namespace:
    padrao = Politica()
    env = os.environ.get
    parser = argparse.ArgumentParser(prog="python -m backend", description=__doc__)
    comandos = parser.add_subparsers(dest="comando", required=True)

    servir = comandos.add_parser("servir", help="sobe a API (valores padrao via ambiente)")
    servir.add_argument("--host", default="127.0.0.1")
    servir.add_argument("--porta", type=int, default=PORTA_PADRAO)
    servir.add_argument(
        "--servico",
        action="append",
        metavar="ID=URL",
        help="repita por servico; substitui a variavel SERVICOS",
    )
    servir.add_argument("--timeout-s", type=float, default=env("TIMEOUT_S", padrao.timeout_s))
    servir.add_argument("--tentativas", type=int, default=env("TENTATIVAS", padrao.tentativas))
    servir.add_argument(
        "--intervalo-s", type=float, default=env("INTERVALO_RETRY_S", padrao.intervalo_s)
    )
    servir.add_argument(
        "--limite-falhas", type=int, default=env("LIMITE_FALHAS", padrao.limite_falhas)
    )
    servir.add_argument(
        "--tempo-aberto-s", type=float, default=env("TEMPO_ABERTO_S", padrao.tempo_aberto_s)
    )
    servir.add_argument("--registro", default=env("REGISTRO", "dados/backend/registro.jsonl"))
    servir.add_argument(
        "--database-url",
        default=env("DATABASE_URL"),
        help="postgresql://... grava o registro de falhas no banco (padrao: env DATABASE_URL)",
    )
    servir.add_argument("--schema-banco", default=env("BANCO_SCHEMA", "backend"))
    servir.add_argument(
        "--retencao-dias",
        type=int,
        default=env("RETENCAO_DIAS", 30),
        help="apaga do banco eventos mais antigos que isto",
    )
    servir.add_argument("--admin-token", default=env("ADMIN_TOKEN"))

    vivo = comandos.add_parser("vivo", help="sai com 0 se o backend responde (healthcheck)")
    vivo.add_argument("--porta", type=int, default=PORTA_PADRAO)
    return parser.parse_args(argumentos)


def main(argumentos: list[str] | None = None) -> int:
    """Executa o comando e devolve o codigo de saida."""
    args = _argumentos(argumentos)
    if args.comando == "vivo":
        try:
            url = f"http://127.0.0.1:{args.porta}/api/vivo"
            with urllib.request.urlopen(url, timeout=5):
                return 0
        except OSError as exc:
            print(f"backend nao respondeu: {exc}")
            return 1

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        texto = ",".join(args.servico or []) or os.environ.get("SERVICOS", SERVICOS_PADRAO)
        servicos = ler_servicos(texto)
        politica = Politica(
            timeout_s=args.timeout_s,
            tentativas=args.tentativas,
            intervalo_s=args.intervalo_s,
            limite_falhas=args.limite_falhas,
            tempo_aberto_s=args.tempo_aberto_s,
        )
    except ValueError as exc:
        print(f"configuracao invalida: {exc}")
        return 2
    destino = None
    if args.database_url:
        from backend.banco import RegistroPostgres

        try:
            destino = RegistroPostgres(args.database_url, args.schema_banco)
        except ValueError as exc:
            print(f"configuracao invalida: {exc}")
            return 2
    registro = Registro(
        Path(args.registro) if args.registro else None,
        destino=destino,
        retencao_dias=args.retencao_dias,
    )
    app = criar_app(servicos, politica, registro=registro, admin_token=args.admin_token)
    uvicorn.run(app, host=args.host, port=args.porta)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
