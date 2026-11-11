## Experimentos 1 e 2 - baseline sem latência artificial

| Modo | n | Média (ms) | ± IC95 (ms) | Mediana (ms) | P95 (ms) | Desvio (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| Sequencial | 15 | 0.62 | 0.06 | 0.61 | 0.83 | 0.11 |
| Concorrente | 15 | 0.44 | 0.03 | 0.45 | 0.53 | 0.06 |

## Experimento 3 - latência artificial

| Latência (ms) | Sequencial (ms, ± IC95) | Concorrente (ms, ± IC95) | Speedup |
| --- | --- | --- | --- |
| 0 | 0.57 ± 0.03 | 0.43 ± 0.09 | 1.32x |
| 25 | 101.98 ± 0.09 | 25.90 ± 0.11 | 3.94x |
| 50 | 201.96 ± 0.06 | 50.77 ± 0.08 | 3.98x |
| 100 | 402.28 ± 0.38 | 101.19 ± 0.53 | 3.98x |
| 200 | 802.04 ± 0.11 | 200.78 ± 0.09 | 3.99x |

## Experimento 4 - múltiplos clientes (latência de 50 ms)

| Clientes | Consultas/rodada | Rodadas | Wall (s) | Throughput (qps, ± IC95) | Latência média (ms) | P95 (ms) | Erros |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 5 | 3 | 0.26 | 19.5 ± 0.3 | 51.39 | 52.72 | 0 |
| 2 | 10 | 3 | 0.26 | 38.9 ± 0.1 | 51.36 | 51.91 | 0 |
| 4 | 20 | 3 | 0.26 | 77.4 ± 0.8 | 51.59 | 52.23 | 0 |
| 8 | 40 | 3 | 0.26 | 152.3 ± 2.1 | 52.06 | 54.41 | 0 |
| 16 | 80 | 3 | 0.28 | 290.6 ± 6.8 | 53.72 | 57.82 | 0 |
| 32 | 160 | 3 | 0.52 | 309.8 ± 3.4 | 97.16 | 108.27 | 0 |
| 64 | 320 | 3 | 1.02 | 313.1 ± 3.8 | 188.52 | 204.84 | 0 |

## Experimento 5 - indisponibilidade e lentidão

| Cenário | Resultados | Falhas | Tipos | Falha detectada em (ms) | Tempo total (ms) |
| --- | --- | --- | --- | --- | --- |
| Fonte lenta (D com 1500 ms, timeout de 200 ms) | 3 | 1 | timeout | 201.7 | 202.53 |
| Referência (4 fontes saudáveis) | 4 | 0 | nenhum | — | 400.73 |
| Fonte D morta (SIGKILL) aos 100 ms, durante a consulta | 3 | 1 | conexao | 101.6 | 400.68 |
| Nova consulta, fonte D ainda fora do ar | 3 | 1 | conexao | 0.4 | 400.62 |
| Fonte D reiniciada | 4 | 0 | nenhum | — | 401.44 |

## Experimento 6 - latências diferentes por farmácia

Latências: Farmácia Saúde 30 ms, Drogaria Popular 80 ms, Farmácia Central 150 ms, Drogaria Bem-Estar 300 ms; jitter de ±10 ms.

| Modo | Observado (ms, ± IC95) | Esperado (ms) | Esperado =  |
| --- | --- | --- | --- |
| Sequencial | 563.57 ± 6.93 | 560 | soma |
| Concorrente | 301.32 ± 2.84 | 300 | máximo |
| Speedup | 1.87x | 1.87x | soma / máximo |

## Experimento 7 - pool de conexões ligado e desligado

| Configuração | Sequencial (ms, ± IC95) | Concorrente (ms, ± IC95) | Conexões TCP abertas | Reutilizadas |
| --- | --- | --- | --- | --- |
| Com pool de conexões | 0.99 ± 0.09 | 0.67 ± 0.05 | 4 | 260 |
| Sem pool (conexão por consulta) | 3.40 ± 0.16 | 1.46 ± 0.07 | 264 | 0 |

## Experimento 8 - saturação do executor

| Threads do executor | Clientes | Throughput (qps, ± IC95) | Limite teórico (qps) | Latência média (ms) | P95 (ms) | Erros |
| --- | --- | --- | --- | --- | --- | --- |
| 4 | 16 | 19.8 ± 0.1 | 20 | 733.6 | 811.3 | 0 |
| 8 | 16 | 39.5 ± 0.0 | 40 | 369.2 | 404.8 | 0 |
| 16 | 16 | 79.0 ± 0.1 | 80 | 187.2 | 203.2 | 0 |
| 32 | 16 | 157.0 ± 0.1 | 160 | 96.5 | 104.3 | 0 |
| 64 | 16 | 292.9 ± 7.0 | 320 | 53.1 | 56.6 | 0 |
