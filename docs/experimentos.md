# Experimentos - Tema 5

Relatório gerado automaticamente em 2026-11-10T00:01:10+00:00.

## Ambiente de execução

- Python: 3.12.14
- Plataforma: Linux-6.18.33.2-microsoft-standard-WSL2-x86_64-with-glibc2.43
- CPUs lógicas: 16
- Comunicação: sockets TCP reais em portas efêmeras
- Banco: SQLite em modo somente leitura, WAL + `synchronous=NORMAL` na semeadura
- Nenhum cache de resultados entre requisições

## Metodologia

Os cinco experimentos seguem a especificação do trabalho. As quatro farmácias
e o agregador rodam como serviços independentes no processo de experimento
(sockets TCP reais, portas distintas). As medições usam o campo
`tempos.total_ms` calculado no servidor, excluindo o tempo de rede do cliente,
e alternam a ordem dos modos para reduzir viés de aquecimento. A latência
artificial é aplicada dentro de cada serviço antes da consulta ao SQLite.

### Experimentos 1 e 2 - sequencial vs concorrente

| Modo | n | Média (ms) | Mediana (ms) | P95 (ms) | Desvio (ms) |
| --- | --- | --- | --- | --- | --- |
| Sequencial | 15 | 3.08 | 2.61 | 6.26 | 1.09 |
| Concorrente | 15 | 2.78 | 2.74 | 3.36 | 0.28 |

### Experimento 3 - simulação de latência

| Latência (ms) | Sequencial médio (ms) | Concorrente médio (ms) | Speedup |
| --- | --- | --- | --- |
| 0 | 8.12 | 5.21 | 1.56x |
| 25 | 105.02 | 27.89 | 3.77x |
| 50 | 204.23 | 52.56 | 3.89x |
| 100 | 403.99 | 102.44 | 3.94x |
| 200 | 803.80 | 202.61 | 3.97x |

![Tempo médio por latência](../resultados/graficos/tempo_vs_latencia.png)

![Speedup por latência](../resultados/graficos/speedup_por_latencia.png)

### Experimento 4 - múltiplos clientes

| Clientes | Consultas | Wall (s) | Throughput (qps) | Latência média (ms) | P95 (ms) | Erros |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 5 | 0.27 | 18.7 | 53.29 | 53.74 | 0 |
| 2 | 10 | 0.27 | 36.9 | 53.60 | 60.44 | 0 |
| 4 | 20 | 0.30 | 66.4 | 58.18 | 83.68 | 0 |
| 8 | 40 | 0.40 | 100.0 | 70.89 | 145.93 | 0 |
| 16 | 80 | 0.57 | 141.0 | 100.78 | 233.71 | 0 |

![Vazão com múltiplos clientes](../resultados/graficos/throughput_clientes.png)

### Experimento 5 - indisponibilidade de serviço

| Cenário | Resultados | Falhas | Tipos | Tempo total (ms) |
| --- | --- | --- | --- | --- |
| Fonte lenta (timeout 200 ms) | 3 | 1 | timeout | 201.82 |
| Fonte recuperada após lentidão | 4 | 0 | nenhum | 2.75 |
| Fonte desligada | 3 | 1 | conexao | 3.17 |

## Discussão

- Com latência artificial, o tempo sequencial cresce aproximadamente de forma
  linear com a soma das quatro fontes, enquanto o concorrente fica próximo da
  fonte mais lenta. O speedup observado se aproxima do limite teórico de 4x,
  descontados o custo de threads, JSON e agregação.
- Sem latência artificial, os tempos ficam próximos (3,08 ms vs 2,78 ms nesta
  execução) e a diferença é pequena. O ganho consistente aparece quando as
  fontes têm latência independente, que é o cenário realista de um agregador.
- O experimento com vários clientes mostra que o agregador atende conexões
  simultâneas e que a vazão cresce até o limite de CPU do ambiente. O pool de
  conexões reduz o custo de handshake TCP e o executor compartilhado evita criar
  um pool de threads por requisição.
- A indisponibilidade de uma fonte não impede a resposta: o agregador consolida
  as fontes saudáveis e registra a falha. Uma fonte lenta é limitada pelo
  timeout por consulta, sem bloquear as demais. O pool descarta conexões
  quebradas e tenta uma vez uma conexão nova antes de reportar a falha.

## Conclusão

A concorrência com threads reduz o tempo total quando as fontes possuem
latência independente, que é o caso realista de serviços externos. O ganho
tende ao número de fontes (4x) e é limitado por CPU, serialização e contenção.
A aplicação também mostra que falhas parciais podem ser tratadas como dados:
o usuário recebe os melhores resultados disponíveis e o sistema informa quais
fontes falharam. O SQLite com índice FTS5, WAL e conexões somente leitura
mantém a consulta leve, sem cache de resultados entre requisições.

## Limitações

- Os experimentos controlados rodam os serviços no mesmo processo para permitir
  alterar a latência em tempo real; a demonstração prática usa processos
  separados. Os tempos de rede são os mesmos em ambos os casos (TCP local).
- Os números dependem da máquina e da carga do ambiente; a reprodução deve ser
  feita com `uv run sd-tema5 experimentos`.
