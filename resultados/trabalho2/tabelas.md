# Resultados dos experimentos (Trabalho 2)

Execução em 2026-12-13T15:51:43+00:00 (perfil completo, dados reais), Python 3.12.16, Linux-7.3.8-1-cachyos-x86_64-with-glibc2.44. Todos os processos na mesma máquina.


## Experimento 1: funcionamento normal

40 buscas com os quatro serviços no ar, 40 completas.

| Medida | Média (ms) | ± IC 95% | Mediana | P95 | Desvio | Produtos/busca |
| --- | --- | --- | --- | --- | --- | --- |
| Pague Menos | 2,7 | 0,1 | 2,6 | 2,9 | 0,2 | 13,3 |
| Extrafarma | 2,0 | 0,1 | 1,9 | 2,3 | 0,2 | 12,4 |
| Drogarias Pacheco | 2,5 | 0,0 | 2,5 | 2,7 | 0,1 | 17,9 |
| Drogaria Venancio | 1,9 | 0,1 | 1,9 | 2,3 | 0,2 | 10,2 |
| **Soma dos serviços** (se fossem consultados em sequência) | 9,1 | 0,1 | 9,1 | 9,9 | 0,5 | — |
| **Backend** (consulta paralela e consolidação) | 3,1 | 0,0 | 3,1 | 3,4 | 0,2 | — |
| **Cliente** (ponta a ponta) | 4,1 | 0,1 | 4,2 | 4,5 | 0,2 | — |

Resultados recebidos por termo (média por busca):

| Termo | Produtos | Comparáveis (2+ farmácias) |
| --- | --- | --- |
| dipirona 500mg | 35,0 | 26,0 |
| paracetamol 750mg | 28,0 | 21,0 |
| ibuprofeno 400mg | 13,0 | 7,0 |
| omeprazol 20mg | 36,0 | 17,0 |
| loratadina 10mg | 8,0 | 4,0 |
| losartana 50mg | 30,0 | 10,0 |
| soro fisiologico | 26,0 | 8,0 |
| dorflex | 33,0 | 16,0 |
| neosaldina | 24,0 | 15,0 |


## Experimento 2: latência

Timeout de 2.000 ms por tentativa; Circuit Breaker desativado para medir só o efeito de timeout e retry.

| Atraso aplicado em | Atraso (ms) | Tempo médio (ms) | ± IC 95% | P95 | Completas / parciais / indisponíveis | Tentativas no serviço lento | Produtos |
| --- | --- | --- | --- | --- | --- | --- | --- |
| um servico | 0 | 4,2 | 0,2 | 4,4 | 5 / 0 / 0 | 1,00 | 33,0 |
| um servico | 200 | 205,9 | 0,7 | 206,6 | 5 / 0 / 0 | 1,00 | 33,0 |
| um servico | 500 | 506,5 | 0,5 | 507,1 | 5 / 0 / 0 | 1,00 | 33,0 |
| um servico | 1.000 | 1.006,8 | 0,8 | 1.007,8 | 5 / 0 / 0 | 1,00 | 33,0 |
| um servico | 1.500 | 1.506,8 | 0,4 | 1.507,2 | 5 / 0 / 0 | 1,00 | 33,0 |
| um servico | 2.500 | 6.607,6 | 1,5 | 6.609,2 | 0 / 5 / 0 | 3,00 | 30,0 |
| todos os servicos | 0 | 4,6 | 0,3 | 4,9 | 5 / 0 / 0 | 1,00 | 33,0 |
| todos os servicos | 200 | 206,5 | 0,2 | 206,7 | 5 / 0 / 0 | 1,00 | 33,0 |
| todos os servicos | 500 | 507,3 | 1,0 | 507,8 | 5 / 0 / 0 | 1,00 | 33,0 |
| todos os servicos | 1.000 | 1.007,1 | 0,7 | 1.007,8 | 5 / 0 / 0 | 1,00 | 33,0 |
| todos os servicos | 1.500 | 1.507,7 | 0,8 | 1.508,4 | 5 / 0 / 0 | 1,00 | 33,0 |
| todos os servicos | 2.500 | 6.607,2 | 1,1 | 6.608,8 | 0 / 0 / 5 | 3,00 | 0,0 |


## Experimento 3: serviço indisponível

| Situação de Drogaria Venancio | Buscas | Resultado parcial | Outros serviços ok (de 3) | Tempo médio (ms) | ± IC 95% | P95 | Tentativas no serviço | Falha registrada |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| todos disponiveis | 8 | 0/8 | 3,00 | 4,3 | 0,1 | 4,5 | 1,00 | 0/8 |
| indisponibilidade simulada (HTTP 503) | 8 | 8/8 | 3,00 | 610,6 | 5,4 | 626,5 | 3,00 | 8/8 |
| processo encerrado (conexao recusada) | 8 | 8/8 | 3,00 | 607,0 | 0,8 | 608,2 | 3,00 | 8/8 |
| queda durante a consulta | 8 | 8/8 | 3,00 | 757,4 | 0,7 | 759,2 | 3,00 | 8/8 |


## Experimento 4: falhas recorrentes e Circuit Breaker

Drogaria Venancio com atraso de 6.000 ms (acima do timeout de 2.000 ms) entre 3,0 s e 24,0 s; circuito abre com 5 falhas seguidas e espera 8,0 s antes de testar de novo.

| Configuração | Buscas | Buscas na fase de falha | Tempo médio na falha (ms) | Pior tempo (ms) | Chamadas HTTP ao serviço na falha | Buscas que o circuito bloqueou | Circuito abriu (s após a falha) | Circuito fechou (s após o fim da falha) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| com circuit breaker | 54 | 20 | 646,3 | 6.607,2 | 6 | 17 | 10,8 | 7,9 |
| sem circuit breaker | 36 | 4 | 5.507,9 | 6.607,9 | 11 | 0 | — | — |

Transições do circuito (com Circuit Breaker):

| Instante (s) | Transição | Motivo |
| --- | --- | --- |
| 13,8 | fechado → aberto | 5 falhas seguidas |
| 21,8 | aberto → meio_aberto | tempo de espera encerrado |
| 23,8 | meio_aberto → aberto | chamada de teste falhou |
| 31,9 | aberto → meio_aberto | tempo de espera encerrado |
| 31,9 | meio_aberto → fechado | servico voltou a responder |


## Experimento 5: múltiplas requisições simultâneas

Cada cliente faz 5 buscas em sequência; todos começam juntos. Vazão: média e IC de 95% entre rodadas.

| Série | Clientes simultâneos | Buscas | Vazão (buscas/s) | Latência média (ms) | P95 (ms) | Máx (ms) | Buscas sem resultado completo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| servicos normais | 1 | 25 | 221,4 ± 1,5 | 4,5 | 5,2 | 5,4 | 0 |
| servicos normais | 5 | 125 | 312,0 ± 43,0 | 15,2 | 22,4 | 43,6 | 0 |
| servicos normais | 10 | 250 | 238,3 ± 13,3 | 39,8 | 58,6 | 63,3 | 0 |
| servicos normais | 25 | 625 | 216,0 ± 7,3 | 108,8 | 139,8 | 215,9 | 0 |
| servicos normais | 50 | 1250 | 235,5 ± 12,5 | 200,5 | 353,7 | 489,8 | 0 |
| servicos normais | 100 | 2500 | 128,4 ± 20,2 | 712,4 | 1.105,4 | 1.681,7 | 0 |
| um servico lento (500 ms) | 1 | 25 | 2,0 ± 0,0 | 507,5 | 509,9 | 510,7 | 0 |
| um servico lento (500 ms) | 5 | 125 | 9,7 ± 0,1 | 511,0 | 525,8 | 534,2 | 0 |
| um servico lento (500 ms) | 10 | 250 | 19,2 ± 0,1 | 514,4 | 539,6 | 551,7 | 0 |
| um servico lento (500 ms) | 25 | 625 | 47,0 ± 0,3 | 520,5 | 579,2 | 599,2 | 0 |
| um servico lento (500 ms) | 50 | 1250 | 89,3 ± 0,3 | 537,7 | 694,7 | 720,1 | 0 |
| um servico lento (500 ms) | 100 | 2500 | 148,1 ± 9,6 | 618,4 | 934,4 | 1.051,7 | 0 |


## Experimento 6: recuperação do serviço

Serviço: Pague Menos; tempo de espera do circuito 8,0 s.

| Marco | Valor |
| --- | --- |
| Processo encerrado em | 4,0 s |
| Primeira busca com falha do serviço | 4,0 s |
| Circuito abriu em | 4,8 s |
| Processo religado (pronto) em | 18,4 s |
| Primeira resposta do serviço após religar | 21,2 s |
| Circuito fechou em | 21,2 s |
| Tempo de recuperação após religar | 2,7 s |
| Buscas durante a queda (parciais) | 29 (29) |
| Demais serviços sempre responderam | sim |
| Backend reiniciado | não |

Transições do circuito:

| Instante (s) | Transição | Motivo |
| --- | --- | --- |
| 4,8 | fechado → aberto | 5 falhas seguidas |
| 13,1 | aberto → meio_aberto | tempo de espera encerrado |
| 13,1 | meio_aberto → aberto | chamada de teste falhou |
| 21,1 | aberto → meio_aberto | tempo de espera encerrado |
| 21,2 | meio_aberto → fechado | servico voltou a responder |

