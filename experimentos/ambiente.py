"""Ambiente dos experimentos: quatro farmacias e o backend como processos independentes.

Cada servico e um processo proprio, em porta propria, o mesmo comando usado na demonstracao.
Os bancos das farmacias vem dos dados coletados (copiados, para nao tocar nos originais) ou,
na falta deles, de dados sinteticos gerados com semente fixa.
"""

from __future__ import annotations

import json
import os
import random
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path
from types import TracebackType
from typing import IO, Any, Literal

import httpx2

from backend.config import Politica
from pipelines.vtex.armazenamento import Armazenamento
from pipelines.vtex.modelos import ProdutoColetado
from pipelines.vtex.termos import ler_termos

RAIZ = Path(__file__).resolve().parent.parent
LOJAS = ("paguemenos", "extrafarma", "drogariaspacheco", "venancio")
HOST = "127.0.0.1"
PORTA_LOJAS = 19200
PORTA_BACKEND = 19210
ARQUIVO_TERMOS = RAIZ / "pipelines" / "termos.txt"

Dados = Literal["auto", "reais", "sinteticos"]
# Variaveis que mudariam o comportamento dos processos filhos se herdadas do ambiente do usuario.
_VARIAVEIS_DO_USUARIO = (
    "ADMIN_TOKEN",
    "SERVICOS",
    "TIMEOUT_S",
    "TENTATIVAS",
    "INTERVALO_RETRY_S",
    "LIMITE_FALHAS",
    "TEMPO_ABERTO_S",
    "REGISTRO",
    "DATABASE_URL",
    "REDIS_URL",
)


def termos_dos_experimentos() -> list[str]:
    """Termos de busca: os mesmos que as farmacias coletam."""
    return ler_termos(ARQUIVO_TERMOS)


def _ean13(numero: int) -> str:
    base = f"789{numero:09d}"
    soma = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(base))
    return base + str((10 - soma % 10) % 10)


def gerar_sinteticos(destino: Path, termos: list[str], semente: int = 2026) -> dict[str, Path]:
    """Um banco por farmacia com os mesmos produtos (por GTIN), em ~80% das lojas cada um."""
    sorteio = random.Random(semente)
    marcas = ("EMS", "Medley", "Neo Quimica", "Eurofarma", "Sandoz", "Generico")
    catalogo = [
        (_ean13(i), f"{termo.title()} {marca} 30 Comprimidos", sorteio.randint(500, 6000))
        for i, (termo, marca) in enumerate((t, m) for t in termos for m in marcas)
    ]
    bancos: dict[str, Path] = {}
    for loja in LOJAS:
        caminho = destino / f"{loja}.sqlite"
        banco = Armazenamento(caminho)
        for i, (gtin, nome, centavos) in enumerate(catalogo):
            # O primeiro de cada termo esta em todas as lojas: sempre ha o que comparar.
            if i % len(marcas) and sorteio.random() > 0.8:
                continue
            banco.salvar_produto(
                ProdutoColetado(
                    sku=str(1000 + i),
                    nome=nome,
                    url=f"https://{loja}.exemplo.com.br/{1000 + i}/p",
                    gtin=gtin,
                    preco_centavos=round(centavos * sorteio.uniform(0.9, 1.1)),
                    disponivel=sorteio.random() > 0.05,
                )
            )
        bancos[loja] = caminho
    return bancos


def preparar_bancos(destino: Path, modo: Dados = "auto") -> tuple[dict[str, Path], str]:
    """Devolve os bancos de cada farmacia e a origem usada (``reais`` ou ``sinteticos``)."""
    destino.mkdir(parents=True, exist_ok=True)
    originais = {loja: RAIZ / "dados" / f"{loja}.sqlite" for loja in LOJAS}
    existem = all(caminho.exists() for caminho in originais.values())
    if modo == "reais" and not existem:
        raise FileNotFoundError("faltam dados/*.sqlite; rode a coleta ou use --dados sinteticos")
    if modo == "sinteticos" or not existem:
        return gerar_sinteticos(destino, termos_dos_experimentos()), "sinteticos"
    bancos: dict[str, Path] = {}
    for loja, origem in originais.items():
        bancos[loja] = destino / f"{loja}.sqlite"
        # A API de backup do SQLite copia tambem o que ainda esta no WAL.
        with closing(sqlite3.connect(origem)) as de, closing(sqlite3.connect(bancos[loja])) as para:
            de.backup(para)
    return bancos, "reais"


class Ambiente:
    """Sobe e derruba as farmacias e o backend; permite matar e religar uma farmacia."""

    def __init__(self, bancos: dict[str, Path], politica: Politica, pasta: Path) -> None:
        self._bancos = bancos
        self._politica = politica
        self._pasta = pasta
        self._lojas: dict[str, subprocess.Popen[bytes]] = {}
        self._backend: subprocess.Popen[bytes] | None = None
        self._logs: list[IO[bytes]] = []
        self._http = httpx2.Client(trust_env=False, timeout=5.0)
        pasta.mkdir(parents=True, exist_ok=True)
        self.arquivo_registro = pasta / "registro.jsonl"

    # --- ciclo de vida -----------------------------------------------------------------
    def __enter__(self) -> Ambiente:
        try:
            for loja in LOJAS:
                self._lojas[loja] = self._iniciar_loja(loja)
            self._backend = self._lancar(
                "backend",
                [
                    "-m", "backend", "servir", "--host", HOST, "--porta", str(PORTA_BACKEND),
                    "--timeout-s", str(self._politica.timeout_s),
                    "--tentativas", str(self._politica.tentativas),
                    "--intervalo-s", str(self._politica.intervalo_s),
                    "--limite-falhas", str(self._politica.limite_falhas),
                    "--tempo-aberto-s", str(self._politica.tempo_aberto_s),
                    "--registro", str(self.arquivo_registro),
                    *(a for loja in LOJAS for a in ("--servico", f"{loja}={self.url_loja(loja)}")),
                ],
            )  # fmt: skip
            self._aguardar("backend", self._backend, self.base)
            for loja, processo in self._lojas.items():
                self._aguardar(loja, processo, self.url_loja(loja))
        except BaseException:
            self.parar()
            raise
        return self

    def __exit__(
        self,
        tipo: type[BaseException] | None,
        erro: BaseException | None,
        pilha: TracebackType | None,
    ) -> None:
        self.parar()

    def parar(self) -> None:
        """Encerra todos os processos que este ambiente iniciou."""
        processos = [*self._lojas.values(), *([self._backend] if self._backend else [])]
        for processo in processos:
            if processo.poll() is None:
                processo.terminate()
        for processo in processos:
            try:
                processo.wait(timeout=5)
            except subprocess.TimeoutExpired:
                processo.kill()
                processo.wait()
        self._lojas.clear()
        self._backend = None
        for arquivo in self._logs:
            arquivo.close()
        self._logs.clear()
        self._http.close()

    # --- enderecos -----------------------------------------------------------------------
    @property
    def base(self) -> str:
        """Endereco do backend."""
        return f"http://{HOST}:{PORTA_BACKEND}"

    def url_loja(self, loja: str) -> str:
        """Endereco de uma farmacia."""
        return f"http://{HOST}:{PORTA_LOJAS + LOJAS.index(loja)}"

    # --- farmacias -------------------------------------------------------------------------
    def matar_loja(self, loja: str) -> None:
        """Mata o processo da farmacia (SIGKILL), como uma queda real."""
        processo = self._lojas.pop(loja)
        processo.kill()
        processo.wait()

    def religar_loja(self, loja: str) -> None:
        """Sobe de novo o processo da farmacia e espera ela responder."""
        processo = self._iniciar_loja(loja)
        self._lojas[loja] = processo
        self._aguardar(loja, processo, self.url_loja(loja))

    def falha(self, loja: str, modo: str, **parametros: float) -> None:
        """Configura a falha simulada de uma farmacia pelo endpoint de administracao do backend."""
        resposta = self._http.put(
            f"{self.base}/api/servicos/{loja}/falhas", json={"modo": modo, **parametros}
        )
        resposta.raise_for_status()

    # --- registro ----------------------------------------------------------------------------
    def eventos(self) -> list[dict[str, Any]]:
        """Todos os eventos gravados pelo backend, em ordem cronologica."""
        if not self.arquivo_registro.exists():
            return []
        linhas = self.arquivo_registro.read_text("utf-8").splitlines()
        return [json.loads(linha) for linha in linhas if linha]

    def copiar_registro(self, destino: Path) -> None:
        """Guarda o registro de falhas do backend para consulta posterior."""
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(
            self.arquivo_registro.read_bytes() if self.arquivo_registro.exists() else b""
        )

    # --- internos ----------------------------------------------------------------------------
    def _iniciar_loja(self, loja: str) -> subprocess.Popen[bytes]:
        porta = PORTA_LOJAS + LOJAS.index(loja)
        return self._lancar(
            loja,
            [
                "-m", f"pipelines.{loja}", "servir", "--sem-coleta", "--host", HOST,
                "--porta", str(porta), "--banco", str(self._bancos[loja]),
            ],
        )  # fmt: skip

    def _lancar(self, nome: str, argumentos: list[str]) -> subprocess.Popen[bytes]:
        ambiente = {k: v for k, v in os.environ.items() if k not in _VARIAVEIS_DO_USUARIO}
        ambiente["PYTHONUNBUFFERED"] = "1"
        log = (self._pasta / f"{nome}.log").open("ab")
        self._logs.append(log)
        return subprocess.Popen(
            [sys.executable, *argumentos],
            cwd=RAIZ,
            env=ambiente,
            stdout=log,
            stderr=subprocess.STDOUT,
        )

    def _aguardar(self, nome: str, processo: subprocess.Popen[bytes], url: str) -> None:
        limite = time.monotonic() + 30
        while time.monotonic() < limite:
            if processo.poll() is not None:
                raise RuntimeError(f"{nome} encerrou ao iniciar; veja {self._pasta / nome}.log")
            try:
                if self._http.get(f"{url}/api/vivo").status_code == 200:
                    return
            except httpx2.HTTPError:
                pass
            time.sleep(0.1)
        raise TimeoutError(f"{nome} nao respondeu em 30 s; veja {self._pasta / nome}.log")


def segundos_entre(inicio: datetime, momento: str) -> float:
    """Segundos de ``inicio`` ate o momento ISO 8601 de um evento do registro."""
    return (datetime.fromisoformat(momento) - inicio).total_seconds()
