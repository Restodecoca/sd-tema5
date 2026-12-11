# Frontend (React + TypeScript)

Interface Web do comparador. Fala só com o backend, pelo caminho `/api`.

```bash
npm install
npm run dev        # http://127.0.0.1:5173, repassa /api para http://127.0.0.1:8000
npm test           # vitest
npm run build      # tsc + vite build, saída em dist/
```

`VITE_BACKEND=http://host:8000 npm run dev` aponta o servidor de desenvolvimento para outro backend.

Telas:

- **Busca**: compara os preços; avisa quais farmácias não responderam e mostra os resultados
  parciais. `?q=dorflex` na URL já faz a busca.
- **Serviços e falhas**: circuito, disponibilidade e tempos de cada farmácia, e controles para
  provocar atraso, indisponibilidade ou falha intermitente. Fora da máquina do backend, informe o
  token de administração (`ADMIN_TOKEN`).
- **Registros**: consultas, tentativas e mudanças do Circuit Breaker, em tempo real.

Em produção, `Dockerfile` e `nginx.conf.template` servem o build e repassam `/api` para
`BACKEND_URL` (padrão `http://backend:8000`).
