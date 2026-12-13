import { useEffect, useState } from 'react';
import type { Destaque } from '../catalogo';
import { linkSeguro } from '../formatar';
import type { Produto } from '../tipos';
import { buscarVitrine } from '../vitrine';
import { Icone } from './Icone';

interface Vitrine {
  fotos: string[];
  aPartirDe: number | null;
}

/** Fotos dos produtos mais comparados (sem repetir foto) e o menor preco entre todos. */
function montarVitrine(produtos: Produto[]): Vitrine {
  const comPreco = produtos.filter((p) => p.menor_preco !== null);
  const fotos: string[] = [];
  for (const p of [...comPreco].sort((a, b) => b.ofertas.length - a.ofertas.length)) {
    const foto = p.imagem ? linkSeguro(p.imagem) : null;
    if (foto && !fotos.includes(foto)) fotos.push(foto);
    if (fotos.length === 2) break;
  }
  const precos = comPreco.map((p) => p.menor_preco as number);
  return { fotos, aPartirDe: precos.length ? Math.min(...precos) : null };
}

function Preco({ valor }: { valor: number }) {
  const [inteiro, centavos] = valor.toFixed(2).split('.');
  return (
    <span className="cartaz-preco">
      <small>a partir de</small>
      <span>
        <span className="cartaz-moeda">R$</span>
        <b>{inteiro}</b>
        <sup>,{centavos}</sup>
      </span>
    </span>
  );
}

/** Cartaz do topo no estilo de encarte: chamada, nome, preco inicial e as fotos dos produtos. */
export function Cartaz({ destaque, aoAbrir }: { destaque: Destaque; aoAbrir: (termo: string) => void }) {
  const [vitrine, setVitrine] = useState<Vitrine | null>(null);
  const [quebradas, setQuebradas] = useState<string[]>([]);

  useEffect(() => {
    let vivo = true;
    buscarVitrine(destaque.termo).then(
      (r) => vivo && setVitrine(montarVitrine(r.produtos)),
      () => vivo && setVitrine({ fotos: [], aPartirDe: null }),
    );
    return () => {
      vivo = false;
    };
  }, [destaque.termo]);

  const fotos = (vitrine?.fotos ?? []).filter((f) => !quebradas.includes(f));

  return (
    <button
      type="button"
      className="destaque"
      style={{ background: destaque.fundo }}
      onClick={() => aoAbrir(destaque.termo)}
    >
      <span className="destaque-chamada">{destaque.chamada}</span>
      <span className="destaque-titulo">{destaque.titulo}</span>
      {vitrine?.aPartirDe != null ? (
        <Preco valor={vitrine.aPartirDe} />
      ) : (
        <span className="destaque-texto">Compare em 4 farmácias</span>
      )}
      <span className={`destaque-vitrine fotos-${fotos.length}`} aria-hidden="true">
        {fotos.length > 0 ? (
          fotos.map((f) => (
            <img
              key={f}
              src={f}
              alt=""
              referrerPolicy="no-referrer"
              onError={() => setQuebradas((q) => [...q, f])}
            />
          ))
        ) : (
          <span className="destaque-arte">
            <Icone nome={destaque.icone} tamanho={110} />
          </span>
        )}
      </span>
      <span className="destaque-botao">Ver preços</span>
    </button>
  );
}
