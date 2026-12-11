import json
from pathlib import Path
from typing import Any

import httpx2
from fastapi.testclient import TestClient

from backend.api import criar_app
from backend.config import Politica, Servico
from backend.registro import Registro
from backend.tests.apoio import DestinoFalso
from pipelines.vtex.api import criar_app as criar_farmacia
from pipelines.vtex.armazenamento import Armazenamento
from pipelines.vtex.modelos import ProdutoColetado

DORFLEX = "7891058017507"
TOKEN = {"X-Admin-Token": "segredo"}


class _Rede(httpx2.AsyncBaseTransport):
    """Liga o backend as APIs de farmacia reais, em memoria; ``fora`` derruba hosts."""

    def __init__(self, transportes: dict[str, httpx2.ASGITransport]) -> None:
        self._transportes = transportes
        self.fora: set[str] = set()

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        host = request.url.host
        if host in self.fora:
            raise httpx2.ConnectError("conexao recusada", request=request)
        return await self._transportes[host].handle_async_request(request)


def _farmacia(pasta: Path, nome: str, centavos: int, *, disponivel: bool = True) -> Any:
    banco = Armazenamento(pasta / f"{nome}.sqlite")
    for sku, titulo, gtin, preco in (
        ("1", f"Dorflex 36 Comprimidos ({nome})", DORFLEX, centavos),
        ("2", f"Dorflex Gel {nome}", None, centavos + 100),
    ):
        banco.salvar_produto(
            ProdutoColetado(
                sku=sku,
                nome=titulo,
                url=f"https://{nome}.exemplo.com.br/{sku}/p",
                gtin=gtin,
                preco_centavos=preco,
                disponivel=disponivel,
            )
        )
    return criar_farmacia(nome, banco, admin_token="segredo")


class _Cenario:
    def __init__(self, pasta: Path, registro: Registro | None = None) -> None:
        apps = {
            "a": _farmacia(pasta, "a", 2399),
            "b": _farmacia(pasta, "b", 1995),
            "c": _farmacia(pasta, "c", 1500, disponivel=False),
        }
        self.rede = _Rede({h: httpx2.ASGITransport(app=app) for h, app in apps.items()})
        self.arquivo = pasta / "registro.jsonl"
        self.api = TestClient(
            criar_app(
                tuple(Servico(h, f"Loja {h.upper()}", f"http://{h}") for h in apps),
                Politica(timeout_s=0.2, intervalo_s=0.0),
                registro=registro or Registro(self.arquivo),
                admin_token="segredo",
                transporte=self.rede,
            )
        )

    def buscar(self, **parametros: Any) -> tuple[int, dict[str, Any]]:
        resposta = self.api.get("/api/busca", params={"nome": "dorflex", **parametros})
        return resposta.status_code, resposta.json()

    def falha(self, servico: str, **corpo: object) -> httpx2.Response:
        return self.api.put(f"/api/servicos/{servico}/falhas", json=corpo, headers=TOKEN)


def _situacoes(corpo: dict[str, Any]) -> dict[str, str]:
    return {s["servico"]: s["situacao"] for s in corpo["servicos"]}


def test_consolida_por_codigo_de_barras(tmp_path: Path) -> None:
    codigo, corpo = _Cenario(tmp_path).buscar()
    assert (codigo, corpo["status"], corpo["total"]) == (200, "completo", 4)
    produto = corpo["produtos"][0]
    assert (produto["gtin"], produto["menor_preco"], produto["economia"]) == (DORFLEX, 19.95, 4.04)
    # A loja sem estoque aparece, mas por ultimo e sem contar no menor preco.
    assert [o["servico"] for o in produto["ofertas"]] == ["b", "a", "c"]
    assert all(len(p["ofertas"]) == 1 for p in corpo["produtos"][1:])


def test_limite_corta_produtos_e_mantem_o_total(tmp_path: Path) -> None:
    _, corpo = _Cenario(tmp_path).buscar(limite=1)
    assert (len(corpo["produtos"]), corpo["total"]) == (1, 4)


def test_resultado_parcial_com_atraso_e_servico_fora(tmp_path: Path) -> None:
    cenario = _Cenario(tmp_path)
    assert cenario.falha("a", modo="atraso", atraso_ms=1000).status_code == 200
    cenario.rede.fora.add("c")
    codigo, corpo = cenario.buscar()
    assert (codigo, corpo["status"]) == (200, "parcial")
    assert _situacoes(corpo) == {"a": "timeout", "b": "sucesso", "c": "erro_conexao"}
    assert [o["servico"] for o in corpo["produtos"][0]["ofertas"]] == ["b"]


def test_todos_fora_responde_503_e_depois_se_recupera(tmp_path: Path) -> None:
    cenario = _Cenario(tmp_path)
    cenario.rede.fora.update("abc")
    codigo, corpo = cenario.buscar()
    assert (codigo, corpo["status"], corpo["produtos"]) == (503, "indisponivel", [])
    cenario.rede.fora.clear()
    assert cenario.buscar()[1]["status"] == "completo"


def test_servicos_registros_e_arquivo(tmp_path: Path) -> None:
    cenario = _Cenario(tmp_path)
    cenario.falha("a", modo="indisponivel")
    cenario.buscar()
    cenario.buscar()
    servicos = {s["servico"]: s for s in cenario.api.get("/api/servicos").json()["servicos"]}
    assert (servicos["a"]["circuito"], servicos["a"]["disponibilidade_pct"]) == ("aberto", 0.0)
    assert servicos["a"]["nova_tentativa_em_s"] > 0
    assert (servicos["b"]["circuito"], servicos["b"]["disponibilidade_pct"]) == ("fechado", 100.0)

    falhas = cenario.api.get("/api/registros", params={"apenas_falhas": True}).json()["eventos"]
    assert {e["servico"] for e in falhas} == {"a"}
    linhas = [json.loads(linha) for linha in cenario.arquivo.read_text("utf-8").splitlines()]
    assert sum(linha["tipo"] == "consulta" for linha in linhas) == 6
    assert [linha["para"] for linha in linhas if linha["tipo"] == "circuito"] == ["aberto"]


def test_administracao_exige_token(tmp_path: Path) -> None:
    cenario = _Cenario(tmp_path)
    assert cenario.api.get("/api/servicos/a/falhas").status_code == 401
    assert cenario.api.get("/api/servicos/zzz/falhas", headers=TOKEN).status_code == 404
    estado = cenario.api.get("/api/servicos/a/falhas", headers=TOKEN).json()
    assert estado["falha"]["modo"] == "normal"
    assert cenario.falha("a", modo="atraso").status_code == 422
    cenario.rede.fora.add("a")
    assert cenario.falha("a", modo="normal").status_code == 502


def test_parametros_invalidos(tmp_path: Path) -> None:
    resposta = _Cenario(tmp_path).api.get("/api/busca")
    assert (resposta.status_code, resposta.json()["status"]) == (422, "erro")


def test_registro_sem_acesso_ao_arquivo_segue_em_memoria(tmp_path: Path) -> None:
    bloqueio = tmp_path / "arquivo"
    bloqueio.write_text("nao e uma pasta")
    registro = Registro(bloqueio / "registro.jsonl")
    registro.circuito("a", "fechado", "aberto", "teste")
    assert registro.eventos()[0]["para"] == "aberto"


def test_historico_no_banco_e_a_busca_nao_depende_dele(tmp_path: Path) -> None:
    destino = DestinoFalso()
    cenario = _Cenario(tmp_path, Registro(destino=destino, intervalo_s=0.01))
    with cenario.api:
        assert cenario.buscar()[1]["status"] == "completo"
        registros = cenario.api.get("/api/registros").json()
        assert registros["fonte"] == "postgres"
        assert {e["servico"] for e in registros["eventos"]} == {"a", "b", "c"}
        assert cenario.api.get("/api/saude").json()["banco"]["ok"] is True

        destino.caido = True  # o banco cai no meio da operacao
        codigo, corpo = cenario.buscar()
        assert (codigo, corpo["status"]) == (200, "completo")
        saude = cenario.api.get("/api/saude")
        assert saude.status_code == 200
        assert saude.json()["banco"]["ok"] is False
        degradado = cenario.api.get("/api/registros").json()
        assert degradado["fonte"] == "memoria"
        assert "indisponivel" in degradado["aviso"]

        destino.caido = False  # ...e volta: o que ficou na fila e gravado
        assert cenario.api.get("/api/registros").json()["fonte"] == "postgres"
        assert len(destino.linhas) == 6
    assert destino.fechado


def test_saude_sem_banco_configurado(tmp_path: Path) -> None:
    corpo = _Cenario(tmp_path).api.get("/api/saude").json()
    assert corpo == {"status": "sucesso", "banco": {"configurado": False}}
