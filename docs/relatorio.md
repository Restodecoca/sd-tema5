# Relatório Técnico — Agregador de Preços de Farmácias

**Disciplina:** Sistemas Distribuídos  
**Professor:** Gleison de Oliveira Medeiros  
**Curso:** Sistemas de Informação — FACSI/UNIFESSPA  
**Tema:** 5 — Agregador de Preços de Farmácias  
**Grupo:** V — Gabriel Silva, Anthony, Luan, Daniel, Isaque  
**Data:** 16/11/2026

## Resumo

Este trabalho apresenta um agregador de preços de farmácias desenvolvido em
Python com comunicação real por sockets TCP e concorrência por threads. Quatro
farmácias independentes executam como processos separados, cada uma com seu
próprio banco SQLite. O agregador recebe consultas de múltiplos clientes,
executa as buscas de forma sequencial ou concorrente e consolida os resultados,
identificando o menor preço e o menor custo total de uma cesta. O sistema
também trata falhas e timeouts de fontes individuais, registra tempos e expõe
estatísticas de uso. Oito experimentos, com intervalos de confiança de 95%, mostram que, com latência artificial de
100 ms por fonte, a consulta concorrente é aproximadamente **3,98×** mais rápida
que a sequencial; com 200 ms, o ganho chega a **3,99×**. Com latências diferentes por
farmácia o ganho segue a razão soma/máximo (1,87×). Uma fonte morta no meio da consulta, desligada ou
lenta não impede a resposta: o agregador devolve os resultados das fontes
saudáveis e registra a falha. O código é validado por **157 testes
automatizados**, `mypy` strict, `pyright` strict e Ruff.

## 1. Introdução

Plataformas de comparação de preços precisam consultar várias fontes
independentes e responder ao usuário em tempo útil. Quando as consultas são
feitas uma após a outra, o tempo total cresce com a soma das latências; quando
são feitas simultaneamente, o tempo se aproxima da fonte mais lenta. Esse é o
problema central do Tema 5: construir um **agregador de preços de farmácias**
que consulte pelo menos quatro serviços independentes, consolide os resultados
e permita comparar as estratégias sequencial e concorrente.

O trabalho integra conceitos de Sistemas Distribuídos e Redes de Computadores
(sockets TCP, processos, threads, concorrência, tolerância a falhas) com
Engenharia de Software (levantamento de requisitos, modelagem UML, testes,
documentação e análise experimental).

### 1.1 Objetivos

- Desenvolver uma aplicação cliente-servidor com sockets TCP reais.
- Consultar quatro farmácias independentes, cada uma com banco SQLite próprio.
- Comparar consultas sequenciais e concorrentes com threads.
- Consolidar preços, ordenar e identificar a melhor opção.
- Tratar indisponibilidade, lentidão e mensagens inválidas.
- Registrar tempos e gerar tabelas e gráficos dos experimentos.
- Documentar requisitos, protocolo, arquitetura, resultados e apresentação.

### 1.2 Escopo

O catálogo é simulado e inclui medicamentos, produtos de saúde e higiene pessoal:
cerca de mil produtos por farmácia (995), formados por 17 itens básicos, usados pela
demonstração e pelos experimentos, e 1000 itens extras, com ausências e estoques
esgotados diferentes em cada farmácia. Não há integração com farmácias reais, pagamento ou autenticação. O
frontend Streamlit é um extra de demonstração; a interface principal é a CLI.
O documento completo de requisitos está em [`requisitos.md`](requisitos.md).

## 2. Requisitos e modelagem

### 2.1 Requisitos funcionais

| Código | Requisito |
| --- | --- |
| RF01 | Pesquisar produtos farmacêuticos e de higiene por nome |
| RF02 | Consultar pelo menos quatro farmácias independentes |
| RF03 | Executar consultas sequenciais |
| RF04 | Executar consultas concorrentes com threads |
| RF05 | Consolidar os resultados em uma resposta única |
| RF06 | Ordenar os resultados por um critério definido (padrão: menor preço) |
| RF07 | Identificar o menor preço e a farmácia vencedora |
| RF08 | Comparar uma cesta e calcular o custo total por farmácia |
| RF09 | Identificar a melhor opção por item |
| RF10 | Registrar tempos por fonte e total |
| RF11 | Atender múltiplos clientes simultaneamente |
| RF12 | Tratar fonte indisponível sem abortar a consulta |
| RF13 | Aplicar timeout por fonte |
| RF14 | Validar mensagens e responder erros padronizados |
| RF15 | Expor estatísticas de uso e do pool |
| RF16 | Oferecer demonstração com processos independentes |
| RF17 | Escolher o critério de ordenação (preço, nome ou estoque) — opcional |
| RF18 | Filtrar por categoria e por disponibilidade em estoque — opcional |
| RF19 | Aceitar quantidades na comparação de uma cesta — opcional |
| RF20 | Devolver resposta parcial dentro do prazo da consulta — desejável |

Os requisitos não funcionais incluem sockets TCP reais, concorrência com
threads, atendimento de múltiplas conexões, tolerância a falhas, experimentos
reproduzíveis, tipagem estática e bancos leves. A rastreabilidade completa
(requisito → módulo → teste) está em [`requisitos.md`](requisitos.md).

### 2.2 Casos de uso

Os casos de uso principais são: consultar preço de um produto, comparar uma
cesta, consultar nos modos sequencial e concorrente, tratar fonte
indisponível/lenta, consultar estatísticas e demonstrar o sistema. As relações entre eles (`«include»`, `«extend»`), os diagramas de componentes,
sequência, implantação e o modelo de dados estão em [`modelagem.md`](modelagem.md).
A figura abaixo é o diagrama de casos de uso; em seguida, a arquitetura e o fluxo
principal.

![Diagrama de casos de uso UML](diagramas/casos-de-uso.png)

```mermaid
flowchart LR
    C[Cliente CLI/Streamlit] -->|TCP/JSON| A[Agregador multithread]
    A -->|TCP/JSON| F1[Farmácia A + SQLite]
    A -->|TCP/JSON| F2[Farmácia B + SQLite]
    A -->|TCP/JSON| F3[Farmácia C + SQLite]
    A -->|TCP/JSON| F4[Farmácia D + SQLite]
```

```mermaid
sequenceDiagram
    actor U as Usuário
    participant C as Cliente
    participant A as Agregador
    participant F as 4 Farmácias
    U->>C: produto e modo
    C->>A: consultar (JSON)
    A->>A: valida com Pydantic
    par Consultas simultâneas
        A->>F: buscar produto
        F-->>A: preços + tempo
    end
    A->>A: ordena, consolida e identifica o menor
    A-->>C: resultados + tempos + falhas
    C-->>U: tabela e menor preço
```

### 2.3 Modelo de dados resumido

Cada farmácia possui `produtos` (nome, categoria, preço em centavos, estoque),
uma tabela virtual FTS5 `produtos_fts` para busca textual e `meta` com nome e
versão do esquema. O banco é criado por `dados.gerar_bancos` e aberto em modo
somente leitura pelos serviços. O detalhamento está em
[`modelagem.md`](modelagem.md).

## 3. Arquitetura e implementação

### 3.1 Visão geral

```text
Cliente (CLI/Streamlit)
        │ TCP/JSON
        ▼
Agregador (processo, porta 9000)
  ├─ servidor TCP multithread (um handler por cliente)
  ├─ ThreadPoolExecutor compartilhado
  ├─ pool de conexões persistentes por farmácia
  └─ consolidação, ranking, timeout e falhas
        │ TCP/JSON
        ▼
Farmácias A, B, C e D (processos, portas 9101..9104)
  └─ servidor TCP multithread + SQLite (FTS5)
```

O projeto é modular:

| Módulo | Papel |
| --- | --- |
| `protocolo.py` | Enquadramento JSON por linha, `Conexao` TCP, timeouts, erros |
| `mensagens.py` | Modelos Pydantic de requisição e resposta |
| `banco.py` | Repositório SQLite, busca FTS5, modo somente leitura, `EXPLAIN` |
| `dados.py` | Catálogo determinístico e geração dos quatro bancos |
| `farmacia.py` | Serviço TCP de uma farmácia, latência artificial e multithread |
| `agregador.py` | Serviço TCP do agregador, pool, executor e consolidação |
| `cliente.py` | Cliente persistente e formatação dos resultados |
| `estatistica.py` | Média, mediana, desvio, P95 e tabelas Markdown |
| `experimentos.py` | Execução dos cinco experimentos obrigatórios |
| `graficos.py` | Gráficos Matplotlib |
| `demo.py` | Orquestração de processos independentes |
| `cli.py` | Subcomandos e interface de linha de comando |

### 3.2 Protocolo de aplicação

A comunicação usa **JSON UTF-8 delimitado por nova linha**. Cada conexão pode
transportar várias mensagens (keep-alive), o que reduz o custo de handshake. O
tamanho máximo de mensagem é 1 MiB. As mensagens são validadas com Pydantic,
que rejeita campos desconhecidos e aplica limites de tamanho.

Exemplo de requisição do cliente:

```json
{"op":"consultar","produto":"dipirona","modo":"concorrente","timeout_s":2.0}
```

Exemplo de resposta consolidada (resumida):

```json
{
  "status": "ok",
  "op": "consultar",
  "modo": "concorrente",
  "produtos": ["dipirona"],
  "resultados": [
    {"fonte":"Farmácia Saúde","consulta":"dipirona","nome":"Dipirona Monoidratada 500mg 20cp","categoria":"medicamentos","preco_centavos":490,"estoque":40}
  ],
  "melhor": {"fonte":"Farmácia Saúde","preco_centavos":490},
  "falhas": [],
  "tempos": {"total_ms": 45.8, "por_fonte": {"Farmácia Saúde": 42.1}, "sequencial_equivalente_ms": 178.6}
}
```

A documentação completa, com todas as operações e códigos de erro, está em
[`protocolo.md`](protocolo.md).

### 3.3 Persistência SQLite

Cada farmácia tem um banco próprio. O esquema contém:

- `produtos`: nome, nome normalizado, categoria, preço em centavos e estoque.
- `produtos_fts`: tabela virtual FTS5 com tokenizador `unicode61` e remoção de
  diacríticos, usada para busca por prefixo.
- `meta`: versão do esquema, nome da farmácia e quantidade de produtos.

A semeadura usa `journal_mode=WAL` e `synchronous=NORMAL`. As conexões de leitura
usam `mode=ro`, `query_only`, `mmap_size`, cache de 16 MB e `temp_store=MEMORY`.
O preço é armazenado em centavos para evitar arredondamento de ponto flutuante.

A revisão dos planos de consulta com `EXPLAIN QUERY PLAN` confirma o uso dos
índices:

```text
=== busca_fts ===
  SCAN produtos_fts VIRTUAL TABLE INDEX 0:M1
  SEARCH p USING INTEGER PRIMARY KEY (rowid=?)
  USE TEMP B-TREE FOR ORDER BY

=== contagem ===
  SCAN produtos USING COVERING INDEX idx_produtos_preco

=== nome_farmacia ===
  SEARCH meta USING INDEX sqlite_autoindex_meta_1 (chave=?)
```

O `EXPLAIN` é usado como revisão de desempenho nos testes, não como
funcionalidade exposta ao usuário final.

### 3.4 Concorrência

O agregador mantém:

- um `ThreadingTCPServer` com uma thread por cliente conectado;
- um `ThreadPoolExecutor` compartilhado para as consultas às fontes;
- um pool LIFO de conexões TCP por farmácia;
- um contador de consultas, modos e falhas protegido por lock.

No modo concorrente, uma tarefa por farmácia é submetida ao executor e o
agregador espera as tarefas até o prazo da consulta (`timeout_s` mais 0,1 s de
folga). No modo sequencial, as fontes são consultadas em ordem. O pool evita
abrir uma conexão TCP nova a cada consulta (o experimento 7 mede o efeito). Se
uma conexão estiver quebrada, ela é descartada **junto com todas as conexões
ociosas da mesma fonte** — quando uma farmácia reinicia, todas ficam obsoletas
de uma vez — e uma conexão nova é tentada uma vez. O timeout é aplicado no
socket de cada fonte, de modo que uma farmácia lenta não bloqueie as demais; a
espera por uma conexão livre do pool também respeita o prazo. Se algo ainda
bloquear uma fonte além do prazo, ela vira falha `timeout` e as demais são
devolvidas (resposta parcial).

> **Defeito encontrado e corrigido.** Com várias conexões ociosas no pool, uma
> farmácia reiniciada fazia a consulta seguinte falhar: as duas tentativas
> gastavam-se em conexões obsoletas. O defeito foi reproduzido por um teste
> (`test_pool_se_recupera_quando_a_fonte_volta_com_varias_conexoes_ociosas`)
> antes da correção.

A consolidação:

1. coleta todas as linhas de todas as fontes;
2. ordena pelo critério pedido (`preco` por padrão, `nome` ou `estoque`);
3. define `melhor` como a linha de menor preço, qualquer que seja a ordenação;
4. em uma cesta, calcula o menor preço de cada termo por fonte, soma
   `preço × quantidade`, ordena o ranking e destaca fontes incompletas.

Os filtros de categoria e de estoque são enviados às farmácias e aplicados no
SQL, antes do `LIMIT`, de modo que o limite nunca descarta itens válidos.

### 3.5 Tratamento de erros

- JSON inválido ou mensagem acima de 1 MiB: resposta de erro `protocolo` e
  fechamento da conexão.
- Campo inválido/ausente: resposta `requisicao_invalida` e conexão mantida.
- Fonte desligada: falha `conexao`, resultados parciais.
- Fonte lenta: falha `timeout`, resultados parciais.
- Fonte sem resposta até o prazo global da consulta (por exemplo, pool sem
  conexão livre): falha `timeout`, resultados parciais.
- Resposta inválida de uma fonte: falha `protocolo`.
- Erro inesperado na fonte: falha `servico`, sem derrubar o agregador.
- Erro interno no agregador: resposta `interno`, serviço continua.

O encerramento do servidor de farmácia fecha conexões keep-alive ativas e espera
os handlers terminarem antes de fechar o banco, evitando erros durante o
shutdown.

### 3.6 Interface e demonstração

A CLI oferece:

```bash
uv run sd-tema5 farmacia --identificador a --porta 9101
uv run sd-tema5 agregador --porta 9000
uv run sd-tema5 cliente --porta 9000 --produto dipirona --modo concorrente
uv run sd-tema5 cliente --porta 9000 --produtos dipirona paracetamol protetor escova
uv run sd-tema5 cliente --porta 9000 --produtos dipirona:3 soro:2        # quantidades
uv run sd-tema5 cliente --porta 9000 --produto protetor --ordenar estoque --em-estoque
uv run sd-tema5 cliente --porta 9000 --stats
```

O comando `sd-tema5 demo` sobe quatro farmácias e o agregador como processos
independentes, executa consultas de exemplo e imprime tabelas, tempos e
estatísticas. O frontend opcional em Streamlit (`web/app.py`) consome o mesmo
protocolo TCP e serve para uma apresentação visual.

### 3.7 Qualidade e testes

- 157 testes automatizados cobrem protocolo, banco, dados, farmácia,
  agregador, cliente, CLI e estatística.
- `mypy` strict: sem erros.
- `pyright` strict: sem erros.
- `ruff` com regras de estilo e docstrings públicas: sem erros.
- Testes de integração usam sockets TCP reais em portas efêmeras.

## 4. Experimentos e resultados

### 4.1 Metodologia

Cada cenário sobe um conjunto novo de **cinco processos independentes**: quatro
farmácias (`sd-tema5 farmacia`) e o agregador (`sd-tema5 agregador`), em portas
TCP distintas, exatamente como na demonstração prática. O processo do
experimento atua apenas como gerador de carga (cliente TCP). A latência
artificial de cada cenário é passada às farmácias por linha de comando
(`--latencia-ms`, e `--jitter-ms` no experimento 6) e aplicada dentro de cada
serviço antes da consulta ao SQLite. Cada medição usa `tempos.total_ms` reportado
pelo agregador (tempo de parede no servidor), alternando a ordem dos modos para
reduzir viés de aquecimento, e cada cenário executa antes consultas de
aquecimento que abrem as conexões do pool. Não há cache de resultados entre
requisições.

São oito experimentos: os cinco obrigatórios (1 a 5) e três complementares (6 a
8), que testam a explicação do modelo (soma contra máximo), o efeito do pool e o
dimensionamento do executor.

**Rigor estatístico.** As médias de tempo trazem o intervalo de confiança de 95%
(`±`, distribuição t de Student sobre as repetições). Nos experimentos 4 e 8, cada
ponto é a média de 3 rodadas independentes e o `±` é o IC95% entre rodadas.

Ambiente: Python 3.12.16, Linux (kernel 7.3.1), 12 CPUs lógicas.
Repetições: 15 para o baseline e o experimento 6, 7 para cada latência do
experimento 3, 30 para o experimento 7 e 5 consultas por cliente nos experimentos
4 e 8. Os dados completos estão em [`experimentos.md`](experimentos.md) e
`resultados/experimentos.json`.

### 4.2 Experimentos 1 e 2 — sequencial vs concorrente sem latência

| Modo | n | Média (ms) | ± IC95 (ms) | Mediana (ms) | P95 (ms) | Desvio (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| Sequencial | 15 | 0,62 | 0,06 | 0,61 | 0,83 | 0,11 |
| Concorrente | 15 | 0,44 | 0,03 | 0,45 | 0,53 | 0,06 |

Sem latência artificial, as consultas levam menos de 1 ms em ambos os modos
(0,62 ms no sequencial e 0,44 ms no concorrente), então a
diferença absoluta é mínima (0,19 ms). Mesmo assim os intervalos de confiança não se sobrepõem: o concorrente já é mais rápido porque cada fonte ainda faz trabalho real (rede e SQLite) e as quatro consultas se sobrepõem. O ganho relevante aparece quando as fontes têm latência, como no
experimento 3.

### 4.3 Experimento 3 — latência artificial

| Latência (ms) | Sequencial (ms, ± IC95) | Concorrente (ms, ± IC95) | Speedup |
| --- | --- | --- | --- |
| 0 | 0,57 ± 0,03 | 0,43 ± 0,09 | 1,32× |
| 25 | 101,98 ± 0,09 | 25,90 ± 0,11 | 3,94× |
| 50 | 201,96 ± 0,06 | 50,77 ± 0,08 | 3,98× |
| 100 | 402,28 ± 0,38 | 101,19 ± 0,53 | 3,98× |
| 200 | 802,04 ± 0,11 | 200,78 ± 0,09 | 3,99× |

![Tempo médio por latência](../resultados/graficos/tempo_vs_latencia.png)

![Speedup por latência](../resultados/graficos/speedup_por_latencia.png)

O speedup chega a 3,94× com 25 ms e a 3,99× com 200 ms, praticamente o limite
teórico de 4× (quatro fontes). O tempo concorrente cresce só com a latência de
uma fonte, enquanto o sequencial cresce com a soma das quatro. Como cada farmácia
é um processo próprio, as quatro esperas realmente se sobrepõem.

### 4.4 Experimento 4 — múltiplos clientes

Latência artificial de 50 ms por farmácia.

| Clientes | Consultas/rodada | Rodadas | Vazão (qps, ± IC95) | Latência média (ms) | P95 (ms) | Erros |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 5 | 3 | 19,5 ± 0,3 | 51,39 | 52,72 | 0 |
| 2 | 10 | 3 | 38,9 ± 0,1 | 51,36 | 51,91 | 0 |
| 4 | 20 | 3 | 77,4 ± 0,8 | 51,59 | 52,23 | 0 |
| 8 | 40 | 3 | 152,3 ± 2,1 | 52,06 | 54,41 | 0 |
| 16 | 80 | 3 | 290,6 ± 6,8 | 53,72 | 57,82 | 0 |
| 32 | 160 | 3 | 309,8 ± 3,4 | 97,16 | 108,27 | 0 |
| 64 | 320 | 3 | 313,1 ± 3,8 | 188,52 | 204,84 | 0 |

![Vazão com múltiplos clientes](../resultados/graficos/throughput_clientes.png)

A vazão cresce de 19,5 para 290,6 consultas por segundo ao passar de 1 para 16
clientes, sem erros, enquanto a latência média de cada consulta praticamente não
muda (51,4 → 53,7 ms): o agregador atende as conexões em paralelo, com
uma thread por cliente. **Acima de 16 clientes a vazão estabiliza** (~313 qps
com 32 e 64 clientes) e a latência média sobe para 97 ms e 189 ms. Isso é
consistente com o tamanho do executor (`max_workers=64`): cada consulta ocupa 4
threads (uma por farmácia), então só 16 consultas avançam ao mesmo tempo e as
demais esperam na fila. O experimento 8 isola esse efeito.

### 4.5 Experimento 5 — indisponibilidade e lentidão

| Cenário | Resultados | Falhas | Tipos | Falha detectada em (ms) | Tempo total (ms) |
| --- | --- | --- | --- | --- | --- |
| Fonte lenta (D com 1500 ms, timeout de 200 ms) | 3 | 1 | timeout | 201,7 | 202,53 |
| Referência (4 fontes saudáveis) | 4 | 0 | — | — | 400,73 |
| Fonte D morta (SIGKILL) aos 100 ms, durante a consulta | 3 | 1 | conexão | 101,6 | 400,68 |
| Nova consulta, fonte D ainda fora do ar | 3 | 1 | conexão | 0,4 | 400,62 |
| Fonte D reiniciada | 4 | 0 | — | — | 401,44 |

![Quando cada falha é percebida](../resultados/graficos/falhas_deteccao.png)

Nos três últimos cenários as farmácias respondem em 400 ms. O processo da
farmácia D é encerrado com `SIGKILL` 102 ms depois do início da consulta, ou
seja, **com a consulta em andamento** nas quatro fontes. O agregador percebe a
queda quando o sistema operacional fecha o socket (102 ms), muito antes de
qualquer timeout, e responde `status: ok` com os três resultados saudáveis e a
falha `conexao`, no tempo das fontes saudáveis (401 ms). Já a fonte lenta
só é percebida quando o prazo vence: a falha `timeout` é detectada em 202 ms e o
tempo total fica no limite configurado (200 ms), não nos 1500 ms da fonte. Com a
fonte ainda fora do ar, a nova consulta falha na hora (0,4 ms, conexão
recusada). Depois que a farmácia D é reiniciada na mesma porta, a consulta
seguinte já retorna as quatro fontes, sem reiniciar o agregador: o pool descarta
a conexão quebrada e as demais conexões ociosas da fonte, e abre outra quando
necessário. (Esse comportamento foi corrigido neste trabalho; ver a seção 3.4.)

### 4.6 Experimento 6 — latências diferentes por farmácia (complementar)

Latências: Farmácia Saúde 30 ms, Drogaria Popular 80 ms, Farmácia Central 150 ms, Drogaria Bem-Estar 300 ms; jitter de ±10 ms.

| Modo | Observado (ms, ± IC95) | Esperado (ms) | Esperado = |
| --- | --- | --- | --- |
| Sequencial | 563,57 ± 6,93 | 560 | soma |
| Concorrente | 301,32 ± 2,84 | 300 | máximo |
| Speedup | 1,87× | 1,87× | soma / máximo |

![Latências heterogêneas](../resultados/graficos/latencias_heterogeneas.png)

Com latências iguais o limite do speedup é o número de fontes (4×). Com latências
diferentes ele passa a ser a razão entre a **soma** e o **máximo** das latências:
o sequencial paga a soma (560 ms) e o concorrente paga a maior latência
(300 ms), o que dá 1,87×. O observado (563,57 ± 6,93 ms e
301,32 ± 2,84 ms; 1,87×) confirma o modelo, mesmo com o jitter. A farmácia
mais lenta domina o tempo da consulta concorrente.

### 4.7 Experimento 7 — pool de conexões ligado e desligado (complementar)

| Configuração | Sequencial (ms, ± IC95) | Concorrente (ms, ± IC95) | Conexões TCP abertas | Reutilizadas |
| --- | --- | --- | --- | --- |
| Com pool de conexões | 0,99 ± 0,09 | 0,67 ± 0,05 | 4 | 260 |
| Sem pool (conexão por consulta) | 3,40 ± 0,16 | 1,46 ± 0,07 | 264 | 0 |

O pool abriu 4 conexões (uma por fonte, mais as de aquecimento) contra
264 sem pool (uma por consulta a cada fonte). A diferença de tempo é
estatisticamente clara em ambos os modos: o sequencial passou de
0,99 para 3,40 ms (+2,42 ms) e o concorrente de 0,67 para
1,46 ms (+0,78 ms). No sequencial as quatro conexões novas são abertas uma
após a outra (≈ 0,60 ms por conexão); no concorrente elas se sobrepõem. O custo
por conexão inclui o handshake TCP e, na farmácia, uma thread de atendimento e uma
conexão SQLite; essa decomposição é uma hipótese e não foi isolada por medição.

### 4.8 Experimento 8 — saturação do executor (complementar)

Latência de 50 ms por farmácia e 16 clientes simultâneos.

| Threads do executor | Clientes | Vazão (qps, ± IC95) | Limite teórico (qps) | Latência média (ms) | P95 (ms) | Erros |
| --- | --- | --- | --- | --- | --- | --- |
| 4 | 16 | 19,8 ± 0,1 | 20 | 733,6 | 811,3 | 0 |
| 8 | 16 | 39,5 ± 0,0 | 40 | 369,2 | 404,8 | 0 |
| 16 | 16 | 79,0 ± 0,1 | 80 | 187,2 | 203,2 | 0 |
| 32 | 16 | 157,0 ± 0,1 | 160 | 96,5 | 104,3 | 0 |
| 64 | 16 | 292,9 ± 7,0 | 320 | 53,1 | 56,6 | 0 |

![Saturação do executor](../resultados/graficos/saturacao_executor.png)

Cada consulta ocupa uma thread do executor por farmácia durante a espera, então a
vazão fica limitada a `max_workers / (4 × 50 ms)`; com 16 clientes em ciclo
fechado há ainda o teto de `16 / 50 ms = 320 qps`. Até 32 threads a vazão
acompanha o limite de perto (dobrar as threads dobra a vazão); com 64 threads ela chega a
293 qps, abaixo do teto de 320 qps, onde passam a pesar o custo de CPU e o gerador
de carga. O resultado justifica o valor padrão de 64 threads: ele comporta 16
consultas simultâneas, e é um parâmetro de **capacidade** (a corretude não
depende dele).

### 4.9 Discussão

- A concorrência é vantajosa quando as fontes têm latência independente: com
  100 ms por fonte o ganho foi de 3,98× e com 200 ms, 3,99×. Com latências
  diferentes o ganho é a razão soma/máximo (1,87×, previsto 1,87×).
- O atendimento multithread mantém a latência por consulta estável e a vazão
  crescente com múltiplos clientes, sem erros, até a capacidade do executor.
- O pool de conexões tem efeito mensurável mesmo em loopback (2,42 ms por consulta
  sequencial).
- A tolerância a falhas é parcial: o usuário recebe o que está disponível e é
  informado sobre as fontes que falharam. Queda abrupta é percebida
  imediatamente; lentidão só é percebida no timeout, por isso o timeout por
  requisição é necessário.
- Os threads ajudam aqui porque o trabalho é limitado por espera de E/S (rede e
  `sleep` de latência), não por CPU: em Python, o GIL impede que threads acelerem
  código puro de CPU, mas é liberado durante a espera em sockets.
- O SQLite com FTS5, índice de preço e conexões somente leitura é suficiente
  para o volume do trabalho e mantém o consumo leve.

### 4.10 Ameaças à validade

- Todos os processos e o gerador de carga rodam na mesma máquina; a rede é o
  loopback, sem perdas nem latência real. A latência é simulada com `sleep` antes
  da consulta ao SQLite, o que não representa a variação de uma rede externa.
- Os clientes dos experimentos 4 e 8 são threads de um único processo Python e
  compartilham o GIL entre si; com muitos clientes, parte da latência medida pode
  vir do próprio gerador de carga.
- O limite teórico do experimento 8 ignora o custo de CPU; serve como referência
  de ordem de grandeza.
- Os tempos dependem da máquina e da carga do ambiente; a reprodução deve usar o
  mesmo comando e preferencialmente uma máquina ociosa. Os intervalos de confiança
  refletem a variação entre repetições de uma mesma execução, não entre máquinas.
- Uma versão anterior dos experimentos executava farmácias, agregador e clientes
  no mesmo processo Python e mediu 141 qps com 16 clientes. Atribuímos a diferença
  para o resultado atual à disputa pelo GIL entre os serviços, mas não isolamos
  essa causa em um experimento próprio.

## 5. Conclusão

O trabalho cumpriu os requisitos do Tema 5: quatro farmácias independentes,
comunicação TCP real, consultas sequenciais e concorrentes com threads,
atendimento de múltiplos clientes, protocolo documentado, tratamento de falhas
e experimentos com resultados. A concorrência reduziu o tempo em até 3,99× no
cenário de latência de 200 ms, e o sistema continuou respondendo quando uma
fonte foi encerrada no meio da consulta ou estava lenta. A separação modular, os testes automatizados e
a verificação estática (`mypy`, `pyright`, Ruff) dão suporte à manutenção e à
apresentação. Como evolução, o sistema pode incluir cache com invalidação,
métricas distribuídas, novos serviços e uma interface web mais elaborada.

## 6. Referências

- TANENBAUM, Andrew S.; VAN STEEN, Maarten. *Distributed Systems: Principles
  and Paradigms*. 2. ed. Prentice Hall, 2007.
- SOMMERVILLE, Ian. *Software Engineering*. 10. ed. Pearson, 2015.
- PYTHON SOFTWARE FOUNDATION. *socket — Low-level networking interface*.
  <https://docs.python.org/3/library/socket.html>.
- PYTHON SOFTWARE FOUNDATION. *threading — Thread-based parallelism*.
  <https://docs.python.org/3/library/threading.html>.
- PYTHON SOFTWARE FOUNDATION. *sqlite3 — DB-API 2.0 interface for SQLite*.
  <https://docs.python.org/3/library/sqlite3.html>.
- SQLITE. *FTS5 Full-Text Search Extension*.
  <https://www.sqlite.org/fts5.html>.

## Apêndice A — Reprodução

```bash
uv sync
uv run sd-tema5 demo
uv run sd-tema5 experimentos
uv run pytest -q
uv run mypy src tests
uv run pyright
uv run ruff check .
```

Artefatos gerados: `resultados/experimentos.json`, `resultados/tabelas.md`,
`resultados/graficos/*.png`, `docs/experimentos.md`.

## Apêndice B — Divisão sugerida para a apresentação

| Integrante | Bloco |
| --- | --- |
| Gabriel Silva | Problema, objetivos e visão geral do Tema 5 |
| Anthony | Requisitos, casos de uso e critérios de aceitação |
| Luan | Arquitetura, protocolo e SQLite |
| Daniel | Concorrência, experimentos e resultados |
| Isaque | Demonstração prática e conclusão |
