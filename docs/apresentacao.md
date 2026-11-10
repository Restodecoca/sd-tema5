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
- **UC02** Comparar uma cesta
- **UC03/UC04** Consultar nos modos sequencial/concorrente
- **UC05/UC06** Tratar farmácia indisponível/lenta
- **UC07** Consultar estatísticas
- **UC08** Demonstrar com processos independentes

```mermaid
flowchart LR
    U([Usuário]) --> UC01(Consultar produto)
    U --> UC02(Comparar cesta)
    U --> UC03(Modo sequencial)
    U --> UC04(Modo concorrente)
    UC01 -.-> UC05(Tratar falha)
    UC04 -.-> UC06(Timeout)
```

---

## Slide 6 — Arquitetura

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

## Slide 7 — Protocolo de aplicação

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

## Slide 8 — Concorrência e decisões

- Uma **thread por cliente** no servidor (ThreadingTCPServer).
- **ThreadPoolExecutor compartilhado** para consultar as fontes.
- **Pool de conexões** por farmácia: evita handshake a cada consulta.
- **Timeout por fonte**: uma farmácia lenta não bloqueia as demais.
- Consolidação: ordena preços, calcula `melhor`, ranking e itens faltantes.
- SQLite: WAL, `synchronous=NORMAL`, leitura `mode=ro`, índice FTS5.

**Fala:** explicar por que threads são adequadas (I/O-bound) e como o pool
reutiliza conexões sem cachear resultados.

---

## Slide 9 — Demonstração

```bash
uv run sd-tema5 demo --manter

uv run sd-tema5 cliente --porta 9106 --produto dipirona --modo concorrente
uv run sd-tema5 cliente --porta 9106 --produto dipirona --modo sequencial
uv run sd-tema5 cliente --porta 9106 --produtos arroz feijao leite dipirona
uv run sd-tema5 cliente --porta 9106 --stats
```

Observar: tabela ordenada, menor preço, tempos, ganho, ranking da cesta e pool.

---

## Slide 10 — Experimentos 1 e 2 (sem latência)

| Modo | n | Média (ms) | Mediana (ms) | P95 (ms) |
| --- | --- | --- | --- | --- |
| Sequencial | 15 | 3,08 | 2,61 | 6,26 |
| Concorrente | 15 | 2,78 | 2,74 | 3,36 |

- Sem latência, os tempos são praticamente equivalentes (3,08 ms vs 2,78 ms).
- A concorrência compensa quando as fontes têm latência independente.

---

## Slide 11 — Experimento 3 (latência artificial)

| Latência | Sequencial | Concorrente | Speedup |
| --- | --- | --- | --- |
| 25 ms | 105,02 ms | 27,89 ms | 3,77× |
| 50 ms | 204,23 ms | 52,56 ms | 3,89× |
| 100 ms | 403,99 ms | 102,44 ms | 3,94× |
| 200 ms | 803,80 ms | 202,61 ms | **3,97×** |

![Tempo médio por latência](../resultados/graficos/tempo_vs_latencia.png)

---

## Slide 12 — Experimento 4 (múltiplos clientes)

| Clientes | Vazão (qps) | Latência média | P95 | Erros |
| --- | --- | --- | --- | --- |
| 1 | 18,7 | 53,29 ms | 53,74 ms | 0 |
| 4 | 66,4 | 58,18 ms | 83,68 ms | 0 |
| 8 | 100,0 | 70,89 ms | 145,93 ms | 0 |
| 16 | **141,0** | 100,78 ms | 233,71 ms | 0 |

![Vazão com múltiplos clientes](../resultados/graficos/throughput_clientes.png)

---

## Slide 13 — Experimento 5 (falhas)

| Cenário | Resultados | Falhas | Tipo | Tempo |
| --- | --- | --- | --- | --- |
| Fonte lenta (timeout 200 ms) | 3 | 1 | timeout | 201,82 ms |
| Fonte recuperada | 4 | 0 | — | 2,75 ms |
| Fonte desligada | 3 | 1 | conexão | 3,17 ms |

- A resposta continua `ok` com resultados parciais.
- O agregador informa a fonte e o tipo da falha.
- O pool descarta conexões quebradas e se recupera.

---

## Slide 14 — Qualidade e entregáveis

- **118 testes** automatizados (unitários + integração com sockets).
- `mypy` strict, `pyright` strict e `ruff` sem erros.
- Código modular com docstrings públicas.
- Documentação: requisitos, protocolo, modelagem, experimentos, relatório.
- Demonstração: `sd-tema5 demo`.
- Extras: frontend Streamlit opcional e revisão de planos SQL com `EXPLAIN`.

---

## Slide 15 — Conclusão

- Quatro farmácias independentes via TCP real.
- Concorrência com threads reduz o tempo em até **3,97×** com latência.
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
