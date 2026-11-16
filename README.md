# Tema 5 — Agregador de Preços de Farmácias

Trabalho 1 da disciplina **Sistemas Distribuídos** (FACSI/UNIFESSPA), Grupo V.
Aplicação cliente-servidor em Python que consulta **quatro farmácias independentes**
via **sockets TCP**, executa as consultas de forma **sequencial ou concorrente com
threads**, consolida os preços e identifica a melhor opção. Cada farmácia possui
seu próprio banco **SQLite**.

> Enunciado original convertido: [`data/TRABALHO EM grupo SD2026.md`](data/TRABALHO%20EM%20grupo%20SD2026.md)

## Demonstração rápida

```bash
uv sync
uv run sd-tema5 demo
```

O comando sobe **quatro processos de farmácia + um processo agregador**, executa
consultas de exemplo e mostra preços, tempos, ranking de cesta e estatísticas.
A demo imprime a porta efetiva do agregador; os exemplos abaixo usam 9106.
Para deixar os serviços no ar e consultar manualmente em outro terminal:

```bash
uv run sd-tema5 demo --manter
# em outro terminal:
uv run sd-tema5 cliente --porta 9106 --produto dipirona --modo concorrente
uv run sd-tema5 cliente --porta 9106 --produtos dipirona paracetamol protetor escova
```

## Execução manual (passo a passo)

```bash
# 1. Em quatro terminais separados, suba cada farmácia
uv run sd-tema5 farmacia --identificador a --porta 9101
uv run sd-tema5 farmacia --identificador b --porta 9102
uv run sd-tema5 farmacia --identificador c --porta 9103
uv run sd-tema5 farmacia --identificador d --porta 9104

# 2. Em outro terminal, sobe o agregador (as fontes padrão são 9101..9104)
uv run sd-tema5 agregador --porta 9000

# 3. Consulta pelo cliente
uv run sd-tema5 cliente --porta 9000 --produto dipirona
uv run sd-tema5 cliente --porta 9000 --produto dipirona --modo sequencial
uv run sd-tema5 cliente --porta 9000 --produtos dipirona paracetamol protetor escova
uv run sd-tema5 cliente --porta 9000 --stats
```

O cliente também possui modo interativo (sem `--produto`/`--produtos`) e saída
JSON com `--json`.

### Consultas mais ricas (opcionais)

```bash
# ordenar por preço (padrão), nome ou estoque; filtrar por categoria e por estoque
uv run sd-tema5 cliente --porta 9000 --produto protetor --ordenar estoque --em-estoque
uv run sd-tema5 cliente --porta 9000 --produto sabonete --categoria higiene

# cesta com quantidades (produto:quantidade): o total soma preço x quantidade
uv run sd-tema5 cliente --porta 9000 --produtos dipirona:3 soro:2 protetor
```

O `melhor` da resposta é sempre a linha de menor preço, qualquer que seja a
ordenação. Os filtros são aplicados no SQL de cada farmácia, antes do `LIMIT`.
Cada farmácia também aceita `--jitter-ms` (variação aleatória da latência artificial).

## Experimentos e artefatos

```bash
uv run sd-tema5 experimentos
```

Gera:

| Arquivo | Conteúdo |
| --- | --- |
| `resultados/experimentos.json` | dados brutos de todos os experimentos |
| `resultados/tabelas.md` | tabelas Markdown |
| `resultados/graficos/*.png` | gráficos de tempo, speedup, vazão, falhas, latências heterogêneas e executor |
| `docs/experimentos.md` | relatório gerado com metodologia e discussão |

Os cinco experimentos obrigatórios estão implementados: baseline sequencial,
baseline concorrente, varredura de latência artificial, múltiplos clientes (de 1 a
64) e indisponibilidade de uma fonte. Três complementares fortalecem a análise:
**(6)** latências diferentes por farmácia com jitter (sequencial paga a soma,
concorrente o máximo), **(7)** agregador com e sem pool de conexões e **(8)**
saturação do executor (`max_workers`). Cada cenário sobe **quatro farmácias e o
agregador como processos independentes** (sockets TCP reais); no experimento 5 a
farmácia D é morta com `SIGKILL` **durante** a consulta e depois reiniciada. As
médias trazem intervalo de confiança de 95% (t de Student; rodadas independentes nos
experimentos 4 e 8). A bateria completa leva cerca de 1 min 30 s.

## Arquitetura

```text
┌─────────────┐   TCP/JSON    ┌──────────────┐   TCP/JSON   ┌──────────────────┐
│   Cliente   │ ────────────▶ │  Agregador   │ ───────────▶ │ Farmácia A SQLite│
│  (CLI/web)  │ ◀──────────── │  (threads)   │ ◀─────────── │  porta 9101      │
└─────────────┘               │              │              └──────────────────┘
                              │  pool de     │ ───────────▶ ┌──────────────────┐
                              │  conexões    │ ◀─────────── │ Farmácia B SQLite│
                              │  + executor  │              └──────────────────┘
                              │              │ ───────────▶ ┌──────────────────┐
                              │              │ ◀─────────── │ Farmácia C SQLite│
                              │              │              └──────────────────┘
                              │              │ ───────────▶ ┌──────────────────┐
                              │              │ ◀─────────── │ Farmácia D SQLite│
                              └──────────────┘              └──────────────────┘
```

- **Cliente**: envia `consultar`/`comparar`, exibe tabelas e tempos.
- **Agregador**: atende vários clientes, dispara uma thread por fonte em paralelo,
  consolida preços, calcula ranking e trata falhas/timeouts.
- **Farmácias**: processos independentes, cada uma com um banco SQLite e busca
  FTS5 com prefixo. O servidor é multithread e atende múltiplas conexões.
- **Protocolo**: JSON UTF-8 delimitado por nova linha, conexões persistentes,
  timeout por requisição e respostas de erro padronizadas.

## Estrutura modular

| Módulo | Responsabilidade |
| --- | --- |
| `src/sd_tema5/protocolo.py` | enquadramento, `Conexao` TCP, timeouts, erros |
| `src/sd_tema5/normalizacao.py` | normalização de texto (caixa, acentos, espaços) |
| `src/sd_tema5/mensagens.py` | modelos Pydantic de requisição/resposta |
| `src/sd_tema5/banco.py` | SQLite, FTS5, consultas somente leitura, `EXPLAIN` |
| `src/sd_tema5/dados.py` | catálogo simulado e geração determinística dos bancos |
| `src/sd_tema5/farmacia.py` | serviço TCP de uma farmácia (multithread) |
| `src/sd_tema5/agregador.py` | serviço TCP do agregador, pool e concorrência |
| `src/sd_tema5/cliente.py` | cliente do agregador e formatação dos resultados |
| `src/sd_tema5/estatistica.py` | média/mediana/P95, IC95% e tabelas Markdown |
| `src/sd_tema5/experimentos.py` | execução dos oito experimentos (cinco obrigatórios + três complementares) |
| `src/sd_tema5/graficos.py` | geração dos gráficos com Matplotlib |
| `src/sd_tema5/demo.py` | orquestração dos processos da demonstração |
| `src/sd_tema5/cli.py` | subcomandos `farmacia`, `agregador`, `cliente`, `demo`, `experimentos` |
| `web/app.py` | frontend opcional em Streamlit |
| `scripts/gerar_apresentacao.py` | geração reproduzível dos slides com python-pptx |
| `scripts/gerar_diagramas.py` | diagrama UML de casos de uso (Matplotlib) |

## Requisitos do trabalho atendidos

- [x] Comunicação real por sockets TCP (sem simulação).
- [x] Agregador + pelo menos quatro serviços independentes em portas distintas.
- [x] Consultas sequenciais e concorrentes com `threading`.
- [x] Atendimento de múltiplos clientes simultâneos.
- [x] Protocolo de aplicação documentado.
- [x] Tratamento de erros, desconexões, timeouts e fonte indisponível.
- [x] Registro de tempos por fonte e total.
- [x] Consolidação, ordenação e identificação do menor preço.
- [x] Comparação de cesta com ranking por farmácia (evolução do tema).
- [x] Opcionais: ordenação por preço/nome/estoque, filtros por categoria e estoque,
  cesta com quantidades e resposta parcial dentro do prazo da consulta.
- [x] Experimentos, tabelas, gráficos, relatório e apresentação.
- [x] Testes automatizados, `mypy` e `pyright` sem erros.

## Qualidade

```bash
uv run pytest -q          # 157 testes
uv run mypy src tests     # strict, sem erros
uv run pyright            # strict, sem erros
uv run ruff check .       # lint/docstrings, sem erros
```

## Documentação

- [`docs/requisitos.md`](docs/requisitos.md) — análise, atores, RF/RNF, critérios de aceitação.
- [`docs/protocolo.md`](docs/protocolo.md) — protocolo de aplicação e exemplos.
- [`docs/modelagem.md`](docs/modelagem.md) — casos de uso (UML), arquitetura e sequência (Mermaid).
- [`docs/diagramas/casos-de-uso.png`](docs/diagramas/casos-de-uso.png) — diagrama UML de casos de uso (`uv run python scripts/gerar_diagramas.py`).
- [`docs/experimentos.md`](docs/experimentos.md) — resultados gerados dos experimentos.
- [`docs/melhorias-e-testes.md`](docs/melhorias-e-testes.md) — melhorias feitas e testes executados.
- [`docs/relatorio.md`](docs/relatorio.md) — relatório técnico completo.
- [`docs/guia-apresentacao.md`](docs/guia-apresentacao.md) — roteiro de 15–20 min e comandos.
- [`docs/apresentacao.md`](docs/apresentacao.md) — conteúdo dos slides.
- [`docs/apresentacao.pptx`](docs/apresentacao.pptx) — slides prontos (editáveis).
- [`docs/apresentacao.pdf`](docs/apresentacao.pdf) — versão em PDF dos slides.

## Frontend opcional (Streamlit)

```bash
uv sync --extra web
uv run streamlit run web/app.py
```

O painel consome o agregador já em execução. A porta padrão é `9106`, usada
pela demo; no modo manual (agregador em `9000`), ajuste a porta na barra lateral.
A CLI continua sendo a interface principal exigida pelo trabalho; o frontend é
um extra para a demonstração.

## Dados simulados

Quatro farmácias com cerca de **mil produtos cada** (995), de medicamentos, saúde e
higiene, em preços de centavos com variação determinística por produto e por farmácia.
O catálogo tem 17 itens básicos (usados pela demo, pelos testes e pelos experimentos) mais
1000 itens extras (100 produtos × 10 marcas fictícias). Cada farmácia deixa de vender 2
itens básicos e cerca de 2% dos extras, e cerca de 6% dos extras ficam esgotados, o que dá
sentido aos filtros de estoque. Os nomes extras não começam com nenhum termo da demo
(`dipirona`, `soro`, `protetor`...), então essas buscas devolvem os mesmos resultados de
antes. A cesta de demonstração (`dipirona`, `paracetamol`, `protetor`, `escova`) está
disponível em todas as farmácias. O catálogo e a geração estão em
`src/sd_tema5/dados.py`.

Termos para experimentar a busca no catálogo maior: `amoxicilina`, `losartana`,
`descartável`, `lenço umedecido`, `30cp` (e use `--ordenar estoque`, `--em-estoque` ou
`--categoria higiene`).

> A demo (`sd-tema5 demo`) recria os bancos a cada execução. No modo manual
> (`sd-tema5 farmacia`), um `dados/farmacia_*.db` já existente é reaproveitado: rode uma
> vez com `--recriar` (ou apague a pasta `dados/`) para gerar o catálogo ampliado.

## Integrantes — Grupo V

Gabriel Silva · Anthony · Luan · Daniel · Isaque
