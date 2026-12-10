"""Contrato de armazenamento: SQLite (local), Postgres (producao) e cache Redis o implementam."""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from typing import Any, Protocol

from pipelines.vtex.modelos import ProdutoColetado


class Repositorio(Protocol):
    """Operacoes que o pipeline e o servidor precisam do banco, independentes do SGBD."""

    def salvar_produto(self, produto: ProdutoColetado, quando: str | None = None) -> bool:
        """Atualiza o catalogo e grava o preco so se mudou. Devolve se houve novo preco."""
        ...

    def registrar_erro(self, url: str, erro: str) -> None:
        """Guarda uma falha de coleta para diagnostico."""
        ...

    def registrar_ciclo(self, inicio: str, resumo: str) -> None:
        """Guarda o resumo (JSON) de um ciclo do pipeline."""
        ...

    def urls_recentes(self, ttl_horas: float) -> set[str]:
        """URLs de produtos coletados ha menos de ``ttl_horas``."""
        ...

    def buscar(self, termo: str, limite: int = 20) -> list[dict[str, Any]]:
        """Busca por trecho do nome/marca, com o preco mais recente, do mais barato ao mais caro."""
        ...

    def historico(self, sku: str) -> list[dict[str, Any]]:
        """Mudancas de preco de um SKU, da mais antiga para a mais recente."""
        ...

    def contagens(self) -> dict[str, Any]:
        """Totais para o comando de status."""
        ...

    def fechar(self) -> None:
        """Libera conexoes (pools)."""
        ...


@contextmanager
def fechando(repositorio: Repositorio) -> Generator[Repositorio]:
    """Garante ``fechar()`` ao sair do bloco (``contextlib.closing`` exige ``close``)."""
    try:
        yield repositorio
    finally:
        repositorio.fechar()
