from collections.abc import Iterator
from pathlib import Path

import pytest

from sd_tema5.banco import BancoFarmacia, ProdutoSeed, criar_banco


def produtos_exemplo() -> list[ProdutoSeed]:
    return [
        ProdutoSeed("Arroz Branco Tipo 1 5kg", "alimentos", 2490, 12),
        ProdutoSeed("Arroz Integral 1kg", "alimentos", 890, 7),
        ProdutoSeed("Feijão Carioca 1kg", "alimentos", 799, 20),
        ProdutoSeed("Açúcar Refinado 1kg", "alimentos", 459, 15),
        ProdutoSeed("Café Torrado e Moído 500g", "alimentos", 1899, 9),
    ]


@pytest.fixture
def banco(tmp_path: Path) -> Iterator[BancoFarmacia]:
    caminho = tmp_path / "farmacia.db"
    criar_banco(caminho, produtos_exemplo(), farmacia_nome="Farmácia Teste")
    banco = BancoFarmacia(caminho)
    yield banco
    banco.fechar()


def test_contar_produtos(banco: BancoFarmacia) -> None:
    assert banco.contar() == 5


def test_busca_ignora_caixa_e_acentos(banco: BancoFarmacia) -> None:
    encontrados = banco.buscar("ACUCAR")
    assert [produto.nome for produto in encontrados] == ["Açúcar Refinado 1kg"]


def test_busca_ordena_pelo_menor_preco(banco: BancoFarmacia) -> None:
    encontrados = banco.buscar("arroz")
    assert [produto.preco_centavos for produto in encontrados] == [890, 2490]


def test_busca_com_multiplas_palavras_exige_todas(banco: BancoFarmacia) -> None:
    encontrados = banco.buscar("arroz integral")
    assert len(encontrados) == 1
    assert encontrados[0].nome == "Arroz Integral 1kg"


def test_busca_sem_resultado_retorna_lista_vazia(banco: BancoFarmacia) -> None:
    assert banco.buscar("medicamento inexistente") == []


def test_busca_respeita_limite(banco: BancoFarmacia) -> None:
    encontrados = banco.buscar("arroz", limite=1)
    assert [produto.preco_centavos for produto in encontrados] == [890]


def test_busca_com_caracteres_especiais_nao_quebra(banco: BancoFarmacia) -> None:
    encontrados = banco.buscar('arroz" OR * --')
    assert [produto.nome for produto in encontrados] == [
        "Arroz Integral 1kg",
        "Arroz Branco Tipo 1 5kg",
    ]


def test_busca_com_termo_vazio_retorna_lista_vazia(banco: BancoFarmacia) -> None:
    assert banco.buscar("   ") == []


def test_produto_preserva_preco_em_centavos(banco: BancoFarmacia) -> None:
    produto = banco.buscar("feijao")[0]
    assert produto.preco_centavos == 799
    assert produto.estoque == 20
    assert produto.categoria == "alimentos"


def test_reabrir_banco_mantem_dados(tmp_path: Path) -> None:
    caminho = tmp_path / "persistente.db"
    criar_banco(caminho, produtos_exemplo())
    banco = BancoFarmacia(caminho)
    assert banco.contar() == 5
    banco.fechar()

    banco2 = BancoFarmacia(caminho)
    assert banco2.contar() == 5
    assert banco2.buscar("cafe")[0].nome == "Café Torrado e Moído 500g"
    banco2.fechar()


def test_criar_banco_recriar_apaga_dados_antigos(tmp_path: Path) -> None:
    caminho = tmp_path / "recriar.db"
    criar_banco(caminho, produtos_exemplo())
    criar_banco(caminho, [ProdutoSeed("Dipirona 500mg", "medicamentos", 399, 30)], recriar=True)
    banco = BancoFarmacia(caminho)
    assert banco.contar() == 1
    assert banco.buscar("arroz") == []
    banco.fechar()


def test_criar_banco_sem_recriar_falha_se_existir(tmp_path: Path) -> None:
    caminho = tmp_path / "existente.db"
    criar_banco(caminho, produtos_exemplo())
    with pytest.raises(FileExistsError):
        criar_banco(caminho, produtos_exemplo())


def test_nome_da_farmacia_fica_gravado(tmp_path: Path) -> None:
    caminho = tmp_path / "nome.db"
    criar_banco(caminho, produtos_exemplo(), farmacia_nome="Drogaria Popular")
    banco = BancoFarmacia(caminho)
    assert banco.nome_farmacia() == "Drogaria Popular"
    banco.fechar()


def test_explicar_consultas_inclui_planos_principais(banco: BancoFarmacia) -> None:
    planos = banco.explicar_consultas("arroz")
    nomes = {plano.nome for plano in planos}
    assert {"busca_fts", "contagem", "nome_farmacia"} <= nomes


def test_plano_da_busca_usa_indice_fts(banco: BancoFarmacia) -> None:
    plano = next(plano for plano in banco.explicar_consultas("arroz") if plano.nome == "busca_fts")
    detalhes = " ".join(plano.detalhes)
    assert "produtos_fts" in detalhes
    assert "VIRTUAL TABLE INDEX" in detalhes
    assert "SCAN produtos " not in detalhes


def test_plano_da_contagem_usa_indice_de_cobertura(banco: BancoFarmacia) -> None:
    plano = next(plano for plano in banco.explicar_consultas("arroz") if plano.nome == "contagem")
    assert any("COVERING INDEX" in detalhe for detalhe in plano.detalhes)


def test_plano_do_nome_usa_indice_da_chave(banco: BancoFarmacia) -> None:
    plano = next(
        plano for plano in banco.explicar_consultas("arroz") if plano.nome == "nome_farmacia"
    )
    assert any("USING INDEX" in detalhe for detalhe in plano.detalhes)
