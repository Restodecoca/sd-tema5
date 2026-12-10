"""Modelos de dados do pipeline."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ProdutoColetado:
    """Produto extraido de uma pagina, ja normalizado (precos em centavos)."""

    sku: str
    nome: str
    url: str
    marca: str | None = None
    gtin: str | None = None
    imagem: str | None = None
    descricao: str | None = None
    preco_centavos: int | None = None
    disponivel: bool = False
    vendedor: str | None = None


@dataclass(slots=True)
class ResumoCiclo:
    """Contadores de um ciclo completo do pipeline."""

    urls_descobertas: int = 0
    urls_ignoradas_recentes: int = 0
    paginas_ok: int = 0
    paginas_com_erro: int = 0
    precos_novos: int = 0
    abortado: str | None = None
