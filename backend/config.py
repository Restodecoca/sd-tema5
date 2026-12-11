"""Configuracao do backend: servicos consultados e parametros de tolerancia a falhas."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit

NOMES = {
    "paguemenos": "Pague Menos",
    "extrafarma": "Extrafarma",
    "drogariaspacheco": "Drogarias Pacheco",
    "venancio": "Drogaria Venancio",
}
SERVICOS_PADRAO = ",".join(
    f"{identificador}=http://127.0.0.1:{9200 + i}" for i, identificador in enumerate(NOMES)
)


@dataclass(frozen=True, slots=True)
class Servico:
    """Um servico de farmacia remoto."""

    id: str
    nome: str
    url: str


@dataclass(frozen=True, slots=True)
class Politica:
    """Parametros de timeout, retry e Circuit Breaker.

    Os servicos respondem do proprio banco em dezenas de milissegundos; 2 s deixam folga
    para a rede entre maquinas sem prender o usuario. No pior caso uma busca leva
    3 x 2 s + 0,2 s + 0,4 s = 6,6 s, e so ate o circuito do servico abrir.
    """

    timeout_s: float = 2.0
    tentativas: int = 3
    intervalo_s: float = 0.2
    limite_falhas: int = 5
    tempo_aberto_s: float = 15.0

    def __post_init__(self) -> None:
        if self.timeout_s <= 0 or self.tempo_aberto_s <= 0 or self.intervalo_s < 0:
            raise ValueError("timeout e tempo aberto devem ser positivos; intervalo, nao negativo")
        if not 1 <= self.tentativas <= 10:
            raise ValueError("tentativas deve estar entre 1 e 10")
        if self.limite_falhas < 1:
            raise ValueError("limite de falhas deve ser maior que zero")

    def intervalo_antes(self, tentativa: int) -> float:
        """Espera antes da tentativa ``tentativa`` (a partir da 2a): dobra a cada vez."""
        return self.intervalo_s * float(2 ** (tentativa - 2))


def ler_servicos(texto: str) -> tuple[Servico, ...]:
    """Interpreta ``id=url,id=url``, o formato de ``--servico`` e da variavel SERVICOS."""
    servicos: dict[str, Servico] = {}
    for parte in (p.strip() for p in texto.split(",")):
        if not parte:
            continue
        identificador, _, url = (trecho.strip() for trecho in parte.partition("="))
        endereco = urlsplit(url)
        if not identificador or endereco.scheme not in ("http", "https") or not endereco.netloc:
            raise ValueError(f"servico invalido: {parte!r} (use id=http://host:porta)")
        if identificador in servicos:
            raise ValueError(f"servico repetido: {identificador!r}")
        nome = NOMES.get(identificador, identificador)
        servicos[identificador] = Servico(identificador, nome, url.rstrip("/"))
    if not servicos:
        raise ValueError("nenhum servico configurado")
    return tuple(servicos.values())
