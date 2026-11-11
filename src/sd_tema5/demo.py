"""Demonstracao pratica: processos independentes e consultas reais."""

from __future__ import annotations

import socket
import subprocess
import sys
import time
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import IO

from sd_tema5.cliente import (
    ClienteAgregador,
    formatar_comparacao,
    formatar_consulta,
    formatar_stats,
)
from sd_tema5.dados import (
    CESTA_DEMO,
    FARMACIAS,
    FarmaciaSeed,
    farmacia_por_identificador,
    gerar_bancos,
)


@dataclass
class Servicos:
    """Processos e portas da demonstracao pratica."""

    farmacias: dict[str, subprocess.Popen[bytes]]
    agregador: subprocess.Popen[bytes]
    portas: dict[str, int]
    porta_agregador: int
    dados: Path
    diretorio_logs: Path
    logs: list[IO[bytes]] = field(default_factory=list[IO[bytes]])

    def derrubar_farmacia(self, identificador: str) -> None:
        """Mata o processo da farmacia com SIGKILL, sem desligamento gracioso.

        E o cenario de falha mais agressivo: o sistema operacional fecha os
        sockets do processo no meio de qualquer consulta em andamento.
        """
        processo = self.farmacias[identificador]
        if processo.poll() is None:
            processo.kill()
        processo.wait(timeout=5.0)

    def reiniciar_farmacia(self, identificador: str, *, latencia_ms: float = 0.0) -> None:
        """Sobe de novo uma farmacia derrubada, na mesma porta de antes."""
        farmacia = farmacia_por_identificador(identificador)
        if farmacia is None:
            raise ValueError(f"identificador de farmacia desconhecido: {identificador}")
        if self.farmacias[identificador].poll() is None:
            raise RuntimeError(f"a farmacia {identificador} ainda esta em execucao")
        log = (self.diretorio_logs / f"farmacia_{identificador}.log").open("ab")
        self.logs.append(log)
        processo = _lancar_farmacia(
            farmacia, self.dados, self.portas[identificador], latencia_ms, log
        )
        self.farmacias[identificador] = processo
        _esperar_porta(self.portas[identificador], processo, farmacia.nome)


def _portas_livres(inicial: int, quantidade: int) -> list[int]:
    """Reserva varias portas distintas de uma vez e devolve as escolhidas."""
    soquetes: list[socket.socket] = []
    portas: list[int] = []
    try:
        for porta in range(inicial, inicial + 300):
            if len(portas) == quantidade:
                break
            soquete = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            soquete.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                soquete.bind(("127.0.0.1", porta))
            except OSError:
                soquete.close()
                continue
            soquetes.append(soquete)
            portas.append(porta)
        if len(portas) < quantidade:
            raise RuntimeError(f"nao ha {quantidade} portas livres a partir de {inicial}")
        return portas
    finally:
        for soquete in soquetes:
            soquete.close()


def _esperar_porta(porta: int, processo: subprocess.Popen[bytes], nome: str) -> None:
    prazo = time.monotonic() + 15.0
    while time.monotonic() < prazo:
        if processo.poll() is not None:
            raise RuntimeError(
                f"{nome} encerrou durante a inicializacao (codigo {processo.returncode})"
            )
        try:
            with socket.create_connection(("127.0.0.1", porta), timeout=0.2):
                return
        except OSError:
            time.sleep(0.05)
    raise RuntimeError(f"timeout esperando {nome} na porta {porta}")


def _lancar_farmacia(
    farmacia: FarmaciaSeed,
    dados: Path,
    porta: int,
    latencia_ms: float,
    log: IO[bytes],
    jitter_ms: float = 0.0,
) -> subprocess.Popen[bytes]:
    return subprocess.Popen(
        [
            sys.executable,
            "-m",
            "sd_tema5",
            "farmacia",
            "--identificador",
            farmacia.identificador,
            "--db",
            str(dados / f"farmacia_{farmacia.identificador}.db"),
            "--porta",
            str(porta),
            "--latencia-ms",
            f"{latencia_ms:.1f}",
            "--jitter-ms",
            f"{jitter_ms:.1f}",
        ],
        stdout=log,
        stderr=subprocess.STDOUT,
    )


@contextmanager
def servicos_em_processos(
    dados: Path,
    *,
    porta_base: int,
    latencia_ms: float = 40.0,
    latencias_por_farmacia: Mapping[str, float] | None = None,
    jitter_ms: float = 0.0,
    logs_dir: Path | None = None,
    max_workers: int | None = None,
    pool_maximo: int | None = None,
    sem_pool: bool = False,
) -> Generator[Servicos, None, None]:
    """Sobe quatro farmacias e o agregador como processos independentes.

    ``latencia_ms`` vale para todas as farmacias; ``latencias_por_farmacia``
    (chaveado pelo identificador ``a``..``d``) sobrescreve o valor de cada uma.
    ``jitter_ms`` soma a cada busca uma variacao aleatoria de +/- esse valor.
    """
    gerar_bancos(dados, recriar=True)
    diretorio_logs = logs_dir or (dados.parent / "resultados" / "logs")
    diretorio_logs.mkdir(parents=True, exist_ok=True)
    # Reserva as quatro portas das farmacias e a do agregador de uma vez;
    # com as portas livres, o agregador fica em 9106.
    portas_escolhidas = _portas_livres(porta_base, len(FARMACIAS) + 2)
    portas = {
        farmacia.identificador: portas_escolhidas[indice]
        for indice, farmacia in enumerate(FARMACIAS)
    }
    porta_agregador = portas_escolhidas[-1]
    latencias = {
        farmacia.identificador: (latencias_por_farmacia or {}).get(
            farmacia.identificador, latencia_ms
        )
        for farmacia in FARMACIAS
    }

    processos: dict[str, subprocess.Popen[bytes]] = {}
    logs: list[IO[bytes]] = []
    agregador: subprocess.Popen[bytes] | None = None
    try:
        # Lanca as quatro farmacias de uma vez e so depois espera cada porta:
        # o tempo de partida do Python passa a ser pago uma unica vez.
        for farmacia in FARMACIAS:
            log = (diretorio_logs / f"farmacia_{farmacia.identificador}.log").open("wb")
            logs.append(log)
            processos[farmacia.identificador] = _lancar_farmacia(
                farmacia,
                dados,
                portas[farmacia.identificador],
                latencias[farmacia.identificador],
                log,
                jitter_ms,
            )
        for farmacia in FARMACIAS:
            _esperar_porta(
                portas[farmacia.identificador], processos[farmacia.identificador], farmacia.nome
            )

        log_agregador = (diretorio_logs / "agregador.log").open("wb")
        logs.append(log_agregador)
        comando = [sys.executable, "-m", "sd_tema5", "agregador", "--porta", str(porta_agregador)]
        for farmacia in FARMACIAS:
            comando.extend(
                [
                    "--fonte",
                    f"{farmacia.nome}=127.0.0.1:{portas[farmacia.identificador]}",
                ]
            )
        if sem_pool:
            comando.append("--sem-pool")
        if max_workers is not None:
            comando.extend(["--max-workers", str(max_workers)])
        if pool_maximo is not None:
            comando.extend(["--pool-maximo", str(pool_maximo)])
        agregador = subprocess.Popen(comando, stdout=log_agregador, stderr=subprocess.STDOUT)
        _esperar_porta(porta_agregador, agregador, "agregador")
        yield Servicos(
            farmacias=processos,
            agregador=agregador,
            portas=portas,
            porta_agregador=porta_agregador,
            dados=dados,
            diretorio_logs=diretorio_logs,
            logs=logs,
        )
    finally:
        if agregador is not None:
            _encerrar(agregador)
        for processo in processos.values():
            _encerrar(processo)
        for arquivo_log in logs:
            arquivo_log.close()


def _encerrar(processo: subprocess.Popen[bytes]) -> None:
    if processo.poll() is not None:
        return
    processo.terminate()
    try:
        processo.wait(timeout=5.0)
    except subprocess.TimeoutExpired:
        processo.kill()
        processo.wait(timeout=5.0)


def _imprimir_consultas(cliente: ClienteAgregador, modo: str = "concorrente") -> None:
    print("\n### Consulta concorrente (dipirona)")
    concorrente = cliente.consultar("dipirona", modo="concorrente")
    print(formatar_consulta(concorrente))

    print("\n### Consulta sequencial (dipirona)")
    sequencial = cliente.consultar("dipirona", modo="sequencial")
    print(formatar_consulta(sequencial))

    total_concorrente = concorrente.tempos.total_ms
    total_sequencial = sequencial.tempos.total_ms
    ganho = total_sequencial / total_concorrente if total_concorrente > 0 else 0.0
    print(
        f"\nResumo: concorrente={total_concorrente:.1f} ms, "
        f"sequencial={total_sequencial:.1f} ms, ganho={ganho:.1f}x"
    )

    print(f"\n### Comparacao de cesta ({', '.join(CESTA_DEMO)})")
    cesta = cliente.comparar(list(CESTA_DEMO))
    print(formatar_comparacao(cesta))


def executar_demo(
    *,
    dados: Path = Path("dados"),
    porta_base: int = 9101,
    manter: bool = False,
    latencia_ms: float = 40.0,
) -> int:
    """Sobe os cinco servicos como processos e executa consultas de exemplo."""
    with servicos_em_processos(dados, porta_base=porta_base, latencia_ms=latencia_ms) as servicos:
        host, porta = "127.0.0.1", servicos.porta_agregador
        with ClienteAgregador(host, porta, timeout_s=10.0) as cliente:
            print("=" * 72)
            print("DEMONSTRACAO - TEMA 5: AGREGADOR DE PRECOS DE FARMACIAS")
            print("=" * 72)
            print(f"4 farmacias em processos independentes | agregador em {host}:{porta}")
            _imprimir_consultas(cliente)
            print("\n### Estatisticas do agregador")
            print(formatar_stats(cliente.stats()))

        print("\nPara consultar manualmente em outro terminal:")
        print(f"  uv run sd-tema5 cliente --porta {porta} --produto dipirona --modo concorrente")
        print(f"  uv run sd-tema5 cliente --porta {porta} --produtos {' '.join(CESTA_DEMO)}")
        if manter:
            print("\nServicos ativos. Pressione Ctrl+C para encerrar.")
            try:
                while True:
                    time.sleep(0.5)
            except KeyboardInterrupt:
                print("\nEncerrando...")
    return 0
