"""Armazenamento em PostgreSQL: um *schema* por loja, mesmas tabelas do SQLite."""

from __future__ import annotations

import re
from dataclasses import replace
from typing import Any

from psycopg import sql
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from pipelines.vtex.armazenamento import agora
from pipelines.vtex.modelos import ProdutoColetado
from pipelines.vtex.normalizacao import simplificar

_SCHEMA_VALIDO = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")

_DDL = """
CREATE TABLE IF NOT EXISTS produtos (
    sku TEXT PRIMARY KEY,
    nome TEXT NOT NULL,
    marca TEXT,
    gtin TEXT,
    url TEXT NOT NULL UNIQUE,
    imagem TEXT,
    descricao TEXT,
    primeira_vez TIMESTAMPTZ NOT NULL,
    ultima_vez TIMESTAMPTZ NOT NULL
);
CREATE TABLE IF NOT EXISTS precos (
    id BIGSERIAL PRIMARY KEY,
    sku TEXT NOT NULL REFERENCES produtos(sku),
    coletado_em TIMESTAMPTZ NOT NULL,
    preco_centavos INTEGER,
    disponivel BOOLEAN NOT NULL,
    vendedor TEXT
);
CREATE INDEX IF NOT EXISTS idx_precos_sku ON precos(sku, id);
CREATE TABLE IF NOT EXISTS erros (
    id BIGSERIAL PRIMARY KEY,
    url TEXT NOT NULL,
    coletado_em TIMESTAMPTZ NOT NULL,
    erro TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ciclos (
    id BIGSERIAL PRIMARY KEY,
    inicio TIMESTAMPTZ NOT NULL,
    fim TIMESTAMPTZ NOT NULL,
    resumo TEXT NOT NULL
);
"""


def _iso(valor: Any) -> str:
    """Datas saem como texto ISO-8601 (UTC), igual ao SQLite, para serializar em JSON."""
    return str(valor.isoformat(timespec="seconds"))


# Mesma normalizacao de ``simplificar``, feita no banco (sem depender da extensao unaccent).
_BUSCA = r"""
SELECT p.sku, p.nome, p.marca, p.gtin, p.url, p.imagem, pr.preco_centavos, pr.disponivel,
       pr.coletado_em
FROM produtos p
JOIN precos pr ON pr.id = (SELECT MAX(id) FROM precos WHERE sku = p.sku)
CROSS JOIN LATERAL (
    SELECT regexp_replace(
        regexp_replace(
            translate(
                lower(p.nome || ' ' || coalesce(p.marca, '')),
                'áàâãäéèêëíìîïóòôõöúùûüç', 'aaaaaeeeeiiiiooooouuuuc'
            ),
            '[^a-z0-9]+', ' ', 'g'
        ),
        '\y(\d+) (mg|mcg|g|ml)\y', '\1\2', 'g'
    ) AS texto
) AS t
WHERE {condicao}
ORDER BY pr.preco_centavos IS NULL, pr.preco_centavos, p.nome
LIMIT %s
"""


class ArmazenamentoPostgres:
    """Repositorio sobre um pool de conexoes; cada loja usa o proprio schema."""

    def __init__(
        self, dsn: str, schema: str, pool_maximo: int = 10, espera_s: float = 30.0
    ) -> None:
        if not _SCHEMA_VALIDO.match(schema):
            raise ValueError(f"nome de schema invalido: {schema!r}")
        self._schema = schema
        self._pool: ConnectionPool[Any] = ConnectionPool(
            dsn,
            min_size=1,
            max_size=pool_maximo,
            kwargs={
                "row_factory": dict_row,
                "options": f"-c search_path={schema} -c timezone=UTC",
            },
            open=True,
        )
        self._pool.wait(timeout=espera_s)
        with self._pool.connection() as conexao:
            # Evita corrida se duas instancias da mesma loja subirem juntas.
            conexao.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (schema,))
            conexao.execute(
                sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(schema))
            )
            conexao.execute(_DDL.encode())

    def salvar_produto(self, produto: ProdutoColetado, quando: str | None = None) -> bool:
        """Atualiza o catalogo e grava o preco so se mudou. Devolve se houve novo preco."""
        quando = quando or agora()
        with self._pool.connection() as conexao:
            # A URL identifica o produto ja cadastrado: ha lojas que alternam o formato do sku
            # da mesma pagina ("43039" e "00043039").
            anterior = conexao.execute(
                "SELECT sku FROM produtos WHERE url = %s", (produto.url,)
            ).fetchone()
            if anterior is not None:
                produto = replace(produto, sku=anterior["sku"])
            conexao.execute(
                """
                INSERT INTO produtos (sku, nome, marca, gtin, url, imagem, descricao,
                                      primeira_vez, ultima_vez)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s::timestamptz, %s::timestamptz)
                ON CONFLICT (sku) DO UPDATE SET
                    nome = EXCLUDED.nome, marca = EXCLUDED.marca, gtin = EXCLUDED.gtin,
                    url = EXCLUDED.url, imagem = EXCLUDED.imagem,
                    descricao = EXCLUDED.descricao, ultima_vez = EXCLUDED.ultima_vez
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
                "SELECT preco_centavos, disponivel FROM precos WHERE sku = %s "
                "ORDER BY id DESC LIMIT 1",
                (produto.sku,),
            ).fetchone()
            if (
                ultimo is not None
                and ultimo["preco_centavos"] == produto.preco_centavos
                and ultimo["disponivel"] == produto.disponivel
            ):
                return False
            conexao.execute(
                "INSERT INTO precos (sku, coletado_em, preco_centavos, disponivel, vendedor) "
                "VALUES (%s, %s::timestamptz, %s, %s, %s)",
                (produto.sku, quando, produto.preco_centavos, produto.disponivel, produto.vendedor),
            )
            return True

    def registrar_erro(self, url: str, erro: str) -> None:
        """Guarda uma falha de coleta para diagnostico."""
        with self._pool.connection() as conexao:
            conexao.execute(
                "INSERT INTO erros (url, coletado_em, erro) VALUES (%s, %s::timestamptz, %s)",
                (url, agora(), erro),
            )

    def registrar_ciclo(self, inicio: str, resumo: str) -> None:
        """Guarda o resumo (JSON) de um ciclo do pipeline."""
        with self._pool.connection() as conexao:
            conexao.execute(
                "INSERT INTO ciclos (inicio, fim, resumo) "
                "VALUES (%s::timestamptz, %s::timestamptz, %s)",
                (inicio, agora(), resumo),
            )

    def urls_recentes(self, ttl_horas: float) -> set[str]:
        """URLs de produtos coletados ha menos de ``ttl_horas`` (para nao recoletar)."""
        if ttl_horas <= 0:
            return set()
        with self._pool.connection() as conexao:
            linhas = conexao.execute(
                "SELECT url FROM produtos WHERE ultima_vez >= now() - (%s * interval '1 hour')",
                (ttl_horas,),
            ).fetchall()
        return {linha["url"] for linha in linhas}

    def buscar(self, termo: str, limite: int = 20) -> list[dict[str, Any]]:
        """Produtos cujo nome/marca tem todas as palavras do termo, do mais barato ao mais caro."""
        palavras = simplificar(termo).split()
        if not palavras:
            return []
        condicao = sql.SQL(" AND ").join([sql.SQL("t.texto LIKE %s")] * len(palavras))
        consulta = sql.SQL(_BUSCA).format(condicao=condicao)
        with self._pool.connection() as conexao:
            linhas = conexao.execute(
                consulta, (*(f"%{palavra}%" for palavra in palavras), limite)
            ).fetchall()
        return [{**linha, "coletado_em": _iso(linha["coletado_em"])} for linha in linhas]

    def historico(self, sku: str) -> list[dict[str, Any]]:
        """Mudancas de preco de um SKU, da mais antiga para a mais recente."""
        with self._pool.connection() as conexao:
            linhas = conexao.execute(
                "SELECT coletado_em, preco_centavos, disponivel, vendedor "
                "FROM precos WHERE sku = %s ORDER BY id",
                (sku,),
            ).fetchall()
        return [{**linha, "coletado_em": _iso(linha["coletado_em"])} for linha in linhas]

    def contagens(self) -> dict[str, Any]:
        """Totais para o comando de status."""
        with self._pool.connection() as conexao:
            produtos = conexao.execute("SELECT COUNT(*) AS n FROM produtos").fetchone()
            precos = conexao.execute("SELECT COUNT(*) AS n FROM precos").fetchone()
            erros = conexao.execute("SELECT COUNT(*) AS n FROM erros").fetchone()
            ciclo = conexao.execute(
                "SELECT inicio, fim, resumo FROM ciclos ORDER BY id DESC LIMIT 1"
            ).fetchone()
        return {
            "produtos": produtos["n"] if produtos else 0,
            "precos": precos["n"] if precos else 0,
            "erros": erros["n"] if erros else 0,
            "ultimo_ciclo": (
                {
                    "inicio": _iso(ciclo["inicio"]),
                    "fim": _iso(ciclo["fim"]),
                    "resumo": ciclo["resumo"],
                }
                if ciclo
                else None
            ),
        }

    def fechar(self) -> None:
        """Fecha o pool de conexoes."""
        self._pool.close()
