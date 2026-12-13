import { useEffect, useState } from 'react';
import { desconto } from '../formatar';
import type { Produto } from '../tipos';
import { buscarVitrine } from '../vitrine';
import { Carrossel } from './Carrossel';
import { CartaoEsqueleto, CartaoProduto } from './CartaoProduto';
import { TituloSecao } from './TituloSecao';

/** Primeiro o que aparece em mais lojas e tem a maior diferenca de preco. */
function ordenarVitrine(produtos: Produto[]): Produto[] {
  return produtos
    .filter((p) => p.menor_preco !== null)
    .sort(
      (a, b) =>
        desconto(b.menor_preco, b.economia) - desconto(a.menor_preco, a.economia) ||
        b.ofertas.length - a.ofertas.length,
    )
    .slice(0, 12);
}

type Estado =
  | { tipo: 'carregando' }
  | { tipo: 'erro' }
  | { tipo: 'ok'; produtos: Produto[]; faltaram: string[] };

interface Props {
  chamada: string;
  titulo: string;
  termo: string;
  aoVerTodos: (termo: string) => void;
}

export function Prateleira({ chamada, titulo, termo, aoVerTodos }: Props) {
  const [estado, setEstado] = useState<Estado>({ tipo: 'carregando' });

  useEffect(() => {
    let vivo = true;
    buscarVitrine(termo).then(
      (r) => {
        if (!vivo) return;
        const faltaram = r.servicos.filter((s) => s.status === 'erro').map((s) => s.farmacia);
        setEstado({ tipo: 'ok', produtos: ordenarVitrine(r.produtos), faltaram });
      },
      () => vivo && setEstado({ tipo: 'erro' }),
    );
    return () => {
      vivo = false;
    };
  }, [termo]);

  if (estado.tipo === 'ok' && estado.produtos.length === 0) return null;

  return (
    <section className="secao prateleira" aria-label={titulo}>
      <TituloSecao chamada={chamada} titulo={titulo}>
        <button type="button" className="ver-todos" onClick={() => aoVerTodos(termo)}>
          Ver todos
        </button>
      </TituloSecao>
      {estado.tipo === 'ok' && estado.faltaram.length > 0 && (
        <p className="nota-vitrine" role="status">
          Sem resposta de {estado.faltaram.join(', ')}: mostrando só as farmácias que responderam.
        </p>
      )}
      {estado.tipo === 'erro' ? (
        <p className="nota-vitrine erro">Não foi possível carregar esta vitrine agora.</p>
      ) : (
        <Carrossel rotulo={titulo}>
          {estado.tipo === 'carregando'
            ? Array.from({ length: 6 }, (_, i) => (
                <div role="listitem" key={i}>
                  <CartaoEsqueleto />
                </div>
              ))
            : estado.produtos.map((p) => (
                <div role="listitem" key={p.gtin ?? `${p.ofertas[0]?.servico}:${p.ofertas[0]?.sku}`}>
                  <CartaoProduto produto={p} />
                </div>
              ))}
        </Carrossel>
      )}
    </section>
  );
}
