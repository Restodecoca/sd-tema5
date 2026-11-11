"""Cliente do agregador e formatacao dos resultados para o usuario."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Self

from pydantic import ValidationError

from sd_tema5.mensagens import (
    Criterio,
    Modo,
    RespostaConsulta,
    RespostaPingAgregador,
    RespostaStats,
)
from sd_tema5.protocolo import Conexao, ConexaoEncerrada, ErroProtocolo


class ErroAgregador(Exception):
    """O agregador respondeu com status de erro de aplicacao."""

    def __init__(self, codigo: str, erro: str) -> None:
        super().__init__(f"{codigo}: {erro}")
        self.codigo = codigo
        self.erro = erro


class ClienteAgregador:
    """Conexao persistente com o agregador, reutilizavel para varias buscas."""

    def __init__(self, host: str, porta: int, *, timeout_s: float = 5.0) -> None:
        self._host = host
        self._porta = porta
        self._timeout_s = timeout_s
        self._conexao = Conexao.conectar(host, porta, timeout_s=timeout_s)

    def consultar(
        self,
        produto: str,
        *,
        modo: Modo = "concorrente",
        timeout_s: float = 2.0,
        ordenar: Criterio = "preco",
        categoria: str | None = None,
        somente_estoque: bool = False,
    ) -> RespostaConsulta:
        """Pesquisa um produto no agregador e devolve a resposta consolidada.

        ``ordenar`` (``preco``, ``nome`` ou ``estoque``), ``categoria`` e
        ``somente_estoque`` sao opcionais; o menor preco sempre vem em ``melhor``.
        """
        mensagem: dict[str, object] = {
            "op": "consultar",
            "produto": produto,
            "modo": modo,
            "timeout_s": timeout_s,
        }
        _acrescentar_filtros(mensagem, ordenar, categoria, somente_estoque)
        return self._consultar(mensagem, timeout_s=timeout_s)

    def comparar(
        self,
        produtos: Sequence[str],
        *,
        modo: Modo = "concorrente",
        timeout_s: float = 2.0,
        quantidades: Sequence[int] | None = None,
        categoria: str | None = None,
        somente_estoque: bool = False,
    ) -> RespostaConsulta:
        """Compara uma lista de produtos e devolve ranking por fonte.

        ``quantidades`` informa as unidades de cada produto (na mesma ordem);
        o total de cada fonte e a soma de ``preco * quantidade``.
        """
        mensagem: dict[str, object] = {
            "op": "comparar",
            "produtos": list(produtos),
            "modo": modo,
            "timeout_s": timeout_s,
        }
        if quantidades is not None:
            mensagem["quantidades"] = list(quantidades)
        _acrescentar_filtros(mensagem, "preco", categoria, somente_estoque)
        return self._consultar(mensagem, timeout_s=timeout_s)

    def ping(self) -> RespostaPingAgregador:
        """Verifica disponibilidade do agregador."""
        self._conexao.enviar({"op": "ping"})
        return RespostaPingAgregador.model_validate(self._receber())

    def stats(self) -> RespostaStats:
        """Obtem contadores e configuracao efetiva do agregador."""
        self._conexao.enviar({"op": "stats"})
        return RespostaStats.model_validate(self._receber())

    def _consultar(
        self,
        mensagem: dict[str, object],
        *,
        timeout_s: float,
    ) -> RespostaConsulta:
        modo = str(mensagem.get("modo", "concorrente"))
        # O modo sequencial soma as fontes; o orcamento cobre ate 8 fontes
        # (o trabalho exige 4) sem transformar uma resposta valida em timeout.
        fator = 8 if modo == "sequencial" else 1
        self._conexao.ajustar_timeout(max(1.0, timeout_s * fator + 1.0))
        try:
            self._conexao.enviar(mensagem)
            bruto = self._receber()
        except (TimeoutError, ConexaoEncerrada, ConnectionError, OSError):
            # Uma resposta atrasada ficaria pendente no socket e seria lida como
            # se fosse a proxima consulta; descartar a conexao evita esse erro.
            self._reconectar()
            raise
        try:
            return RespostaConsulta.model_validate(bruto)
        except ValidationError as exc:
            raise ErroProtocolo(f"resposta invalida do agregador: {exc}") from exc

    def _reconectar(self) -> None:
        """Descarta a conexao atual e abre uma nova com o mesmo endereco."""
        try:
            self._conexao.fechar()
        except OSError:
            pass
        self._conexao = Conexao.conectar(self._host, self._porta, timeout_s=self._timeout_s)

    def _receber(self) -> dict[str, object]:
        bruto = self._conexao.receber()
        if bruto.get("status") == "erro":
            raise ErroAgregador(
                str(bruto.get("codigo", "erro")),
                str(bruto.get("erro", "erro desconhecido")),
            )
        return bruto

    def fechar(self) -> None:
        """Fecha a conexao com o agregador."""
        self._conexao.fechar()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.fechar()


def _acrescentar_filtros(
    mensagem: dict[str, object],
    ordenar: Criterio,
    categoria: str | None,
    somente_estoque: bool,
) -> None:
    """Inclui na mensagem apenas os filtros diferentes do padrao do protocolo."""
    if ordenar != "preco":
        mensagem["ordenar"] = ordenar
    if categoria is not None:
        mensagem["categoria"] = categoria
    if somente_estoque:
        mensagem["somente_estoque"] = True


def analisar_produto(texto: str) -> tuple[str, int]:
    """Separa ``produto`` ou ``produto:quantidade`` em (produto, quantidade)."""
    nome, separador, quantidade = texto.rpartition(":")
    if not separador:
        return texto.strip(), 1
    if not nome.strip() or not quantidade.strip().isdecimal() or int(quantidade) < 1:
        raise ValueError(f"item deve ser 'produto' ou 'produto:quantidade': {texto!r}")
    return nome.strip(), int(quantidade)


def formatar_moeda(centavos: int) -> str:
    """Formata centavos como moeda brasileira, por exemplo ``R$ 4,99``."""
    reais, resto = divmod(centavos, 100)
    inteiro = f"{reais:,}".replace(",", ".")
    return f"R$ {inteiro},{resto:02d}"


def _ajustar(texto: str, largura: int) -> str:
    if len(texto) <= largura:
        return texto.ljust(largura)
    if largura <= 1:
        return texto[:largura]
    return texto[: largura - 1] + "…"


def _linha_tempos(resposta: RespostaConsulta) -> str:
    total = resposta.tempos.total_ms
    sequencial = resposta.tempos.sequencial_equivalente_ms
    ganho = sequencial / total if total > 0 else 0.0
    return (
        f"Tempo total: {total:.1f} ms | Soma sequencial: {sequencial:.1f} ms | Ganho: {ganho:.1f}x"
    )


def _linha_falhas(resposta: RespostaConsulta) -> str:
    if not resposta.falhas:
        return "Falhas: nenhuma"
    detalhes = "; ".join(f"{falha.fonte} ({falha.tipo})" for falha in resposta.falhas)
    return f"Falhas: {detalhes}"


def formatar_consulta(resposta: RespostaConsulta) -> str:
    """Renderiza uma consulta consolidada como tabela legivel no terminal."""
    linhas = [
        f"Consulta de '{resposta.produtos[0] if resposta.produtos else ''}' "
        f"(modo: {resposta.modo})",
        f"Fontes consultadas: {len(resposta.por_fonte)} | Resultados: {len(resposta.resultados)}",
        "",
        f"{'Fonte':<24} {'Produto':<44} {'Preço':>12} {'Estoque':>8}",
        "-" * 93,
    ]
    for item in resposta.resultados:
        marcador = "  < menor" if resposta.melhor == item else ""
        linhas.append(
            f"{_ajustar(item.fonte, 24)} {_ajustar(item.nome, 44)} "
            f"{formatar_moeda(item.preco_centavos):>12} {item.estoque:>8}{marcador}"
        )
    linhas.append("-" * 93)
    if resposta.melhor is None:
        linhas.append("Menor preço: nenhum resultado encontrado")
    else:
        melhor = resposta.melhor
        linhas.append(
            f"Menor preço: {formatar_moeda(melhor.preco_centavos)} - {melhor.fonte} ({melhor.nome})"
        )
    linhas.extend(["", _linha_tempos(resposta), _linha_falhas(resposta)])
    return "\n".join(linhas)


def formatar_comparacao(resposta: RespostaConsulta) -> str:
    """Renderiza o ranking de fontes e o melhor preco por item."""
    linhas = [
        f"Comparação de {len(resposta.produtos)} produto(s) (modo: {resposta.modo})",
        "",
        "Ranking por custo total:",
        f"{'#':<4}{'Fonte':<26}{'Total':>14}  {'Status'}",
        "-" * 68,
    ]
    for posicao, ranking in enumerate(resposta.ranking or [], start=1):
        status = "completo" if ranking.completo else "incompleto"
        if ranking.itens_faltantes:
            status += f" (falta: {', '.join(ranking.itens_faltantes)})"
        linhas.append(
            f"{posicao:<4}{_ajustar(ranking.fonte, 26)}"
            f"{formatar_moeda(ranking.total_centavos):>14}  {status}"
        )
    if not resposta.ranking:
        linhas.append("Ranking indisponível.")
    linhas.extend(
        ["", "Melhor opção por item:", f"{'Item':<16}{'Qtd':>4}  {'Fonte':<24}{'Preço unit.':>12}"]
    )
    linhas.append("-" * 58)
    for item in resposta.melhor_por_item or []:
        linhas.append(
            f"{_ajustar(item.consulta, 16)}{item.quantidade:>4}  {_ajustar(item.fonte, 24)}"
            f"{formatar_moeda(item.preco_centavos):>12}  ({item.nome})"
        )
    linhas.extend(["", _linha_tempos(resposta), _linha_falhas(resposta)])
    return "\n".join(linhas)


def formatar_stats(stats: RespostaStats) -> str:
    """Renderiza os contadores do agregador para o terminal."""
    pool = "ativo" if stats.usar_pool else "desativado"
    return "\n".join(
        [
            f"Agregador em execução há {stats.uptime_s:.1f} s",
            f"Consultas: {stats.consultas} ({stats.comparacoes} comparações)",
            f"Modos: {stats.modo_sequencial} sequenciais, {stats.modo_concorrente} concorrentes",
            f"Falhas de fontes: {stats.falhas}",
            f"pool: {stats.pool_criacoes} criadas, {stats.pool_reusos} reutilizadas "
            f"({pool}), até {stats.max_workers} threads",
            f"Fontes: {', '.join(stats.fontes)}",
        ]
    )
