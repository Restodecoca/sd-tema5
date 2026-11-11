"""Persistencia em SQLite das farmacias.

O banco e criado uma unica vez (semeadura) e consultado em modo somente
leitura pelos servicos.  A busca usa FTS5 com prefixo, o que permite
encontrar "dipirona" em "Dipirona Monoidratada 500mg 20cp" sem varrer a tabela.
"""

from __future__ import annotations

import re
import sqlite3
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final
from urllib.parse import quote

from sd_tema5.normalizacao import normalizar

VERSAO_ESQUEMA: Final = "1"
OPERADORES_FTS: Final = frozenset({"and", "or", "not", "near"})
LIMITE_MAXIMO_BUSCA: Final = 100
ORDEM_SQL: Final = {
    "preco": "p.preco_centavos ASC, p.nome ASC",
    "nome": "p.nome ASC, p.preco_centavos ASC",
    "estoque": "p.estoque DESC, p.preco_centavos ASC, p.nome ASC",
}


def _sql_busca(ordenar: str, *, categoria: bool, somente_estoque: bool) -> str:
    """Monta o SELECT da busca; so ``ORDEM_SQL`` (lista fechada) entra no texto."""
    condicoes = ["produtos_fts MATCH ?"]
    if categoria:
        condicoes.append("lower(p.categoria) = ?")
    if somente_estoque:
        condicoes.append("p.estoque > 0")
    return (
        "SELECT p.id, p.nome, p.categoria, p.preco_centavos, p.estoque "
        "FROM produtos_fts JOIN produtos AS p ON p.id = produtos_fts.rowid "
        f"WHERE {' AND '.join(condicoes)} "
        f"ORDER BY {ORDEM_SQL[ordenar]} LIMIT ?"
    )


SQL_BUSCA: Final = _sql_busca("preco", categoria=False, somente_estoque=False)
SQL_CONTAGEM: Final = "SELECT COUNT(*) AS total FROM produtos"
SQL_NOME_FARMACIA: Final = "SELECT valor FROM meta WHERE chave = 'farmacia_nome'"
PRAGMAS_LEITURA: Final = (
    "PRAGMA query_only = ON",
    "PRAGMA mmap_size = 67108864",
    "PRAGMA cache_size = -16000",
    "PRAGMA temp_store = MEMORY",
    "PRAGMA busy_timeout = 5000",
)


@dataclass(frozen=True, slots=True)
class ProdutoSeed:
    """Produto usado para popular o banco de uma farmacia."""

    nome: str
    categoria: str
    preco_centavos: int
    estoque: int


@dataclass(frozen=True, slots=True)
class Produto:
    """Produto retornado por uma busca."""

    id: int
    nome: str
    categoria: str
    preco_centavos: int
    estoque: int


@dataclass(frozen=True, slots=True)
class PlanoConsulta:
    """Plano devolvido pelo ``EXPLAIN QUERY PLAN`` de uma consulta."""

    nome: str
    sql: str
    detalhes: tuple[str, ...]


def _tokens_busca(termo: str) -> list[str]:
    return [token for token in re.findall(r"\w+", normalizar(termo)) if token not in OPERADORES_FTS]


def _consulta_fts(termo: str) -> str:
    """Monta uma expressao FTS5 segura (tokens entre aspas + prefixo)."""
    tokens = _tokens_busca(termo)
    return " AND ".join(f'"{token}"*' for token in tokens)


def _uri_somente_leitura(caminho: Path) -> str:
    return f"file:{quote(str(caminho.resolve()))}?mode=ro"


def criar_banco(
    caminho: Path,
    produtos: Sequence[ProdutoSeed],
    *,
    farmacia_nome: str = "Farmácia",
    recriar: bool = False,
) -> None:
    """Cria e popula o banco SQLite de uma farmacia.

    Levanta ``FileExistsError`` se o arquivo ja existe e ``recriar`` e falso,
    evitando sobrescrever dados acidentalmente.
    """
    caminho = caminho.resolve()
    if caminho.exists():
        if not recriar:
            raise FileExistsError(f"banco ja existe: {caminho}")
        for sufixo in ("", "-wal", "-shm"):
            arquivo = caminho.with_name(caminho.name + sufixo)
            arquivo.unlink(missing_ok=True)
    caminho.parent.mkdir(parents=True, exist_ok=True)

    conexao = sqlite3.connect(caminho)
    try:
        conexao.executescript(
            """
            PRAGMA journal_mode = WAL;
            PRAGMA synchronous = NORMAL;
            PRAGMA temp_store = MEMORY;
            CREATE TABLE produtos (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                nome            TEXT    NOT NULL,
                nome_normalizado TEXT   NOT NULL,
                categoria       TEXT    NOT NULL,
                preco_centavos  INTEGER NOT NULL CHECK (preco_centavos > 0),
                estoque         INTEGER NOT NULL CHECK (estoque >= 0)
            );
            CREATE INDEX idx_produtos_preco ON produtos (preco_centavos);
            CREATE VIRTUAL TABLE produtos_fts USING fts5(
                nome_normalizado,
                content = 'produtos',
                content_rowid = 'id',
                tokenize = 'unicode61 remove_diacritics 2'
            );
            CREATE TABLE meta (
                chave TEXT PRIMARY KEY,
                valor TEXT NOT NULL
            );
            """
        )
        conexao.executemany(
            """
            INSERT INTO produtos (nome, nome_normalizado, categoria, preco_centavos, estoque)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (
                    produto.nome,
                    normalizar(produto.nome),
                    produto.categoria,
                    produto.preco_centavos,
                    produto.estoque,
                )
                for produto in produtos
            ],
        )
        conexao.execute(
            """
            INSERT INTO produtos_fts (rowid, nome_normalizado)
            SELECT id, nome_normalizado FROM produtos
            """
        )
        conexao.executemany(
            "INSERT INTO meta (chave, valor) VALUES (?, ?)",
            [
                ("schema_version", VERSAO_ESQUEMA),
                ("farmacia_nome", farmacia_nome),
                ("quantidade_produtos", str(len(produtos))),
            ],
        )
        conexao.commit()
        conexao.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        conexao.close()


class BancoFarmacia:
    """Repositorio somente leitura, com uma conexao SQLite por thread."""

    def __init__(self, caminho: Path) -> None:
        self._caminho = caminho.resolve()
        if not self._caminho.exists():
            raise FileNotFoundError(f"banco nao encontrado: {self._caminho}")
        self._conexoes: dict[int, sqlite3.Connection] = {}
        self._lock = threading.Lock()
        self._fechado = False

    @property
    def caminho(self) -> Path:
        """Caminho do arquivo SQLite aberto."""
        return self._caminho

    def _conexao(self) -> sqlite3.Connection:
        if self._fechado:
            raise RuntimeError("banco ja foi fechado")
        ident = threading.get_ident()
        with self._lock:
            existente = self._conexoes.get(ident)
        if existente is not None:
            return existente
        conexao = sqlite3.connect(
            _uri_somente_leitura(self._caminho),
            uri=True,
            check_same_thread=False,
        )
        conexao.row_factory = sqlite3.Row
        for pragma in PRAGMAS_LEITURA:
            conexao.execute(pragma)
        with self._lock:
            self._conexoes[ident] = conexao
        return conexao

    def buscar(
        self,
        termo: str,
        *,
        limite: int = 20,
        ordenar: str = "preco",
        categoria: str | None = None,
        somente_estoque: bool = False,
    ) -> list[Produto]:
        """Busca produtos por prefixo FTS5.

        ``ordenar`` aceita ``preco`` (padrao, menor primeiro), ``nome`` ou
        ``estoque`` (maior primeiro). ``categoria`` e ``somente_estoque``
        filtram no proprio SQL, antes do ``LIMIT``.
        """
        if limite <= 0:
            return []
        if ordenar not in ORDEM_SQL:
            raise ValueError(f"criterio de ordenacao desconhecido: {ordenar!r}")
        expressao = _consulta_fts(termo)
        if not expressao:
            return []
        limite = min(limite, LIMITE_MAXIMO_BUSCA)
        categoria_normalizada = normalizar(categoria) if categoria else ""
        parametros: list[object] = [expressao]
        if categoria_normalizada:
            parametros.append(categoria_normalizada)
        parametros.append(limite)
        sql = _sql_busca(
            ordenar, categoria=bool(categoria_normalizada), somente_estoque=somente_estoque
        )
        linhas = self._conexao().execute(sql, parametros).fetchall()
        return [
            Produto(
                id=int(linha["id"]),
                nome=str(linha["nome"]),
                categoria=str(linha["categoria"]),
                preco_centavos=int(linha["preco_centavos"]),
                estoque=int(linha["estoque"]),
            )
            for linha in linhas
        ]

    def contar(self) -> int:
        """Quantidade de produtos cadastrados na farmacia."""
        linha = self._conexao().execute(SQL_CONTAGEM).fetchone()
        return int(linha["total"]) if linha is not None else 0

    def nome_farmacia(self) -> str:
        """Nome da farmacia gravado nos metadados do banco."""
        linha = self._conexao().execute(SQL_NOME_FARMACIA).fetchone()
        return str(linha["valor"]) if linha is not None else "Farmácia"

    def explicar_consultas(self, termo: str = "dipirona") -> list[PlanoConsulta]:
        """Devolve ``EXPLAIN QUERY PLAN`` das consultas executadas em producao."""
        expressao = _consulta_fts(termo) or _consulta_fts("produto")
        consultas: list[tuple[str, str, tuple[object, ...]]] = [
            ("busca_fts", SQL_BUSCA, (expressao, 20)),
            ("contagem", SQL_CONTAGEM, ()),
            ("nome_farmacia", SQL_NOME_FARMACIA, ()),
        ]
        planos: list[PlanoConsulta] = []
        for nome, sql, parametros in consultas:
            linhas = self._conexao().execute(f"EXPLAIN QUERY PLAN {sql}", parametros).fetchall()
            planos.append(
                PlanoConsulta(
                    nome=nome,
                    sql=" ".join(sql.split()),
                    detalhes=tuple(str(linha["detail"]) for linha in linhas),
                )
            )
        return planos

    def fechar(self) -> None:
        """Fecha todas as conexoes abertas por threads deste repositorio."""
        with self._lock:
            conexoes = list(self._conexoes.values())
            self._conexoes.clear()
            self._fechado = True
        for conexao in conexoes:
            try:
                conexao.close()
            except sqlite3.Error:
                pass

    def fechar_conexao_da_thread(self) -> None:
        """Fecha a conexao SQLite pertencente a thread atual, se existir."""
        ident = threading.get_ident()
        with self._lock:
            conexao = self._conexoes.pop(ident, None)
        if conexao is not None:
            try:
                conexao.close()
            except sqlite3.Error:
                pass
