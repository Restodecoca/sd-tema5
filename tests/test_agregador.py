import time
from concurrent.futures import ThreadPoolExecutor
from typing import cast

import pytest
from pydantic import ValidationError

from sd_tema5.agregador import (
    ConfiguracaoAgregador,
    FonteConfig,
    ServicoAgregador,
)
from sd_tema5.dados import CESTA_DEMO, FARMACIAS
from sd_tema5.farmacia import ConfiguracaoFarmacia, ServicoFarmacia
from sd_tema5.protocolo import Conexao
from tests.apoio import Infra

ESPERA_SEGURANCA_S = 2.0


def enviar(infra: Infra, mensagem: dict[str, object]) -> dict[str, object]:
    with Conexao.conectar(*infra.agregador.endereco, timeout_s=ESPERA_SEGURANCA_S) as conexao:
        conexao.enviar(mensagem)
        return conexao.receber()


def consultar(
    infra: Infra,
    produto: str,
    *,
    modo: str = "concorrente",
    timeout_s: float = 2.0,
) -> dict[str, object]:
    return enviar(
        infra,
        {
            "op": "consultar",
            "produto": produto,
            "modo": modo,
            "timeout_s": timeout_s,
        },
    )


def lista(resposta: dict[str, object], campo: str) -> list[dict[str, object]]:
    valor = resposta[campo]
    assert isinstance(valor, list)
    itens = cast("list[object]", valor)
    return [cast("dict[str, object]", item) for item in itens]


def tempo_total(resposta: dict[str, object]) -> float:
    tempos = resposta["tempos"]
    assert isinstance(tempos, dict)
    valores = cast("dict[str, object]", tempos)
    valor = valores["total_ms"]
    assert isinstance(valor, float)
    return valor


def test_configuracao_rejeita_fontes_com_nome_repetido() -> None:
    with pytest.raises(ValidationError):
        ConfiguracaoAgregador(
            fontes=[
                FonteConfig(nome="A", porta=1),
                FonteConfig(nome="A", porta=2),
            ]
        )


def test_consulta_concorrente_consolida_as_quatro_fontes(infra: Infra) -> None:
    resposta = consultar(infra, "dipirona")
    assert resposta["status"] == "ok"
    assert resposta["op"] == "consultar"
    assert resposta["modo"] == "concorrente"
    assert resposta["produtos"] == ["dipirona"]

    resultados = lista(resposta, "resultados")
    assert len(resultados) == 4
    assert {item["fonte"] for item in resultados} == {f.nome for f in FARMACIAS}
    precos = [cast("int", item["preco_centavos"]) for item in resultados]
    assert precos == sorted(precos)

    melhor = resposta["melhor"]
    assert isinstance(melhor, dict)
    assert melhor["preco_centavos"] == precos[0]

    por_fonte = lista(resposta, "por_fonte")
    assert len(por_fonte) == 4
    assert all(item["ok"] is True for item in por_fonte)
    assert lista(resposta, "falhas") == []

    tempos = resposta["tempos"]
    assert isinstance(tempos, dict)
    assert len(cast("dict[str, object]", tempos["por_fonte"])) == 4
    assert tempo_total(resposta) > 0


def test_consulta_sequencial_retorna_mesmos_resultados(infra: Infra) -> None:
    concorrente = consultar(infra, "dipirona", modo="concorrente")
    sequencial = consultar(infra, "dipirona", modo="sequencial")
    assert sequencial["modo"] == "sequencial"
    assert sequencial["resultados"] == concorrente["resultados"]
    assert tempo_total(sequencial) >= 0
    tempos = cast("dict[str, object]", sequencial["tempos"])
    assert cast("float", tempos["sequencial_equivalente_ms"]) > 0


def test_comparacao_de_lista_gera_ranking(infra: Infra) -> None:
    resposta = enviar(
        infra,
        {
            "op": "comparar",
            "produtos": list(CESTA_DEMO),
            "modo": "concorrente",
        },
    )
    assert resposta["status"] == "ok"
    assert resposta["op"] == "comparar"
    assert resposta["produtos"] == list(CESTA_DEMO)

    ranking = lista(resposta, "ranking")
    assert len(ranking) == 4
    assert all(item["completo"] is True for item in ranking)
    totais = [cast("int", item["total_centavos"]) for item in ranking]
    assert totais == sorted(totais)
    assert ranking[0]["fonte"] in {f.nome for f in FARMACIAS}

    melhor_por_item = lista(resposta, "melhor_por_item")
    assert len(melhor_por_item) == 4
    assert {item["consulta"] for item in melhor_por_item} == set(CESTA_DEMO)


def test_comparacao_marca_fonte_incompleta(infra: Infra) -> None:
    resposta = enviar(
        infra,
        {"op": "comparar", "produtos": ["desodorante", "dipirona"], "modo": "concorrente"},
    )
    ranking = {cast("str", item["fonte"]): item for item in lista(resposta, "ranking")}
    incompleta = next(item for item in ranking.values() if item["completo"] is False)
    assert incompleta["itens_faltantes"] == ["desodorante"]
    assert incompleta["fonte"] == "Drogaria Bem-Estar"
    assert all(
        item["completo"] is False
        for item in ranking.values()
        if item["fonte"] == incompleta["fonte"]
    )


def test_fonte_desligada_nao_impede_consulta(infra: Infra) -> None:
    infra.farmacias["a"].parar()
    resposta = consultar(infra, "dipirona")
    assert resposta["status"] == "ok"
    assert len(lista(resposta, "resultados")) == 3
    falhas = lista(resposta, "falhas")
    assert len(falhas) == 1
    assert falhas[0]["fonte"] == "Farmácia Saúde"
    assert falhas[0]["tipo"] == "conexao"


def test_fonte_lenta_respeita_timeout(infra: Infra) -> None:
    infra.farmacias["b"].latencia_ms = 1500.0
    resposta = consultar(infra, "dipirona", timeout_s=0.2)
    assert resposta["status"] == "ok"
    assert len(lista(resposta, "resultados")) == 3
    falhas = lista(resposta, "falhas")
    assert len(falhas) == 1
    assert falhas[0]["tipo"] == "timeout"
    assert tempo_total(resposta) < 900.0


def test_recupera_apos_falha_de_fonte(infra: Infra) -> None:
    infra.farmacias["b"].latencia_ms = 1200.0
    falha = consultar(infra, "dipirona", timeout_s=0.15)
    assert len(lista(falha, "falhas")) == 1

    infra.farmacias["b"].latencia_ms = 0.0
    resposta = consultar(infra, "dipirona")
    assert len(lista(resposta, "falhas")) == 0
    assert len(lista(resposta, "resultados")) == 4


def test_ping_e_estatisticas(infra: Infra) -> None:
    ping = enviar(infra, {"op": "ping"})
    assert ping["status"] == "ok"
    assert ping["fontes"] == 4

    antes = enviar(infra, {"op": "stats"})
    assert antes["consultas"] == 0

    consultar(infra, "paracetamol")
    consultar(infra, "soro")
    depois = enviar(infra, {"op": "stats"})
    assert depois["consultas"] == 2
    assert depois["modo_concorrente"] == 2
    assert depois["modo_sequencial"] == 0
    assert cast("int", depois["pool_reusos"]) > 0


def test_estatisticas_contam_comparacoes(infra: Infra) -> None:
    enviar(infra, {"op": "comparar", "produtos": ["paracetamol", "soro"]})
    stats = enviar(infra, {"op": "stats"})
    assert stats["comparacoes"] == 1
    assert stats["consultas"] == 1


def test_requisicao_invalida_mantem_conexao(infra: Infra) -> None:
    with Conexao.conectar(*infra.agregador.endereco, timeout_s=2.0) as conexao:
        conexao.enviar({"op": "consultar"})
        erro = conexao.receber()
        assert erro["status"] == "erro"
        assert erro["codigo"] == "requisicao_invalida"
        conexao.enviar({"op": "ping"})
        assert conexao.receber()["status"] == "ok"


def test_varios_clientes_simultaneos(infra: Infra) -> None:
    def cliente(indice: int) -> bool:
        resposta = consultar(infra, "dipirona")
        return resposta["status"] == "ok" and len(lista(resposta, "resultados")) == 4

    with ThreadPoolExecutor(max_workers=8) as executor:
        resultados = list(executor.map(cliente, range(16)))
    assert all(resultados)


def test_concorrencia_e_mais_rapida_que_sequencial_com_latencia(infra: Infra) -> None:
    for farmacia in infra.farmacias.values():
        farmacia.latencia_ms = 60.0
    consultar(infra, "dipirona")  # aquecimento

    sequencial = consultar(infra, "dipirona", modo="sequencial")
    concorrente = consultar(infra, "dipirona", modo="concorrente")
    assert tempo_total(concorrente) < tempo_total(sequencial) * 0.6


def test_timeout_limita_o_prazo_total_por_fonte(infra: Infra) -> None:
    infra.farmacias["a"].latencia_ms = 150.0
    resposta = enviar(
        infra,
        {
            "op": "comparar",
            "produtos": ["dipirona", "soro"],
            "timeout_s": 0.2,
        },
    )
    falhas = lista(resposta, "falhas")
    assert any(falha["tipo"] == "timeout" for falha in falhas)
    assert tempo_total(resposta) < 900.0


def test_comparacao_com_itens_repetidos_soma_as_unidades(infra: Infra) -> None:
    simples = enviar(infra, {"op": "comparar", "produtos": ["dipirona"], "modo": "concorrente"})
    dupla = enviar(
        infra,
        {"op": "comparar", "produtos": ["dipirona", "dipirona"], "modo": "concorrente"},
    )
    ranking_simples = {item["fonte"]: item["total_centavos"] for item in lista(simples, "ranking")}
    ranking_dupla = {item["fonte"]: item["total_centavos"] for item in lista(dupla, "ranking")}
    fonte = "Farmácia Saúde"
    total_simples = cast("int", ranking_simples[fonte])
    total_dupla = cast("int", ranking_dupla[fonte])
    assert total_dupla == 2 * total_simples


def test_pool_se_recupera_quando_a_fonte_volta_com_varias_conexoes_ociosas(
    infra: Infra,
) -> None:
    """Conexoes ociosas ficam obsoletas quando a fonte reinicia; nenhuma deve causar falha."""
    for farmacia in infra.farmacias.values():
        farmacia.latencia_ms = 80.0
    # Clientes simultaneos obrigam o pool de cada fonte a abrir varias conexoes.
    with ThreadPoolExecutor(max_workers=6) as executor:
        for futuro in [executor.submit(consultar, infra, "dipirona") for _ in range(6)]:
            futuro.result()
    for farmacia in infra.farmacias.values():
        farmacia.latencia_ms = 0.0

    antiga = infra.farmacias["d"]
    configuracao = ConfiguracaoFarmacia(
        nome=antiga.nome,
        caminho_banco=antiga.caminho_banco,
        porta=antiga.endereco[1],
    )
    antiga.parar()
    nova = ServicoFarmacia(configuracao)
    nova.iniciar()
    infra.farmacias["d"] = nova

    resposta = consultar(infra, "dipirona")
    assert lista(resposta, "falhas") == []
    assert len(lista(resposta, "resultados")) == 4


def test_consulta_ordenada_por_estoque_mantem_o_menor_preco_em_melhor(infra: Infra) -> None:
    resposta = enviar(
        infra,
        {"op": "consultar", "produto": "protetor", "ordenar": "estoque", "modo": "concorrente"},
    )
    estoques = [cast("int", item["estoque"]) for item in lista(resposta, "resultados")]
    assert estoques == sorted(estoques, reverse=True)
    precos = [cast("int", item["preco_centavos"]) for item in lista(resposta, "resultados")]
    melhor = cast("dict[str, object]", resposta["melhor"])
    assert melhor["preco_centavos"] == min(precos)


def test_consulta_ordenada_por_nome(infra: Infra) -> None:
    resposta = enviar(infra, {"op": "consultar", "produto": "escova", "ordenar": "nome"})
    nomes = [cast("str", item["nome"]) for item in lista(resposta, "resultados")]
    assert nomes == sorted(nomes)


def test_filtro_de_categoria_chega_as_farmacias(infra: Infra) -> None:
    higiene = enviar(infra, {"op": "consultar", "produto": "protetor", "categoria": "higiene"})
    assert len(lista(higiene, "resultados")) == 4
    medicamentos = enviar(
        infra, {"op": "consultar", "produto": "protetor", "categoria": "medicamentos"}
    )
    assert lista(medicamentos, "resultados") == []
    assert medicamentos["melhor"] is None
    assert lista(medicamentos, "falhas") == []


def test_quantidades_ponderam_o_total_do_ranking(infra: Infra) -> None:
    unitaria = enviar(infra, {"op": "comparar", "produtos": ["dipirona", "soro"]})
    ponderada = enviar(
        infra, {"op": "comparar", "produtos": ["dipirona", "soro"], "quantidades": [3, 2]}
    )
    primeira_fonte = lista(unitaria, "por_fonte")[0]
    itens = cast("list[dict[str, object]]", primeira_fonte["itens"])
    precos = {cast("str", item["consulta"]): cast("int", item["preco_centavos"]) for item in itens}
    fonte = cast("str", primeira_fonte["fonte"])
    total = {
        cast("str", item["fonte"]): cast("int", item["total_centavos"])
        for item in lista(ponderada, "ranking")
    }
    assert total[fonte] == 3 * precos["dipirona"] + 2 * precos["soro"]
    quantidades = {
        cast("str", item["consulta"]): item["quantidade"]
        for item in lista(ponderada, "melhor_por_item")
    }
    assert quantidades == {"dipirona": 3, "soro": 2}


def test_quantidades_de_tamanho_errado_sao_rejeitadas(infra: Infra) -> None:
    resposta = enviar(
        infra, {"op": "comparar", "produtos": ["dipirona", "soro"], "quantidades": [1]}
    )
    assert resposta["status"] == "erro"
    assert resposta["codigo"] == "requisicao_invalida"


def test_prazo_global_devolve_timeout_quando_o_pool_esta_esgotado(infra: Infra) -> None:
    """Sem conexao livre no pool, a consulta nao espera alem do proprio timeout."""
    for farmacia in infra.farmacias.values():
        farmacia.latencia_ms = 1500.0
    fontes = [
        FonteConfig(nome=f.nome, porta=infra.farmacias[f.identificador].endereco[1])
        for f in FARMACIAS
    ]
    agregador = ServicoAgregador(ConfiguracaoAgregador(porta=0, fontes=fontes, pool_maximo=1))
    agregador.iniciar()
    try:
        ocupante = ThreadPoolExecutor(max_workers=1)
        longa = ocupante.submit(
            agregador.consultar, ["dipirona"], modo="concorrente", timeout_s=5.0
        )
        time.sleep(0.15)  # a consulta longa ja ocupa a unica conexao de cada fonte

        inicio = time.perf_counter()
        curta = agregador.consultar(["dipirona"], modo="concorrente", timeout_s=0.2)
        decorrido = time.perf_counter() - inicio

        assert curta.resultados == []
        assert {falha.tipo for falha in curta.falhas} == {"timeout"}
        assert len(curta.falhas) == 4
        assert decorrido < 0.6
        assert len(longa.result(timeout=10.0).resultados) == 4
        ocupante.shutdown()
    finally:
        agregador.parar()
