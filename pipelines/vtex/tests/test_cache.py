from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest

from pipelines.vtex.armazenamento import Armazenamento
from pipelines.vtex.cache import RepositorioComCache
from pipelines.vtex.modelos import ProdutoColetado


class RedisFalso:
    """Implementa so o que o cache usa; ``derrubar()`` simula o Redis fora do ar."""

    def __init__(self) -> None:
        self.dados: dict[str, str] = {}
        self.expiracoes: dict[str, int] = {}
        self.fora = False

    def _checar(self) -> None:
        if self.fora:
            raise ConnectionError("redis fora do ar")

    def get(self, name: str) -> str | None:
        self._checar()
        return self.dados.get(name)

    def setex(self, name: str, time: int, value: str) -> object:
        self._checar()
        self.dados[name] = value
        self.expiracoes[name] = time
        return True

    def incr(self, name: str) -> int:
        self._checar()
        novo = int(self.dados.get(name, "0")) + 1
        self.dados[name] = str(novo)
        return novo


class BancoEspiao(Armazenamento):
    """SQLite que conta quantas leituras realmente chegaram ao banco."""

    def __init__(self, caminho: Path) -> None:
        super().__init__(caminho)
        self.leituras = 0

    def buscar(self, termo: str, limite: int = 20) -> list[dict[str, Any]]:
        self.leituras += 1
        return super().buscar(termo, limite)


def _produto(preco: int) -> ProdutoColetado:
    return ProdutoColetado(
        sku="1", nome="Dipirona", url="https://loja/1/p", preco_centavos=preco, disponivel=True
    )


def _montar(tmp_path: Path) -> tuple[RepositorioComCache, BancoEspiao, RedisFalso]:
    banco = BancoEspiao(tmp_path / "t.sqlite")
    redis = RedisFalso()
    return RepositorioComCache(banco, redis, "loja", ttl_s=60), banco, redis


def test_segunda_leitura_vem_do_cache(tmp_path: Path) -> None:
    cache, banco, redis = _montar(tmp_path)
    cache.salvar_produto(_produto(500))
    primeira = cache.buscar("dipirona")
    segunda = cache.buscar("  DIPIRONA ")  # mesma chave: normaliza espacos e caixa
    assert primeira == segunda
    assert banco.leituras == 1
    assert set(redis.expiracoes.values()) == {60}
    stats = cache.contagens()["cache"]
    assert stats["acertos"] >= 1


def test_preco_novo_invalida_e_igual_nao(tmp_path: Path) -> None:
    cache, banco, _ = _montar(tmp_path)
    cache.salvar_produto(_produto(500))
    cache.buscar("dipirona")
    cache.salvar_produto(_produto(500))  # sem mudanca: cache continua valido
    cache.buscar("dipirona")
    assert banco.leituras == 1
    cache.salvar_produto(_produto(400))  # mudou: invalida
    assert cache.buscar("dipirona")[0]["preco_centavos"] == 400
    assert banco.leituras == 2


def test_redis_fora_do_ar_nao_derruba_o_servico(tmp_path: Path) -> None:
    cache, banco, redis = _montar(tmp_path)
    redis.fora = True
    assert cache.salvar_produto(_produto(500)) is True
    assert cache.buscar("dipirona")[0]["preco_centavos"] == 500
    assert cache.buscar("dipirona")[0]["preco_centavos"] == 500
    assert banco.leituras == 2  # sem cache, mas sem erro
    assert cache.historico("1")[0]["preco_centavos"] == 500
    cache.registrar_erro("https://loja/x/p", "falha")
    assert cache.contagens()["erros"] == 1


def test_contagens_refletem_ciclo_novo(tmp_path: Path) -> None:
    cache, _, _ = _montar(tmp_path)
    assert cache.contagens()["ultimo_ciclo"] is None
    cache.registrar_ciclo("2026-11-30T10:00:00+00:00", "{}")
    assert cache.contagens()["ultimo_ciclo"] is not None


def test_urls_recentes_nao_usa_cache(tmp_path: Path) -> None:
    cache, _, _ = _montar(tmp_path)
    cache.salvar_produto(_produto(500))
    assert cache.urls_recentes(24) == {"https://loja/1/p"}


@pytest.mark.skipif(not os.environ.get("TEST_REDIS_URL"), reason="defina TEST_REDIS_URL")
def test_com_redis_real(tmp_path: Path) -> None:
    import redis

    cliente: Any = redis.Redis.from_url(  # pyright: ignore[reportUnknownMemberType]
        os.environ["TEST_REDIS_URL"], decode_responses=True
    )
    loja = f"teste-{os.getpid()}"
    banco = BancoEspiao(tmp_path / "t.sqlite")
    cache = RepositorioComCache(banco, cliente, loja, ttl_s=30)
    try:
        cache.salvar_produto(_produto(500))
        cache.buscar("dipirona")
        cache.buscar("dipirona")
        assert banco.leituras == 1
        chaves = cliente.keys(f"pipeline:{loja}:*")
        assert any(":buscar:" in c for c in chaves)
        assert all(cliente.ttl(c) > 0 for c in chaves if ":buscar:" in c)
    finally:
        for chave in cliente.keys(f"pipeline:{loja}:*"):
            cliente.delete(chave)
