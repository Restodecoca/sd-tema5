"""Etapa de coleta: download educado (taxa limitada, robots.txt, sem driblar bloqueios)."""

from __future__ import annotations

import gzip
import logging
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class SiteVtex:
    """Identidade de uma loja VTEX monitorada (cada farmacia define a sua)."""

    nome: str
    host: str
    porta_padrao: int

    @property
    def base(self) -> str:
        """URL raiz da loja."""
        return f"https://{self.host}"

    @property
    def user_agent(self) -> str:
        """User-Agent que identifica o projeto perante o site."""
        return f"sd-tema5-pipeline/0.1 (projeto academico de Sistemas Distribuidos; {self.nome})"

    @property
    def banco_padrao(self) -> str:
        """Caminho padrao do banco SQLite desta loja."""
        return f"dados/{self.nome}.sqlite"


class ErroColeta(Exception):
    """Falha recuperavel ao coletar uma URL (a pagina e registrada e o ciclo segue)."""


class AcessoBloqueado(Exception):
    """O site recusou o acesso (403/429 persistente). O ciclo para; nao ha contorno."""


class Fetcher(Protocol):
    """Contrato de qualquer fonte de paginas (HTTP real ou arquivos nos testes)."""

    def baixar(self, url: str) -> str:
        """Devolve o corpo textual de ``url`` ou levanta ``ErroColeta``/``AcessoBloqueado``."""
        ...


def url_permitida(url: str, site: SiteVtex) -> bool:
    """Restringe a coleta a sitemaps e paginas de produto (``/<slug>/p``) do dominio.

    A busca (``/busca``, ``?_q=``, ``map=``...) e proibida pelo robots.txt do site,
    entao nunca e consultada, mesmo que o robots.txt nao possa ser lido.
    """
    partes = urlsplit(url)
    if partes.scheme != "https" or partes.netloc != site.host or partes.query:
        return False
    caminho = partes.path
    if caminho == "/robots.txt" or caminho == "/sitemap.xml":
        return True
    if caminho.startswith("/sitemap/") and caminho.endswith(".xml"):
        return True
    segmentos = [parte for parte in caminho.split("/") if parte]
    return len(segmentos) == 2 and segmentos[1] == "p"


class LimitadorDeTaxa:
    """Garante um intervalo minimo entre inicios de requisicoes (valido entre threads)."""

    def __init__(
        self,
        intervalo_s: float,
        relogio: Callable[[], float] = time.monotonic,
        dormir: Callable[[float], None] = time.sleep,
    ) -> None:
        self._intervalo_s = intervalo_s
        self._relogio = relogio
        self._dormir = dormir
        self._lock = threading.Lock()
        self._proximo = 0.0

    def aguardar(self) -> None:
        """Bloqueia ate a proxima requisicao poder comecar."""
        with self._lock:
            agora = self._relogio()
            espera = max(0.0, self._proximo - agora)
            self._proximo = max(agora, self._proximo) + self._intervalo_s
        if espera > 0:
            self._dormir(espera)


class HttpFetcher:
    """Fetcher HTTP com limite de taxa, repeticao com recuo e respeito ao robots.txt."""

    def __init__(
        self,
        site: SiteVtex,
        intervalo_s: float = 1.0,
        timeout_s: float = 30.0,
        tentativas: int = 3,
        respeitar_robots: bool = True,
    ) -> None:
        self._site = site
        self._limitador = LimitadorDeTaxa(intervalo_s)
        self._timeout_s = timeout_s
        self._tentativas = tentativas
        self._respeitar_robots = respeitar_robots
        self._robots: RobotFileParser | None = None
        self._lock = threading.Lock()

    def baixar(self, url: str) -> str:
        """Baixa ``url`` aplicando as regras de boa conduta."""
        if not url_permitida(url, self._site):
            raise ErroColeta(f"URL fora do escopo permitido: {url}")
        robots_url = f"{self._site.base}/robots.txt"
        if self._respeitar_robots and url != robots_url and not self._robots_permite(url):
            raise ErroColeta(f"bloqueada pelo robots.txt: {url}")
        return self._requisitar(url)

    def _robots_permite(self, url: str) -> bool:
        with self._lock:
            if self._robots is None:
                parser = RobotFileParser()
                parser.parse(self._requisitar(f"{self._site.base}/robots.txt").splitlines())
                self._robots = parser
            robots = self._robots
        return robots.can_fetch(self._site.user_agent, url)

    def _requisitar(self, url: str) -> str:
        ultimo_erro = "sem tentativas"
        for tentativa in range(1, self._tentativas + 1):
            self._limitador.aguardar()
            pedido = urllib.request.Request(
                url,
                headers={
                    "User-Agent": self._site.user_agent,
                    "Accept-Encoding": "gzip",
                    "Accept-Language": "pt-BR,pt;q=0.9",
                },
            )
            try:
                with urllib.request.urlopen(pedido, timeout=self._timeout_s) as resposta:
                    corpo: bytes = resposta.read()
                    if resposta.headers.get("Content-Encoding") == "gzip":
                        corpo = gzip.decompress(corpo)
                    return corpo.decode("utf-8", errors="replace")
            except urllib.error.HTTPError as exc:
                if exc.code == 403:
                    raise AcessoBloqueado(f"403 em {url}: o site bloqueia este cliente") from exc
                if exc.code == 404:
                    raise ErroColeta(f"404 em {url}") from exc
                ultimo_erro = f"HTTP {exc.code}"
                if exc.code == 429 and tentativa == self._tentativas:
                    raise AcessoBloqueado(f"429 persistente em {url}") from exc
                espera = _espera_retry_after(exc.headers.get("Retry-After"), tentativa)
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                ultimo_erro = f"{type(exc).__name__}: {exc}"
                espera = 2.0**tentativa
            logger.warning("falha em %s (%s); tentativa %d", url, ultimo_erro, tentativa)
            if tentativa < self._tentativas:
                time.sleep(espera)
        raise ErroColeta(f"{ultimo_erro} em {url}")


def _espera_retry_after(valor: str | None, tentativa: int) -> float:
    if valor is not None and valor.isdigit():
        return min(float(valor), 60.0)
    return float(2**tentativa)
