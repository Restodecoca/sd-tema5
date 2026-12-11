# Resultados dos experimentos (Trabalho 2)

Execução em 2026-12-11T19:06:03+00:00 (perfil completo, dados reais), Python 3.12.16, Linux-7.3.8-1-cachyos-x86_64-with-glibc2.44. Todos os processos na mesma máquina.


## Experimento 1: funcionamento normal

40 buscas com os quatro serviços no ar, 40 completas.

| Medida | Média (ms) | ± IC 95% | Mediana | P95 | Desvio | Produtos/busca |
| --- | --- | --- | --- | --- | --- | --- |
| Pague Menos | 12,0 | 0,6 | 11,6 | 15,7 | 2,0 | 13,3 |
| Extrafarma | 12,0 | 0,5 | 12,1 | 13,9 | 1,6 | 12,4 |
| Drogarias Pacheco | 13,8 | 0,5 | 14,0 | 15,6 | 1,5 | 17,9 |
| Drogaria Venancio | 11,4 | 0,4 | 11,4 | 13,3 | 1,3 | 10,2 |
| **Soma dos serviços** (se fossem consultados em sequência) | 49,3 | 1,7 | 49,5 | 56,1 | 5,4 | — |
| **Backend** (consulta paralela e consolidação) | 16,7 | 0,6 | 16,9 | 18,8 | 1,8 | — |
| **Cliente** (ponta a ponta) | 21,7 | 0,7 | 22,2 | 24,7 | 2,4 | — |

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
| um servico | 0 | 15,2 | 1,0 | 16,5 | 5 / 0 / 0 | 1,00 | 33,0 |
| um servico | 200 | 219,2 | 7,3 | 227,2 | 5 / 0 / 0 | 1,00 | 33,0 |
| um servico | 500 | 519,1 | 5,5 | 525,0 | 5 / 0 / 0 | 1,00 | 33,0 |
| um servico | 1.000 | 1.016,7 | 4,7 | 1.021,4 | 5 / 0 / 0 | 1,00 | 33,0 |
| um servico | 1.500 | 1.522,5 | 2,2 | 1.524,6 | 5 / 0 / 0 | 1,00 | 33,0 |
| um servico | 2.500 | 6.615,7 | 3,7 | 6.620,3 | 0 / 5 / 0 | 3,00 | 30,0 |
| todos os servicos | 0 | 24,8 | 0,8 | 25,9 | 5 / 0 / 0 | 1,00 | 33,0 |
| todos os servicos | 200 | 218,3 | 1,5 | 219,9 | 5 / 0 / 0 | 1,00 | 33,0 |
| todos os servicos | 500 | 525,9 | 7,5 | 532,8 | 5 / 0 / 0 | 1,00 | 33,0 |
| todos os servicos | 1.000 | 1.026,7 | 6,7 | 1.032,5 | 5 / 0 / 0 | 1,00 | 33,0 |
| todos os servicos | 1.500 | 1.522,3 | 4,1 | 1.526,6 | 5 / 0 / 0 | 1,00 | 33,0 |
| todos os servicos | 2.500 | 6.613,6 | 1,6 | 6.615,2 | 0 / 0 / 5 | 3,00 | 0,0 |


## Experimento 3: serviço indisponível

| Situação de Drogaria Venancio | Buscas | Resultado parcial | Outros serviços ok (de 3) | Tempo médio (ms) | ± IC 95% | P95 | Tentativas no serviço | Falha registrada |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| todos disponiveis | 8 | 0/8 | 3,00 | 18,1 | 0,9 | 19,4 | 1,00 | 0/8 |
| indisponibilidade simulada (HTTP 503) | 8 | 8/8 | 3,00 | 625,0 | 1,6 | 626,9 | 3,00 | 8/8 |
| processo encerrado (conexao recusada) | 8 | 8/8 | 3,00 | 620,2 | 2,3 | 623,4 | 3,00 | 8/8 |
| queda durante a consulta | 8 | 8/8 | 3,00 | 768,4 | 2,4 | 775,1 | 3,00 | 8/8 |


## Experimento 4: falhas recorrentes e Circuit Breaker

Drogaria Venancio com atraso de 6.000 ms (acima do timeout de 2.000 ms) entre 3,0 s e 24,0 s; circuito abre com 5 falhas seguidas e espera 8,0 s antes de testar de novo.

| Configuração | Buscas | Buscas na fase de falha | Tempo médio na falha (ms) | Pior tempo (ms) | Chamadas HTTP ao serviço na falha | Buscas que o circuito bloqueou | Circuito abriu (s após a falha) | Circuito fechou (s após o fim da falha) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| com circuit breaker | 54 | 20 | 662,2 | 6.621,9 | 6 | 17 | 10,9 | 7,9 |
| sem circuit breaker | 36 | 4 | 5.515,3 | 6.616,7 | 11 | 0 | — | — |

Transições do circuito (com Circuit Breaker):

| Instante (s) | Transição | Motivo |
| --- | --- | --- |
| 13,9 | fechado → aberto | 5 falhas seguidas |
| 21,9 | aberto → meio_aberto | tempo de espera encerrado |
| 23,9 | meio_aberto → aberto | chamada de teste falhou |
| 31,9 | aberto → meio_aberto | tempo de espera encerrado |
| 31,9 | meio_aberto → fechado | servico voltou a responder |


## Experimento 5: múltiplas requisições simultâneas

Cada cliente faz 5 buscas em sequência; todos começam juntos. Vazão: média e IC de 95% entre rodadas.

| Série | Clientes simultâneos | Buscas | Vazão (buscas/s) | Latência média (ms) | P95 (ms) | Máx (ms) | Buscas sem resultado completo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| servicos normais | 1 | 25 | 81,3 ± 5,0 | 12,3 | 13,9 | 14,0 | 0 |
| servicos normais | 5 | 125 | 138,5 ± 14,6 | 34,1 | 53,3 | 83,2 | 0 |
| servicos normais | 10 | 250 | 116,9 ± 11,2 | 80,3 | 131,0 | 188,3 | 0 |
| servicos normais | 25 | 625 | 114,6 ± 25,0 | 211,2 | 342,7 | 468,8 | 0 |
| servicos normais | 50 | 1250 | 120,8 ± 18,4 | 393,7 | 682,3 | 939,9 | 0 |
| servicos normais | 100 | 2500 | 97,0 ± 19,2 | 977,7 | 1.744,8 | 1.942,3 | 0 |
| um servico lento (500 ms) | 1 | 25 | 1,9 ± 0,0 | 516,5 | 519,2 | 520,9 | 0 |
| um servico lento (500 ms) | 5 | 125 | 9,5 ± 0,1 | 522,6 | 544,9 | 562,6 | 0 |
| um servico lento (500 ms) | 10 | 250 | 18,5 ± 0,1 | 529,5 | 580,1 | 596,5 | 0 |
| um servico lento (500 ms) | 25 | 625 | 43,2 ± 0,4 | 549,3 | 687,3 | 750,8 | 0 |
| um servico lento (500 ms) | 50 | 1250 | 78,1 ± 3,1 | 592,1 | 895,8 | 1.068,2 | 0 |
| um servico lento (500 ms) | 100 | 2500 | 84,4 ± 15,7 | 1.103,5 | 1.685,0 | 1.919,9 | 0 |


## Experimento 6: recuperação do serviço

Serviço: Pague Menos; tempo de espera do circuito 8,0 s.

| Marco | Valor |
| --- | --- |
| Processo encerrado em | 4,0 s |
| Primeira busca com falha do serviço | 4,0 s |
| Circuito abriu em | 4,8 s |
| Processo religado (pronto) em | 18,7 s |
| Primeira resposta do serviço após religar | 21,2 s |
| Circuito fechou em | 21,2 s |
| Tempo de recuperação após religar | 2,5 s |
| Buscas durante a queda (parciais) | 29 (29) |
| Demais serviços sempre responderam | sim |
| Backend reiniciado | não |

Transições do circuito:

| Instante (s) | Transição | Motivo |
| --- | --- | --- |
| 4,8 | fechado → aberto | 5 falhas seguidas |
| 13,2 | aberto → meio_aberto | tempo de espera encerrado |
| 13,2 | meio_aberto → aberto | chamada de teste falhou |
| 21,2 | aberto → meio_aberto | tempo de espera encerrado |
| 21,2 | meio_aberto → fechado | servico voltou a responder |

