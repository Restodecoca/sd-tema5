# Tema 5 — Agregador de Preços de Farmácias

## Entrega do Trabalho 2

| Entregável | Onde está |
| --- | --- |
| Aplicação Web publicada | <https://agregador.blipe.cloud> |
| Código-fonte (ramo `trabalho-2`) | <https://github.com/Restodecoca/sd-tema5/tree/trabalho-2> |
| Documentação técnica | [`entregaveis/documentacao-tecnica.pdf`](entregaveis/documentacao-tecnica.pdf) |
| Relatório experimental | [`entregaveis/relatorio-experimental.pdf`](entregaveis/relatorio-experimental.pdf) |
| Slides da apresentação | [`entregaveis/apresentacao.pptx`](entregaveis/apresentacao.pptx) |

Instalação e execução: seção 10 da [documentação técnica](docs/trabalho-2.md).

## Trabalho 1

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
| `scripts/graficos_slides.py` | gráficos dos experimentos do Trabalho 2 no formato dos slides (Matplotlib) |
| `pipelines/vtex/` | motor comum dos pipelines de sites reais (coleta, sitemap, extração, armazenamento SQLite/Postgres, cache Redis, API REST, CLI) |
| `pipelines/<farmacia>/` | pipeline de cada farmácia: domínio, porta, extrator (se próprio) e testes |
| `Dockerfile`, `compose.yaml` | imagem única e orquestração: pipelines, Postgres, Redis e (opcional) o trabalho original |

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
uv run pytest -q          # 285 testes (152 do trabalho 1, 83 dos pipelines, 44 do backend, 6 dos experimentos); 11 usam Postgres/Redis
                          # e só rodam com TEST_DATABASE_URL / TEST_REDIS_URL (veja a seção Docker)
uv run mypy src tests pipelines backend experimentos   # strict, sem erros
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
- [`docs/trabalho-2.md`](docs/trabalho-2.md) — documentação técnica do Trabalho 2.
- [`docs/relatorio-trabalho-2.md`](docs/relatorio-trabalho-2.md) — relatório experimental do Trabalho 2.
- [`entregaveis/relatorio-experimental.pdf`](entregaveis/relatorio-experimental.pdf) — relatório experimental em PDF, com capa (`uv run --with reportlab python scripts/gerar_relatorio_pdf.py`).
- [`entregaveis/documentacao-tecnica.pdf`](entregaveis/documentacao-tecnica.pdf) — documentação técnica em PDF (`uv run --with reportlab python scripts/gerar_documentacao_pdf.py`).
- [`docs/guia-apresentacao.md`](docs/guia-apresentacao.md) — roteiro de 15–20 min e comandos.
- [`docs/apresentacao.md`](docs/apresentacao.md) — conteúdo dos slides.
- [`docs/apresentacao.pptx`](docs/apresentacao.pptx) — slides prontos (editáveis).
- [`docs/apresentacao.pdf`](docs/apresentacao.pdf) — versão em PDF dos slides.
- [`pipelines/vtex/README.md`](pipelines/vtex/README.md) — motor comum dos pipelines e como adicionar uma farmácia.
- [`compose.yaml`](compose.yaml) e [`Dockerfile`](Dockerfile) — orquestração dos containers (seção Docker acima).
- [`pipelines/paguemenos/README.md`](pipelines/paguemenos/README.md),
  [`pipelines/extrafarma/README.md`](pipelines/extrafarma/README.md),
  [`pipelines/drogariaspacheco/README.md`](pipelines/drogariaspacheco/README.md),
  [`pipelines/venancio/README.md`](pipelines/venancio/README.md) — pipeline de cada farmácia.

## Frontend opcional (Streamlit)

```bash
uv sync --extra web
uv run streamlit run web/app.py
```

O painel consome o agregador já em execução. A porta padrão é `9106`, usada
pela demo; no modo manual (agregador em `9000`), ajuste a porta na barra lateral.
A CLI continua sendo a interface principal exigida pelo trabalho; o frontend é
um extra para a demonstração.

## Pipelines de sites reais (extra)

Além do agregador com dados simulados (que é o escopo do trabalho), o repositório tem
**pipelines de dados que monitoram o preço de farmácias reais**. Cada farmácia tem a sua pasta
em `pipelines/`; o motor genérico fica em `pipelines/vtex/`.

```text
sitemap.xml ─▶ descobrir ─▶ coletar ─▶ extrair ─▶ normalizar ─▶ SQLite (catálogo + histórico)
                                                                  │
                                              API REST (JSON) ◀── consultar
```

| Pasta | Site | Plataforma | Extração | Porta | Banco |
| --- | --- | --- | --- | --- | --- |
| `pipelines/paguemenos/` | www.paguemenos.com.br | VTEX IO | JSON-LD (padrão) | 9200 | `dados/paguemenos.sqlite` |
| `pipelines/extrafarma/` | www.extrafarma.com.br | VTEX IO | JSON-LD (padrão) | 9201 | `dados/extrafarma.sqlite` |
| `pipelines/drogariaspacheco/` | www.drogariaspacheco.com.br | VTEX legado | `skuJson` (própria) | 9202 | `dados/drogariaspacheco.sqlite` |
| `pipelines/venancio/` | www.drogariavenancio.com.br | VTEX | JSON-LD (padrão) | 9203 | `dados/venancio.sqlite` |

```bash
# um ciclo de coleta (50 produtos, 1 requisição/s) e sai
uv run python -m pipelines.paguemenos coletar --limite 50

# serviço REST, com coleta periódica (a cada 6 h)
uv run python -m pipelines.paguemenos servir

# em outro terminal: status, busca por termo ou histórico de um SKU
uv run python -m pipelines.paguemenos consultar --termo dipirona
uv run python -m pipelines.paguemenos consultar --sku 00007536
```

Troque `paguemenos` por `extrafarma`, `drogariaspacheco` ou `venancio` para as outras farmácias.

### Produtos comparáveis

Cada loja ordena o sitemap de um jeito: coletando "os primeiros 50", as farmácias ficam com
produtos diferentes. Por isso há uma lista comum em [`pipelines/termos.txt`](pipelines/termos.txt):

```bash
uv run python -m pipelines.venancio coletar --termos-arquivo pipelines/termos.txt
```

Com termos, todos os shards do sitemap são lidos e só são coletadas as páginas cujo endereço
tem todas as palavras de algum termo. O mesmo produto é reconhecido entre lojas pelo **código
de barras (EAN)**, aceito apenas se o dígito verificador conferir (códigos internos são
descartados). O `compose.yaml` já usa essa lista.

- **Histórico de preços:** uma linha só é gravada quando o preço ou a disponibilidade mudam.
- **Boa conduta:** só lê sitemaps e páginas de produto, respeita o `robots.txt`, usa
  User-Agent identificado, 1 requisição por segundo e recuo exponencial. Resposta **403** ou
  **429 persistente encerra o ciclo**: o pipeline nunca tenta contornar bloqueios.
- **Drogasil** ficou de fora de propósito: o site bloqueia clientes automatizados (403, Akamai).
- **Fontes não independentes:** Pague Menos e Extrafarma são do mesmo grupo e devolveram os
  mesmos preços nos produtos testados. Considere isso antes de tratá-las como fontes distintas.
- Sem configuração, os dados vão para um SQLite em `dados/` (ignorado pelo git). Com
  `DATABASE_URL` usam **Postgres** e com `REDIS_URL` ganham **cache Redis** (veja a seção Docker).
  Os testes não acessam a rede.
- Antes de usar em volume, confira os termos de uso de cada site.

## Serviços de farmácia em REST

Cada farmácia é um serviço HTTP independente (FastAPI). O protocolo é **REST com JSON**:

```bash
uv run python -m pipelines.venancio servir --sem-coleta     # só atende, sem acessar o site
curl 'http://127.0.0.1:9203/api/produtos?nome=dorflex&limite=1'
```

```json
{
  "servico": "venancio",
  "status": "sucesso",
  "consulta": "dorflex",
  "resultados": [
    {
      "sku": "123", "nome": "Dorflex 36 Comprimidos", "marca": "Sanofi",
      "gtin": "7891058017507", "url": "https://.../p",
      "preco": 25.99, "preco_centavos": 2599, "disponivel": true,
      "coletado_em": "2026-12-10T22:04:39+00:00"
    }
  ]
}
```

(valores ilustrativos). Erros usam o mesmo envelope, `{"servico", "status": "erro", "erro"}`,
com o código HTTP: 422 (pedido inválido), 401/403 (administração), 503 (indisponível).
Os endpoints estão no [README de cada farmácia](pipelines/paguemenos/README.md#api-rest-json)
e em `/docs` de cada serviço.

### Simulação de falhas

```bash
alias farmacia='uv run python -m pipelines.venancio'
farmacia falha atraso --atraso-ms 3000 --duracao-s 60   # responde com 3 s de atraso
farmacia falha indisponivel                             # responde 503
farmacia falha intermitente --falhas 2                  # falha 2 vezes e se recupera
farmacia falha normal                                   # recuperação imediata
```

O mesmo vale por HTTP: `PUT /api/admin/falhas` com
`{"modo": "atraso", "atraso_ms": 3000, "duracao_s": 60}`. Com `ADMIN_TOKEN` definido, envie
o cabeçalho `X-Admin-Token`; sem ele, a administração só é aceita da própria máquina.
Para uma queda real (conexão recusada), encerre o processo ou use `docker compose stop`.

Para adicionar uma farmácia VTEX, veja [`pipelines/vtex/README.md`](pipelines/vtex/README.md).

## Backend Web (Trabalho 2)

O backend consulta as quatro farmácias em paralelo, junta as ofertas pelo código de barras e
continua respondendo quando alguma delas falha (timeout, nova tentativa, Circuit Breaker e
registro de falhas). Endpoints, formatos e mecanismos em [backend/README.md](backend/README.md).

```bash
uv run python -m pipelines.venancio servir --sem-coleta   # um terminal para cada farmácia (9200-9203)
uv run python -m backend servir                           # porta 8000
curl 'http://127.0.0.1:8000/api/busca?nome=dorflex%2036'
```

## Frontend Web (Trabalho 2)

Interface em React (pasta [frontend/](frontend/README.md)): busca com aviso de resultado parcial,
painel de circuitos e falhas, e registros ao vivo.

```bash
cd frontend && npm install && npm run dev    # http://127.0.0.1:5173 (backend em :8000)
```

## Experimentos (Trabalho 2)

Os seis experimentos obrigatórios rodam com um comando e geram tabelas e gráficos em
`resultados/trabalho2/` (detalhes em [experimentos/README.md](experimentos/README.md)):

```bash
uv run python -m experimentos executar --rapido   # confere o roteiro (~1 min)
uv run python -m experimentos executar            # perfil completo (~15 min)
```

O [relatório experimental](docs/relatorio-trabalho-2.md) analisa a execução contra os dois
servidores (`resultados/trabalho2-remoto/`).

## Docker: pipelines em servidores separados, Postgres e Redis

```text
 pipeline-paguemenos ───────┐
 pipeline-extrafarma ───────┤                    ┌─▶ Postgres 17  (schema por loja)
 pipeline-drogariaspacheco ─┼─ leitura/escrita ──┤
 pipeline-venancio ─────────┘                    └─▶ Redis 7      (cache de leituras)
        │ HTTP 9200 / 9201 / 9202 / 9203            └─ consultar: Redis → (miss) → Postgres
        ▼
      clientes
```

Cada pipeline é **um container próprio** (mesma imagem, comando diferente). Subir tudo:

```bash
cp .env.example .env              # opcional: troque a senha do Postgres
docker compose up -d --build      # postgres, redis e os 4 pipelines
docker compose ps                 # todos devem ficar "healthy"
```

| Serviço | Porta no host | Função |
| --- | --- | --- |
| `pipeline-paguemenos` | 9200 | coleta e serve a Pague Menos |
| `pipeline-extrafarma` | 9201 | coleta e serve a Extrafarma |
| `pipeline-drogariaspacheco` | 9202 | coleta e serve as Drogarias Pacheco |
| `pipeline-venancio` | 9203 | coleta e serve a Drogaria Venancio |
| `postgres` | 5432 | dados (volume `postgres_dados`) |
| `redis` | 6379 | cache (sem persistência, 128 MB, descarte LRU) |

Todas as portas escutam só em `127.0.0.1`. Consultas (dentro do container, que já tem a CLI):

```bash
docker compose exec pipeline-paguemenos python -m pipelines.paguemenos consultar --termo dipirona
docker compose exec pipeline-paguemenos python -m pipelines.paguemenos consultar   # status + cache
docker compose exec postgres psql -U pipelines -d pipelines -c "select count(*) from paguemenos.produtos"
docker compose logs -f pipeline-drogariaspacheco
```

Variáveis (`.env`): `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `ADMIN_TOKEN` (padrão `demo-local`), `LIMITE` (produtos por
ciclo, padrão 500), `CICLO_MIN` (minutos entre ciclos, padrão 360) e `CACHE_TTL_S` (padrão 300).
Para um teste curto: `LIMITE=5 docker compose up -d`.

**Como o armazenamento funciona**

- **Postgres:** um *schema* por loja (`paguemenos`, `extrafarma`, `drogariaspacheco`, `venancio`) com as
  mesmas tabelas do SQLite (`produtos`, `precos`, `erros`, `ciclos`). Cada pipeline só escreve
  no seu schema, e o histórico de preços sobrevive a reinícios (a coleta pula o que já está
  fresco, conforme `--ttl-horas`).
- **Redis:** cache das leituras `consultar`, `historico` e `status`, com validade de
  `CACHE_TTL_S`. Quando um preço novo é gravado, a **versão** da loja sobe e as entradas antigas
  deixam de valer na hora, sem precisar apagá-las. Se o Redis cair, o serviço continua lendo
  direto do Postgres. O `status` mostra `cache: {acertos, faltas}`.
- **SQLite continua sendo o padrão local:** sem `DATABASE_URL` nada muda. O trabalho original
  (4 farmácias simuladas, **um SQLite por farmácia**, como o enunciado pede) **não** foi migrado.

Rodar com Postgres/Redis fora do Docker, ou os testes que dependem deles:

```bash
docker compose up -d postgres redis
export DATABASE_URL=postgresql://pipelines:pipelines@127.0.0.1:5432/pipelines
export REDIS_URL=redis://127.0.0.1:6379/0
uv sync --extra pipelines
uv run python -m pipelines.paguemenos coletar --limite 20

TEST_DATABASE_URL=$DATABASE_URL TEST_REDIS_URL=redis://127.0.0.1:6379/1 uv run pytest -q pipelines
```

**Trabalho original em containers** (perfil opcional): agregador e 4 farmácias simuladas, cada
uma com seu SQLite no volume `trabalho_dados`.

```bash
docker compose --profile trabalho up -d --build
docker compose exec agregador python -m sd_tema5 cliente --porta 9000 --produtos dipirona:3 soro:2 protetor
```

Parar: `docker compose --profile trabalho stop`. Apagar também os dados:
`docker compose --profile trabalho down -v`.

**Atenção:** o `compose.yaml` usa a senha padrão `pipelines` se não houver `.env`. Isso serve para
desenvolvimento local; troque-a antes de expor o Postgres fora do seu computador.

## Dados simulados

Quatro farmácias com 15 produtos cada (17 no catálogo de medicamentos, saúde e
higiene, com duas ausências
diferentes por farmácia), preços em centavos e variação determinística por
produto. A cesta de demonstração (`dipirona`, `paracetamol`, `protetor`, `escova`) está
disponível em todas as farmácias. O catálogo e a geração estão em
`src/sd_tema5/dados.py`.

## Integrantes — Grupo V

Gabriel Silva · Anthony · Luan · Daniel · Isaque
