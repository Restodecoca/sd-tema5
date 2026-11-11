# Documento de Requisitos — Agregador de Preços de Farmácias

**Disciplina:** Sistemas Distribuídos  
**Professor:** Gleison de Oliveira Medeiros  
**Curso:** Sistemas de Informação — FACSI/UNIFESSPA  
**Tema:** 5 — Agregador de Preços de Farmácias  
**Grupo:** V — Gabriel Silva, Anthony, Luan, Daniel, Isaque  
**Data de apresentação:** 16/11/2026

## 1. Descrição do problema

Um usuário que precisa comprar um medicamento ou produto de higiene consulta
hoje vários sites e aplicativos de farmácias, um por vez, para descobrir onde o
preço é menor. Cada consulta tem latência própria e pode falhar ou demorar mais
que o esperado. Fazer isso de forma sequencial é lento; além disso, o usuário
precisa comparar manualmente os resultados.

O sistema proposto é um **agregador de preços**: o usuário informa um produto
(ou uma lista de produtos) e recebe, em uma única resposta, os preços
encontrados em quatro farmácias independentes, ordenados do menor para o maior,
com identificação da melhor opção e registro dos tempos de consulta.

## 2. Objetivo do sistema

Desenvolver uma aplicação cliente-servidor, com comunicação real por **sockets
TCP**, capaz de:

1. consultar quatro serviços de farmácia independentes;
2. executar as consultas de forma **sequencial** ou **concorrente com threads**;
3. consolidar e ordenar os resultados;
4. identificar o menor preço e a farmácia com menor custo total de uma cesta;
5. tratar falhas, timeouts e indisponibilidade parcial;
6. registrar tempos e permitir comparar o desempenho das duas estratégias.

## 3. Escopo

### 3.1 Incluído

- Catálogo simulado de produtos farmacêuticos e de higiene.
- Quatro farmácias independentes, cada uma com banco SQLite próprio.
- Agregador que atende múltiplos clientes por TCP.
- Consulta de produto único e comparação de cesta (evolução do tema).
- Modos sequencial e concorrente.
- Tratamento de erros e timeouts.
- Estatísticas de uso e tempos.
- Experiências de desempenho, relatório e apresentação.

### 3.2 Excluído

- Integração com sistemas comerciais reais ou APIs de farmácias.
- Pagamento, cadastro de usuários, autenticação e controle de estoque real.
- Persistência de histórico de consultas em banco de dados.
- Interface web obrigatória (o frontend Streamlit é um extra de demonstração).

## 4. Atores

| Ator | Descrição | Interesse |
| --- | --- | --- |
| Usuário/Cliente | Pessoa que pesquisa produtos e compara preços | Resposta rápida, preços ordenados e melhor opção |
| Agregador | Componente que recebe a pesquisa e coordena as consultas | Consultar todas as fontes, consolidar e tratar falhas |
| Serviço de Farmácia | Processo independente com catálogo e preços próprios | Responder consultas e continuar disponível para outros clientes |
| Administrador/Apresentador | Sobe os processos, executa experimentos e demonstra | Facilidade de operação, logs e evidências de desempenho |

## 5. Casos de uso

![Diagrama de casos de uso UML](diagramas/casos-de-uso.png)

| Código | Caso de uso | Ator principal | Resultado |
| --- | --- | --- | --- |
| UC01 | Consultar preço de um produto | Usuário | Lista de preços das quatro farmácias, ordenada, com menor preço |
| UC02 | Comparar uma cesta de produtos (`«include»` UC01) | Usuário | Ranking de farmácias por custo total e melhor opção por item |
| UC03 | Consultar no modo sequencial (`«extend»` UC01) | Usuário | Resultado igual ao concorrente, com tempo maior quando há latência |
| UC04 | Consultar no modo concorrente (`«extend»` UC01) | Usuário | Consultas simultâneas com threads e tempo próximo da fonte mais lenta |
| UC05 | Tratar farmácia indisponível (`«extend»` UC01) | Sistema (ator secundário: Serviço de Farmácia) | Resposta parcial com as fontes saudáveis e registro da falha |
| UC06 | Tratar farmácia lenta (`«extend»` UC01) | Sistema (ator secundário: Serviço de Farmácia) | Timeout por fonte, sem bloquear as demais |
| UC07 | Consultar estatísticas | Apresentador/Administrador | Contadores de consultas, modos, falhas e reuso do pool |
| UC08 | Demonstrar o sistema | Apresentador/Administrador | Quatro farmácias e agregador em processos separados, consultas reais |

### 5.1 Detalhamento do UC01 — Consultar preço

**Pré-condições:** agregador e quatro farmácias em execução; banco de cada
farmácia criado.

**Fluxo principal:**

1. O usuário informa o produto e o modo (`concorrente` por padrão).
2. O cliente envia `{"op":"consultar","produto":"dipirona", ...}` ao agregador.
3. O agregador valida a mensagem e dispara uma tarefa por farmácia.
4. Cada farmácia consulta seu SQLite e devolve produtos e preços.
5. O agregador consolida, ordena por preço, identifica o menor e responde.
6. O cliente exibe a tabela, o menor preço e os tempos.

**Fluxos alternativos:**

- Uma farmácia está desligada: o agregador registra falha de conexão e retorna
  os resultados das demais.
- Uma farmácia demora mais que o timeout: o agregador registra `timeout` e
  retorna os resultados das demais.
- Produto não encontrado em uma farmácia: a fonte responde com lista vazia; a
  consulta continua válida.
- Mensagem inválida: o agregador responde `status: erro` e mantém a conexão
  para novas tentativas.

## 6. Requisitos funcionais

| Código | Requisito | Prioridade | Critério de aceitação |
| --- | --- | --- | --- |
| RF01 | O sistema deve permitir pesquisar produtos farmacêuticos e de higiene por nome. | Essencial | Busca encontra produtos ignorando caixa e acentos |
| RF02 | O sistema deve consultar pelo menos quatro farmácias independentes. | Essencial | Cada consulta retorna resultados das quatro fontes quando saudáveis |
| RF03 | O sistema deve executar consultas sequenciais. | Essencial | Modo `sequencial` consulta uma fonte após a outra |
| RF04 | O sistema deve executar consultas concorrentes com threads. | Essencial | Modo `concorrente` dispara uma thread por fonte |
| RF05 | O sistema deve consolidar os resultados em uma única resposta. | Essencial | Resposta contém todas as linhas e a fonte de cada preço |
| RF06 | O sistema deve ordenar os resultados por um critério definido; o padrão é o menor preço. | Essencial | Por padrão, a lista consolidada é não decrescente em `preco_centavos` (ver RF17 para os demais critérios) |
| RF07 | O sistema deve identificar o menor preço e a farmácia vencedora. | Essencial | Campo `melhor` preenchido com a menor linha |
| RF08 | O sistema deve comparar uma lista de produtos e calcular o custo total por farmácia. | Desejável (evolução) | Campo `ranking` ordenado por `total_centavos`; fontes incompletas sinalizadas |
| RF09 | O sistema deve identificar a melhor opção por item em uma cesta. | Desejável (evolução) | Campo `melhor_por_item` com uma entrada por produto encontrado |
| RF10 | O sistema deve registrar o tempo de cada fonte e o tempo total. | Essencial | Campos `tempos.por_fonte`, `total_ms` e `sequencial_equivalente_ms` |
| RF11 | O sistema deve atender múltiplos clientes simultaneamente. | Essencial | Experimento com até 64 clientes simultâneos termina sem erros |
| RF12 | O sistema deve tratar farmácia indisponível sem abortar a consulta. | Essencial | Resposta `ok` com falha registrada e resultados parciais |
| RF13 | O sistema deve aplicar timeout por fonte. | Essencial | Fonte lenta gera falha `timeout` e não bloqueia as demais |
| RF14 | O sistema deve validar mensagens e responder erros padronizados. | Essencial | JSON inválido/campos ausentes geram `status: erro` com código |
| RF15 | O sistema deve expor estatísticas de uso e do pool de conexões. | Desejável | Operação `stats` retorna contadores e configuração |
| RF16 | O sistema deve oferecer uma demonstração com processos independentes. | Desejável | `sd-tema5 demo` sobe quatro farmácias e o agregador |
| RF17 | O sistema deve permitir escolher o critério de ordenação da consulta (preço, nome ou estoque). | Opcional | Campo `ordenar`; `melhor` continua sendo a linha de menor preço em qualquer critério |
| RF18 | O sistema deve permitir filtrar por categoria e por disponibilidade em estoque. | Opcional | Campos `categoria` e `somente_estoque`, aplicados no SQL da farmácia antes do `LIMIT` |
| RF19 | O sistema deve aceitar quantidades na comparação de uma cesta. | Opcional | Campo `quantidades`; o `total_centavos` de cada fonte soma `preco × quantidade` |
| RF20 | O sistema deve devolver resposta parcial dentro do prazo da consulta, mesmo que algo fora da fonte bloqueie. | Desejável | No modo concorrente, fonte sem resposta até `timeout_s` vira falha `timeout` e as demais são devolvidas |

## 7. Requisitos não funcionais

| Código | Requisito | Categoria | Critério de aceitação |
| --- | --- | --- | --- |
| RNF01 | A comunicação entre componentes deve usar sockets TCP. | Arquitetura | Nenhuma consulta usa chamada direta entre agregador e banco da farmácia |
| RNF02 | A concorrência deve usar threads no agregador e no atendimento aos clientes. | Desempenho | `ThreadPoolExecutor` e `ThreadingTCPServer` em uso |
| RNF03 | O servidor de farmácia deve atender múltiplas conexões simultâneas. | Escalabilidade | Teste com 16 conexões concorrentes passa |
| RNF04 | O sistema deve tratar erros de rede, protocolo, timeout e desconexão. | Confiabilidade | Falhas isoladas não derrubam o serviço; testes cobrem conexão, timeout e protocolo nos serviços |
| RNF05 | O sistema deve permitir experimentos de desempenho reproduzíveis. | Avaliação | `sd-tema5 experimentos` gera JSON, tabelas e gráficos |
| RNF06 | O código deve ser tipado e verificado estaticamente. | Qualidade | `mypy` strict e `pyright` strict sem erros |
| RNF07 | Os bancos devem ser leves e adequados a um servidor pequeno. | Eficiência | SQLite em processo, modo somente leitura, WAL na semeadura |
| RNF08 | A interface deve ser utilizável por terminal e opcionalmente web. | Usabilidade | CLI com tabelas legíveis; Streamlit opcional |
| RNF09 | O protocolo deve ser documentado e depurável. | Manutenibilidade | JSON por linha; exemplos e códigos de erro documentados |
| RNF10 | A aplicação deve iniciar em poucos segundos. | Operação | `demo` fica pronto em menos de 15 s no ambiente de teste |

## 8. Restrições

- A aplicação deve usar **sockets TCP reais**; não é aceita simulação de
  comunicação sem sockets.
- Devem existir **pelo menos quatro serviços independentes**.
- Cada serviço deve poder rodar como **processo independente**, em portas TCP
  distintas na mesma máquina.
- A linguagem recomendada é **Python** (adotada).
- Os dados de produtos e preços podem ser **simulados**.
- A apresentação deve durar **15 a 20 minutos** e incluir demonstração prática.

## 9. Critérios de aceitação gerais

1. `uv run sd-tema5 demo` sobe quatro farmácias e o agregador e executa consultas
   reais por TCP.
2. Consultar `dipirona` retorna quatro resultados, ordenados, com menor preço.
3. Consultar no modo sequencial e no concorrente retorna os mesmos produtos.
4. Com latência artificial de 100 ms, o modo concorrente é pelo menos 3× mais
   rápido que o sequencial.
5. Parar uma farmácia não impede a resposta; o campo `falhas` identifica a fonte.
6. Uma farmácia com latência acima do timeout gera falha `timeout`.
7. O cliente aceita consulta de um produto e de uma lista (cesta).
8. `pytest`, `mypy`, `pyright` e `ruff` passam sem erros.
9. Os experimentos geram pelo menos duas tabelas e dois gráficos.
10. Documentação de requisitos, protocolo, modelagem, relatório e slides está
    presente em `docs/`.
11. `sd-tema5 cliente --produtos dipirona:3 soro:2` pondera o total pelas quantidades, e
    `--produto protetor --ordenar estoque --categoria higiene --em-estoque` ordena e
    filtra a consulta.
12. Reiniciar uma farmácia na mesma porta não deixa falhas residuais no agregador: a
    consulta seguinte já devolve as quatro fontes.

## 10. Rastreabilidade requisito → implementação → teste

| Requisito | Implementação | Teste/evidência |
| --- | --- | --- |
| RF01, RF02 | `banco.py`, `dados.py`, `farmacia.py` | `test_banco.py`, `test_farmacia.py`, `test_dados.py` |
| RF03, RF04 | `agregador.py` (`consultar`) | `test_agregador.py` (modos e latência) |
| RF05, RF06, RF07 | `agregador.py`, `cliente.py` | `test_agregador.py`, `test_cliente.py` |
| RF08, RF09 | `agregador.py` (`_ranking`, `_melhor_por_item`) | `test_agregador.py` (cesta) |
| RF10 | `farmacia.py`, `agregador.py`, `mensagens.py` | respostas `tempo_ms` e `tempos` |
| RF11 | `ServidorFarmacia`, `ServidorAgregador` | `test_farmacia.py`, `test_agregador.py` |
| RF12, RF13 | `_consultar_fonte`, `_classificar_erro` | `test_agregador.py` (fonte desligada/lenta) |
| RF14 | `mensagens.py`, `protocolo.py` | `test_mensagens.py`, `test_protocolo.py`, `test_farmacia.py` |
| RF15 | `ServicoAgregador.estatisticas` | `test_agregador.py` (estatísticas e pool) |
| RF17, RF18 | `banco.py` (`buscar`), `agregador.py`, `mensagens.py` (`_Filtros`) | `test_banco.py`, `test_farmacia.py`, `test_mensagens.py`, `test_agregador.py` |
| RF19 | `agregador.py` (`_ranking`), `cliente.py` (`analisar_produto`) | `test_agregador.py`, `test_cli.py` |
| RF20 | `agregador.py` (`_consultar_concorrente`, `PoolConexoes`) | `test_agregador.py` (prazo global e recuperação do pool) |
| RF16 | `demo.py`, `cli.py` | execução manual documentada |
| RNF01–RNF03 | sockets, threads, servidores | testes de integração com portas reais |
| RNF05 | `experimentos.py`, `demo.py`, `graficos.py`, `estatistica.py` | `docs/experimentos.md` (IC95%); `test_experimentos.py` (fonte morta durante a consulta) |
| RNF06 | configuração `mypy`/`pyright` | execução no CI local |
| RNF07 | `banco.py` (WAL, FTS5, somente leitura) | `EXPLAIN QUERY PLAN` revisado nos testes |
| RNF09 | `docs/protocolo.md` | exemplos e códigos de erro |

## 11. Referências

- TANENBAUM, Andrew S.; VAN STEEN, Maarten. *Distributed Systems: Principles
  and Paradigms*. 2. ed. Prentice Hall, 2007.
- SOMMERVILLE, Ian. *Software Engineering*. 10. ed. Pearson, 2015.
- PYTHON SOFTWARE FOUNDATION. *socket — Low-level networking interface*.
  Disponível em: <https://docs.python.org/3/library/socket.html>.
- PYTHON SOFTWARE FOUNDATION. *threading — Thread-based parallelism*.
  Disponível em: <https://docs.python.org/3/library/threading.html>.
- PYTHON SOFTWARE FOUNDATION. *sqlite3 — DB-API 2.0 interface for SQLite*.
  Disponível em: <https://docs.python.org/3/library/sqlite3.html>.
