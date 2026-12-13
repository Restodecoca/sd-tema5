"""Os seis experimentos contra a aplicacao publicada (dois servidores).

    uv run python -m experimentos.remoto                 # os seis (pede o ADMIN_TOKEN)
    uv run python -m experimentos.remoto --exp 1 4       # so alguns

Diferencas em relacao aos experimentos locais (``python -m experimentos``): aqui nao da para
desligar o Circuit Breaker nem matar processos, entao as falhas sao simuladas pela API e a queda
do experimento 6 e provocada por quem executa, parando o farmacias-azure no Dokploy.

Nao faca buscas na pagina durante a execucao: elas mudam o estado dos circuitos.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import os
import statistics
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx2

from experimentos.ambiente import LOJAS, RAIZ, termos_dos_experimentos
from experimentos.cenarios import ALVO, TERMO_COMUM, informacoes, resumo_exp4
from experimentos.medicao import Busca, buscar, como_registro, novo_cliente, resumir
from experimentos.relatorio import gerar_relatorio
from sd_tema5.estatistica import meia_largura_ic95

BASE_PADRAO = "https://agregador.blipe.cloud"
SAIDA_PADRAO = RAIZ / "resultados" / "trabalho2-remoto"
LOJAS_LOCAIS_DO_BACKEND = ("paguemenos", "extrafarma")
# Rede de seguranca: se o roteiro for interrompido, a falha simulada expira sozinha.
FALHA_EXPIRA_S = 600.0
# Atraso maximo esperado entre o clique no Dokploy e o Enter de quem executa o experimento 6.
FOLGA_DO_ENTER_S = 30.0

Esperar = Callable[[str], object]


@dataclass(frozen=True, slots=True)
class Perfil:
    """Tamanho dos experimentos; ``RAPIDO`` so confere o roteiro."""

    buscas_exp1: int = 40
    buscas_frias_exp1: int = 5
    pausa_fria_s: float = 6.0  # o backend fecha conexoes ociosas depois de 5 s
    atrasos_exp2: tuple[float, ...] = (0, 200, 500, 1000, 1500, 2500)
    repeticoes: int = 5
    clientes_exp5: tuple[int, ...] = (1, 5, 10, 25)
    buscas_por_cliente: int = 5
    rodadas_exp5: int = 3
    duracao_exp4: tuple[float, float, float] = (5.0, 40.0, 65.0)
    queda_minima_s: float = 30.0
    limite_exp6_s: float = 600.0


COMPLETO = Perfil()
RAPIDO = Perfil(
    buscas_exp1=4,
    buscas_frias_exp1=1,
    pausa_fria_s=0.5,
    atrasos_exp2=(0, 2500),
    repeticoes=1,
    clientes_exp5=(1, 5),
    buscas_por_cliente=2,
    rodadas_exp5=2,
    queda_minima_s=5.0,
)


class Remoto:
    """A aplicacao publicada: falhas simuladas, circuitos e registro, sempre pela API."""

    def __init__(self, base: str, token: str, perfil: Perfil) -> None:
        self.base = base.rstrip("/")
        self.perfil = perfil
        cabecalhos = {"X-Admin-Token": token} if token else {}
        self._http = httpx2.Client(trust_env=False, timeout=20.0, headers=cabecalhos)
        self.politica: dict[str, float] = {}

    def conferir(self) -> None:
        """Le a politica do backend e confirma que o token permite simular falhas."""
        servicos = self._http.get(f"{self.base}/api/servicos")
        servicos.raise_for_status()
        self.politica = servicos.json()["politica"]
        for loja in LOJAS:
            resposta = self._http.get(f"{self.base}/api/servicos/{loja}/falhas")
            if resposta.status_code != 200:
                raise RuntimeError(
                    f"falhas de {loja}: HTTP {resposta.status_code} {resposta.text[:200]}"
                )

    def falha(self, loja: str, modo: str, **parametros: float) -> None:
        """Ativa ou desativa a falha simulada de uma farmacia."""
        corpo: dict[str, Any] = {"modo": modo, **parametros}
        if modo != "normal":
            corpo["duracao_s"] = FALHA_EXPIRA_S
        resposta = self._http.put(f"{self.base}/api/servicos/{loja}/falhas", json=corpo)
        resposta.raise_for_status()

    def normalizar(self) -> None:
        """Desliga todas as falhas simuladas (ignora farmacia que nao responde)."""
        for loja in LOJAS:
            try:
                self.falha(loja, "normal")
            except httpx2.HTTPError as exc:
                print(f"  aviso: nao consegui normalizar {loja}: {exc}")

    def eventos(self, servico: str) -> list[dict[str, Any]]:
        """Eventos recentes de uma farmacia no registro do backend."""
        resposta = self._http.get(
            f"{self.base}/api/registros", params={"limite": 1000, "servico": servico}
        )
        resposta.raise_for_status()
        return list(resposta.json()["eventos"])

    def fechar(self) -> None:
        """Fecha as conexoes."""
        self._http.close()

    async def estado_limpo(self, cliente: httpx2.AsyncClient) -> None:
        """Sem falhas e com os quatro circuitos fechados (o circuito so muda com buscas)."""
        await asyncio.to_thread(self.normalizar)
        limite = time.monotonic() + 90
        while True:
            busca = await buscar(cliente, self.base, TERMO_COMUM, 0.0)
            servicos = como_registro(busca)["servicos"]
            ruins = [
                f"{loja}: {s['situacao']}/{s['circuito']}"
                for loja, s in servicos.items()
                if s["situacao"] != "sucesso" or s["circuito"] != "fechado"
            ]
            if servicos and not ruins:
                return
            if time.monotonic() > limite:
                raise RuntimeError(f"a aplicacao nao voltou ao normal: {ruins or busca.erro}")
            await asyncio.sleep(2)


def _momento(evento: dict[str, Any]) -> datetime:
    return datetime.fromisoformat(evento["momento"])


def transicoes_do_circuito(
    eventos: list[dict[str, Any]], buscas: list[dict[str, Any]], inicio: datetime
) -> list[dict[str, Any]]:
    """Mudancas do circuito no relogio do experimento, corrigindo o relogio do servidor."""
    fim_no_cliente = {
        b["requisicao"]: inicio + timedelta(seconds=b["t"] + b["cliente_ms"] / 1000) for b in buscas
    }
    diferencas = [
        (_momento(e) - fim_no_cliente[e["requisicao"]]).total_seconds()
        for e in eventos
        if e["tipo"] == "consulta" and e["requisicao"] in fim_no_cliente
    ]
    deslocamento = statistics.median(diferencas) if diferencas else 0.0
    mudancas = [
        {
            "t": round((_momento(e) - inicio).total_seconds() - deslocamento, 2),
            "servico": e["servico"],
            "de": e["de"],
            "para": e["para"],
            "motivo": e["motivo"],
        }
        for e in reversed(eventos)  # a API entrega do mais novo para o mais antigo
        if e["tipo"] == "circuito"
    ]
    return sorted((m for m in mudancas if m["t"] >= 0), key=lambda m: m["t"])


# --- Experimento 1: funcionamento normal ---------------------------------------------------
async def experimento_1(amb: Remoto, cliente: httpx2.AsyncClient) -> dict[str, Any]:
    """Buscas seguidas (conexoes reaproveitadas) e buscas depois de uma pausa (conexao nova)."""
    termos = termos_dos_experimentos()
    t0 = time.perf_counter()
    for termo in termos:  # aquecimento: nao entra nas medidas
        await buscar(cliente, amb.base, termo, t0)
    buscas = [
        como_registro(await buscar(cliente, amb.base, termos[i % len(termos)], t0))
        for i in range(amb.perfil.buscas_exp1)
    ]
    frias: list[dict[str, Any]] = []
    for _ in range(amb.perfil.buscas_frias_exp1):
        await asyncio.sleep(amb.perfil.pausa_fria_s)
        frias.append(como_registro(await buscar(cliente, amb.base, TERMO_COMUM, t0)))

    def por_loja(linhas: list[dict[str, Any]]) -> dict[str, Any]:
        return {loja: resumir([b["servicos"][loja]["tempo_ms"] for b in linhas]) for loja in LOJAS}

    return {
        "buscas": buscas,
        "frias": frias,
        "resumo": {
            "por_servico": por_loja(buscas),
            "frio": por_loja(frias),
            "backend": resumir([b["backend_ms"] for b in buscas]),
            "cliente": resumir([b["cliente_ms"] for b in buscas]),
            "soma_dos_servicos": resumir(
                [sum(s["tempo_ms"] for s in b["servicos"].values()) for b in buscas]
            ),
            "por_termo": {
                termo: {
                    "buscas": len(linhas),
                    "produtos": round(sum(b["total"] for b in linhas) / len(linhas), 1),
                    "comparaveis": round(sum(b["comparaveis"] for b in linhas) / len(linhas), 1),
                }
                for termo in termos
                if (linhas := [b for b in buscas if b["termo"] == termo])
            },
            "completas": sum(b["status"] == "completo" for b in buscas),
        },
    }


# --- Experimentos 2 e 3: latencia e indisponibilidade --------------------------------------
async def _repetir(
    amb: Remoto,
    cliente: httpx2.AsyncClient,
    alvos: tuple[str, ...],
    modo: str,
    atraso_ms: float,
) -> list[dict[str, Any]]:
    """Repete a busca com a falha ligada, sem deixar o circuito abrir entre as repeticoes."""
    parametros = {"atraso_ms": atraso_ms} if modo == "atraso" else {}
    medidas: list[dict[str, Any]] = []
    for repeticao in range(amb.perfil.repeticoes):
        # Com falha ligada, zera a contagem antes de cada busca: um atraso abaixo do timeout
        # tambem pode estourar quando somado ao tempo de rede entre os servidores.
        if modo != "normal" or repeticao == 0:
            await amb.estado_limpo(cliente)
            for loja in alvos:
                await asyncio.to_thread(amb.falha, loja, modo, **parametros)
        medidas.append(como_registro(await buscar(cliente, amb.base, TERMO_COMUM, 0.0)))
    return medidas


async def experimento_2(amb: Remoto, cliente: httpx2.AsyncClient) -> dict[str, Any]:
    """Atraso artificial em um servico e em todos, abaixo e acima do timeout."""
    medidas: list[dict[str, Any]] = []
    grupos: dict[str, Any] = {}
    for alvo, lojas in (("um servico", (ALVO,)), ("todos os servicos", LOJAS)):
        for atraso in amb.perfil.atrasos_exp2:
            modo = "atraso" if atraso else "normal"
            linhas = await _repetir(amb, cliente, lojas, modo, atraso)
            medidas += [{"alvo": alvo, "atraso_ms": atraso, **m} for m in linhas]
            grupos[f"{alvo}|{atraso:g}"] = {
                "alvo": alvo,
                "atraso_ms": atraso,
                "cliente": resumir([m["cliente_ms"] for m in linhas]),
                "status": {
                    s: sum(m["status"] == s for m in linhas)
                    for s in ("completo", "parcial", "indisponivel", "erro")
                },
                "tentativas_no_alvo": round(
                    sum(m["servicos"][ALVO]["tentativas"] for m in linhas) / len(linhas), 2
                ),
                "produtos": round(sum(m["total"] for m in linhas) / len(linhas), 1),
            }
    return {
        "timeout_s": amb.politica["timeout_s"],
        "nota": "Circuit Breaker ligado, com a contagem de falhas zerada antes de cada busca. O "
        "atraso simulado se soma ao tempo de rede entre os servidores.",
        "medidas": medidas,
        "resumo": grupos,
    }


async def experimento_3(amb: Remoto, cliente: httpx2.AsyncClient) -> dict[str, Any]:
    """Um servico responde erro; os outros tres devem seguir respondendo."""
    medidas: list[dict[str, Any]] = []
    for variante, modo in (
        ("todos disponiveis", "normal"),
        ("indisponibilidade simulada (HTTP 503)", "indisponivel"),
    ):
        linhas = await _repetir(amb, cliente, (ALVO,), modo, 0)
        medidas += [{"variante": variante, **m} for m in linhas]
    registradas = {
        e["requisicao"]
        for e in await asyncio.to_thread(amb.eventos, ALVO)
        if e["tipo"] == "consulta" and e["situacao"] != "sucesso"
    }
    resumo: dict[str, Any] = {}
    for variante in dict.fromkeys(m["variante"] for m in medidas):
        linhas = [m for m in medidas if m["variante"] == variante]
        outros = sum(
            s["situacao"] == "sucesso"
            for m in linhas
            for loja, s in m["servicos"].items()
            if loja != ALVO
        )
        resumo[variante] = {
            "buscas": len(linhas),
            "parciais": sum(m["status"] == "parcial" for m in linhas),
            "outros_ok": round(outros / len(linhas), 2),
            "cliente": resumir([m["cliente_ms"] for m in linhas]),
            "tentativas_no_alvo": round(
                sum(m["servicos"][ALVO]["tentativas"] for m in linhas) / len(linhas), 2
            ),
            "situacoes": sorted({m["servicos"][ALVO]["situacao"] for m in linhas}),
            "falha_registrada": sum(m["requisicao"] in registradas for m in linhas),
        }
    return {"alvo": ALVO, "medidas": medidas, "resumo": resumo}


# --- Experimento 4: falhas recorrentes e Circuit Breaker -----------------------------------
async def experimento_4(amb: Remoto, cliente: httpx2.AsyncClient) -> dict[str, Any]:
    """Uma busca a cada 0,5 s enquanto um servico fica mais lento que o timeout."""
    ligar, desligar, fim = amb.perfil.duracao_exp4
    atraso_ms = amb.politica["timeout_s"] * 3000
    await amb.estado_limpo(cliente)
    acoes: list[dict[str, Any]] = []
    buscas: list[Busca] = []
    inicio = datetime.now(UTC)
    t0 = time.perf_counter()

    async def agendar(quando: float, nome: str, modo: str, **parametros: float) -> None:
        await asyncio.sleep(max(0.0, quando - (time.perf_counter() - t0)))
        comeco = time.perf_counter() - t0
        await asyncio.to_thread(amb.falha, ALVO, modo, **parametros)
        fim_acao = time.perf_counter() - t0
        acoes.append({"acao": nome, "t_inicio": round(comeco, 2), "t_fim": round(fim_acao, 2)})

    tarefas = [
        asyncio.create_task(agendar(ligar, "falha ligada", "atraso", atraso_ms=atraso_ms)),
        asyncio.create_task(agendar(desligar, "falha desligada", "normal")),
    ]
    while (comeco := time.perf_counter() - t0) < fim:
        buscas.append(await buscar(cliente, amb.base, TERMO_COMUM, t0))
        await asyncio.sleep(max(0.0, 0.5 - (time.perf_counter() - t0 - comeco)))
    await asyncio.gather(*tarefas)

    registros = [como_registro(b) for b in buscas]
    eventos = await asyncio.to_thread(amb.eventos, ALVO)
    execucao: dict[str, Any] = {
        "buscas": registros,
        "acoes": sorted(acoes, key=lambda a: a["t_inicio"]),
        "transicoes": transicoes_do_circuito(eventos, registros, inicio),
    }
    execucao["resumo"] = resumo_exp4(execucao)
    return {
        "alvo": ALVO,
        "atraso_ms": atraso_ms,
        "fases": {"falha_a_partir_de_s": ligar, "falha_ate_s": desligar, "fim_s": fim},
        "politica": amb.politica,
        "execucoes": {"com circuit breaker": execucao},
    }


# --- Experimento 5: requisicoes simultaneas ------------------------------------------------
async def experimento_5(amb: Remoto, cliente: httpx2.AsyncClient) -> dict[str, Any]:
    """Varios usuarios ao mesmo tempo, com os servicos normais e com um deles lento."""
    termos = termos_dos_experimentos()
    perfil = amb.perfil

    async def rodada(clientes: int) -> dict[str, Any]:
        t0 = time.perf_counter()

        async def usuario(i: int) -> list[Busca]:
            return [
                await buscar(cliente, amb.base, termos[(i + k) % len(termos)], t0)
                for k in range(perfil.buscas_por_cliente)
            ]

        por_usuario = await asyncio.gather(*(usuario(i) for i in range(clientes)))
        duracao = time.perf_counter() - t0
        todas = [b for grupo in por_usuario for b in grupo]
        return {
            "buscas": len(todas),
            "vazao": len(todas) / duracao,
            "erros": sum(b.status != "completo" for b in todas),
            "latencias_ms": [round(b.cliente_ms, 1) for b in todas],
        }

    series: dict[str, Any] = {}
    for serie, atraso in (("servicos normais", 0.0), ("um servico lento (500 ms)", 500.0)):
        await amb.estado_limpo(cliente)
        if atraso:
            await asyncio.to_thread(amb.falha, ALVO, "atraso", atraso_ms=atraso)
        await rodada(2)  # aquecimento
        niveis: dict[str, Any] = {}
        for clientes in perfil.clientes_exp5:
            print(f"  {serie}: {clientes} clientes", flush=True)
            rodadas = [await rodada(clientes) for _ in range(perfil.rodadas_exp5)]
            vazoes = [r["vazao"] for r in rodadas]
            desvio = statistics.stdev(vazoes) if len(vazoes) > 1 else 0.0
            niveis[str(clientes)] = {
                "clientes": clientes,
                "buscas": sum(r["buscas"] for r in rodadas),
                "vazao": round(statistics.mean(vazoes), 1),
                "vazao_ic95": round(meia_largura_ic95(desvio, len(vazoes)), 1),
                "latencia": resumir([x for r in rodadas for x in r["latencias_ms"]]),
                "erros": sum(r["erros"] for r in rodadas),
            }
        series[serie] = niveis
    return {"series": series, "buscas_por_cliente": perfil.buscas_por_cliente}


# --- Experimento 6: queda e recuperacao da maquina -----------------------------------------
async def experimento_6(
    amb: Remoto, cliente: httpx2.AsyncClient, esperar: Esperar = input
) -> dict[str, Any]:
    """Buscas continuas enquanto quem executa para e religa as farmacias da Azure."""
    await amb.estado_limpo(cliente)
    buscas: list[dict[str, Any]] = []
    marcos: dict[str, float] = {}
    inicio = datetime.now(UTC)
    t0 = time.perf_counter()

    async def pedir(marco: str, mensagem: str) -> None:
        await asyncio.to_thread(esperar, f"\n>>> {mensagem}\n>>> Aperte Enter logo apos clicar. ")
        marcos[marco] = round(time.perf_counter() - t0, 2)
        print("  anotado; continuando a medir...", flush=True)

    parada = asyncio.create_task(
        pedir("parou", "No Dokploy, abra o farmacias-azure e clique em STOP.")
    )
    religada: asyncio.Task[None] | None = None
    recuperada_em: float | None = None
    while True:
        comeco = time.perf_counter() - t0
        busca = como_registro(await buscar(cliente, amb.base, TERMO_COMUM, t0))
        buscas.append(busca)
        alvo = busca["servicos"].get(ALVO, {"situacao": "erro", "circuito": "?"})
        parada_ha = comeco - marcos.get("parou", comeco)
        # Pede para religar quando a queda ja apareceu (circuito aberto) ou apos 2 minutos.
        if (
            religada is None
            and parada_ha >= amb.perfil.queda_minima_s
            and (alvo["circuito"] != "fechado" or parada_ha > 120)
        ):
            religada = asyncio.create_task(
                pedir("religou", "Agora clique em START no farmacias-azure.")
            )
        voltou = alvo["situacao"] == "sucesso" and alvo["circuito"] == "fechado"
        if religada is not None and religada.done() and voltou:
            recuperada_em = recuperada_em or comeco
            if comeco - recuperada_em >= 5:
                break
        if comeco > amb.perfil.limite_exp6_s:
            print("  limite de tempo atingido; encerrando o experimento 6")
            break
        await asyncio.sleep(max(0.0, 0.5 - (time.perf_counter() - t0 - comeco)))

    await parada
    if religada is not None:
        await religada
    eventos = await asyncio.to_thread(amb.eventos, ALVO)
    transicoes = transicoes_do_circuito(eventos, buscas, inicio)
    return resumo_exp6(buscas, transicoes, marcos, amb.politica)


def resumo_exp6(
    buscas: list[dict[str, Any]],
    transicoes: list[dict[str, Any]],
    marcos: dict[str, float],
    politica: dict[str, float],
) -> dict[str, Any]:
    """Marcos da queda e da recuperacao, no formato das tabelas do experimento 6."""
    fim = buscas[-1]["t"]
    parou = marcos.get("parou", fim)
    religou = marcos.get("religou", fim)

    def ok(busca: dict[str, Any]) -> bool:
        return bool(busca["servicos"]) and busca["servicos"][ALVO]["situacao"] == "sucesso"

    # Quem executa aperta Enter alguns segundos depois de clicar em Stop. Se uma busca ja falhou
    # nesse intervalo, a queda comecou ali, e nao no Enter.
    primeira_falha = next(
        (b["t"] for b in buscas if parou - FOLGA_DO_ENTER_S <= b["t"] < religou and not ok(b)), None
    )
    if primeira_falha is not None:
        parou = min(parou, primeira_falha)
    abriu = next((x["t"] for x in transicoes if x["para"] == "aberto"), None)
    sucesso = next((b["t"] for b in buscas if b["t"] >= religou and ok(b)), None)
    fechou = next((x["t"] for x in transicoes if x["para"] == "fechado" and x["t"] > religou), None)
    durante = [b for b in buscas if parou <= b["t"] < religou and b["servicos"]]
    return {
        "alvo": ALVO,
        "politica": politica,
        "rotulos": ["Stop no farmacias-azure", "Start no farmacias-azure"],
        "buscas": buscas,
        "acoes": [
            {"acao": "processo encerrado", "t_inicio": parou, "t_fim": parou},
            {"acao": "processo religado", "t_inicio": religou, "t_fim": religou},
        ],
        "transicoes": transicoes,
        "resumo": {
            "queda_em_s": parou,
            "primeira_falha_em_s": primeira_falha,
            "circuito_abriu_em_s": abriu,
            "religado_em_s": religou,
            "primeiro_sucesso_em_s": sucesso,
            "circuito_fechou_em_s": fechou,
            "recuperacao_apos_religar_s": None if sucesso is None else round(sucesso - religou, 1),
            "buscas_durante_a_queda": len(durante),
            "parciais_durante_a_queda": sum(b["status"] == "parcial" for b in durante),
            "outros_servicos_sempre_ok": all(
                b["servicos"][loja]["situacao"] == "sucesso"
                for b in durante
                for loja in LOJAS_LOCAIS_DO_BACKEND
            ),
            "backend_reiniciado": False,
        },
    }


EXPERIMENTOS = {
    1: experimento_1,
    2: experimento_2,
    3: experimento_3,
    4: experimento_4,
    5: experimento_5,
    6: experimento_6,
}


async def executar(
    amb: Remoto, numeros: list[int], saida: Path, *, esperar: Esperar = input
) -> None:
    """Roda os experimentos pedidos, gravando a cada um; deixa a aplicacao sem falhas."""
    saida.mkdir(parents=True, exist_ok=True)
    arquivo = saida / "experimentos.json"
    resultados: dict[str, Any] = json.loads(arquivo.read_text("utf-8")) if arquivo.exists() else {}
    resultados["meta"] = {
        **informacoes("publicados", "completo" if amb.perfil == COMPLETO else "rapido"),
        "local": f"Aplicação publicada em {amb.base} (dois servidores); cliente fora deles.",
    }
    try:
        async with novo_cliente() as cliente:
            for numero in numeros:
                print(f"experimento {numero}...", flush=True)
                if numero == 6:
                    dados = await experimento_6(amb, cliente, esperar)
                else:
                    dados = await EXPERIMENTOS[numero](amb, cliente)
                resultados[f"exp{numero}"] = dados
                arquivo.write_text(json.dumps(resultados, ensure_ascii=False, indent=1), "utf-8")
    finally:
        amb.normalizar()
    gerar_relatorio(resultados, saida)
    print(f"resultados em {saida}")


def main(argumentos: list[str] | None = None) -> int:
    """Executa o comando e devolve o codigo de saida."""
    parser = argparse.ArgumentParser(prog="python -m experimentos.remoto", description=__doc__)
    parser.add_argument("--base", default=BASE_PADRAO, help="endereco da aplicacao")
    parser.add_argument("--exp", type=int, nargs="+", choices=sorted(EXPERIMENTOS))
    parser.add_argument("--rapido", action="store_true", help="roteiro curto, so para conferir")
    parser.add_argument("--saida", type=Path, default=SAIDA_PADRAO)
    args = parser.parse_args(argumentos)

    token = os.environ.get("ADMIN_TOKEN") or getpass.getpass("ADMIN_TOKEN (nao aparece): ")
    amb = Remoto(args.base, token.strip(), RAPIDO if args.rapido else COMPLETO)
    try:
        amb.conferir()
        saida: Path = args.saida / "rapido" if args.rapido else args.saida
        asyncio.run(executar(amb, args.exp or sorted(EXPERIMENTOS), saida))
    except (RuntimeError, httpx2.HTTPError) as exc:
        print(f"erro: {exc}")
        return 1
    finally:
        amb.fechar()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
