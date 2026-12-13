"""Etapa de carga: SQLite com catalogo atual e historico de precos."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from pipelines.vtex.modelos import ProdutoColetado
from pipelines.vtex.normalizacao import simplificar

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS produtos (
    sku TEXT PRIMARY KEY,
    nome TEXT NOT NULL,
    marca TEXT,
    gtin TEXT,
    url TEXT NOT NULL UNIQUE,
    imagem TEXT,
    descricao TEXT,
    primeira_vez TEXT NOT NULL,
    ultima_vez TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS precos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sku TEXT NOT NULL REFERENCES produtos(sku),
    coletado_em TEXT NOT NULL,
    preco_centavos INTEGER,
    disponivel INTEGER NOT NULL,
    vendedor TEXT
);
CREATE INDEX IF NOT EXISTS idx_precos_sku ON precos(sku, id);
CREATE TABLE IF NOT EXISTS erros (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT NOT NULL,
    coletado_em TEXT NOT NULL,
    erro TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ciclos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    inicio TEXT NOT NULL,
    fim TEXT NOT NULL,
    resumo TEXT NOT NULL
);
"""


def agora() -> str:
    """Instante atual em UTC, formato ISO-8601 (ordenavel como texto)."""
    return datetime.now(UTC).isoformat(timespec="seconds")


class Armazenamento:
    """Acesso ao banco; cada operacao abre e fecha sua propria conexao (thread-safe)."""

    def __init__(self, caminho: Path | str) -> None:
        self._caminho = str(caminho)
        if self._caminho != ":memory:":
            Path(self._caminho).parent.mkdir(parents=True, exist_ok=True)
        with closing(self._conectar()) as conexao:
            conexao.execute("PRAGMA journal_mode = WAL")
            conexao.executescript(_ESQUEMA)

    def fechar(self) -> None:
        """Sem estado a liberar: cada operacao abre e fecha a propria conexao."""

    def _conectar(self) -> sqlite3.Connection:
        conexao = sqlite3.connect(self._caminho, timeout=30.0)
        conexao.row_factory = sqlite3.Row
        return conexao

    def salvar_produto(self, produto: ProdutoColetado, quando: str | None = None) -> bool:
        """Atualiza o catalogo e grava o preco so se mudou. Devolve se houve novo preco."""
        quando = quando or agora()
        with closing(self._conectar()) as conexao, conexao:
            # A URL identifica o produto ja cadastrado: ha lojas que alternam o formato do sku
            # da mesma pagina ("43039" e "00043039").
            anterior = conexao.execute(
                "SELECT sku FROM produtos WHERE url = ?", (produto.url,)
            ).fetchone()
            if anterior is not None:
                produto = replace(produto, sku=anterior["sku"])
            conexao.execute(
                """
                INSERT INTO produtos (sku, nome, marca, gtin, url, imagem, descricao,
                                      primeira_vez, ultima_vez)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(sku) DO UPDATE SET
                    nome = excluded.nome, marca = excluded.marca, gtin = excluded.gtin,
                    url = excluded.url, imagem = excluded.imagem,
                    descricao = excluded.descricao, ultima_vez = excluded.ultima_vez
                """,
                (
                    produto.sku,
                    produto.nome,
                    produto.marca,
                    produto.gtin,
                    produto.url,
                    produto.imagem,
                    produto.descricao,
                    quando,
                    quando,
                ),
            )
            ultimo = conexao.execute(
                "SELECT preco_centavos, disponivel FROM precos WHERE sku = ? ORDER BY id DESC LIMIT 1",
                (produto.sku,),
            ).fetchone()
            if (
                ultimo is not None
                and ultimo["preco_centavos"] == produto.preco_centavos
                and bool(ultimo["disponivel"]) == produto.disponivel
            ):
                return False
            conexao.execute(
                "INSERT INTO precos (sku, coletado_em, preco_centavos, disponivel, vendedor) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    produto.sku,
                    quando,
                    produto.preco_centavos,
                    int(produto.disponivel),
                    produto.vendedor,
                ),
            )
            return True

    def registrar_erro(self, url: str, erro: str) -> None:
        """Guarda uma falha de coleta para diagnostico."""
        with closing(self._conectar()) as conexao, conexao:
            conexao.execute(
                "INSERT INTO erros (url, coletado_em, erro) VALUES (?, ?, ?)", (url, agora(), erro)
            )

    def registrar_ciclo(self, inicio: str, resumo: str) -> None:
        """Guarda o resumo (JSON) de um ciclo do pipeline."""
        with closing(self._conectar()) as conexao, conexao:
            conexao.execute(
                "INSERT INTO ciclos (inicio, fim, resumo) VALUES (?, ?, ?)",
                (inicio, agora(), resumo),
            )

    def urls_recentes(self, ttl_horas: float) -> set[str]:
        """URLs de produtos coletados ha menos de ``ttl_horas`` (para nao recoletar)."""
        if ttl_horas <= 0:
            return set()
        limite = (datetime.now(UTC) - timedelta(hours=ttl_horas)).isoformat(timespec="seconds")
        with closing(self._conectar()) as conexao:
            linhas = conexao.execute(
                "SELECT url FROM produtos WHERE ultima_vez >= ?", (limite,)
            ).fetchall()
        return {linha["url"] for linha in linhas}

    def buscar(self, termo: str, limite: int = 20) -> list[dict[str, Any]]:
        """Produtos cujo nome/marca tem todas as palavras do termo, do mais barato ao mais caro."""
        palavras = simplificar(termo).split()
        if not palavras:
            return []
        # ``condicoes`` so repete um trecho fixo; as palavras vao como parametros.
        condicoes = " AND ".join(["simplifica(p.nome || ' ' || coalesce(p.marca, '')) LIKE ?"] * len(palavras))
        with closing(self._conectar()) as conexao:
            conexao.create_function("simplifica", 1, simplificar, deterministic=True)
            linhas = conexao.execute(
                f"""
                SELECT p.sku, p.nome, p.marca, p.gtin, p.url, p.imagem, pr.preco_centavos,
                       pr.disponivel, pr.coletado_em
                FROM produtos p
                JOIN precos pr ON pr.id = (SELECT MAX(id) FROM precos WHERE sku = p.sku)
                WHERE {condicoes}
                ORDER BY pr.preco_centavos IS NULL, pr.preco_centavos, p.nome
                LIMIT ?
                """,
                (*(f"%{palavra}%" for palavra in palavras), limite),
            ).fetchall()
        return [{**dict(linha), "disponivel": bool(linha["disponivel"])} for linha in linhas]

    def historico(self, sku: str) -> list[dict[str, Any]]:
        """Mudancas de preco de um SKU, da mais antiga para a mais recente."""
        with closing(self._conectar()) as conexao:
            linhas = conexao.execute(
                "SELECT coletado_em, preco_centavos, disponivel, vendedor "
                "FROM precos WHERE sku = ? ORDER BY id",
                (sku,),
            ).fetchall()
        return [{**dict(linha), "disponivel": bool(linha["disponivel"])} for linha in linhas]

    def contagens(self) -> dict[str, Any]:
        """Totais para o comando de status."""
        with closing(self._conectar()) as conexao:
            produtos = conexao.execute("SELECT COUNT(*) FROM produtos").fetchone()[0]
            precos = conexao.execute("SELECT COUNT(*) FROM precos").fetchone()[0]
            erros = conexao.execute("SELECT COUNT(*) FROM erros").fetchone()[0]
            ciclo = conexao.execute(
                "SELECT inicio, fim, resumo FROM ciclos ORDER BY id DESC LIMIT 1"
            ).fetchone()
        return {
            "produtos": produtos,
            "precos": precos,
            "erros": erros,
            "ultimo_ciclo": dict(ciclo) if ciclo is not None else None,
        }
