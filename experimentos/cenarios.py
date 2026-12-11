"""Os seis experimentos obrigatorios do enunciado (secao 9).

Cada ``experimento_N`` sobe um ambiente novo (estado limpo: circuitos fechados, sem falhas),
executa o roteiro e devolve um dicionario serializavel com as medidas brutas e o resumo.
"""

from __future__ import annotations

import asyncio
import platform
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import Any

from backend.config import Politica
from experimentos.ambiente import LOJAS, Ambiente, segundos_entre
from experimentos.medicao import Busca, buscar, como_registro, novo_cliente, resumir
from sd_tema5.estatistica import meia_largura_ic95

# Sem circuito: limite tao alto que nunca abre, para medir so o efeito de timeout e retry.
SEM_CIRCUITO = 10_000
ALVO = "venancio"
TERMO_COMUM = "dorflex"


@dataclass(frozen=True, slots=True)
class Perfil:
    """Tamanho dos experimentos. ``completo`` e o do relatorio; ``rapido`` so confere o roteiro."""

    timeout_s: float
    buscas_exp1: int
    atrasos_exp2: tuple[float, ...]
    repeticoes_exp2: int
    repeticoes_exp3: int
    clientes_exp5: tuple[int, ...]
    buscas_por_cliente: int
    rodadas_exp5: int
    tempo_aberto_s: float
    duracao_exp4: tuple[float, float, float]
    duracao_exp6: tuple[float, float, float]


COMPLETO = Perfil(
    timeout_s=2.0,
    buscas_exp1=40,
    atrasos_exp2=(0, 200, 500, 1000, 1500, 2500),
    repeticoes_exp2=5,
    repeticoes_exp3=8,
    clientes_exp5=(1, 5, 10, 25, 50, 100),
    buscas_por_cliente=5,
    rodadas_exp5=5,
    tempo_aberto_s=8.0,
    duracao_exp4=(3.0, 24.0, 38.0),
    duracao_exp6=(4.0, 18.0, 32.0),
)
RAPIDO = Perfil(
    timeout_s=0.5,
    buscas_exp1=6,
    atrasos_exp2=(0, 200, 800),
    repeticoes_exp2=2,
    repeticoes_exp3=2,
    clientes_exp5=(1, 5, 10),
    buscas_por_cliente=2,
    rodadas_exp5=2,
    tempo_aberto_s=2.0,
    duracao_exp4=(1.5, 6.0, 10.0),
    duracao_exp6=(1.5, 6.0, 10.0),
)


@dataclass(frozen=True, slots=True)
class Contexto:
    """O que todo experimento precisa: perfil, bancos, termos e onde gravar."""

    perfil: Perfil
    bancos: dict[str, Path]
    termos: list[str]
    pasta: Path

    def ambiente(
        self, nome: str, *, limite_falhas: int | None = None, tempo_aberto_s: float | None = None
    ) -> Ambiente:
        """Ambiente novo, com a politica do experimento (o resto usa os valores padrao)."""
        padrao = Politica(timeout_s=self.perfil.timeout_s)
        politica = replace(
            padrao,
            limite_falhas=limite_falhas or padrao.limite_falhas,
            tempo_aberto_s=tempo_aberto_s or padrao.tempo_aberto_s,
        )
        return Ambiente(self.bancos, politica, self.pasta / "tmp" / nome)

    def guardar_registro(self, ambiente: Ambiente, nome: str) -> None:
        """Copia o registro de falhas do backend para a pasta de logs dos resultados."""
        ambiente.copiar_registro(self.pasta / "logs" / f"{nome}.jsonl")


def informacoes(origem_dados: str, perfil: str) -> dict[str, Any]:
    """Onde e como os experimentos rodaram."""
    return {
        "data": datetime.now(UTC).isoformat(timespec="seconds"),
        "perfil": perfil,
        "dados": origem_dados,
        "python": platform.python_version(),
        "sistema": platform.platform(),
        "processador": platform.processor() or platform.machine(),
    }


# --- Experimento 1: funcionamento normal ---------------------------------------------------
def experimento_1(ctx: Contexto) -> dict[str, Any]:
    """Todos os servicos no ar: tempo total, tempo de cada servico e resultados recebidos."""
    with ctx.ambiente("exp1") as amb:

        async def roteiro() -> list[dict[str, Any]]:
            async with novo_cliente() as cliente:
                t0 = time.perf_counter()
                for termo in ctx.termos:  # aquecimento: nao entra nas medidas
                    await buscar(cliente, amb.base, termo, t0)
                buscas = [
                    await buscar(cliente, amb.base, ctx.termos[i % len(ctx.termos)], t0)
                    for i in range(ctx.perfil.buscas_exp1)
                ]
            return [como_registro(b) for b in buscas]

        buscas = asyncio.run(roteiro())
        ctx.guardar_registro(amb, "exp1")

    por_servico = {
        loja: resumir([b["servicos"][loja]["tempo_ms"] for b in buscas]) for loja in LOJAS
    }
    soma = [sum(s["tempo_ms"] for s in b["servicos"].values()) for b in buscas]
    por_termo = {
        termo: {
            "buscas": len(linhas),
            "produtos": round(sum(b["total"] for b in linhas) / len(linhas), 1),
            "comparaveis": round(sum(b["comparaveis"] for b in linhas) / len(linhas), 1),
        }
        for termo in ctx.termos
        if (linhas := [b for b in buscas if b["termo"] == termo])
    }
    return {
        "buscas": buscas,
        "resumo": {
            "por_servico": por_servico,
            "backend": resumir([b["backend_ms"] for b in buscas]),
            "cliente": resumir([b["cliente_ms"] for b in buscas]),
            "soma_dos_servicos": resumir(soma),
            "por_termo": por_termo,
            "completas": sum(b["status"] == "completo" for b in buscas),
        },
    }


# --- Experimento 2: latencia ---------------------------------------------------------------
def experimento_2(ctx: Contexto) -> dict[str, Any]:
    """Atraso artificial em um servico e em todos, de valores abaixo e acima do timeout."""
    medidas: list[dict[str, Any]] = []
    with ctx.ambiente("exp2", limite_falhas=SEM_CIRCUITO) as amb:

        async def roteiro() -> None:
            async with novo_cliente() as cliente:
                t0 = time.perf_counter()
                await buscar(cliente, amb.base, TERMO_COMUM, t0)  # aquecimento
                for alvo, lojas in (("um servico", (ALVO,)), ("todos os servicos", LOJAS)):
                    for atraso in ctx.perfil.atrasos_exp2:
                        for loja in lojas:
                            amb.falha(loja, "atraso" if atraso else "normal", atraso_ms=atraso)
                        for _ in range(ctx.perfil.repeticoes_exp2):
                            busca = await buscar(cliente, amb.base, TERMO_COMUM, t0)
                            medidas.append(
                                {"alvo": alvo, "atraso_ms": atraso, **como_registro(busca)}
                            )
                for loja in LOJAS:
                    amb.falha(loja, "normal")

        asyncio.run(roteiro())
        ctx.guardar_registro(amb, "exp2")

    grupos: dict[str, Any] = {}
    for alvo in ("um servico", "todos os servicos"):
        for atraso in ctx.perfil.atrasos_exp2:
            linhas = [m for m in medidas if m["alvo"] == alvo and m["atraso_ms"] == atraso]
            grupos[f"{alvo}|{atraso:g}"] = {
                "alvo": alvo,
                "atraso_ms": atraso,
                "cliente": resumir([m["cliente_ms"] for m in linhas]),
                "status": {s: sum(m["status"] == s for m in linhas) for s in _STATUS},
                "tentativas_no_alvo": round(
                    sum(m["servicos"][ALVO]["tentativas"] for m in linhas) / len(linhas), 2
                ),
                "produtos": round(sum(m["total"] for m in linhas) / len(linhas), 1),
            }
    return {"timeout_s": ctx.perfil.timeout_s, "medidas": medidas, "resumo": grupos}


_STATUS = ("completo", "parcial", "indisponivel", "erro")


# --- Experimento 3: servico indisponivel -----------------------------------------------------
def experimento_3(ctx: Contexto) -> dict[str, Any]:
    """Um servico sai do ar de tres formas; os outros tres devem seguir respondendo."""
    reps = ctx.perfil.repeticoes_exp3
    medidas: list[dict[str, Any]] = []
    with ctx.ambiente("exp3", limite_falhas=SEM_CIRCUITO) as amb:

        async def noutra_thread(funcao: Callable[..., Any], *args: Any, **kw: Any) -> Any:
            return await asyncio.to_thread(funcao, *args, **kw)

        async def roteiro() -> None:
            async with novo_cliente() as cliente:
                t0 = time.perf_counter()

                async def uma(variante: str) -> None:
                    busca = await buscar(cliente, amb.base, TERMO_COMUM, t0)
                    medidas.append({"variante": variante, **como_registro(busca)})

                await uma("aquecimento")
                medidas.clear()
                for _ in range(reps):
                    await uma("todos disponiveis")

                await noutra_thread(amb.falha, ALVO, "indisponivel")
                for _ in range(reps):
                    await uma("indisponibilidade simulada (HTTP 503)")
                await noutra_thread(amb.falha, ALVO, "normal")

                await noutra_thread(amb.matar_loja, ALVO)
                for _ in range(reps):
                    await uma("processo encerrado (conexao recusada)")
                await noutra_thread(amb.religar_loja, ALVO)

                # A queda acontece com a requisicao ja em andamento no servico.
                for _ in range(reps):
                    await noutra_thread(amb.falha, ALVO, "atraso", atraso_ms=600)
                    busca_em_curso = asyncio.create_task(uma("queda durante a consulta"))
                    await asyncio.sleep(0.15)
                    await noutra_thread(amb.matar_loja, ALVO)
                    await busca_em_curso
                    await noutra_thread(amb.religar_loja, ALVO)
                    await noutra_thread(amb.falha, ALVO, "normal")

        asyncio.run(roteiro())
        eventos = amb.eventos()
        ctx.guardar_registro(amb, "exp3")

    falhas_registradas = {
        e["requisicao"]
        for e in eventos
        if e["tipo"] == "consulta" and e["servico"] == ALVO and e["situacao"] != "sucesso"
    }
    resumo: dict[str, Any] = {}
    for variante in dict.fromkeys(m["variante"] for m in medidas):
        linhas = [m for m in medidas if m["variante"] == variante]
        resumo[variante] = {
            "buscas": len(linhas),
            "parciais": sum(m["status"] == "parcial" for m in linhas),
            "outros_ok": round(
                sum(
                    sum(
                        s["situacao"] == "sucesso"
                        for loja, s in m["servicos"].items()
                        if loja != ALVO
                    )
                    for m in linhas
                )
                / len(linhas),
                2,
            ),
            "cliente": resumir([m["cliente_ms"] for m in linhas]),
            "tentativas_no_alvo": round(
                sum(m["servicos"][ALVO]["tentativas"] for m in linhas) / len(linhas), 2
            ),
            "situacoes": sorted({m["servicos"][ALVO]["situacao"] for m in linhas}),
            "falha_registrada": sum(m["requisicao"] in falhas_registradas for m in linhas),
        }
    return {"alvo": ALVO, "medidas": medidas, "resumo": resumo}


# --- linha do tempo: base dos experimentos 4 e 6 ---------------------------------------------
Acao = tuple[float, str, Callable[[], None]]


async def _linha_do_tempo(
    amb: Ambiente, duracao_s: float, intervalo_s: float, acoes: list[Acao]
) -> dict[str, Any]:
    """Busca a cada ``intervalo_s`` por ``duracao_s`` enquanto ``acoes`` ocorrem nos instantes dados."""
    executadas: list[dict[str, Any]] = []
    buscas: list[Busca] = []
    t0 = time.perf_counter()
    inicio_utc = datetime.now(UTC)

    async def agendar(quando: float, nome: str, funcao: Callable[[], None]) -> None:
        await asyncio.sleep(max(0.0, quando - (time.perf_counter() - t0)))
        comeco = time.perf_counter() - t0
        await asyncio.to_thread(funcao)
        fim = time.perf_counter() - t0
        executadas.append({"acao": nome, "t_inicio": round(comeco, 2), "t_fim": round(fim, 2)})

    tarefas = [asyncio.create_task(agendar(*acao)) for acao in acoes]
    async with novo_cliente() as cliente:
        while (inicio := time.perf_counter() - t0) < duracao_s:
            buscas.append(await buscar(cliente, amb.base, TERMO_COMUM, t0))
            espera = intervalo_s - (time.perf_counter() - t0 - inicio)
            if espera > 0:
                await asyncio.sleep(espera)
    await asyncio.gather(*tarefas)
    transicoes = [
        {
            "t": round(segundos_entre(inicio_utc, e["momento"]), 2),
            "servico": e["servico"],
            "de": e["de"],
            "para": e["para"],
            "motivo": e["motivo"],
        }
        for e in amb.eventos()
        if e["tipo"] == "circuito"
    ]
    return {
        "buscas": [como_registro(b) for b in buscas],
        "acoes": sorted(executadas, key=lambda a: a["t_inicio"]),
        "transicoes": transicoes,
    }


def _situacao_do_alvo(busca: dict[str, Any], alvo: str) -> str:
    return str(busca["servicos"][alvo]["situacao"]) if busca["servicos"] else "erro"


# --- Experimento 4: falhas recorrentes e Circuit Breaker -----------------------------------
def experimento_4(ctx: Contexto) -> dict[str, Any]:
    """A mesma falha, com o Circuit Breaker ativo e desativado, para comparar."""
    ligar, desligar, fim = ctx.perfil.duracao_exp4
    # Atraso acima do timeout: cada tentativa gasta o timeout inteiro, o pior caso para o usuario.
    atraso_ms = ctx.perfil.timeout_s * 1000 * 3
    execucoes: dict[str, Any] = {}
    for nome, limite in (("com circuit breaker", 5), ("sem circuit breaker", SEM_CIRCUITO)):
        with ctx.ambiente(
            f"exp4-{limite}",
            limite_falhas=limite,
            tempo_aberto_s=ctx.perfil.tempo_aberto_s,
        ) as amb:
            acoes: list[Acao] = [
                (ligar, "falha ligada", partial(amb.falha, ALVO, "atraso", atraso_ms=atraso_ms)),
                (desligar, "falha desligada", partial(amb.falha, ALVO, "normal")),
            ]
            execucao = asyncio.run(_linha_do_tempo(amb, fim, 0.5, acoes))
            ctx.guardar_registro(amb, f"exp4-{'com' if limite == 5 else 'sem'}-cb")
        execucao["resumo"] = resumo_exp4(execucao)
        execucoes[nome] = execucao
    return {
        "alvo": ALVO,
        "atraso_ms": atraso_ms,
        "fases": {"falha_a_partir_de_s": ligar, "falha_ate_s": desligar, "fim_s": fim},
        "politica": {
            "timeout_s": ctx.perfil.timeout_s,
            "limite_falhas": 5,
            "tempo_aberto_s": ctx.perfil.tempo_aberto_s,
        },
        "execucoes": execucoes,
    }


def resumo_exp4(execucao: dict[str, Any]) -> dict[str, Any]:
    """Medidas do Circuit Breaker de uma execucao do experimento 4."""
    buscas = execucao["buscas"]
    ligada = next(a["t_inicio"] for a in execucao["acoes"] if a["acao"] == "falha ligada")
    desligada = next(a["t_inicio"] for a in execucao["acoes"] if a["acao"] == "falha desligada")
    na_falha = [b for b in buscas if ligada <= b["t"] < desligada]
    transicoes = execucao["transicoes"]
    abriu = next((x["t"] for x in transicoes if x["para"] == "aberto"), None)
    fechou = next(
        (x["t"] for x in transicoes if x["para"] == "fechado" and x["t"] > desligada), None
    )
    apos = [b for b in buscas if b["t"] >= desligada and _situacao_do_alvo(b, ALVO) == "sucesso"]
    return {
        "buscas": len(buscas),
        "buscas_na_falha": len(na_falha),
        "cliente_na_falha": resumir([b["cliente_ms"] for b in na_falha]),
        "chamadas_ao_servico_na_falha": sum(b["servicos"][ALVO]["tentativas"] for b in na_falha),
        "bloqueadas_pelo_circuito": sum(
            _situacao_do_alvo(b, ALVO) == "circuito_aberto" for b in na_falha
        ),
        "parciais": sum(b["status"] == "parcial" for b in buscas),
        "abriu_apos_s": None if abriu is None else round(abriu - ligada, 1),
        "fechou_apos_s": None if fechou is None else round(fechou - desligada, 1),
        "primeiro_sucesso_apos_s": round(apos[0]["t"] - desligada, 1) if apos else None,
        "falha_ligada_s": ligada,
        "falha_desligada_s": desligada,
    }


# --- Experimento 5: requisicoes simultaneas ----------------------------------------------------
def experimento_5(ctx: Contexto) -> dict[str, Any]:
    """Varios usuarios ao mesmo tempo, com os servicos normais e com um deles lento."""
    # O servico lento fica bem abaixo do timeout: so atrasa, nao falha.
    lento = ctx.perfil.timeout_s * 250
    series = {"servicos normais": None, f"um servico lento ({lento:g} ms)": lento}
    resultados: dict[str, Any] = {}
    with ctx.ambiente("exp5") as amb:

        async def rodada(clientes: int) -> dict[str, Any]:
            async with novo_cliente() as cliente:
                t0 = time.perf_counter()

                async def usuario(i: int) -> list[Busca]:
                    termos = ctx.termos
                    return [
                        await buscar(cliente, amb.base, termos[(i + k) % len(termos)], t0)
                        for k in range(ctx.perfil.buscas_por_cliente)
                    ]

                por_usuario = await asyncio.gather(*(usuario(i) for i in range(clientes)))
                duracao = time.perf_counter() - t0
            todas = [b for grupo in por_usuario for b in grupo]
            return {
                "buscas": len(todas),
                "duracao_s": round(duracao, 3),
                "vazao": round(len(todas) / duracao, 1),
                "erros": sum(b.status != "completo" for b in todas),
                "latencias_ms": [round(b.cliente_ms, 1) for b in todas],
            }

        async def roteiro() -> None:
            for serie, atraso in series.items():
                amb.falha(ALVO, "atraso" if atraso else "normal", atraso_ms=atraso or 0)
                await rodada(2)  # aquecimento
                niveis: dict[str, Any] = {}
                for clientes in ctx.perfil.clientes_exp5:
                    rodadas = [await rodada(clientes) for _ in range(ctx.perfil.rodadas_exp5)]
                    vazoes = [r["vazao"] for r in rodadas]
                    latencias = [x for r in rodadas for x in r["latencias_ms"]]
                    media = sum(vazoes) / len(vazoes)
                    desvio = (
                        sum((v - media) ** 2 for v in vazoes) / max(1, len(vazoes) - 1)
                    ) ** 0.5
                    niveis[str(clientes)] = {
                        "clientes": clientes,
                        "buscas": sum(r["buscas"] for r in rodadas),
                        "vazao": round(media, 1),
                        "vazao_ic95": round(meia_largura_ic95(desvio, len(vazoes)), 1),
                        "latencia": resumir(latencias),
                        "erros": sum(r["erros"] for r in rodadas),
                    }
                resultados[serie] = niveis
            amb.falha(ALVO, "normal")

        asyncio.run(roteiro())
        ctx.guardar_registro(amb, "exp5")
    return {"series": resultados, "buscas_por_cliente": ctx.perfil.buscas_por_cliente}


# --- Experimento 6: recuperacao do servico -----------------------------------------------------
def experimento_6(ctx: Contexto) -> dict[str, Any]:
    """Um servico cai (processo morto) e volta (processo religado) sem reiniciar o backend."""
    cair, voltar, fim = ctx.perfil.duracao_exp6
    alvo = LOJAS[0]
    with ctx.ambiente("exp6", tempo_aberto_s=ctx.perfil.tempo_aberto_s) as amb:
        acoes: list[Acao] = [
            (cair, "processo encerrado", lambda: amb.matar_loja(alvo)),
            (voltar, "processo religado", lambda: amb.religar_loja(alvo)),
        ]
        execucao = asyncio.run(_linha_do_tempo(amb, fim, 0.5, acoes))
        ctx.guardar_registro(amb, "exp6")

    buscas = execucao["buscas"]
    # A falha vale desde o inicio do SIGKILL; o servico so volta quando o religamento termina.
    caiu = next(a["t_inicio"] for a in execucao["acoes"] if a["acao"] == "processo encerrado")
    voltou = next(a["t_fim"] for a in execucao["acoes"] if a["acao"] == "processo religado")
    transicoes = execucao["transicoes"]
    primeira_falha = next(
        (b["t"] for b in buscas if b["t"] >= caiu and _situacao_do_alvo(b, alvo) != "sucesso"), None
    )
    abriu = next((x["t"] for x in transicoes if x["para"] == "aberto"), None)
    sucesso = next(
        (b["t"] for b in buscas if b["t"] >= voltou and _situacao_do_alvo(b, alvo) == "sucesso"),
        None,
    )
    fechou = next((x["t"] for x in transicoes if x["para"] == "fechado" and x["t"] > voltou), None)
    durante = [b for b in buscas if caiu <= b["t"] < voltou]
    return {
        "alvo": alvo,
        "politica": {
            "timeout_s": ctx.perfil.timeout_s,
            "tempo_aberto_s": ctx.perfil.tempo_aberto_s,
        },
        **execucao,
        "resumo": {
            "queda_em_s": caiu,
            "primeira_falha_em_s": primeira_falha,
            "circuito_abriu_em_s": abriu,
            "religado_em_s": voltou,
            "primeiro_sucesso_em_s": sucesso,
            "circuito_fechou_em_s": fechou,
            "recuperacao_apos_religar_s": None if sucesso is None else round(sucesso - voltou, 1),
            "buscas_durante_a_queda": len(durante),
            "parciais_durante_a_queda": sum(b["status"] == "parcial" for b in durante),
            "outros_servicos_sempre_ok": all(
                s["situacao"] == "sucesso"
                for b in durante
                for loja, s in b["servicos"].items()
                if loja != alvo
            ),
            "backend_reiniciado": False,
        },
    }


EXPERIMENTOS: dict[int, Callable[[Contexto], dict[str, Any]]] = {
    1: experimento_1,
    2: experimento_2,
    3: experimento_3,
    4: experimento_4,
    5: experimento_5,
    6: experimento_6,
}
