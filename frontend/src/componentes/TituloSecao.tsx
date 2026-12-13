import type { ReactNode } from 'react';

/** Titulo de secao no estilo vitrine: chamada pequena em cima, titulo forte e um filete embaixo. */
export function TituloSecao({
  chamada,
  titulo,
  nivel = 2,
  children,
}: {
  chamada: string;
  titulo: string;
  nivel?: 1 | 2;
  children?: ReactNode;
}) {
  const Titulo = nivel === 1 ? 'h1' : 'h2';
  return (
    <header className="titulo-secao">
      <div>
        <p className="chamada">{chamada}</p>
        <Titulo>{titulo}</Titulo>
      </div>
      {children}
    </header>
  );
}
