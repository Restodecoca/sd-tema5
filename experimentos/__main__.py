"""Linha de comando dos experimentos.

python -m experimentos executar                  # os seis, perfil completo (~7 min)
python -m experimentos executar --exp 1 4        # so alguns
python -m experimentos executar --rapido         # confere o roteiro em ~1 min
python -m experimentos relatorio                 # refaz tabelas e graficos do JSON salvo
"""

from __future__ import annotations

import argparse
import json
import shutil
import tempfile
from pathlib import Path
from typing import Any

from experimentos.ambiente import RAIZ, preparar_bancos, termos_dos_experimentos
from experimentos.cenarios import COMPLETO, EXPERIMENTOS, RAPIDO, Contexto, informacoes

SAIDA_PADRAO = RAIZ / "resultados" / "trabalho2"


def _argumentos(argumentos: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m experimentos", description=__doc__)
    comandos = parser.add_subparsers(dest="comando", required=True)
    executar = comandos.add_parser("executar", help="roda os experimentos e gera o relatorio")
    executar.add_argument("--exp", type=int, nargs="+", choices=sorted(EXPERIMENTOS))
    executar.add_argument("--rapido", action="store_true", help="roteiro curto, so para conferir")
    executar.add_argument("--dados", choices=["auto", "reais", "sinteticos"], default="auto")
    for comando in (executar, comandos.add_parser("relatorio", help="refaz tabelas e graficos")):
        comando.add_argument("--saida", type=Path, default=SAIDA_PADRAO)
    return parser.parse_args(argumentos)


def main(argumentos: list[str] | None = None) -> int:
    """Executa o comando e devolve o codigo de saida."""
    from experimentos.relatorio import gerar_relatorio

    args = _argumentos(argumentos)
    arquivo = args.saida / "experimentos.json"
    if args.comando == "relatorio":
        if not arquivo.exists():
            print(f"nao ha resultados em {arquivo}; rode 'executar' antes")
            return 1
        gerar_relatorio(json.loads(arquivo.read_text("utf-8")), args.saida)
        return 0

    perfil, nome_perfil = (RAPIDO, "rapido") if args.rapido else (COMPLETO, "completo")
    # O perfil rapido nao deve sobrescrever os resultados do relatorio.
    saida: Path = args.saida / "rapido" if args.rapido else args.saida
    arquivo = saida / "experimentos.json"
    saida.mkdir(parents=True, exist_ok=True)
    resultados: dict[str, Any] = json.loads(arquivo.read_text("utf-8")) if arquivo.exists() else {}

    temporaria = Path(tempfile.mkdtemp(prefix="experimentos-"))
    try:
        bancos, origem = preparar_bancos(temporaria / "bancos", args.dados)
        print(f"dados {origem}; perfil {nome_perfil}")
        ctx = Contexto(perfil, bancos, termos_dos_experimentos(), saida)
        resultados["meta"] = informacoes(origem, nome_perfil)
        for numero in args.exp or sorted(EXPERIMENTOS):
            print(f"experimento {numero}...", flush=True)
            resultados[f"exp{numero}"] = EXPERIMENTOS[numero](ctx)
            # Salva a cada experimento: uma falha no meio nao perde o que ja foi medido.
            arquivo.write_text(json.dumps(resultados, ensure_ascii=False, indent=1), "utf-8")
    finally:
        shutil.rmtree(temporaria, ignore_errors=True)
    shutil.rmtree(saida / "tmp", ignore_errors=True)
    gerar_relatorio(resultados, saida)
    print(f"resultados em {saida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
