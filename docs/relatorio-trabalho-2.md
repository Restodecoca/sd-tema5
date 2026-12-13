# Relatório Experimental — Trabalho 2

**Comparador de preços de farmácias: aplicação Web distribuída com tolerância a falhas**

**Disciplina:** Sistemas Distribuídos — FACSI/UNIFESSPA
**Professor:** Gleison de Oliveira Medeiros
**Tema 5 — Grupo V:** Gabriel Silva, Anthony, Luan, Daniel, Isaque

Este relatório descreve os seis experimentos obrigatórios (seção 9 do enunciado), com tabelas,
gráficos e análise. A arquitetura, os endpoints e os mecanismos de tolerância a falhas estão
descritos na [documentação técnica](trabalho-2.md).

## Resumo

Os experimentos foram executados na aplicação publicada em duas máquinas de provedores
diferentes, com um cliente externo aos dois servidores. Com todas as farmácias no ar, uma busca
leva 229 ms. A consulta paralela custa o tempo da farmácia mais lenta (192 ms no backend), e não
a soma de todas (389 ms). Até 1,5 s de atraso artificial, todas as buscas são completas e o
tempo cresce na mesma medida do atraso. Acima do timeout de 2 s, a busca termina em 6,7 s com os
preços das outras três farmácias. Com uma farmácia fora do ar, as outras três continuam
respondendo em todas as buscas, e a falha fica registrada. O Circuit Breaker abriu após 5 falhas
seguidas e bloqueou 43 das 47 buscas durante a falha, que passaram a levar 264 ms (mediana) em
vez de 6,7 s. Com até 25 clientes simultâneos, nenhuma das 1.230 buscas ficou incompleta.
Quando o contêiner da segunda máquina foi parado e religado, o backend voltou a consultá-lo
20,3 s depois, sem ser reiniciado.

## 1. Ambiente e metodologia

### 1.1 Ambiente

| Item | Valor |
| --- | --- |
| Máquina 1 (Hostinger, VPS) | frontend, backend, Pague Menos e Extrafarma |
| Máquina 2 (Microsoft Azure, VM B2ats v2, 2 vCPUs, 1 GB) | Drogarias Pacheco e Drogaria Venancio |
| Cliente | computador de um integrante do grupo, fora das duas máquinas, acessando `https://agregador.blipe.cloud` pela Internet |
| Data | 13 de dezembro de 2026 |
| Dados | catálogos coletados dos sites das farmácias e já gravados nos bancos de cada máquina |

O backend fala com as farmácias da máquina 1 pela rede interna e com as da máquina 2 por HTTPS,
pela Internet. Essa diferença aparece em todos os resultados: as farmácias locais respondem em
cerca de 5 ms, e as remotas em cerca de 190 ms.

### 1.2 Política de tolerância a falhas usada em todos os experimentos

| Parâmetro | Valor |
| --- | --- |
| Timeout por tentativa | 2 s |
| Tentativas por farmácia em uma busca | 3, só em falhas temporárias (timeout, erro de conexão, HTTP 5xx ou 429) |
| Intervalo entre tentativas | 0,2 s e depois 0,4 s |
| Abertura do circuito | 5 falhas seguidas (cada tentativa conta) |
| Tempo com o circuito aberto | 15 s, depois uma chamada de teste |

Com esses valores, uma farmácia que nunca responde prende a busca por no máximo
3 × 2 s + 0,2 s + 0,4 s = 6,6 s.

### 1.3 Como as medidas foram obtidas

Os experimentos foram executados pelo roteiro `experimentos/remoto.py`, que usa a aplicação como
um cliente qualquer:

- faz as buscas pela API pública (`GET /api/busca`);
- ativa e desativa as falhas simuladas pela API de administração dos serviços;
- lê o estado dos circuitos e o registro de falhas pelos endpoints do backend.

Ao terminar, o roteiro desliga todas as falhas simuladas. Durante a execução ninguém usou a
aplicação, para não alterar o estado dos circuitos.

Medidas coletadas em cada busca:

| Medida | Onde é medida |
| --- | --- |
| Tempo do cliente | do envio da requisição até a resposta completa, no cliente (ponta a ponta) |
| Tempo do backend | da chegada da busca à resposta consolidada, informado pelo backend |
| Tempo de cada farmácia | duração da chamada do backend a cada serviço, com as tentativas |
| Situação de cada farmácia | sucesso, timeout, erro de conexão, erro HTTP, circuito aberto etc. |
| Tentativas e estado do circuito | por farmácia, em cada busca |
| Produtos | total de produtos e de produtos encontrados em duas ou mais farmácias |

As tabelas trazem média, intervalo de confiança de 95% da média (± IC 95%), mediana, percentil
95 (P95) e desvio-padrão. Nos experimentos 2 a 6, a farmácia que sofre a falha é a Drogaria
Venancio (máquina 2), e o termo buscado é "dorflex". As falhas foram provocadas pela simulação
dos próprios serviços, exceto no experimento 6, em que o contêiner foi de fato parado.

Os dados brutos estão em `resultados/trabalho2-remoto/experimentos.json`, e as tabelas completas
em `resultados/trabalho2-remoto/tabelas.md`. O Apêndice A explica como repetir os experimentos.

## 2. Experimento 1 — Funcionamento normal

**Objetivo:** medir o tempo total, o tempo de cada serviço e a quantidade de resultados com todas
as farmácias no ar.

**Procedimento:** 40 buscas seguidas, alternando os nove termos que as farmácias coletam. Depois,
mais 5 buscas com 6 s de pausa entre elas. Essa pausa é maior que o tempo em que o backend mantém
uma conexão ociosa (5 s), então cada uma dessas buscas abre conexões novas.

**Resultados:** as 40 buscas foram completas.

| Medida | Média (ms) | ± IC 95% | Mediana | P95 | Produtos por busca |
| --- | --- | --- | --- | --- | --- |
| Pague Menos (máquina 1) | 5,7 | 0,4 | 5,4 | 8,0 | 13,3 |
| Extrafarma (máquina 1) | 5,1 | 0,3 | 5,0 | 6,6 | 12,5 |
| Drogarias Pacheco (máquina 2) | 188,8 | 0,3 | 188,8 | 190,4 | 17,9 |
| Drogaria Venancio (máquina 2) | 189,2 | 0,3 | 189,1 | 191,0 | 10,1 |
| **Soma dos serviços** (se fossem consultados em sequência) | 388,8 | 0,9 | 388,7 | 394,4 | — |
| **Backend** (consulta paralela e consolidação) | 191,7 | 0,4 | 191,6 | 193,9 | — |
| **Cliente** (ponta a ponta) | 228,8 | 2,2 | 226,9 | 232,5 | — |

| Farmácia | Conexão reaproveitada (ms) | Conexão nova (ms) |
| --- | --- | --- |
| Pague Menos | 5,7 | 16,2 |
| Extrafarma | 5,1 | 13,9 |
| Drogarias Pacheco | 188,8 | 582,9 |
| Drogaria Venancio | 189,2 | 582,9 |

| Termo | Produtos por busca | Encontrados em 2 ou mais farmácias |
| --- | --- | --- |
| dipirona 500mg | 35 | 26 |
| paracetamol 750mg | 28 | 21 |
| ibuprofeno 400mg | 12 | 7 |
| omeprazol 20mg | 36 | 17 |
| loratadina 10mg | 8 | 4 |
| losartana 50mg | 30 | 10 |
| soro fisiológico | 26 | 8 |
| dorflex | 33 | 16 |
| neosaldina | 24 | 15 |

![Experimento 1: tempo de cada serviço e da consulta completa](../resultados/trabalho2-remoto/graficos/exp1_tempos.png)

**Análise:**

- **Rede entre as máquinas:** o tempo das farmácias é dominado pela rede, e não pelo
  processamento. Os quatro serviços usam o mesmo código e respondem a partir do próprio banco.
  Mesmo assim, as farmácias da máquina 2 levam mais de 30 vezes mais que as da máquina 1, porque a
  chamada atravessa a Internet. A diferença entre o backend e o cliente (37 ms) é o trajeto do
  cliente até a máquina 1.
- **Consulta paralela:** o backend levou 192 ms, quase o tempo da farmácia mais lenta (189 ms),
  e a consolidação custou cerca de 3 ms. Em sequência, as quatro consultas somariam 389 ms. O
  ganho é de 2 vezes aqui, e seria maior se as quatro farmácias estivessem igualmente distantes.
- **Conexões reaproveitadas:** abrir uma conexão HTTPS nova com a máquina 2 custa 583 ms, cerca
  de três idas e voltas na rede (TCP e TLS antes da requisição). Manter as conexões abertas
  entre buscas economiza quase 400 ms por busca.
- **Resultados:** a maior parte dos produtos de cada busca aparece em mais de uma farmácia, o
  que permite a comparação de preços.

## 3. Experimento 2 — Latência da rede

**Objetivo:** analisar o efeito de atrasos artificiais no tempo de resposta.

**Procedimento:**

- Atrasos de 0, 200, 500, 1.000, 1.500 e 2.500 ms, primeiro só na Drogaria Venancio e depois
  nas quatro farmácias ao mesmo tempo.
- 5 buscas para cada combinação.
- A contagem do circuito é zerada antes de cada busca, para isolar o efeito do timeout e do
  retry.

**Resultados:**

| Atraso aplicado em | Atraso (ms) | Tempo médio (ms) | ± IC 95% | P95 | Completas / parciais / indisponíveis | Tentativas na Venancio | Produtos |
| --- | --- | --- | --- | --- | --- | --- | --- |
| um serviço | 0 | 237,3 | 15,9 | 259,4 | 5 / 0 / 0 | 1 | 33 |
| um serviço | 200 | 462,3 | 5,1 | 469,4 | 5 / 0 / 0 | 1 | 33 |
| um serviço | 500 | 764,0 | 7,7 | 773,7 | 5 / 0 / 0 | 1 | 33 |
| um serviço | 1.000 | 1.260,8 | 4,2 | 1.266,6 | 5 / 0 / 0 | 1 | 33 |
| um serviço | 1.500 | 1.786,0 | 55,8 | 1.865,4 | 5 / 0 / 0 | 1 | 33 |
| um serviço | 2.500 | 6.679,7 | 4,2 | 6.684,8 | 0 / 5 / 0 | 3 | 30 |
| todos | 0 | 243,3 | 26,6 | 274,1 | 5 / 0 / 0 | 1 | 33 |
| todos | 200 | 472,7 | 33,1 | 520,4 | 5 / 0 / 0 | 1 | 33 |
| todos | 500 | 764,8 | 5,9 | 772,3 | 5 / 0 / 0 | 1 | 33 |
| todos | 1.000 | 1.283,5 | 40,2 | 1.335,2 | 5 / 0 / 0 | 1 | 33 |
| todos | 1.500 | 1.783,3 | 40,7 | 1.830,7 | 5 / 0 / 0 | 1 | 33 |
| todos | 2.500 | 6.654,2 | 20,2 | 6.682,7 | 0 / 0 / 5 | 3 | 0 |

![Experimento 2: efeito da latência no tempo de resposta](../resultados/trabalho2-remoto/graficos/exp2_latencia.png)

**Análise:**

- **Abaixo do timeout:** o tempo da busca cresce na mesma medida do atraso. Com 1.000 ms de
  atraso, a busca levou 1.024 ms a mais que sem atraso.
- **Um serviço ou todos:** atrasar uma farmácia ou as quatro dá praticamente o mesmo tempo. Como
  as consultas são paralelas, a busca espera só a mais lenta. Em sequência, o atraso em todas se
  somaria quatro vezes (linha tracejada do gráfico), e já com 500 ms a busca passaria de 2 s.
- **Folga do timeout:** o atraso simulado se soma aos 190 ms de rede da máquina 2. Por isso, as
  farmácias remotas aguentam até cerca de 1,8 s de atraso antes de estourar o timeout de 2 s.
- **Acima do timeout (2.500 ms):** o backend não espera indefinidamente. Ele faz as três
  tentativas e desiste em 6,7 s (3 × 2 s + 0,6 s de intervalos). A busca chega com as outras
  três farmácias (30 dos 33 produtos) e a página informa que a Venancio não respondeu.
- **Todas acima do timeout:** com as quatro farmácias atrasadas, a busca termina como
  "indisponível", sem produtos, e a página explica o motivo em vez de ficar carregando.
- **Custo do retry:** repetir uma chamada que estourou o timeout triplica a espera. Contra um
  serviço que voltou a responder isso compensa, mas contra um serviço apenas lento não adianta.
  O Circuit Breaker (experimento 4) limita esse custo a poucas buscas.

## 4. Experimento 3 — Serviço indisponível

**Objetivo:** verificar se a aplicação continua funcionando, se os outros serviços respondem
normalmente, se o usuário recebe resultados parciais e se a falha é registrada.

**Procedimento:** 5 buscas com todas as farmácias no ar e 5 com a Drogaria Venancio respondendo
HTTP 503 (indisponibilidade simulada). O registro de falhas do backend foi consultado ao fim.

**Resultados:**

| Situação da Venancio | Buscas | Resultado parcial | Outras farmácias com sucesso (de 3) | Tempo médio (ms) | ± IC 95% | P95 | Tentativas na Venancio | Falha registrada |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| todas disponíveis | 5 | 0/5 | 3,00 | 249,2 | 29,6 | 286,7 | 1 | 0/5 |
| indisponível (HTTP 503) | 5 | 5/5 | 3,00 | 1.235,6 | 6,4 | 1.243,4 | 3 | 5/5 |

![Experimento 3: serviço indisponível](../resultados/trabalho2-remoto/graficos/exp3_indisponibilidade.png)

**Análise:**

- **A aplicação continuou funcionando:** todas as buscas chegaram ao usuário com os preços das
  outras três farmácias. A busca não é interrompida pela falha de um serviço.
- **Classificação:** o 503 foi tratado como `erro_http`, uma falha temporária, por isso houve
  três tentativas.
- **Tempo:** a busca levou 1,2 s, porque o 503 chega rápido (3 × 190 ms de rede mais 0,6 s de
  intervalos). É bem menos que os 6,7 s de um serviço que não responde, e o usuário fica sabendo
  qual farmácia faltou.
- **Registro:** as 5 buscas com falha aparecem no registro do backend, com farmácia, horário,
  tempo, situação, tentativas e estado do circuito. As buscas normais também são registradas,
  mas como sucesso.

## 5. Experimento 4 — Falhas recorrentes e Circuit Breaker

**Objetivo:** demonstrar a identificação das falhas, a abertura do circuito, o bloqueio das
chamadas, a tentativa de recuperação e o retorno ao funcionamento normal.

**Procedimento:**

- Uma busca a cada 0,5 s durante 65 s. Uma busca só começa quando a anterior termina.
- Entre 5 s e 40 s, a Drogaria Venancio responde com 6 s de atraso, o triplo do timeout.

**Resultados:**

| Buscas | Buscas na fase de falha | Bloqueadas pelo circuito | Chamadas HTTP à Venancio na falha | Tempo na falha: média / mediana / pior (ms) | Circuito abriu | Circuito fechou |
| --- | --- | --- | --- | --- | --- | --- |
| 107 | 47 | 43 | 7 | 544 / 264 / 6.686 | 11,7 s após o início da falha | 9,6 s após o fim da falha |

| Instante (s) | Transição | Motivo |
| --- | --- | --- |
| 16,7 | fechado → aberto | 5 falhas seguidas |
| 31,8 | aberto → meio aberto | 15 s se passaram |
| 33,8 | meio aberto → aberto | a chamada de teste estourou o timeout |
| 49,0 | aberto → meio aberto | 15 s se passaram |
| 49,6 | meio aberto → fechado | a Venancio voltou a responder |

![Experimento 4: Circuit Breaker](../resultados/trabalho2-remoto/graficos/exp4_circuit_breaker.png)

**Análise:**

- **Identificação das falhas:** a primeira busca da fase de falha levou 6,7 s (três timeouts).
  A segunda fez mais duas tentativas e, com a quinta falha seguida, o circuito abriu no meio
  dela (4,3 s).
- **Por que levou 11,7 s para abrir:** o circuito conta chamadas, e não buscas, e o roteiro faz
  uma busca de cada vez. Com mais usuários buscando ao mesmo tempo, as cinco falhas
  aconteceriam antes.
- **Bloqueio:** com o circuito aberto, o backend nem chama a Venancio. As 43 buscas seguintes
  responderam em cerca de 260 ms com as outras três farmácias. Durante os 35 s de falha, a
  Venancio recebeu só 7 chamadas. Sem o circuito, cada busca faria três chamadas e levaria
  6,7 s, como no experimento 2.
- **Tentativa de recuperação:** a cada 15 s, o circuito passa a meio aberto e deixa passar uma
  única chamada de teste. Em 31,8 s a falha ainda estava ativa: o teste estourou o timeout, essa
  busca levou 2,1 s e o circuito voltou a abrir.
- **Retorno ao normal:** a falha terminou em 40 s, e o teste seguinte (49,0 s) teve sucesso. O
  circuito fechou e as buscas voltaram a ser completas.
- **Tempo até fechar:** os 9,6 s entre o fim da falha e o fechamento são a espera pelo próximo
  teste. Esse atraso pode chegar a 15 s e é o preço de não insistir num serviço que está falhando.

## 6. Experimento 5 — Múltiplas requisições simultâneas

**Objetivo:** avaliar o comportamento do backend, os tempos de resposta e a capacidade de
atendimento com vários clientes ao mesmo tempo.

**Procedimento:**

- 1, 5, 10 e 25 clientes começam juntos, e cada um faz 5 buscas em sequência.
- Cada nível foi repetido em 3 rodadas.
- Duas séries: com as farmácias normais e com a Venancio 500 ms mais lenta.
- O máximo foi 25 clientes porque a máquina 1 também hospeda outras aplicações.

**Resultados:**

| Série | Clientes | Buscas | Vazão (buscas/s) | Latência média (ms) | P95 (ms) | Máx (ms) | Buscas incompletas |
| --- | --- | --- | --- | --- | --- | --- | --- |
| normais | 1 | 15 | 4,2 ± 0,3 | 238,4 | 316,8 | 316,8 | 0 |
| normais | 5 | 75 | 18,0 ± 10,4 | 263,1 | 452,4 | 949,6 | 0 |
| normais | 10 | 150 | 36,3 ± 18,1 | 255,4 | 285,0 | 811,0 | 0 |
| normais | 25 | 375 | 74,2 ± 33,1 | 302,7 | 464,3 | 1.120,0 | 0 |
| um serviço lento | 1 | 15 | 1,2 ± 0,1 | 806,6 | 917,7 | 917,7 | 0 |
| um serviço lento | 5 | 75 | 5,8 ± 0,3 | 815,1 | 1.247,3 | 1.304,2 | 0 |
| um serviço lento | 10 | 150 | 11,4 ± 1,7 | 810,6 | 1.131,5 | 1.293,6 | 0 |
| um serviço lento | 25 | 375 | 26,4 ± 7,1 | 886,4 | 1.434,1 | 2.082,4 | 0 |

![Experimento 5: múltiplas requisições simultâneas](../resultados/trabalho2-remoto/graficos/exp5_concorrencia.png)

**Análise:**

- **Sem falhas:** nenhuma das 1.230 buscas ficou incompleta, e nenhum circuito abriu.
- **A vazão cresce com o número de clientes:** de 1 para 25 clientes, a vazão subiu de 4,2 para
  74,2 buscas/s, enquanto a latência média subiu só 27% (de 238 para 303 ms).
- **O limite é a latência, não o backend:** cada cliente espera uma busca terminar antes de
  fazer a próxima, então a vazão máxima é o número de clientes dividido pela latência. Com 25
  clientes e 303 ms, isso dá 82 buscas/s, perto das 74 medidas. Com o serviço lento, dá
  25 / 0,886 s = 28 buscas/s, perto das 26,4 medidas. O backend não chegou a saturar até
  25 clientes.
- **Um serviço lento afeta todas as buscas:** com a Venancio 500 ms mais lenta, a latência de
  todos subiu cerca de 570 ms e a vazão caiu para um terço. Cada busca espera a farmácia mais
  lenta, e 500 ms está abaixo do timeout, então nenhum mecanismo de falha atua. É o caso em que
  a degradação é aceita em troca de mostrar os preços de todas as farmácias.
- **Variação entre rodadas:** os intervalos de confiança da vazão são largos porque há só 3
  rodadas por nível e o cliente acessa a aplicação pela Internet. As médias seguem a tendência esperada
  pela conta acima.

## 7. Experimento 6 — Recuperação do serviço

**Objetivo:** interromper um serviço, restabelecê-lo depois e verificar se a aplicação volta a
consultá-lo sem ser reiniciada.

**Procedimento:**

- Uma busca a cada 0,5 s durante todo o experimento.
- Com as buscas correndo, um integrante parou o contêiner `farmacias-azure` no Dokploy. Esse
  contêiner roda as duas farmácias da máquina 2 (Pacheco e Venancio).
- Cerca de 90 s depois, o mesmo integrante religou o contêiner.
- O backend e as farmácias da máquina 1 não foram tocados.

**Resultados:**

| Marco | Instante |
| --- | --- |
| Contêiner parado (primeira busca com falha) | 12,5 s |
| Circuito abriu | 14,5 s |
| Contêiner religado | 105,0 s |
| Primeira resposta da Venancio | 125,4 s |
| Circuito fechou | 126,2 s |
| **Recuperação após religar** | **20,3 s** |

| Medida | Valor |
| --- | --- |
| Buscas durante a queda | 176, todas parciais (21 produtos, contra 33 com tudo no ar) |
| Pague Menos e Extrafarma durante a queda | sucesso nas 176 buscas |
| Tempo médio das buscas com o circuito aberto | 103 ms |
| Chamadas de teste com falha | 6 (a cada 15 s) |
| Backend reiniciado | não |

| Instante (s) | Transição |
| --- | --- |
| 14,5 | fechado → aberto (5 falhas seguidas) |
| 30,0 a 110,1 | seis ciclos aberto → meio aberto → aberto: cada teste encontrou o serviço fora |
| 125,5 | aberto → meio aberto |
| 126,2 | meio aberto → fechado (o serviço voltou a responder) |

![Experimento 6: recuperação do serviço](../resultados/trabalho2-remoto/graficos/exp6_recuperacao.png)

**Análise:**

- **Falha real:** esta foi a única falha não simulada. Com o contêiner parado, o proxy da
  máquina 2 responde HTTP 404 no lugar do serviço. O backend classifica esse 404 como serviço
  fora do ar, porque a resposta não vem da farmácia. Em 2 s, o circuito abriu.
- **Durante a queda:** as buscas ficaram mais rápidas que o normal (103 ms contra cerca de
  260 ms). Com os circuitos das duas farmácias remotas abertos, o backend responde só com as da
  máquina 1, sem esperar a rede até a máquina 2. A página mostrou os preços da Pague Menos e da
  Extrafarma e avisou que as outras duas não responderam.
- **Testes durante a queda:** a cada 15 s uma única chamada de teste foi feita, custando cerca
  de 0,7 s a uma busca. Os picos do gráfico são esses testes.
- **Recuperação:**
  - O contêiner foi religado em 105,0 s.
  - O teste de 109,5 s ainda falhou, porque o serviço estava subindo.
  - O teste de 125,5 s teve sucesso, e o circuito fechou em 126,2 s.
  - Os 20,3 s de recuperação somam o tempo de subida do contêiner e a espera até o próximo
    teste.
- **Sem reinício:** o backend voltou a consultar o serviço sozinho, sem nenhuma intervenção. Isso
  atende ao objetivo do experimento.

**Problema encontrado e corrigido:** na primeira execução deste experimento, o circuito nunca
abriu. Nas 837 buscas feitas com o contêiner parado, o backend chamou a Venancio todas as vezes.
O 404 do proxy estava sendo tratado como recusa do próprio serviço, uma falha que não conta para
o circuito. O backend passou a diferenciar os dois casos pelo corpo da resposta, e o experimento
foi repetido. Os resultados acima são da segunda execução. A falha simulada pela API não
mostrava esse problema: só a parada real do contêiner o revelou.

## 8. Comparação dos tempos de resposta

| Situação | Tempo da busca | Resultado | Experimento |
| --- | --- | --- | --- |
| Todas as farmácias no ar | 229 ms | completo | 1 |
| Mesmas consultas, se feitas em sequência (no backend) | 389 ms, contra 192 ms em paralelo | — | 1 |
| Primeira busca depois de 5 s sem uso (conexão nova com a máquina 2) | +394 ms por farmácia remota | completo | 1 |
| Uma farmácia 500 ms mais lenta | 764 ms | completo | 2 |
| Uma farmácia 1,5 s mais lenta | 1.786 ms | completo | 2 |
| Uma farmácia acima do timeout | 6.680 ms | parcial | 2 |
| Todas acima do timeout | 6.654 ms | indisponível | 2 |
| Uma farmácia respondendo HTTP 503 | 1.236 ms | parcial | 3 |
| Farmácia em falha com o circuito aberto | 264 ms (mediana) | parcial | 4 |
| Máquina 2 fora do ar, circuitos abertos | 103 ms | parcial | 6 |
| 25 clientes simultâneos | 303 ms | completo | 5 |
| 25 clientes, uma farmácia 500 ms mais lenta | 886 ms | completo | 5 |

O tempo de uma busca é o tempo da farmácia mais lenta que o backend espera. O timeout limita
essa espera a 6,6 s, e o circuito aberto elimina a espera. Os piores tempos são os dos serviços
que não respondem enquanto o circuito ainda está fechado. Os melhores são os do circuito aberto,
porque a farmácia com problema deixa de ser consultada.

## 9. Análise das situações de falha

| Situação | Como o backend detecta | Nova tentativa | Conta para o circuito | O que o usuário vê | Tempo da busca |
| --- | --- | --- | --- | --- | --- |
| Serviço lento, abaixo do timeout | — | — | não | resultado completo, mais lento | atraso + tempo normal |
| Serviço lento, acima do timeout | `timeout` | sim, até 3 | sim | "Resultado parcial", farmácia com "tempo esgotado após 3 tentativas" | até 6,6 s |
| Serviço responde 5xx | `erro_http` | sim, até 3 | sim | "Resultado parcial", farmácia com "erro no serviço" e o detalhe | cerca de 1,2 s |
| Contêiner parado (proxy responde 404) | `erro_http` | sim, até 3 | sim | "Resultado parcial", farmácia com "erro no serviço" e o detalhe | cerca de 1,3 s |
| Falhas seguidas | 5 falhas seguidas | não: o serviço não é chamado | — | "Resultado parcial", farmácia com "chamadas suspensas (circuito aberto)" | normal ou menor |
| Todas as farmácias falham | todas sem resposta | sim | sim | "Nenhuma farmácia respondeu. Tente novamente em instantes." | até 6,6 s |

Em nenhum experimento uma falha de uma farmácia impediu as outras de responder. A busca
retornou os dados disponíveis e indicou qual farmácia faltou e por quê. Todas as falhas ficaram
no registro do backend, com farmácia, horário, tempo, tipo de erro, tentativas e estado do
circuito.

## 10. Discussão dos mecanismos de recuperação

**Timeout.** É o mecanismo que garante que a busca termina. O valor de 2 s deixa uma folga de
10 vezes sobre os 190 ms de rede até a máquina 2 e ainda tolera atrasos de até 1,8 s
(experimento 2). Um timeout menor tornaria a busca mais rápida no pior caso, mas descartaria
respostas apenas lentas. Um maior aumentaria a espera do usuário quando o serviço não responde.

**Retry.**
- **Quando ajuda:** contra falhas passageiras. Uma conexão perdida ou um erro isolado são
  resolvidos na segunda tentativa, sem o usuário perceber.
- **Quando atrapalha:** contra uma falha que persiste, repetir custa tempo: triplicou a espera
  de um serviço lento (6,7 s) e somou cerca de 1 s ao erro 503.
- **Como o custo foi limitado:**
  - o retry só vale para as falhas que podem passar sozinhas;
  - são no máximo três tentativas, com intervalo crescente;
  - erros que são do próprio serviço, como uma requisição inválida, não são repetidos.

**Circuit Breaker.**
- **Complementa o retry:** depois de 5 falhas seguidas, o backend para de chamar o serviço. As
  buscas voltam a ser rápidas e o serviço com problema deixa de receber carga. Nos
  experimentos 4 e 6, as buscas com o circuito aberto ficaram tão rápidas quanto as normais, ou
  mais.
- **Recuperação automática:** a cada 15 s, uma única chamada de teste verifica se o serviço
  voltou, sem intervenção de ninguém.
- **Custo do tempo de 15 s:** um serviço que volta pode esperar até 15 s para ser consultado de
  novo (foram 9,6 s após o fim da falha no experimento 4). Um tempo
  menor recuperaria mais rápido, mas testaria mais vezes um serviço ainda fora do ar.

**Resultados parciais.** É o que o usuário percebe de toda a tolerância a falhas: em vez de um
erro, recebe os preços que foi possível obter e a indicação clara do que faltou. Quando todas as
farmácias falham, recebe uma mensagem de indisponibilidade em vez de uma página que não termina
de carregar.

**Registro de falhas.** Os registros permitiram reconstruir as transições do circuito em cada
experimento (as tabelas de transições vêm deles). Também permitiram diagnosticar o problema do
404 do proxy no experimento 6: os eventos mostravam a falha classificada como recusa e o
circuito sempre fechado.

## 11. Limitações dos experimentos

- **Um único cliente:** o gerador de carga roda numa única máquina, ligada à aplicação pela
  Internet. As variações dessa rede aparecem nos tempos do cliente e nos intervalos largos do experimento 5.
- **Carga limitada:** o experimento 5 parou em 25 clientes. Os resultados mostram que o backend
  não saturou nesse nível, mas não indicam onde está o limite.
- **Falhas simuladas:** só o experimento 6 usa uma falha real. Nos outros, o atraso e o erro são
  produzidos pelo próprio serviço, o que não reproduz perdas de pacotes ou conexões presas no
  meio do caminho.
- **Escolha da farmácia com falha:** a Drogaria Venancio foi escolhida por estar na máquina
  remota, onde a rede pesa mais. Nas farmácias da máquina 1, os tempos absolutos seriam menores,
  mas o comportamento dos mecanismos seria o mesmo.
- **Repetições:** os experimentos 2 e 3 usam 5 buscas por condição, suficientes para os efeitos
  medidos, que são grandes e estáveis (intervalos de confiança pequenos), mas não para detectar
  diferenças pequenas.

## 12. Conclusões

1. **A distribuição tem custo, e a rede domina o tempo.** As farmácias da máquina remota levam
   190 ms, contra 5 ms das locais, com o mesmo código. Consultar em paralelo e reaproveitar
   conexões são as decisões que mais pesam no tempo normal da busca.
2. **A falha de um componente não derrubou a aplicação.** Em todos os experimentos, as farmácias
   saudáveis continuaram respondendo e o usuário recebeu os dados disponíveis, com a indicação do
   que faltou.
3. **Cada mecanismo resolve uma parte do problema.**
   - O timeout garante que a busca termina.
   - O retry absorve falhas passageiras.
   - O Circuit Breaker evita insistir num serviço que já está falhando e detecta sozinho quando
     ele volta.
   - Sozinho, o retry pioraria as falhas longas. Com o circuito, o custo fica restrito às
     primeiras buscas.
4. **A recuperação foi automática.** Depois de uma queda real de 90 s, o backend voltou a
   consultar o serviço 20 s após ele ser religado, sem reinício e sem intervenção manual.
5. **Testar com falhas reais revela problemas que a simulação esconde.** A parada do contêiner
   mostrou que o proxy responde no lugar do serviço, um caso que a falha simulada não cobria e
   que impedia o circuito de abrir.
6. **Tolerância a falhas envolve escolher entre rapidez e completude.**
   - Timeout, número de tentativas e tempo de circuito aberto equilibram esperar por um serviço
     e desistir dele.
   - Um serviço lento abaixo do timeout atrasa todas as buscas (experimento 5).
   - Um serviço que volta espera até 15 s para ser usado de novo.
   - Os valores escolhidos priorizam mostrar os preços de todas as farmácias sempre que
     possível, com uma espera máxima de 6,6 s.

## Apêndice A — Reprodução

Com a aplicação publicada e o token de administração:

```bash
uv sync
export ADMIN_TOKEN=...                           # token de administração das farmácias
uv run python -m experimentos.remoto --exp 1 2 3 4 5
uv run python -m experimentos.remoto --exp 6     # interativo: pede Stop e Start no Dokploy
```

O roteiro grava `resultados/trabalho2-remoto/experimentos.json`, `tabelas.md` e os gráficos em
`graficos/`. Para refazer só as tabelas e os gráficos a partir do JSON:

```bash
uv run python -c "import json; from pathlib import Path; from experimentos.relatorio import gerar_relatorio; p = Path('resultados/trabalho2-remoto'); gerar_relatorio(json.loads((p / 'experimentos.json').read_text()), p)"
```

Os experimentos também podem ser executados numa única máquina, com as farmácias como processos
locais (`uv run python -m experimentos executar`). Os detalhes estão em `experimentos/README.md`.
