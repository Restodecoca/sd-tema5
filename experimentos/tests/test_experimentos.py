import json
import os
from pathlib import Path

import pytest

from experimentos.ambiente import LOJAS, gerar_sinteticos, termos_dos_experimentos
from experimentos.cenarios import EXPERIMENTOS, RAPIDO, Contexto, resumo_exp4
from experimentos.medicao import resumir
from experimentos.relatorio import gerar_relatorio
from pipelines.vtex.armazenamento import Armazenamento
from pipelines.vtex.gtin import gtin_valido


def test_dados_sinteticos_tem_gtins_validos_e_comuns_entre_lojas(tmp_path: Path) -> None:
    termos = termos_dos_experimentos()
    bancos = gerar_sinteticos(tmp_path, termos)
    por_loja: dict[str, set[str]] = {
        loja: {p["gtin"] for p in Armazenamento(bancos[loja]).buscar(termos[0], 200)}
        for loja in LOJAS
    }
    assert all(gtin_valido(g) for gtins in por_loja.values() for g in gtins)
    comuns = set(por_loja[LOJAS[0]]).intersection(*(por_loja[loja] for loja in LOJAS[1:]))
    assert len(comuns) >= 1


def test_dados_sinteticos_sao_reprodutiveis(tmp_path: Path) -> None:
    termos = termos_dos_experimentos()
    a = gerar_sinteticos(tmp_path / "a", termos)["venancio"]
    b = gerar_sinteticos(tmp_path / "b", termos)["venancio"]

    # A hora da geracao (coletado_em) muda; o resto dos dados tem de ser identico.
    def conteudo(caminho: Path) -> list[dict[str, object]]:
        itens = Armazenamento(caminho).buscar(termos[0], 200)
        return [{k: v for k, v in item.items() if k != "coletado_em"} for item in itens]

    assert conteudo(a) == conteudo(b)


def test_resumir() -> None:
    assert resumir([]) is None
    resumo = resumir([10.0, 20.0, 30.0])
    assert resumo is not None
    assert (resumo["media"], resumo["mediana"], resumo["n"]) == (20.0, 20.0, 3)


def _busca(t: float, situacao: str, tentativas: int) -> dict[str, object]:
    servico = {"situacao": situacao, "tempo_ms": 1.0, "tentativas": tentativas}
    return {"t": t, "cliente_ms": 100.0, "status": "parcial", "servicos": {"venancio": servico}}


def test_resumo_do_experimento_4_conta_chamadas_bloqueios_e_prazos() -> None:
    execucao = {
        "buscas": [
            _busca(0.0, "sucesso", 1),
            _busca(2.0, "timeout", 3),  # na falha
            _busca(5.0, "timeout", 2),  # na falha: o circuito abre aqui
            _busca(6.0, "circuito_aberto", 0),  # na falha
            _busca(11.0, "sucesso", 1),
        ],
        "acoes": [
            {"acao": "falha ligada", "t_inicio": 1.0, "t_fim": 1.1},
            {"acao": "falha desligada", "t_inicio": 10.0, "t_fim": 10.1},
        ],
        "transicoes": [
            {"t": 7.0, "para": "aberto"},
            {"t": 12.0, "para": "fechado"},
        ],
    }
    r = resumo_exp4(execucao)
    assert (r["buscas_na_falha"], r["chamadas_ao_servico_na_falha"]) == (3, 5)
    assert (r["bloqueadas_pelo_circuito"], r["abriu_apos_s"], r["fechou_apos_s"]) == (1, 6.0, 2.0)
    assert r["primeiro_sucesso_apos_s"] == 1.0


def test_roteiro_rapido_dos_experimentos_1_e_6_e_relatorio(tmp_path: Path) -> None:
    termos = termos_dos_experimentos()
    ctx = Contexto(RAPIDO, gerar_sinteticos(tmp_path / "bancos", termos), termos, tmp_path)
    resultados = {"exp1": EXPERIMENTOS[1](ctx), "exp6": EXPERIMENTOS[6](ctx)}

    exp1 = resultados["exp1"]["resumo"]
    assert exp1["completas"] == RAPIDO.buscas_exp1
    # Consultar em paralelo custa menos que a soma dos tempos de cada servico.
    assert exp1["backend"]["media"] < exp1["soma_dos_servicos"]["media"]

    exp6 = resultados["exp6"]["resumo"]
    assert exp6["parciais_durante_a_queda"] == exp6["buscas_durante_a_queda"] > 0
    assert exp6["outros_servicos_sempre_ok"]
    assert exp6["primeiro_sucesso_em_s"] is not None
    assert "fechado" in {t["para"] for t in resultados["exp6"]["transicoes"]}
    assert (tmp_path / "logs" / "exp6.jsonl").stat().st_size > 0

    # O JSON precisa sobreviver ao salvamento: o relatorio e refeito a partir dele.
    gerar_relatorio(json.loads(json.dumps(resultados)), tmp_path)
    assert "Experimento 6" in (tmp_path / "tabelas.md").read_text("utf-8")
    assert (tmp_path / "graficos" / "exp1_tempos.png").stat().st_size > 0
    assert (tmp_path / "graficos" / "exp6_recuperacao.png").stat().st_size > 0


@pytest.mark.skipif(not os.environ.get("EXPERIMENTOS_COMPLETOS"), reason="leva ~1 min")
def test_roteiro_rapido_dos_seis_experimentos(tmp_path: Path) -> None:
    termos = termos_dos_experimentos()
    ctx = Contexto(RAPIDO, gerar_sinteticos(tmp_path / "bancos", termos), termos, tmp_path)
    resultados = {f"exp{n}": roteiro(ctx) for n, roteiro in EXPERIMENTOS.items()}
    gerar_relatorio(resultados, tmp_path)
    assert len(list((tmp_path / "graficos").glob("*.png"))) == 6


def test_resumo_do_experimento_6_usa_a_primeira_falha_quando_o_enter_atrasa() -> None:
    from experimentos.remoto import resumo_exp6

    def busca(t: float, situacao: str) -> dict[str, object]:
        servicos = {loja: {"situacao": "sucesso", "circuito": "fechado"} for loja in LOJAS}
        servicos["venancio"] = {"situacao": situacao, "circuito": "fechado"}
        return {
            "t": t,
            "status": "completo" if situacao == "sucesso" else "parcial",
            "servicos": servicos,
        }

    buscas = [busca(t, "sucesso" if t < 12 or t >= 40 else "erro_http") for t in range(0, 50, 2)]
    transicoes = [{"t": 14.0, "para": "aberto"}, {"t": 41.0, "para": "fechado"}]
    # Stop clicado aos 12 s, Enter so aos 17 s; Start aos 38 s.
    r = resumo_exp6(buscas, transicoes, {"parou": 17.0, "religou": 38.0}, {})["resumo"]
    assert (r["queda_em_s"], r["primeira_falha_em_s"], r["circuito_abriu_em_s"]) == (12, 12, 14.0)
    assert (r["primeiro_sucesso_em_s"], r["circuito_fechou_em_s"]) == (40, 41.0)
    assert r["buscas_durante_a_queda"] == r["parciais_durante_a_queda"] == 13
