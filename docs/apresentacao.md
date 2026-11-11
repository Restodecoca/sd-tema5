# Apresentação — Agregador de Preços de Farmácias

**Tema 5 · Sistemas Distribuídos · Grupo V**  
Gabriel Silva · Anthony · Luan · Daniel · Isaque  
16/11/2026

> Versão em slides: [`apresentacao.pptx`](apresentacao.pptx)  
> Roteiro cronometrado e comandos: [`guia-apresentacao.md`](guia-apresentacao.md)

---

## Slide 1 — Título

**Agregador de Preços de Farmácias**  
Comunicação TCP, concorrência com threads e SQLite

- Tema 5 — Sistemas Distribuídos
- Grupo V: Gabriel Silva, Anthony, Luan, Daniel, Isaque
- FACSI/UNIFESSPA — 16/11/2026

**Fala:** apresentar o tema e a divisão geral.

---

## Slide 2 — Problema

- Comparar preços de farmácias manualmente é lento e repetitivo.
- Cada farmácia tem latência, falhas e indisponibilidade próprias.
- Consultas sequenciais somam a latência de todas as fontes.
- O usuário precisa de uma resposta consolidada, ordenada e confiável.

**Fala:** destacar que o problema é simultaneamente de rede, concorrência e
tolerância a falhas.

---

## Slide 3 — Objetivos

- Cliente-servidor com **sockets TCP reais**.
- **Quatro farmácias independentes**, cada uma com SQLite.
- Consultas **sequenciais** e **concorrentes com threads**.
- Consolidar preços, ordenar e identificar a melhor opção.
- Comparar uma **cesta** e calcular o custo total por farmácia.
- Tratar falhas, timeouts e múltiplos clientes.
- Gerar experimentos, tabelas, gráficos e documentação.

---

## Slide 4 — Requisitos essenciais

| Requisito | Descrição |
| --- | --- |
| RF01 | Pesquisar produtos farmacêuticos e de higiene |
| RF02 | Consultar quatro farmácias independentes |
| RF03/RF04 | Modos sequencial e concorrente |
| RF05/RF06 | Consolidar e ordenar os resultados |
| RF07 | Identificar o menor preço e a farmácia vencedora |
| RF08/RF09 | Cesta: ranking e melhor por item |
| RF10 | Registrar tempos por fonte e total |
| RF11 | Atender múltiplos clientes simultaneamente |
| RF12/RF13 | Tratar fonte indisponível e aplicar timeout |
| RF14 | Validar mensagens e responder erros padronizados |

**Fala:** a matriz completa de requisitos e critérios de aceitação está em
`docs/requisitos.md`.

---

## Slide 5 — Casos de uso

- **UC01** Consultar preço de um produto
- **UC02** Comparar uma cesta (`«include»` UC01)
- **UC03/UC04** Consultar nos modos sequencial/concorrente (`«extend»` do UC01)
- **UC05/UC06** Tratar farmácia indisponível/lenta (`«extend»` do UC01)
- **UC07** Consultar estatísticas
- **UC08** Demonstrar com processos independentes


---

## Slide 6 — Diagrama UML de casos de uso

![Diagrama de casos de uso UML](diagramas/casos-de-uso.png)

**Fala:** atores (Usuário, Apresentador, Serviço de Farmácia como ator
secundário); UC02 inclui UC01; modos, falha e timeout são extensões do UC01.

---

## Slide 7 — Arquitetura

```text
Cliente ──TCP/JSON──▶ Agregador ──TCP/JSON──▶ Farmácia A (SQLite)
                         │  ├────────────────▶ Farmácia B (SQLite)
                         │  ├────────────────▶ Farmácia C (SQLite)
                         │  └────────────────▶ Farmácia D (SQLite)
                         │
                  servidor multithread
                  executor compartilhado
                  pool de conexões
```

- Quatro farmácias em **processos independentes** e portas distintas.
- Agregador atende vários clientes e coordena as consultas.
- Cada farmácia tem banco SQLite próprio e busca FTS5.

---

## Slide 8 — Protocolo de aplicação

- TCP + **JSON UTF-8 por linha** (uma mensagem por `\n`).
- Conexões **persistentes** (keep-alive) e limite de 1 MiB.
- Validação com **Pydantic** (`extra="forbid"`).
- Erros padronizados: `requisicao_invalida`, `protocolo`, `interno`.

```json
{"op":"consultar","produto":"dipirona","modo":"concorrente","timeout_s":2.0}

{"status":"ok","op":"consultar","resultados":[...],"melhor":{...},
 "falhas":[],"tempos":{"total_ms":45.8,"sequencial_equivalente_ms":178.6}}
```

Documentação completa: `docs/protocolo.md`.

---

## Slide 9 — Concorrência e decisões

- Uma **thread por cliente** no servidor (ThreadingTCPServer).
- **ThreadPoolExecutor compartilhado** para consultar as fontes.
- **Pool de conexões** por farmácia: evita handshake a cada consulta.
- **Timeout por fonte**: uma farmácia lenta não bloqueia as demais.
- Consolidação: ordena preços, calcula `melhor`, ranking e itens faltantes.
- SQLite: WAL, `synchronous=NORMAL`, leitura `mode=ro`, índice FTS5.

**Fala:** explicar por que threads são adequadas (I/O-bound) e como o pool
reutiliza conexões sem cachear resultados.

---

## Slide 10 — Demonstração

```bash
uv run sd-tema5 demo --manter

uv run sd-tema5 cliente --porta 9106 --produto dipirona --modo concorrente
uv run sd-tema5 cliente --porta 9106 --produto dipirona --modo sequencial
uv run sd-tema5 cliente --porta 9106 --produtos dipirona paracetamol protetor escova
uv run sd-tema5 cliente --porta 9106 --stats
```

Observar: tabela ordenada, menor preço, tempos, ganho, ranking da cesta e pool.

---

## Slide 11 — Experimentos 1 e 2 (sem latência)

| Modo | n | Média (ms) | Mediana (ms) | P95 (ms) |
| --- | --- | --- | --- | --- |
| Sequencial | 15 | 0,62 | 0,61 | 0,83 |
| Concorrente | 15 | 0,44 | 0,45 | 0,53 |

- Sem latência, as consultas levam menos de 1 ms e a diferença absoluta é mínima (0,19 ms).
- A concorrência compensa quando as fontes têm latência independente.

---

## Slide 12 — Experimento 3 (latência artificial)

| Latência | Sequencial | Concorrente | Speedup |
| --- | --- | --- | --- |
| 25 ms | 101,98 ms | 25,90 ms | 3,94× |
| 50 ms | 201,96 ms | 50,77 ms | 3,98× |
| 100 ms | 402,28 ms | 101,19 ms | 3,98× |
| 200 ms | 802,04 ms | 200,78 ms | **3,99×** |

![Tempo médio por latência](../resultados/graficos/tempo_vs_latencia.png)

---

## Slide 13 — Experimento 4 (múltiplos clientes)

| Clientes | Vazão (qps) | Latência média | P95 | Erros |
| --- | --- | --- | --- | --- |
| 1 | 19,5 ± 0,3 | 51,39 ms | 52,72 ms | 0 |
| 4 | 77,4 ± 0,8 | 51,59 ms | 52,23 ms | 0 |
| 8 | 152,3 ± 2,1 | 52,06 ms | 54,41 ms | 0 |
| 16 | 290,6 ± 6,8 | 53,72 ms | 57,82 ms | 0 |
| 32 | 309,8 ± 3,4 | 97,16 ms | 108,27 ms | 0 |
| 64 | 313,1 ± 3,8 | 188,52 ms | 204,84 ms | 0 |

![Vazão com múltiplos clientes](../resultados/graficos/throughput_clientes.png)

- Vazão sobe até 16 clientes e **estabiliza em ~313 qps**: o executor (64 threads ÷ 4 fontes) comporta 16 consultas simultâneas; acima disso, fila.

---

## Slide 14 — Experimento 5 (falhas)

| Cenário | Resultados | Falhas | Tipo | Detectada | Tempo |
| --- | --- | --- | --- | --- | --- |
| Fonte lenta (D com 1500 ms, timeout de 200 ms) | 3 | 1 | timeout | 202 ms | 202,53 ms |
| Referência (4 fontes saudáveis) | 4 | 0 | — | — | 400,73 ms |
| Fonte D morta (SIGKILL) aos 100 ms, durante a consulta | 3 | 1 | conexão | 102 ms | 400,68 ms |
| Nova consulta, fonte D ainda fora do ar | 3 | 1 | conexão | 0 ms | 400,62 ms |
| Fonte D reiniciada | 4 | 0 | — | — | 401,44 ms |

- A resposta continua `ok` com resultados parciais.
- A fonte morta com `SIGKILL` **durante** a consulta é percebida em ~102 ms (socket fechado), sem esperar o timeout.
- O pool descarta conexões quebradas **e as ociosas da mesma fonte**; com a fonte reiniciada, a consulta seguinte volta a ter 4 resultados.

![Quando cada falha é percebida](../resultados/graficos/falhas_deteccao.png)

---

## Slide 15 — Experimentos 6 e 7 (latências diferentes e pool)

- Latências Farmácia Saúde 30 ms, Drogaria Popular 80 ms, Farmácia Central 150 ms, Drogaria Bem-Estar 300 ms; jitter de ±10 ms.
- Sequencial: 563,57 ± 6,93 ms (soma = 560). Concorrente: 301,32 ± 2,84 ms (máximo = 300). Speedup 1,87× (teórico 1,87×).

| Pool | Sequencial | Concorrente | Conexões abertas |
| --- | --- | --- | --- |
| Com | 0,99 ms | 0,67 ms | 4 |
| Sem | 3,40 ms | 1,46 ms | 264 |

![Latências heterogêneas](../resultados/graficos/latencias_heterogeneas.png)

---

## Slide 16 — Experimento 8 (saturação do executor)

| Threads | Vazão (qps) | Limite teórico |
| --- | --- | --- |
| 4 | 19,8 | 20 |
| 8 | 39,5 | 40 |
| 16 | 79,0 | 80 |
| 32 | 157,0 | 160 |
| 64 | 292,9 | 320 |

- Cada consulta usa uma thread por farmácia: vazão ≤ threads ÷ (4 × 50 ms).
- Dobrar as threads dobra a vazão (16 clientes em ciclo fechado).

![Saturação do executor](../resultados/graficos/saturacao_executor.png)

---

## Slide 17 — Além do enunciado

- **Ordenação** por preço (padrão), nome ou estoque; `melhor` continua sendo o menor preço.
- **Filtros** por categoria e só com estoque, aplicados no SQL antes do `LIMIT`.
- **Cesta com quantidades**: `dipirona:3 soro:2` pondera o total por farmácia.
- **Resposta parcial**: prazo global por consulta; o pool descarta conexões obsoletas após a fonte reiniciar.

---

## Slide 18 — Qualidade e entregáveis

- **152 testes** automatizados (unitários + integração com sockets).
- `mypy` strict, `pyright` strict e `ruff` sem erros.
- Código modular com docstrings públicas.
- Documentação: requisitos, protocolo, modelagem, experimentos, relatório.
- Demonstração: `sd-tema5 demo`.
- Extras: frontend Streamlit opcional e revisão de planos SQL com `EXPLAIN`.

---

## Slide 19 — Conclusão

- Quatro farmácias independentes via TCP real.
- Concorrência com threads reduz o tempo em até **3,99×** com latência.
- O sistema atende múltiplos clientes e tolera falhas parciais.
- SQLite + FTS5 mantém a solução leve e adequada ao escopo.
- Limitações: latência simulada, dados fictícios, ambiente local.
- Evolução: cache com invalidação, métricas, novos serviços.

**Obrigado! Perguntas?**

---

## Notas para o apresentador

- Não ler os slides: usar as tabelas como apoio visual.
- Na demo, deixar a saída do terminal visível e aumentar a fonte.
- Se a demo falhar, usar `docs/experimentos.md` e os gráficos já gerados.
- Enfatizar a diferença entre **resultado correto** e **desempenho**.
- Fechar com a frase: “o ganho cresce com a latência das fontes, que é o
  cenário realista de um agregador”.
