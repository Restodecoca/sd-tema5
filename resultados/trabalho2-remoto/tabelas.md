# Resultados dos experimentos (Trabalho 2)

Execução em 2026-12-13T18:13:53+00:00 (perfil completo, dados publicados), Python 3.12.16, Linux-7.3.8-1-cachyos-x86_64-with-glibc2.44. Aplicação publicada em https://agregador.blipe.cloud (dois servidores); cliente fora deles.


## Experimento 1: funcionamento normal

40 buscas com os quatro serviços no ar, 40 completas.

| Medida | Média (ms) | ± IC 95% | Mediana | P95 | Desvio | Produtos/busca |
| --- | --- | --- | --- | --- | --- | --- |
| Pague Menos | 5,7 | 0,4 | 5,4 | 8,0 | 1,3 | 13,3 |
| Extrafarma | 5,1 | 0,3 | 5,0 | 6,6 | 0,9 | 12,5 |
| Drogarias Pacheco | 188,8 | 0,3 | 188,8 | 190,4 | 1,0 | 17,9 |
| Drogaria Venancio | 189,2 | 0,3 | 189,1 | 191,0 | 1,0 | 10,1 |
| **Soma dos serviços** (se fossem consultados em sequência) | 388,8 | 0,9 | 388,7 | 394,4 | 3,0 | — |
| **Backend** (consulta paralela e consolidação) | 191,7 | 0,4 | 191,6 | 193,9 | 1,2 | — |
| **Cliente** (ponta a ponta) | 228,8 | 2,2 | 226,9 | 232,5 | 7,1 | — |

Resultados recebidos por termo (média por busca):

| Termo | Produtos | Comparáveis (2+ farmácias) |
| --- | --- | --- |
| dipirona 500mg | 35,0 | 26,0 |
| paracetamol 750mg | 28,0 | 21,0 |
| ibuprofeno 400mg | 12,0 | 7,0 |
| omeprazol 20mg | 36,0 | 17,0 |
| loratadina 10mg | 8,0 | 4,0 |
| losartana 50mg | 30,0 | 10,0 |
| soro fisiologico | 26,0 | 8,0 |
| dorflex | 33,0 | 16,0 |
| neosaldina | 24,0 | 15,0 |

Tempo por farmácia, medido no backend:

| Farmácia | Conexão reaproveitada (ms) | Conexão nova (ms) |
| --- | --- | --- |
| Pague Menos | 5,7 | 16,2 |
| Extrafarma | 5,1 | 13,9 |
| Drogarias Pacheco | 188,8 | 582,9 |
| Drogaria Venancio | 189,2 | 582,9 |


## Experimento 2: latência

Timeout de 2.000 ms por tentativa; Circuit Breaker ligado, com a contagem de falhas zerada antes de cada busca. O atraso simulado se soma ao tempo de rede entre os servidores.

| Atraso aplicado em | Atraso (ms) | Tempo médio (ms) | ± IC 95% | P95 | Completas / parciais / indisponíveis | Tentativas no serviço lento | Produtos |
| --- | --- | --- | --- | --- | --- | --- | --- |
| um servico | 0 | 237,3 | 15,9 | 259,4 | 5 / 0 / 0 | 1,00 | 33,0 |
| um servico | 200 | 462,3 | 5,1 | 469,4 | 5 / 0 / 0 | 1,00 | 33,0 |
| um servico | 500 | 764,0 | 7,7 | 773,7 | 5 / 0 / 0 | 1,00 | 33,0 |
| um servico | 1.000 | 1.260,8 | 4,2 | 1.266,6 | 5 / 0 / 0 | 1,00 | 33,0 |
| um servico | 1.500 | 1.786,0 | 55,8 | 1.865,4 | 5 / 0 / 0 | 1,00 | 33,0 |
| um servico | 2.500 | 6.679,7 | 4,2 | 6.684,8 | 0 / 5 / 0 | 3,00 | 30,0 |
| todos os servicos | 0 | 243,3 | 26,6 | 274,1 | 5 / 0 / 0 | 1,00 | 33,0 |
| todos os servicos | 200 | 472,7 | 33,1 | 520,4 | 5 / 0 / 0 | 1,00 | 33,0 |
| todos os servicos | 500 | 764,8 | 5,9 | 772,3 | 5 / 0 / 0 | 1,00 | 33,0 |
| todos os servicos | 1.000 | 1.283,5 | 40,2 | 1.335,2 | 5 / 0 / 0 | 1,00 | 33,0 |
| todos os servicos | 1.500 | 1.783,3 | 40,7 | 1.830,7 | 5 / 0 / 0 | 1,00 | 33,0 |
| todos os servicos | 2.500 | 6.654,2 | 20,2 | 6.682,7 | 0 / 0 / 5 | 3,00 | 0,0 |


## Experimento 3: serviço indisponível

| Situação de Drogaria Venancio | Buscas | Resultado parcial | Outros serviços ok (de 3) | Tempo médio (ms) | ± IC 95% | P95 | Tentativas no serviço | Falha registrada |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| todos disponiveis | 5 | 0/5 | 3,00 | 249,2 | 29,6 | 286,7 | 1,00 | 0/5 |
| indisponibilidade simulada (HTTP 503) | 5 | 5/5 | 3,00 | 1.235,6 | 6,4 | 1.243,4 | 3,00 | 5/5 |


## Experimento 4: falhas recorrentes e Circuit Breaker

Drogaria Venancio com atraso de 6.000 ms (acima do timeout de 2.000 ms) entre 5,0 s e 40,0 s; circuito abre com 5 falhas seguidas e espera 15,0 s antes de testar de novo.

| Configuração | Buscas | Buscas na fase de falha | Tempo médio na falha (ms) | Pior tempo (ms) | Chamadas HTTP ao serviço na falha | Buscas que o circuito bloqueou | Circuito abriu (s após a falha) | Circuito fechou (s após o fim da falha) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| com circuit breaker | 107 | 47 | 544,4 | 6.686,3 | 7 | 43 | 11,7 | 9,6 |

Transições do circuito (com Circuit Breaker):

| Instante (s) | Transição | Motivo |
| --- | --- | --- |
| 16,7 | fechado → aberto | 5 falhas seguidas |
| 31,8 | aberto → meio_aberto | tempo de espera encerrado |
| 33,8 | meio_aberto → aberto | chamada de teste falhou |
| 49,0 | aberto → meio_aberto | tempo de espera encerrado |
| 49,6 | meio_aberto → fechado | servico voltou a responder |


## Experimento 5: múltiplas requisições simultâneas

Cada cliente faz 5 buscas em sequência; todos começam juntos. Vazão: média e IC de 95% entre rodadas.

| Série | Clientes simultâneos | Buscas | Vazão (buscas/s) | Latência média (ms) | P95 (ms) | Máx (ms) | Buscas sem resultado completo |
| --- | --- | --- | --- | --- | --- | --- | --- |
| servicos normais | 1 | 15 | 4,2 ± 0,3 | 238,4 | 316,8 | 316,8 | 0 |
| servicos normais | 5 | 75 | 18,0 ± 10,4 | 263,1 | 452,4 | 949,6 | 0 |
| servicos normais | 10 | 150 | 36,3 ± 18,1 | 255,4 | 285,0 | 811,0 | 0 |
| servicos normais | 25 | 375 | 74,2 ± 33,1 | 302,7 | 464,3 | 1.120,0 | 0 |
| um servico lento (500 ms) | 1 | 15 | 1,2 ± 0,1 | 806,6 | 917,7 | 917,7 | 0 |
| um servico lento (500 ms) | 5 | 75 | 5,8 ± 0,3 | 815,1 | 1.247,3 | 1.304,2 | 0 |
| um servico lento (500 ms) | 10 | 150 | 11,4 ± 1,7 | 810,6 | 1.131,5 | 1.293,6 | 0 |
| um servico lento (500 ms) | 25 | 375 | 26,4 ± 7,1 | 886,4 | 1.434,1 | 2.082,4 | 0 |


## Experimento 6: recuperação do serviço

Serviço: Drogaria Venancio; tempo de espera do circuito 15,0 s.

| Marco | Valor |
| --- | --- |
| Stop no farmacias-azure em | 12,5 s |
| Primeira busca com falha do serviço | 12,5 s |
| Circuito abriu em | 14,5 s |
| Start no farmacias-azure em | 105,0 s |
| Primeira resposta do serviço após religar | 125,4 s |
| Circuito fechou em | 126,2 s |
| Tempo de recuperação após religar | 20,3 s |
| Buscas durante a queda (parciais) | 176 (176) |
| Demais serviços sempre responderam | sim |
| Backend reiniciado | não |

Transições do circuito:

| Instante (s) | Transição | Motivo |
| --- | --- | --- |
| 14,5 | fechado → aberto | 5 falhas seguidas |
| 30,0 | aberto → meio_aberto | tempo de espera encerrado |
| 30,6 | meio_aberto → aberto | chamada de teste falhou |
| 45,9 | aberto → meio_aberto | tempo de espera encerrado |
| 46,5 | meio_aberto → aberto | chamada de teste falhou |
| 61,8 | aberto → meio_aberto | tempo de espera encerrado |
| 62,4 | meio_aberto → aberto | chamada de teste falhou |
| 77,7 | aberto → meio_aberto | tempo de espera encerrado |
| 78,3 | meio_aberto → aberto | chamada de teste falhou |
| 93,7 | aberto → meio_aberto | tempo de espera encerrado |
| 94,3 | meio_aberto → aberto | chamada de teste falhou |
| 109,5 | aberto → meio_aberto | tempo de espera encerrado |
| 110,1 | meio_aberto → aberto | chamada de teste falhou |
| 125,5 | aberto → meio_aberto | tempo de espera encerrado |
| 126,2 | meio_aberto → fechado | servico voltou a responder |

