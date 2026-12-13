import { useRef, type ReactNode } from 'react';
import { Icone } from './Icone';

/** Faixa horizontal com setas nas laterais; no celular rola com o dedo. */
export function Carrossel({ rotulo, children }: { rotulo: string; children: ReactNode }) {
  const faixa = useRef<HTMLDivElement>(null);
  const mover = (sentido: 1 | -1) => {
    const el = faixa.current;
    if (el) el.scrollBy({ left: sentido * el.clientWidth * 0.9, behavior: 'smooth' });
  };
  return (
    <div className="carrossel">
      <button type="button" className="seta esquerda" onClick={() => mover(-1)} aria-label={`${rotulo}: anteriores`}>
        <Icone nome="esquerda" />
      </button>
      <div className="carrossel-faixa" ref={faixa} role="list" aria-label={rotulo}>
        {children}
      </div>
      <button type="button" className="seta direita" onClick={() => mover(1)} aria-label={`${rotulo}: próximos`}>
        <Icone nome="direita" />
      </button>
    </div>
  );
}
