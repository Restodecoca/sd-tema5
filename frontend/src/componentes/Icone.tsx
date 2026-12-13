const CAMINHOS = {
  lupa: <><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></>,
  capsula: <><path d="M10.5 20.5a5 5 0 0 1-7-7l6-6a5 5 0 0 1 7 7z" /><path d="m8.5 8.5 7 7" /></>,
  comprimido: <><circle cx="12" cy="12" r="9" /><path d="M5.6 18.4 18.4 5.6" /></>,
  termometro: <path d="M14 14.76V4a2 2 0 0 0-4 0v10.76a4 4 0 1 0 4 0z" />,
  coracao: <path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1-1.1a5.5 5.5 0 0 0-7.8 7.8L12 21l8.8-8.6a5.5 5.5 0 0 0 0-7.8z" />,
  gota: <path d="M12 2.7 6.3 8.4a8 8 0 1 0 11.4 0z" />,
  folha: <><path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 2 4.2 2 8 0 5.5-4.8 10-10 10z" /><path d="M2 21c0-3 1.9-5.4 5.2-6" /></>,
  raio: <path d="M13 2 3 14h9l-1 8 10-12h-9z" />,
  cruz: <path d="M9 3h6v6h6v6h-6v6H9v-6H3V9h6z" />,
  escudo: <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />,
  etiqueta: <><path d="M20.6 13.4 13.4 20.6a2 2 0 0 1-2.8 0L2 12V2h10l8.6 8.6a2 2 0 0 1 0 2.8z" /><circle cx="7" cy="7" r="1.5" /></>,
  relogio: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
  servidor: <><rect x="3" y="4" width="18" height="7" rx="2" /><rect x="3" y="13" width="18" height="7" rx="2" /><path d="M7 7.5h.01M7 16.5h.01" /></>,
  lista: <path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01" />,
  esquerda: <path d="m15 18-6-6 6-6" />,
  direita: <path d="m9 18 6-6-6-6" />,
  cima: <path d="m18 15-6-6-6 6" />,
  mais: <path d="M12 5v14M5 12h14" />,
  ajuda: <><circle cx="12" cy="12" r="9" /><path d="M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3M12 17h.01" /></>,
  loja: <path d="M3 9l1.5-5h15L21 9M4 9v11h16V9M3 9h18M9 20v-6h6v6" />,
  fechar: <path d="M18 6 6 18M6 6l12 12" />,
  externo: <path d="M15 3h6v6M10 14 21 3M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />,
  paralelo: <path d="M4 6h16M4 12h16M4 18h16M8 3v6M14 9v6M10 15v6" />,
} as const;

export type NomeIcone = keyof typeof CAMINHOS;

/** Icones de traco simples, na cor do texto ao redor. Decorativos: o texto ao lado diz o que sao. */
export function Icone({ nome, tamanho = 20 }: { nome: NomeIcone; tamanho?: number }) {
  return (
    <svg
      className="icone"
      width={tamanho}
      height={tamanho}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {CAMINHOS[nome]}
    </svg>
  );
}

export function Logo() {
  return (
    <span className="logo">
      <span className="logo-simbolo" aria-hidden="true">
        <Icone nome="cruz" tamanho={16} />
      </span>
      <span className="logo-texto">
        <b>farma</b>compara
      </span>
    </span>
  );
}
