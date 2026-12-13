# Frontend (React + TypeScript)

Interface Web do comparador. Fala só com o backend, pelo caminho `/api`.

```bash
npm install
npm run dev        # http://127.0.0.1:5173, repassa /api para http://127.0.0.1:8000
npm test           # vitest
npm run build      # tsc + vite build, saída em dist/
```

`VITE_BACKEND=http://host:8000 npm run dev` aponta o servidor de desenvolvimento para outro backend.

O visual segue o de uma loja online de farmácia: faixa no topo, busca larga, menu de
departamentos, cartazes, prateleiras em carrossel e rodapé em colunas. Os departamentos e as
prateleiras usam os termos que os pipelines coletam (`src/catalogo.ts`), e as cores da marca ficam
nas variáveis do início de `src/estilo.css`.

Telas:

- **Início** (`/`): vitrine com três prateleiras, cada uma uma busca real no backend (guardada por
  5 minutos no navegador). Os cartões mostram o menor preço, o mais alto riscado e a diferença em %.
- **Busca** (`?q=dorflex`): compara os preços; avisa quais farmácias não responderam e mostra os
  resultados parciais. O botão de cada cartão abre as ofertas de todas as farmácias.
- **Situação das farmácias** (`#servicos`): circuito, disponibilidade e tempos de cada farmácia, e controles para
  provocar atraso, indisponibilidade ou falha intermitente. Fora da máquina do backend, informe o
  token de administração (`ADMIN_TOKEN`).
- **Registros** (`#registros`): consultas, tentativas e mudanças do Circuit Breaker, em tempo real.

Em produção, `Dockerfile` e `nginx.conf.template` servem o build e repassam `/api` para
`BACKEND_URL` (padrão `http://backend:8000`).
