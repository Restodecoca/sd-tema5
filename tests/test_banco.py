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


@pytest.fixture
def banco_misto(tmp_path: Path) -> Iterator[BancoFarmacia]:
    caminho = tmp_path / "misto.db"
    criar_banco(
        caminho,
        [
            ProdutoSeed("Sabonete Neutro 90g", "higiene", 299, 35),
            ProdutoSeed("Sabonete Antisséptico 90g", "higiene", 450, 0),
            ProdutoSeed("Sabonete Líquido 250ml", "higiene", 890, 12),
            ProdutoSeed("Sabonete Medicinal 80g", "saude", 650, 4),
        ],
        farmacia_nome="Farmácia Mista",
    )
    banco = BancoFarmacia(caminho)
    yield banco
    banco.fechar()


def test_ordenar_por_nome(banco_misto: BancoFarmacia) -> None:
    nomes = [produto.nome for produto in banco_misto.buscar("sabonete", ordenar="nome")]
    assert nomes == sorted(nomes)


def test_ordenar_por_estoque_do_maior_para_o_menor(banco_misto: BancoFarmacia) -> None:
    estoques = [produto.estoque for produto in banco_misto.buscar("sabonete", ordenar="estoque")]
    assert estoques == [35, 12, 4, 0]


def test_filtrar_por_categoria_ignora_caixa_e_acentos(banco_misto: BancoFarmacia) -> None:
    higiene = banco_misto.buscar("sabonete", categoria="HIGIENE")
    assert {produto.categoria for produto in higiene} == {"higiene"}
    assert len(higiene) == 3
    assert [produto.nome for produto in banco_misto.buscar("sabonete", categoria="saúde")] == [
        "Sabonete Medicinal 80g"
    ]


def test_filtrar_somente_com_estoque(banco_misto: BancoFarmacia) -> None:
    encontrados = banco_misto.buscar("sabonete", somente_estoque=True)
    assert len(encontrados) == 3
    assert all(produto.estoque > 0 for produto in encontrados)


def test_filtros_sao_aplicados_antes_do_limite(banco_misto: BancoFarmacia) -> None:
    # O mais barato (R$ 2,99) e o unico de higiene com estoque; sem estoque
    # o segundo da lista de higiene por preco seria o item zerado.
    encontrados = banco_misto.buscar(
        "sabonete", categoria="higiene", somente_estoque=True, limite=2
    )
    assert [produto.preco_centavos for produto in encontrados] == [299, 890]


def test_criterio_de_ordenacao_desconhecido_e_rejeitado(banco_misto: BancoFarmacia) -> None:
    with pytest.raises(ValueError):
        banco_misto.buscar("sabonete", ordenar="; DROP TABLE produtos")
