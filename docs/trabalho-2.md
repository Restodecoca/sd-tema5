# Documentação Técnica — Trabalho 2

**Comparador de preços de farmácias: aplicação Web distribuída com tolerância a falhas**

**Disciplina:** Sistemas Distribuídos — FACSI/UNIFESSPA
**Professor:** Gleison de Oliveira Medeiros
**Tema 5 — Grupo V:** Gabriel Silva, Anthony, Luan, Daniel, Isaque

Este documento descreve a arquitetura, os requisitos, a comunicação, os mecanismos de
tolerância a falhas, a modelagem e a implantação. Os experimentos, com tabelas, gráficos e
análise, são tratados no [relatório experimental](relatorio-trabalho-2.md).

## 1. Visão geral

O usuário pesquisa um medicamento em uma página Web e recebe os preços de quatro farmácias
(Pague Menos, Extrafarma, Drogarias Pacheco e Drogaria Venancio), agrupados por produto, com o
menor preço em destaque. Se alguma farmácia estiver lenta ou fora do ar, a busca continua com as
demais e a página informa qual falhou e por quê.

### 1.1 Evolução em relação ao Trabalho 1

| Aspecto | Trabalho 1 | Trabalho 2 |
| --- | --- | --- |
| Interface | linha de comando (Streamlit opcional) | aplicação Web em React |
| Intermediário | agregador por sockets TCP | backend REST em FastAPI |
| Protocolo | JSON por linha sobre TCP | REST/JSON sobre HTTP e HTTPS |
| Fontes | 4 farmácias simuladas, SQLite | 4 serviços com preços coletados dos sites |
| Falhas | timeout e resultado parcial | timeout, retry, Circuit Breaker, registro e simulação |
| Execução | processos em uma máquina | contêineres em duas máquinas de provedores diferentes |

O código do Trabalho 1 permanece no repositório, em `src/sd_tema5`.

## 2. Arquitetura distribuída

### 2.1 Componentes

```mermaid
flowchart LR
    U["Navegador"] -->|"HTTPS"| F["Frontend<br/>React servido por nginx"]
    F -->|"/api (HTTP/JSON)"| B["Backend<br/>FastAPI"]
    B -->|"REST/JSON"| S1["Serviço Pague Menos :9200"]
    B -->|"REST/JSON"| S2["Serviço Extrafarma :9201"]
    B -->|"REST/JSON"| S3["Serviço Drogarias Pacheco :9202"]
    B -->|"REST/JSON"| S4["Serviço Venancio :9203"]
    B -.->|"registro de falhas"| DB[("PostgreSQL")]
    S1 & S2 & S3 & S4 -.->|"coleta periódica"| W["Sites das farmácias"]
```

| Componente | Responsabilidade | Tecnologia | Código |
| --- | --- | --- | --- |
| Frontend | vitrine, busca, resultados, avisos de falha, situação das farmácias e registros | React 19, TypeScript, Vite, nginx | `frontend/` |
| Backend | consultar as farmácias em paralelo, aplicar a tolerância a falhas, consolidar e registrar | Python, FastAPI, httpx2 | `backend/` |
| Serviço de farmácia (4) | coletar preços, armazenar, responder buscas e simular falhas | Python, FastAPI | `pipelines/` |
| PostgreSQL | catálogo e histórico de preços (um *schema* por farmácia) e registro do backend | PostgreSQL 17 | — |
| Redis | cache das leituras dos serviços | Redis 7 | — |

Os quatro serviços são processos independentes, cada um com porta, *schema* e ciclo de coleta
próprios. Compartilham o código base (`pipelines/vtex/`) porque as quatro lojas usam a mesma
plataforma de comércio eletrônico, mas nenhum depende de outro em execução.

### 2.2 Implantação em duas máquinas

![Arquitetura nos dois servidores](diagramas/arquitetura-t2.png)

| Item | Máquina 1 | Máquina 2 |
| --- | --- | --- |
| Provedor | Hostinger (VPS) | Microsoft Azure (VM B2ats v2, 2 vCPUs, 1 GB, mais 2 GB de swap) |
| Arquivo | `compose.hostinger.yaml` | `compose.azure.yaml` |
| Serviços | frontend, backend, Pague Menos, Extrafarma | Drogarias Pacheco, Venancio |
| Dados | PostgreSQL e Redis próprios | PostgreSQL e Redis próprios |
| Endereços públicos | `agregador.blipe.cloud` | `pacheco.blipe.cloud`, `venancio.blipe.cloud` |

A implantação é feita pelo Dokploy, instalado na máquina 1, que administra a máquina 2 como
servidor remoto por SSH. Cada máquina tem seu próprio proxy Traefik, com certificado Let's
Encrypt. Não há cluster: as máquinas só se comunicam pelas chamadas HTTPS do backend.

**Decisões.** Cada máquina tem o próprio banco e o próprio cache, de modo que a queda de uma não
afeta os dados da outra. Nenhuma porta de banco é publicada. A separação permite demonstrar
falhas reais de rede e de máquina, além das simuladas.

## 3. Requisitos

### 3.1 Requisitos funcionais

| Código | O sistema deve... | Onde é atendido |
| --- | --- | --- |
| RF01 | oferecer uma interface Web para pesquisar produtos | frontend, campo de busca do topo |
| RF02 | pesquisar por nome, ignorando caixa e acentos | serviços de farmácia |
| RF03 | consultar quatro farmácias independentes em paralelo | backend |
| RF04 | agrupar as ofertas do mesmo produto pelo código de barras (GTIN) | `backend/consolidacao.py` |
| RF05 | destacar o menor preço, a farmácia que o oferece e a economia | frontend |
| RF06 | identificar o serviço indisponível e o motivo | backend e frontend |
| RF07 | apresentar resultados parciais com aviso | frontend |
| RF08 | repetir automaticamente chamadas com falha passageira | `backend/consulta.py` |
| RF09 | suspender as chamadas a um serviço com falhas recorrentes e testar sua volta | `backend/circuito.py` |
| RF10 | registrar cada consulta, tentativa, falha e mudança do circuito | `backend/registro.py` |
| RF11 | permitir consultar o registro e filtrar apenas as falhas | frontend, tela *Registros* |
| RF12 | mostrar o circuito, a disponibilidade e o tempo médio de cada serviço | frontend, tela *Situação das farmácias* |
| RF13 | permitir simular atraso, indisponibilidade e falha intermitente, e recuperar | serviços e painel |
| RF14 | coletar periodicamente os preços nos sites | serviços de farmácia |
| RF15 | guardar o histórico de mudanças de preço de cada produto | serviços (`/api/produtos/{sku}/historico`) |
| RF16 | exigir um token para as operações de administração | backend e serviços |

### 3.2 Requisitos não funcionais

| Código | Requisito | Critério |
| --- | --- | --- |
| RNF01 | Frontend e backend independentes | contêineres separados, comunicação só por `/api` |
| RNF02 | Serviços independentes | processos próprios, que podem rodar em máquinas distintas |
| RNF03 | Comunicação por REST/JSON | HTTP na mesma máquina, HTTPS entre máquinas |
| RNF04 | Tempo de espera limitado | 2 s por tentativa e no máximo 6,6 s por busca |
| RNF05 | Falha isolada não interrompe a aplicação | resposta parcial enquanto ao menos um serviço responder |
| RNF06 | Recuperação sem reinício | o circuito volta a fechar quando o serviço responde |
| RNF07 | Registro sem afetar a busca | gravação em segundo plano; a busca funciona com o banco fora |
| RNF08 | Segurança da administração | token obrigatório pela rede; bancos sem porta publicada |
| RNF09 | Coleta responsável | respeita `robots.txt`, uma requisição por segundo, para em bloqueio |
| RNF10 | Qualidade verificável | testes automatizados e tipagem estrita |

## 4. Casos de uso

![Diagrama de casos de uso](diagramas/casos-de-uso-t2.png)

| Código | Caso de uso | Ator | Resultado |
| --- | --- | --- | --- |
| UC01 | Comparar preços de um produto | Usuário | produtos com as ofertas de cada farmácia |
| UC02 | Ver aviso de resultado parcial | Usuário | lista das farmácias que não responderam e o motivo |
| UC03 | Acompanhar a situação dos serviços | Usuário, Operador | circuito e disponibilidade de cada um |
| UC04 | Consultar o registro de falhas | Operador | eventos recentes, com tentativas e tempos |
| UC05 | Simular falha e recuperação | Operador | serviço passa a falhar ou volta ao normal |
| UC06 | Coletar preços periodicamente | Sistema (com o site da farmácia) | catálogo e preços atualizados |
| UC07 | Tratar serviço lento ou indisponível | Sistema | timeout, novas tentativas e resultado parcial |
| UC08 | Suspender chamadas | Sistema | circuito aberto para o serviço com falhas |

## 5. Sequência da operação principal

Busca com três farmácias saudáveis e uma sem responder:

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuário
    participant F as Frontend
    participant B as Backend
    participant S as Três farmácias saudáveis
    participant V as Venancio (sem responder)
    participant R as Registro

    U->>F: pesquisa "dorflex"
    F->>B: GET /api/busca?nome=dorflex&limite=30
    par consultas em paralelo
        B->>S: GET /api/produtos?nome=dorflex&limite=100
        S-->>B: 200 com os produtos
    and
        B->>V: tentativa 1
        Note over B,V: timeout de 2 s
        B->>V: tentativa 2, após 0,2 s
        Note over B,V: timeout de 2 s
        B->>V: tentativa 3, após 0,4 s
        Note over B,V: timeout de 2 s
    end
    B->>R: registra cada consulta e suas tentativas
    B->>B: agrupa por GTIN e ordena
    B-->>F: 200 status "parcial", serviços e produtos
    F-->>U: preços disponíveis e aviso sobre a Venancio
```

## 6. Comunicação

### 6.1 Protocolo escolhido: REST com JSON

A alternativa A do enunciado foi escolhida porque o HTTP já fornece o que o trabalho precisa
(métodos, códigos de status para distinguir tipos de erro, HTTPS e proxies prontos), o JSON é
lido diretamente pelo frontend e o FastAPI valida as mensagens e gera a documentação
interativa em `/docs`. SOAP exigiria envelopes XML e contrato WSDL sem benefício para este
problema.

### 6.2 Endpoints do backend (usados pelo frontend)

| Método e caminho | Função | Códigos |
| --- | --- | --- |
| `GET /api/busca?nome=&limite=30` | consulta as farmácias e consolida | 200, 422, 503 |
| `GET /api/servicos` | política em uso, circuito e disponibilidade | 200 |
| `GET /api/registros?limite=&servico=&apenas_falhas=` | eventos registrados | 200, 422 |
| `GET /api/saude` | estado do backend e do banco | 200 |
| `GET /api/servicos/{id}/falhas` | falha simulada ativa | 200, 401, 404, 502 |
| `PUT /api/servicos/{id}/falhas` | ativa ou desativa uma falha | 200, 401, 404, 422, 502 |
| `GET /api/vivo` | o backend está de pé | 200 |

### 6.3 Endpoints de cada serviço de farmácia (usados pelo backend)

| Método e caminho | Função | Sujeito à falha simulada |
| --- | --- | --- |
| `GET /api/produtos?nome=&limite=20` | busca de produtos (limite até 200) | sim |
| `GET /api/produtos/{sku}/historico` | mudanças de preço | sim |
| `GET /api/saude` | totais e último ciclo de coleta | sim |
| `GET /api/vivo` | o processo está de pé | não |
| `GET` e `PUT /api/admin/falhas` | consultar e configurar a falha | não (exige token) |
| `POST /api/admin/coletar` | antecipa um ciclo de coleta | não (exige token) |

## 7. Formatos de mensagens

Todas as mensagens são JSON em UTF-8. Datas em ISO 8601 (UTC). Os valores abaixo são
ilustrativos.

### 7.1 Serviço de farmácia → backend

```json
{
  "servico": "venancio",
  "status": "sucesso",
  "consulta": "dorflex",
  "resultados": [
    {"sku": "123", "nome": "Dorflex 36 Comprimidos", "marca": "Dorflex",
     "gtin": "7891058017507", "url": "https://...", "imagem": "https://...",
     "preco_centavos": 1995,
     "preco": 19.95, "disponivel": true, "coletado_em": "2026-12-10T12:00:00+00:00"}
  ]
}
```

Erro: `{"servico": "venancio", "status": "erro", "erro": "servico indisponivel (falha simulada)"}`.

### 7.2 Backend → frontend (busca)

```json
{
  "status": "parcial",
  "consulta": "dorflex",
  "requisicao": "9f2c1a7b4e10",
  "tempo_ms": 6606.1,
  "servicos": [
    {"servico": "venancio", "farmacia": "Drogaria Venancio", "status": "erro",
     "situacao": "timeout", "erro": "sem resposta em 2 s", "tempo_ms": 6605.0,
     "tentativas": 3, "circuito": "fechado", "total": 0}
  ],
  "total": 1,
  "produtos": [
    {"gtin": "7891058017507", "nome": "Dorflex 36 Comprimidos", "marca": "Dorflex",
     "imagem": "https://...", "menor_preco": 19.95, "economia": 0.0,
     "ofertas": [
       {"servico": "drogariaspacheco", "farmacia": "Drogarias Pacheco", "sku": "123",
        "nome": "Dorflex 36 Comprimidos", "preco": 19.95, "disponivel": true,
        "url": "https://...", "coletado_em": "2026-12-10T12:00:00+00:00"}
     ]}
  ]
}
```

A lista `servicos` traz uma entrada para cada uma das quatro farmácias (o exemplo mostra uma).

| `status` | Quando | HTTP |
| --- | --- | --- |
| `completo` | as quatro responderam | 200 |
| `parcial` | ao menos uma falhou | 200 |
| `indisponivel` | todas falharam | 503 |

### 7.3 Configuração de falha

```json
{"modo": "atraso", "atraso_ms": 5000, "duracao_s": 30}
```

`modo` é `normal`, `atraso`, `indisponivel` ou `intermitente`. `atraso_ms` vale para o atraso,
`falhas` (quantas requisições falham) para o modo intermitente, e `duracao_s`, opcional, faz o
serviço voltar ao normal sozinho.

## 8. Mecanismos de tolerância a falhas

| Parâmetro | Valor padrão | Variável |
| --- | --- | --- |
| Timeout por tentativa | 2 s | `TIMEOUT_S` |
| Tentativas por busca | 3 | `TENTATIVAS` |
| Intervalo entre tentativas | 0,2 s e depois 0,4 s | `INTERVALO_RETRY_S` |
| Falhas seguidas para abrir o circuito | 5 | `LIMITE_FALHAS` |
| Tempo com o circuito aberto | 15 s | `TEMPO_ABERTO_S` |

### 8.1 Timeout

Os serviços respondem a partir do próprio banco, em milissegundos. O limite de 2 s deixa folga
para a rede entre as máquinas sem prender o usuário. O prazo vale para a chamada inteira. Como
as farmácias são consultadas em paralelo, uma lenta não atrasa as outras consultas, mas a
resposta final espera a mais lenta: no pior caso, 3 × 2 s + 0,2 s + 0,4 s = 6,6 s.

### 8.2 Retry

A nova tentativa só ocorre quando a falha pode passar sozinha. São no máximo três, com espera
que dobra a cada vez.

| Situação | Significado | Nova tentativa | Conta para o circuito |
| --- | --- | --- | --- |
| `timeout` | não respondeu no prazo | sim | sim |
| `erro_conexao` | conexão recusada, DNS ou certificado | sim | sim |
| `erro_http` | HTTP 5xx ou 429, ou 4xx do proxy sem resposta do serviço | sim | sim |
| `resposta_invalida` | corpo fora do formato | não | sim |
| `recusada` | HTTP 4xx do próprio serviço (corpo `{"servico", "status": "erro"}`) | não | não |

Um 4xx só é tratado como recusa quando vem do serviço. Com o contêiner parado, o proxy da
máquina (Traefik) responde 404 sozinho; esse caso conta como serviço fora do ar.

### 8.3 Circuit Breaker

Há um circuito por farmácia, que conta cada chamada HTTP. Com três tentativas por busca, ele abre
durante a segunda busca seguida a um serviço fora do ar.

```mermaid
stateDiagram-v2
    [*] --> Fechado
    Fechado --> Aberto: 5 falhas seguidas
    Aberto --> MeioAberto: passados 15 s, na próxima busca
    MeioAberto --> Fechado: chamada de teste com sucesso
    MeioAberto --> Aberto: chamada de teste com falha
```

| Estado | Comportamento |
| --- | --- |
| Fechado | chamadas normais; um sucesso zera a contagem |
| Aberto | o serviço nem é chamado (`circuito_aberto`) e a busca responde com os demais |
| Meio aberto | uma única chamada de teste decide se o circuito fecha ou volta a abrir |

Respostas de chamadas iniciadas antes de uma mudança de estado são ignoradas, para que um
resultado atrasado não altere o circuito.

### 8.4 Indisponibilidade e resultados parciais

A falha de um serviço vira um resultado com a situação do erro, e nunca interrompe a busca. A
página mostra os preços das farmácias que responderam, quais falharam, o motivo, o número de
tentativas e o tempo gasto, além de avisar que pode haver ofertas melhores nas que faltaram.

Os serviços também toleram falhas internas: se o Redis cair, leem direto do banco. O backend
sobe e responde mesmo com farmácias ou banco fora do ar.

### 8.5 Registro de falhas

| Informação pedida no enunciado | Campo registrado |
| --- | --- |
| Serviço consultado | `servico` |
| Data e horário | `momento` |
| Tempo de resposta | `tempo_ms` (total e por tentativa) |
| Ocorrência de timeout | `timeout` |
| Erros de comunicação | `situacao` e `detalhe` de cada tentativa |
| Tentativas de recuperação | `tentativas` e eventos de mudança do circuito |
| Situação de disponibilidade | `disponivel` e `circuito` |

Os eventos ficam em memória (os mil mais recentes), em um arquivo JSON Lines e no PostgreSQL. A
gravação no banco é feita em segundo plano: se ele cair, as buscas continuam e os eventos
esperam em uma fila limitada. Os contadores do painel zeram quando o backend reinicia; o
histórico no banco permanece por 30 dias.

### 8.6 Simulação de falhas

| Condição pedida | Como provocar |
| --- | --- |
| Funcionamento normal | modo `normal` |
| Atraso artificial | modo `atraso` |
| Indisponibilidade temporária | modo `indisponivel` (com ou sem `duracao_s`) |
| Falha passageira | modo `intermitente`, para observar o retry |
| Recuperação | modo `normal` ou fim da duração |
| Queda real | parar o contêiner ou a máquina |

A falha é ativada na tela *Situação das farmácias*, com o token de administração, ou pela API.

## 9. Dados das farmácias

Cada serviço executa o ciclo **descobrir → coletar → extrair → normalizar → carregar**:

1. lê os *sitemaps* da loja e seleciona os produtos dos termos de `pipelines/termos.txt`;
2. baixa as páginas, respeitando o `robots.txt`, a uma requisição por segundo, com
   identificação do projeto;
3. extrai os dados estruturados da página (JSON-LD) e o código de barras;
4. grava o produto e registra o preço apenas quando ele muda.

O ciclo se repete a cada 6 horas e não baixa de novo um produto coletado há menos de 24 horas.
Diante de HTTP 403, ou de 429 persistente, o coletor para: não há contorno de bloqueios. A busca
nos serviços responde sempre do próprio banco, sem acessar o site na hora da consulta.

Na consolidação, o backend mantém no máximo uma oferta por farmácia para cada GTIN. Produtos sem
código de barras não são agrupados, porque nomes parecidos não garantem o mesmo produto.

## 10. Instalação e execução

Requisitos: Python 3.12 com [uv](https://docs.astral.sh/uv/), Node 24 para o frontend e Docker
com Compose para os contêineres.

### 10.1 Uma máquina, com Docker

```bash
cp .env.example .env          # ajuste a senha e o token
docker compose up -d --build  # abre em http://127.0.0.1:8080
```

### 10.2 Uma máquina, sem Docker

```bash
uv sync --extra pipelines --extra backend
uv run python -m pipelines.paguemenos servir --termos-arquivo pipelines/termos.txt
# repita, em outros terminais, para extrafarma, drogariaspacheco e venancio
uv run python -m backend servir
cd frontend && npm install && npm run dev
```

### 10.3 Duas máquinas, com Dokploy

1. Cadastrar a segunda máquina em *Remote Servers* (chave SSH) e executar *Setup Server*.
2. Criar no DNS um registro A para cada endereço público, apontando para a máquina onde o
   serviço roda.
3. Criar dois serviços do tipo *Compose*, cada um no servidor correto:
   `compose.hostinger.yaml` na máquina 1 e `compose.azure.yaml` na máquina 2.
4. Definir as variáveis e os domínios, e fazer o *Deploy*.

| Variável | Máquina 1 | Máquina 2 |
| --- | --- | --- |
| `POSTGRES_PASSWORD` | sim | sim |
| `ADMIN_TOKEN` (o mesmo nas duas) | sim | sim |
| `URL_DROGARIASPACHECO`, `URL_VENANCIO` | sim | não |

| Domínio | Serviço no compose | Porta |
| --- | --- | --- |
| `agregador.blipe.cloud` | `sd-frontend` | 80 |
| `pacheco.blipe.cloud` | `pipeline-drogariaspacheco` | 9202 |
| `venancio.blipe.cloud` | `pipeline-venancio` | 9203 |

## 11. Limitações conhecidas

- **Drogarias Pacheco na máquina 2:** o site responde 403 à VM da Azure, e o coletor para a cada
  ciclo, como previsto. O serviço está no ar e responde com os 208 produtos já guardados no banco,
  mas os preços dele não se atualizam nessa máquina.
- **Ponto único de falha:** há um só frontend e um só backend, na máquina 1. Não há
  balanceamento de carga nem réplicas.
- **Estado em memória:** o circuito, os contadores e a falha simulada se perdem quando o
  processo reinicia.
- **Banco compartilhado por máquina:** os dois serviços de uma mesma máquina dividem o
  PostgreSQL e o Redis.
- **Fontes correlacionadas:** Pague Menos e Extrafarma são do mesmo grupo e apresentaram os
  mesmos preços nos produtos testados.
- **Lista limitada:** a página mostra até 30 produtos, embora o total informado possa ser maior.
