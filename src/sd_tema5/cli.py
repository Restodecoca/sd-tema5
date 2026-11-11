"""Interface de linha de comando do agregador de farmacias."""

from __future__ import annotations

import argparse
import logging
import signal
import sys
import threading
from collections.abc import Sequence
from pathlib import Path
from types import FrameType
from typing import cast

from pydantic import ValidationError

from sd_tema5.agregador import ConfiguracaoAgregador, FonteConfig, ServicoAgregador
from sd_tema5.banco import criar_banco
from sd_tema5.cliente import (
    ClienteAgregador,
    ErroAgregador,
    analisar_produto,
    formatar_comparacao,
    formatar_consulta,
    formatar_stats,
)
from sd_tema5.dados import (
    FARMACIAS,
    farmacia_por_identificador,
    produtos_da_farmacia,
)
from sd_tema5.farmacia import ConfiguracaoFarmacia, ServicoFarmacia
from sd_tema5.mensagens import Criterio, Modo
from sd_tema5.protocolo import ErroProtocolo

NIVEIS_LOG = ("DEBUG", "INFO", "WARNING", "ERROR")
CRITERIOS = ("preco", "nome", "estoque")


def construir_parser() -> argparse.ArgumentParser:
    """Monta o parser com os subcomandos farmacia, agregador, cliente, demo e experimentos."""
    parser = argparse.ArgumentParser(
        prog="sd-tema5",
        description="Agregador concorrente de preços de farmácias (Tema 5).",
    )
    parser.add_argument(
        "--log-nivel",
        choices=NIVEIS_LOG,
        default="WARNING",
        help="nível de log (default: WARNING)",
    )
    subparsers = parser.add_subparsers(dest="comando", required=True)

    farmacia = subparsers.add_parser("farmacia", help="sobe um serviço de farmácia")
    farmacia.add_argument(
        "--identificador", choices=[f.identificador for f in FARMACIAS], default="a"
    )
    farmacia.add_argument("--nome", default=None, help="nome exibido (default: metadado do banco)")
    farmacia.add_argument("--db", type=Path, default=None, help="caminho do banco SQLite")
    farmacia.add_argument("--host", default="127.0.0.1")
    farmacia.add_argument("--porta", type=int, default=9101)
    farmacia.add_argument("--latencia-ms", type=float, default=0.0)
    farmacia.add_argument(
        "--jitter-ms",
        type=float,
        default=0.0,
        help="variação aleatória (+/-) somada à latência de cada busca",
    )
    farmacia.add_argument("--recriar", action="store_true", help="recria o banco do zero")

    agregador = subparsers.add_parser("agregador", help="sobe o agregador")
    agregador.add_argument("--host", default="127.0.0.1")
    agregador.add_argument("--porta", type=int, default=9000)
    agregador.add_argument(
        "--fonte",
        action="append",
        default=None,
        metavar="NOME=HOST:PORTA",
        help="fonte de preços; pode ser repetida",
    )
    agregador.add_argument("--porta-base", type=int, default=9101)
    agregador.add_argument("--sem-pool", action="store_true", help="não reutiliza conexões")
    agregador.add_argument("--max-workers", type=int, default=64)
    agregador.add_argument("--pool-maximo", type=int, default=16)

    cliente = subparsers.add_parser("cliente", help="consulta o agregador")
    cliente.add_argument("--host", default="127.0.0.1")
    cliente.add_argument("--porta", type=int, default=9000)
    grupo = cliente.add_mutually_exclusive_group()
    grupo.add_argument("--produto", default=None, help="produto único a pesquisar")
    grupo.add_argument(
        "--produtos", nargs="+", default=None, help="lista de produtos para comparar"
    )
    cliente.add_argument("--modo", choices=["concorrente", "sequencial"], default="concorrente")
    cliente.add_argument(
        "--ordenar",
        choices=CRITERIOS,
        default="preco",
        help="critério de ordenação da consulta de um produto (default: preco)",
    )
    cliente.add_argument("--categoria", default=None, help="filtra por categoria (ex.: higiene)")
    cliente.add_argument("--em-estoque", action="store_true", help="descarta produtos sem estoque")
    cliente.add_argument("--timeout", type=float, default=2.0)
    cliente.add_argument("--json", action="store_true", help="imprime a resposta JSON crua")
    cliente.add_argument("--ping", action="store_true", help="verifica se o agregador responde")
    cliente.add_argument("--stats", action="store_true", help="exibe estatísticas do agregador")

    demo = subparsers.add_parser("demo", help="demonstração com processos independentes")
    demo.add_argument("--dados", type=Path, default=Path("dados"))
    demo.add_argument("--porta-base", type=int, default=9101)
    demo.add_argument("--latencia-ms", type=float, default=40.0)
    demo.add_argument("--manter", action="store_true", help="mantém os serviços ativos")

    experimentos = subparsers.add_parser(
        "experimentos", help="executa os cinco experimentos e gera tabelas/gráficos"
    )
    experimentos.add_argument("--saida", type=Path, default=Path("resultados"))
    experimentos.add_argument("--repeticoes", type=int, default=15)
    experimentos.add_argument("--clientes", type=int, nargs="+", default=[1, 2, 4, 8, 16, 32, 64])
    experimentos.add_argument("--consultas-por-cliente", type=int, default=5)
    experimentos.add_argument(
        "--rodadas",
        type=int,
        default=3,
        help="rodadas independentes por ponto dos experimentos 4 e 8 (para o IC95%%)",
    )
    experimentos.add_argument(
        "--workers",
        type=int,
        nargs="+",
        default=[4, 8, 16, 32, 64],
        help="tamanhos do executor do agregador no experimento 8",
    )
    experimentos.add_argument(
        "--rapido",
        action="store_true",
        help="reduz repetições para uma verificação rápida",
    )
    return parser


def _aguardar_encerramento() -> None:
    evento = threading.Event()

    def _parar(_signum: int, _frame: FrameType | None) -> None:
        evento.set()

    signal.signal(signal.SIGTERM, _parar)
    try:
        evento.wait()
    except KeyboardInterrupt:
        pass


def _preparar_banco(caminho: Path, identificador: str, *, recriar: bool) -> None:
    if caminho.exists() and not recriar:
        return
    farmacia = farmacia_por_identificador(identificador)
    if farmacia is None:
        raise ValueError(f"identificador de farmacia desconhecido: {identificador}")
    criar_banco(
        caminho,
        produtos_da_farmacia(farmacia),
        farmacia_nome=farmacia.nome,
        recriar=recriar,
    )


def _cmd_farmacia(args: argparse.Namespace) -> int:
    identificador = str(args.identificador)
    caminho = (
        args.db if isinstance(args.db, Path) else Path("dados") / f"farmacia_{identificador}.db"
    )
    _preparar_banco(caminho, identificador, recriar=bool(args.recriar))
    configuracao = ConfiguracaoFarmacia(
        nome=str(args.nome) if args.nome is not None else None,
        caminho_banco=caminho,
        host=str(args.host),
        porta=int(args.porta),
        latencia_ms=float(args.latencia_ms),
        jitter_ms=float(args.jitter_ms),
    )
    servico = ServicoFarmacia(configuracao)
    servico.iniciar()
    try:
        _aguardar_encerramento()
    finally:
        servico.parar()
    return 0


def analisar_fonte(texto: str) -> FonteConfig:
    """Converte ``NOME=HOST:PORTA`` em uma :class:`FonteConfig` validada."""
    if "=" not in texto:
        raise ValueError(f"fonte deve estar no formato NOME=HOST:PORTA: {texto!r}")
    nome, endereco = texto.split("=", 1)
    host, separador, porta = endereco.rpartition(":")
    if not separador or not host:
        raise ValueError(f"endereco invalido na fonte {nome!r}: {endereco!r}")
    return FonteConfig(nome=nome, host=host, porta=int(porta))


def _fontes_padrao(porta_base: int) -> list[FonteConfig]:
    return [
        FonteConfig(nome=farmacia.nome, porta=porta_base + indice)
        for indice, farmacia in enumerate(FARMACIAS)
    ]


def _cmd_agregador(args: argparse.Namespace) -> int:
    textos = cast("list[str] | None", args.fonte)
    fontes = (
        [analisar_fonte(texto) for texto in textos]
        if textos
        else _fontes_padrao(int(args.porta_base))
    )
    configuracao = ConfiguracaoAgregador(
        host=str(args.host),
        porta=int(args.porta),
        fontes=fontes,
        usar_pool=not bool(args.sem_pool),
        max_workers=int(args.max_workers),
        pool_maximo=int(args.pool_maximo),
    )
    servico = ServicoAgregador(configuracao)
    servico.iniciar()
    try:
        _aguardar_encerramento()
    finally:
        servico.parar()
    return 0


def _cmd_cliente(args: argparse.Namespace) -> int:
    host = str(args.host)
    porta = int(args.porta)
    modo = cast("Modo", str(args.modo))
    ordenar = cast("Criterio", str(args.ordenar))
    categoria = cast("str | None", args.categoria)
    em_estoque = bool(args.em_estoque)
    timeout = float(args.timeout)
    with ClienteAgregador(host, porta, timeout_s=timeout + 3.0) as cliente:
        if bool(args.ping):
            ping = cliente.ping()
            if bool(args.json):
                print(ping.model_dump_json(indent=2))
            else:
                print(f"pong: {ping.fontes} fontes disponiveis em {ping.horario}")
            return 0
        if bool(args.stats):
            stats = cliente.stats()
            if bool(args.json):
                print(stats.model_dump_json(indent=2))
            else:
                print(formatar_stats(stats))
            return 0

        produto = args.produto
        produtos = cast("list[str] | None", args.produtos)
        if produto is not None:
            resposta = cliente.consultar(
                str(produto),
                modo=modo,
                timeout_s=timeout,
                ordenar=ordenar,
                categoria=categoria,
                somente_estoque=em_estoque,
            )
            print(resposta.model_dump_json(indent=2) if args.json else formatar_consulta(resposta))
            return 0
        if produtos:
            itens = [analisar_produto(str(item)) for item in produtos]
            comparacao = cliente.comparar(
                [nome for nome, _ in itens],
                modo=modo,
                timeout_s=timeout,
                quantidades=[quantidade for _, quantidade in itens],
                categoria=categoria,
                somente_estoque=em_estoque,
            )
            print(
                comparacao.model_dump_json(indent=2)
                if args.json
                else formatar_comparacao(comparacao)
            )
            return 0
        _modo_interativo(
            cliente,
            modo=modo,
            timeout=timeout,
            json=bool(args.json),
            ordenar=ordenar,
            categoria=categoria,
            em_estoque=em_estoque,
        )
    return 0


def _modo_interativo(
    cliente: ClienteAgregador,
    *,
    modo: Modo,
    timeout: float,
    json: bool,
    ordenar: Criterio,
    categoria: str | None,
    em_estoque: bool,
) -> None:
    print(
        "Digite um produto ou uma lista separada por virgulas, "
        "com quantidade opcional (dipirona:2, soro). Vazio para sair."
    )
    while True:
        try:
            linha = input("> ")
        except EOFError:
            break
        itens = [item.strip() for item in linha.split(",") if item.strip()]
        if not itens:
            break
        try:
            analisados = [analisar_produto(item) for item in itens]
        except ValueError as exc:
            print(f"erro: {exc}")
            continue
        if len(analisados) == 1 and analisados[0][1] == 1:
            resposta = cliente.consultar(
                analisados[0][0],
                modo=modo,
                timeout_s=timeout,
                ordenar=ordenar,
                categoria=categoria,
                somente_estoque=em_estoque,
            )
            print(resposta.model_dump_json(indent=2) if json else formatar_consulta(resposta))
        else:
            comparacao = cliente.comparar(
                [nome for nome, _ in analisados],
                modo=modo,
                timeout_s=timeout,
                quantidades=[quantidade for _, quantidade in analisados],
                categoria=categoria,
                somente_estoque=em_estoque,
            )
            print(comparacao.model_dump_json(indent=2) if json else formatar_comparacao(comparacao))


def _cmd_demo(args: argparse.Namespace) -> int:
    from sd_tema5.demo import executar_demo

    return executar_demo(
        dados=cast("Path", args.dados),
        porta_base=int(args.porta_base),
        manter=bool(args.manter),
        latencia_ms=float(args.latencia_ms),
    )


def _cmd_experimentos(args: argparse.Namespace) -> int:
    from sd_tema5.experimentos import executar_experimentos

    repeticoes = 5 if bool(args.rapido) else int(args.repeticoes)
    clientes = [1, 2, 4] if bool(args.rapido) else [int(c) for c in args.clientes]
    workers = [8, 64] if bool(args.rapido) else [int(w) for w in args.workers]
    rodadas = 2 if bool(args.rapido) else int(args.rodadas)
    relatorio = executar_experimentos(
        saida=cast("Path", args.saida),
        repeticoes=repeticoes,
        clientes=clientes,
        consultas_por_cliente=int(args.consultas_por_cliente),
        rodadas=rodadas,
        workers=workers,
    )
    print(relatorio)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Ponto de entrada da CLI; devolve 0 em sucesso e 1 em erro tratado."""
    parser = construir_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, str(args.log_nivel)),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    comando = cast("str", args.comando)
    try:
        if comando == "farmacia":
            return _cmd_farmacia(args)
        if comando == "agregador":
            return _cmd_agregador(args)
        if comando == "cliente":
            return _cmd_cliente(args)
        if comando == "demo":
            return _cmd_demo(args)
        if comando == "experimentos":
            return _cmd_experimentos(args)
        parser.error(f"comando desconhecido: {comando}")
    except (
        ErroAgregador,
        ErroProtocolo,
        ValidationError,
        OSError,
        RuntimeError,
        ValueError,
    ) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
