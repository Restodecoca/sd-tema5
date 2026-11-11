# Experimentos - Tema 5

Relatório gerado automaticamente em 2026-11-11T18:54:07+00:00.

## Ambiente de execução

- Python: 3.12.16
- Plataforma: Linux-7.3.1-1-cachyos-x86_64-with-glibc2.44
- CPUs lógicas: 12
- Comunicação: sockets TCP reais, em portas distintas da máquina local
- Processos: cada farmácia e o agregador são processos separados (`sd-tema5 farmacia`
  e `sd-tema5 agregador`); o processo do experimento apenas gera carga como cliente
- Banco: SQLite em modo somente leitura, WAL + `synchronous=NORMAL` na semeadura
- Nenhum cache de resultados entre requisições

## Metodologia

Os cinco experimentos obrigatórios e três complementares seguem a especificação do
trabalho. Cada cenário sobe um conjunto novo de **cinco processos** (quatro farmácias
e o agregador), em portas TCP distintas, exatamente como na demonstração; ao final,
todos são encerrados. A latência artificial de cada cenário é passada às farmácias por
linha de comando (`--latencia-ms`, e `--jitter-ms` no experimento 6) e aplicada dentro
de cada serviço antes da consulta ao SQLite. As medições usam o campo `tempos.total_ms`
calculado no agregador, excluindo o tempo de rede do cliente, e alternam a ordem dos
modos para reduzir viés de aquecimento. Antes de medir, cada cenário executa consultas
de aquecimento que abrem as conexões do pool.

**Rigor estatístico.** As médias de tempo vêm com o intervalo de confiança de 95%
(`±`, distribuição t de Student sobre as repetições). Nos experimentos 4 e 8, cada ponto
é a média de 3 rodadas independentes e o `±` é o IC95% entre rodadas.

### Experimentos 1 e 2 - sequencial vs concorrente

| Modo | n | Média (ms) | ± IC95 (ms) | Mediana (ms) | P95 (ms) | Desvio (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| Sequencial | 15 | 0.62 | 0.06 | 0.61 | 0.83 | 0.11 |
| Concorrente | 15 | 0.44 | 0.03 | 0.45 | 0.53 | 0.06 |

### Experimento 3 - simulação de latência

| Latência (ms) | Sequencial (ms, ± IC95) | Concorrente (ms, ± IC95) | Speedup |
| --- | --- | --- | --- |
| 0 | 0.57 ± 0.03 | 0.43 ± 0.09 | 1.32x |
| 25 | 101.98 ± 0.09 | 25.90 ± 0.11 | 3.94x |
| 50 | 201.96 ± 0.06 | 50.77 ± 0.08 | 3.98x |
| 100 | 402.28 ± 0.38 | 101.19 ± 0.53 | 3.98x |
| 200 | 802.04 ± 0.11 | 200.78 ± 0.09 | 3.99x |

![Tempo médio por latência](../resultados/graficos/tempo_vs_latencia.png)

![Speedup por latência](../resultados/graficos/speedup_por_latencia.png)

### Experimento 4 - múltiplos clientes

| Clientes | Consultas/rodada | Rodadas | Wall (s) | Throughput (qps, ± IC95) | Latência média (ms) | P95 (ms) | Erros |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 5 | 3 | 0.26 | 19.5 ± 0.3 | 51.39 | 52.72 | 0 |
| 2 | 10 | 3 | 0.26 | 38.9 ± 0.1 | 51.36 | 51.91 | 0 |
| 4 | 20 | 3 | 0.26 | 77.4 ± 0.8 | 51.59 | 52.23 | 0 |
| 8 | 40 | 3 | 0.26 | 152.3 ± 2.1 | 52.06 | 54.41 | 0 |
| 16 | 80 | 3 | 0.28 | 290.6 ± 6.8 | 53.72 | 57.82 | 0 |
| 32 | 160 | 3 | 0.52 | 309.8 ± 3.4 | 97.16 | 108.27 | 0 |
| 64 | 320 | 3 | 1.02 | 313.1 ± 3.8 | 188.52 | 204.84 | 0 |

![Vazão com múltiplos clientes](../resultados/graficos/throughput_clientes.png)

### Experimento 5 - indisponibilidade de serviço

| Cenário | Resultados | Falhas | Tipos | Falha detectada em (ms) | Tempo total (ms) |
| --- | --- | --- | --- | --- | --- |
| Fonte lenta (D com 1500 ms, timeout de 200 ms) | 3 | 1 | timeout | 201.7 | 202.53 |
| Referência (4 fontes saudáveis) | 4 | 0 | nenhum | — | 400.73 |
| Fonte D morta (SIGKILL) aos 100 ms, durante a consulta | 3 | 1 | conexao | 101.6 | 400.68 |
| Nova consulta, fonte D ainda fora do ar | 3 | 1 | conexao | 0.4 | 400.62 |
| Fonte D reiniciada | 4 | 0 | nenhum | — | 401.44 |

![Quando cada falha é percebida](../resultados/graficos/falhas_deteccao.png)

### Experimento 6 - latências diferentes por farmácia (complementar)

Latências: Farmácia Saúde 30 ms, Drogaria Popular 80 ms, Farmácia Central 150 ms, Drogaria Bem-Estar 300 ms; jitter de ±10 ms.

| Modo | Observado (ms, ± IC95) | Esperado (ms) | Esperado =  |
| --- | --- | --- | --- |
| Sequencial | 563.57 ± 6.93 | 560 | soma |
| Concorrente | 301.32 ± 2.84 | 300 | máximo |
| Speedup | 1.87x | 1.87x | soma / máximo |

![Latências heterogêneas](../resultados/graficos/latencias_heterogeneas.png)

### Experimento 7 - pool de conexões ligado e desligado (complementar)

| Configuração | Sequencial (ms, ± IC95) | Concorrente (ms, ± IC95) | Conexões TCP abertas | Reutilizadas |
| --- | --- | --- | --- | --- |
| Com pool de conexões | 0.99 ± 0.09 | 0.67 ± 0.05 | 4 | 260 |
| Sem pool (conexão por consulta) | 3.40 ± 0.16 | 1.46 ± 0.07 | 264 | 0 |

### Experimento 8 - saturação do executor (complementar)

| Threads do executor | Clientes | Throughput (qps, ± IC95) | Limite teórico (qps) | Latência média (ms) | P95 (ms) | Erros |
| --- | --- | --- | --- | --- | --- | --- |
| 4 | 16 | 19.8 ± 0.1 | 20 | 733.6 | 811.3 | 0 |
| 8 | 16 | 39.5 ± 0.0 | 40 | 369.2 | 404.8 | 0 |
| 16 | 16 | 79.0 ± 0.1 | 80 | 187.2 | 203.2 | 0 |
| 32 | 16 | 157.0 ± 0.1 | 160 | 96.5 | 104.3 | 0 |
| 64 | 16 | 292.9 ± 7.0 | 320 | 53.1 | 56.6 | 0 |

![Saturação do executor](../resultados/graficos/saturacao_executor.png)

## Discussão

- Com latência artificial, o tempo sequencial cresce aproximadamente de forma
  linear com a soma das quatro fontes, enquanto o concorrente fica próximo da
  fonte mais lenta. O speedup observado se aproxima do limite teórico de 4x
  quando as latências são iguais, descontados o custo de threads, JSON e agregação.
- Sem latência artificial as consultas levam menos de 1 ms (0.62 ms sequencial, 0.44 ms concorrente), então a diferença absoluta é mínima. Mesmo assim o concorrente foi 0.19 ms mais rápido, com intervalos de confiança separados: cada fonte ainda faz trabalho real (rede e SQLite), e as quatro consultas se sobrepõem. O ganho grande aparece quando a latência de cada fonte é independente (experimento 3).
- Com latências **diferentes** (experimento 6), o limite deixa de ser 4x: o
  sequencial paga a soma (560 ms) e o concorrente paga a
  maior latência (300 ms), então o speedup teórico é
  1.87x; o observado foi 1.87x. A fonte
  mais lenta domina o tempo da consulta concorrente.
- O experimento com vários clientes mostra que o agregador atende conexões
  simultâneas. Com 64 clientes a vazão foi de
  313.1 qps. O pool evita o handshake TCP e o executor
  compartilhado evita criar um pool de threads por requisição.
- Experimento 8: cada consulta ocupa uma thread do executor por farmácia durante a
  espera, então a vazão fica limitada a `max_workers / (4 * latência)`. Com
  4 threads a vazão foi de 19.8 qps e com
  64 threads, 292.9 qps (limite teórico de
  320 qps com 16 clientes em ciclo fechado). O dimensionamento
  do executor é, portanto, um parâmetro de capacidade, não de correção.
- Experimento 7: no modo concorrente, abrir uma conexão por consulta custou 0.78 ms a mais (1.46 ± 0.07 ms sem pool contra 0.67 ± 0.05 ms com pool; os intervalos de confiança não se sobrepõem); no modo sequencial, abrir uma conexão por consulta custou 2.42 ms a mais (3.40 ± 0.16 ms sem pool contra 0.99 ± 0.09 ms com pool; os intervalos de confiança não se sobrepõem). O pool abriu 4 conexões
  contra 264 sem pool. Cada conexão nova custa o handshake TCP e,
  na farmácia, uma thread de atendimento e uma conexão SQLite (hipótese de causa, não
  isolada por medição); o modo sequencial paga esse custo quatro vezes por consulta.
- A vazão do experimento 4 estabiliza a partir de 16 clientes: o executor padrão tem 64
  threads e cada consulta ocupa 4 delas (uma por farmácia), então só 16 consultas
  avançam ao mesmo tempo; acima disso as demais esperam na fila e a latência média
  sobe (experimento 8 isola esse efeito).
- A indisponibilidade de uma fonte não impede a resposta: o agregador consolida
  as fontes saudáveis e registra a falha. Uma fonte lenta é limitada pelo
  timeout por consulta, sem bloquear as demais, e a falha só é percebida quando
  o prazo vence (coluna "Falha detectada em"). Já uma fonte **morta com SIGKILL
  durante a consulta** é percebida assim que o sistema operacional fecha o
  socket, muito antes do timeout: a consulta termina no tempo das fontes
  saudáveis, com resultado parcial. O pool descarta as conexões quebradas e as
  ociosas (que ficam obsoletas junto), e tenta uma vez uma conexão nova antes de
  reportar a falha; depois que a fonte é reiniciada na mesma porta, a consulta
  seguinte volta a retornar as quatro fontes, sem reiniciar o agregador. Há ainda
  um prazo global por consulta: se algo fora da fonte bloquear (por exemplo, o
  pool sem conexão livre), a fonte vira falha `timeout` e as demais são devolvidas.

## Conclusão

A concorrência com threads reduz o tempo total quando as fontes possuem
latência independente, que é o caso realista de serviços externos. O ganho
tende ao número de fontes (4x) com latências iguais e à razão soma/máximo com
latências diferentes; é limitado por CPU, serialização, contenção e pelo tamanho do
executor. A aplicação também mostra que falhas parciais podem ser tratadas como dados:
o usuário recebe os melhores resultados disponíveis e o sistema informa quais
fontes falharam. O SQLite com índice FTS5, WAL e conexões somente leitura
mantém a consulta leve, sem cache de resultados entre requisições.

## Limitações

- Todos os processos e o gerador de carga rodam na mesma máquina; a rede é o
  loopback, sem perdas nem latência real de rede. A latência é artificial
  (`sleep` dentro da farmácia).
- Os clientes dos experimentos 4 e 8 são threads de um único processo Python e
  compartilham o GIL entre si; com muitos clientes, parte da latência medida
  pode vir do próprio gerador de carga.
- O limite teórico do experimento 8 ignora o custo de CPU; serve como referência
  de ordem de grandeza, não como previsão exata.
- Os números dependem da máquina e da carga do ambiente; a reprodução deve ser
  feita com `uv run sd-tema5 experimentos`.
