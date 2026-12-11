from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from pipelines.vtex.api import criar_app
from pipelines.vtex.armazenamento import Armazenamento
from pipelines.vtex.falhas import SimuladorFalhas
from pipelines.vtex.modelos import ProdutoColetado

TOKEN = {"X-Admin-Token": "segredo"}


def _banco(tmp_path: Path) -> Armazenamento:
    banco = Armazenamento(tmp_path / "t.sqlite")
    banco.salvar_produto(
        ProdutoColetado(
            sku="1",
            nome="Dorflex 36 Comprimidos",
            url="https://loja.exemplo.com.br/dorflex/p",
            gtin="7891058017507",
            preco_centavos=2599,
            disponivel=True,
        )
    )
    return banco


class _Cenario:
    def __init__(self, tmp_path: Path) -> None:
        self.agora = 0.0
        self.esperas: list[float] = []

        async def dormir(segundos: float) -> None:
            self.esperas.append(segundos)

        app: FastAPI = criar_app(
            "teste",
            _banco(tmp_path),
            falhas=SimuladorFalhas(relogio=lambda: self.agora),
            admin_token="segredo",
            dormir=dormir,
        )
        self.api = TestClient(app)

    def falha(self, **corpo: object) -> int:
        return self.api.put("/api/admin/falhas", json=corpo, headers=TOKEN).status_code

    def buscar(self) -> int:
        return self.api.get("/api/produtos", params={"nome": "dorflex"}).status_code


def test_busca_historico_e_saude(tmp_path: Path) -> None:
    api = _Cenario(tmp_path).api
    corpo = api.get("/api/produtos", params={"nome": "dorflex"}).json()
    assert (corpo["servico"], corpo["status"]) == ("teste", "sucesso")
    item = corpo["resultados"][0]
    assert (item["preco"], item["preco_centavos"], item["gtin"]) == (25.99, 2599, "7891058017507")
    assert api.get("/api/produtos/1/historico").json()["precos"][0]["preco_centavos"] == 2599
    assert api.get("/api/saude").json()["produtos"] == 1


def test_erros_seguem_o_mesmo_formato(tmp_path: Path) -> None:
    api = _Cenario(tmp_path).api
    for url, codigo in (
        ("/api/produtos", 422),
        ("/api/produtos?nome=a&limite=0", 422),
        ("/nada", 404),
    ):
        resposta = api.get(url)
        assert resposta.status_code == codigo
        assert resposta.json()["status"] == "erro"


def test_indisponibilidade_e_recuperacao(tmp_path: Path) -> None:
    cenario = _Cenario(tmp_path)
    assert cenario.falha(modo="indisponivel") == 200
    assert cenario.buscar() == 503
    assert cenario.api.get("/api/saude").status_code == 503
    assert cenario.api.get("/api/vivo").status_code == 200
    assert cenario.falha(modo="normal") == 200
    assert cenario.buscar() == 200


def test_atraso_expira_sozinho(tmp_path: Path) -> None:
    cenario = _Cenario(tmp_path)
    assert cenario.falha(modo="atraso", atraso_ms=3000, duracao_s=10) == 200
    assert cenario.buscar() == 200
    assert cenario.esperas == [3.0]
    cenario.agora = 11.0
    assert cenario.buscar() == 200
    assert cenario.esperas == [3.0]


def test_intermitente_falha_n_vezes_e_volta(tmp_path: Path) -> None:
    cenario = _Cenario(tmp_path)
    assert cenario.falha(modo="intermitente", falhas=2) == 200
    assert [cenario.buscar() for _ in range(3)] == [503, 503, 200]


def test_pedido_de_falha_invalido(tmp_path: Path) -> None:
    cenario = _Cenario(tmp_path)
    assert cenario.falha(modo="atraso") == 422
    assert cenario.falha(modo="intermitente") == 422
    assert cenario.falha(modo="explodir") == 422


def test_admin_exige_token_ou_acesso_local(tmp_path: Path) -> None:
    api = _Cenario(tmp_path).api
    assert api.get("/api/admin/falhas").status_code == 401
    assert api.get("/api/admin/falhas", headers={"X-Admin-Token": "outro"}).status_code == 401
    sem_token = criar_app("teste", _banco(tmp_path))
    assert TestClient(sem_token).get("/api/admin/falhas").status_code == 403
    local = TestClient(sem_token, client=("127.0.0.1", 5000))
    assert local.get("/api/admin/falhas").status_code == 200
    assert local.post("/api/admin/coletar").status_code == 409
