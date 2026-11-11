"""Modelos Pydantic do protocolo de aplicacao.

A validacao fica concentrada na borda (mensagens recebidas), garantindo que
o restante do codigo trabalhe com objetos tipados e ja normalizados.  O
``extra='forbid'`` evita que erros de digitacao passem silenciosamente.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Annotated, Literal, Self, TypeAlias

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    TypeAdapter,
    ValidationError,
    model_validator,
)

from sd_tema5.protocolo import ErroRequisicao

__all__ = [
    "BuscaFarmacia",
    "Comparar",
    "Consultar",
    "Criterio",
    "ErroRequisicao",
    "InfoFarmacia",
    "Modo",
    "Ping",
    "PingAgregador",
    "Stats",
    "validar_requisicao_agregador",
    "validar_requisicao_farmacia",
]

Texto = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
]
Modo: TypeAlias = Literal["sequencial", "concorrente"]
Criterio: TypeAlias = Literal["preco", "nome", "estoque"]
Timeout = Annotated[float, Field(ge=0.05, le=30.0)]


class _Mensagem(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class _Filtros(_Mensagem):
    """Criterio de ordenacao e filtros opcionais de uma busca."""

    ordenar: Criterio = "preco"
    """``preco`` e ``nome`` em ordem crescente; ``estoque`` do maior para o menor."""
    categoria: Texto | None = None
    somente_estoque: bool = False
    """Quando verdadeiro, descarta produtos sem unidades em estoque."""


class BuscaFarmacia(_Filtros):
    """Pedido de busca de um produto em uma farmacia."""

    op: Literal["buscar"]
    produto: Texto
    limite: Annotated[int, Field(ge=1, le=100)] = 20


class Ping(_Mensagem):
    """Verificacao de disponibilidade de uma farmacia."""

    op: Literal["ping"]


class InfoFarmacia(_Mensagem):
    """Pedido de metadados e latencia de uma farmacia."""

    op: Literal["info"]


RequisicaoFarmacia: TypeAlias = Annotated[
    BuscaFarmacia | Ping | InfoFarmacia,
    Field(discriminator="op"),
]
RequisicaoFarmaciaBase: TypeAlias = BuscaFarmacia | Ping | InfoFarmacia


class Consultar(_Filtros):
    """Pedido de consulta de um unico produto ao agregador."""

    op: Literal["consultar"]
    produto: Texto
    modo: Modo = "concorrente"
    timeout_s: Timeout = 2.0


class Comparar(_Filtros):
    """Pedido de comparacao de uma lista de produtos ao agregador."""

    op: Literal["comparar"]
    produtos: Annotated[list[Texto], Field(min_length=1, max_length=10)]
    quantidades: list[Annotated[int, Field(ge=1, le=999)]] | None = None
    """Unidades de cada produto, na mesma ordem de ``produtos`` (padrao: 1 de cada)."""
    modo: Modo = "concorrente"
    timeout_s: Timeout = 2.0

    @model_validator(mode="after")
    def _validar_quantidades(self) -> Self:
        if self.quantidades is not None and len(self.quantidades) != len(self.produtos):
            raise ValueError("quantidades deve ter o mesmo tamanho de produtos")
        return self


class PingAgregador(_Mensagem):
    """Verificacao de disponibilidade do agregador."""

    op: Literal["ping"]


class Stats(_Mensagem):
    """Pedido de estatisticas de uso do agregador."""

    op: Literal["stats"]


RequisicaoAgregador: TypeAlias = Annotated[
    Consultar | Comparar | PingAgregador | Stats,
    Field(discriminator="op"),
]
RequisicaoAgregadorBase: TypeAlias = Consultar | Comparar | PingAgregador | Stats


class ItemPreco(_Mensagem):
    """Produto e preco retornados por uma farmacia."""

    nome: str
    categoria: str
    preco_centavos: int = Field(gt=0)
    estoque: int = Field(ge=0)


class RespostaBusca(_Mensagem):
    """Resposta de busca de uma farmacia."""

    status: Literal["ok"] = "ok"
    op: Literal["buscar"] = "buscar"
    fonte: str
    produto: str
    resultados: list[ItemPreco]
    tempo_ms: float = Field(ge=0)


class RespostaPing(_Mensagem):
    """Resposta de ping de uma farmacia."""

    status: Literal["ok"] = "ok"
    op: Literal["ping"] = "ping"
    fonte: str
    horario: str


class RespostaInfo(_Mensagem):
    """Resposta com metadados e latencia de uma farmacia."""

    status: Literal["ok"] = "ok"
    op: Literal["info"] = "info"
    fonte: str
    produtos: int = Field(ge=0)
    latencia_ms: float = Field(ge=0)
    uptime_s: float = Field(ge=0)


class RespostaErro(_Mensagem):
    """Resposta padrao de erro do protocolo."""

    status: Literal["erro"] = "erro"
    codigo: Literal["requisicao_invalida", "protocolo", "interno"]
    erro: str


TipoFalha: TypeAlias = Literal["conexao", "timeout", "protocolo", "servico"]


class Falha(_Mensagem):
    """Falha de uma fonte durante uma consulta consolidada."""

    fonte: str
    tipo: TipoFalha
    erro: str


class ItemFonte(_Mensagem):
    """Melhor preco de um item em uma fonte."""

    consulta: str
    nome: str
    preco_centavos: int = Field(gt=0)
    quantidade: int = Field(default=1, ge=1)


class ResultadoFonte(_Mensagem):
    """Resultado e tempo de resposta de uma fonte."""

    fonte: str
    ok: bool
    tempo_ms: float = Field(ge=0)
    itens: list[ItemFonte]


class ResultadoConsolidado(_Mensagem):
    """Linha consolidada de preco de uma fonte."""

    fonte: str
    consulta: str
    nome: str
    categoria: str
    preco_centavos: int = Field(gt=0)
    estoque: int = Field(ge=0)


class MelhorItem(_Mensagem):
    """Melhor fonte e preco para um item comparado."""

    consulta: str
    fonte: str
    nome: str
    preco_centavos: int = Field(gt=0)
    quantidade: int = Field(default=1, ge=1)


class RankingFonte(_Mensagem):
    """Custo total e completude de uma fonte na cesta."""

    fonte: str
    total_centavos: int = Field(ge=0)
    completo: bool
    itens_faltantes: list[str]


class Tempos(_Mensagem):
    """Tempos medidos na consulta consolidada."""

    total_ms: float = Field(ge=0)
    por_fonte: dict[str, float]
    sequencial_equivalente_ms: float = Field(ge=0)


class RespostaConsulta(_Mensagem):
    """Resposta consolidada de consulta ou comparacao."""

    status: Literal["ok"] = "ok"
    op: Literal["consultar", "comparar"]
    modo: Modo
    produtos: list[str]
    resultados: list[ResultadoConsolidado]
    melhor: ResultadoConsolidado | None
    por_fonte: list[ResultadoFonte]
    falhas: list[Falha]
    tempos: Tempos
    ranking: list[RankingFonte] | None = None
    melhor_por_item: list[MelhorItem] | None = None


class RespostaPingAgregador(_Mensagem):
    """Resposta de ping do agregador."""

    status: Literal["ok"] = "ok"
    op: Literal["ping"] = "ping"
    servico: str = "agregador"
    horario: str
    fontes: int = Field(ge=0)


class RespostaStats(_Mensagem):
    """Resposta com estatisticas do agregador."""

    status: Literal["ok"] = "ok"
    op: Literal["stats"] = "stats"
    uptime_s: float = Field(ge=0)
    consultas: int = Field(ge=0)
    comparacoes: int = Field(ge=0)
    falhas: int = Field(ge=0)
    modo_sequencial: int = Field(ge=0)
    modo_concorrente: int = Field(ge=0)
    pool_criacoes: int = Field(ge=0)
    pool_reusos: int = Field(ge=0)
    usar_pool: bool
    max_workers: int = Field(ge=1)
    fontes: list[str]


_ADAPTADOR_FARMACIA: TypeAdapter[RequisicaoFarmaciaBase] = TypeAdapter(RequisicaoFarmacia)
_ADAPTADOR_AGREGADOR: TypeAdapter[RequisicaoAgregadorBase] = TypeAdapter(RequisicaoAgregador)


def _detalhar_erro(exc: ValidationError) -> str:
    partes: list[str] = []
    for erro in exc.errors():
        local = ".".join(str(parte) for parte in erro["loc"])
        mensagem = str(erro["msg"])
        partes.append(f"{local}: {mensagem}" if local else mensagem)
    return "; ".join(partes)


def validar_requisicao_farmacia(mensagem: Mapping[str, object]) -> RequisicaoFarmaciaBase:
    """Valida uma mensagem destinada a uma farmacia com Pydantic."""
    try:
        return _ADAPTADOR_FARMACIA.validate_python(dict(mensagem))
    except ValidationError as exc:
        raise ErroRequisicao(f"requisicao invalida: {_detalhar_erro(exc)}") from exc


def validar_requisicao_agregador(mensagem: Mapping[str, object]) -> RequisicaoAgregadorBase:
    """Valida uma mensagem destinada ao agregador com Pydantic."""
    try:
        return _ADAPTADOR_AGREGADOR.validate_python(dict(mensagem))
    except ValidationError as exc:
        raise ErroRequisicao(f"requisicao invalida: {_detalhar_erro(exc)}") from exc
