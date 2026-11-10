## Experimentos 1 e 2 - baseline sem latência artificial

| Modo | n | Média (ms) | Mediana (ms) | P95 (ms) | Desvio (ms) |
| --- | --- | --- | --- | --- | --- |
| Sequencial | 15 | 3.08 | 2.61 | 6.26 | 1.09 |
| Concorrente | 15 | 2.78 | 2.74 | 3.36 | 0.28 |

## Experimento 3 - latência artificial

| Latência (ms) | Sequencial médio (ms) | Concorrente médio (ms) | Speedup |
| --- | --- | --- | --- |
| 0 | 8.12 | 5.21 | 1.56x |
| 25 | 105.02 | 27.89 | 3.77x |
| 50 | 204.23 | 52.56 | 3.89x |
| 100 | 403.99 | 102.44 | 3.94x |
| 200 | 803.80 | 202.61 | 3.97x |

## Experimento 4 - múltiplos clientes (latência de 50 ms)

| Clientes | Consultas | Wall (s) | Throughput (qps) | Latência média (ms) | P95 (ms) | Erros |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 5 | 0.27 | 18.7 | 53.29 | 53.74 | 0 |
| 2 | 10 | 0.27 | 36.9 | 53.60 | 60.44 | 0 |
| 4 | 20 | 0.30 | 66.4 | 58.18 | 83.68 | 0 |
| 8 | 40 | 0.40 | 100.0 | 70.89 | 145.93 | 0 |
| 16 | 80 | 0.57 | 141.0 | 100.78 | 233.71 | 0 |

## Experimento 5 - indisponibilidade e lentidão

| Cenário | Resultados | Falhas | Tipos | Tempo total (ms) |
| --- | --- | --- | --- | --- |
| Fonte lenta (timeout 200 ms) | 3 | 1 | timeout | 201.82 |
| Fonte recuperada após lentidão | 4 | 0 | nenhum | 2.75 |
| Fonte desligada | 3 | 1 | conexao | 3.17 |
