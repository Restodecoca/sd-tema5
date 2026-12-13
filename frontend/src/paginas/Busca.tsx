import { useEffect, useMemo, useState } from 'react';
import { buscar, ErroApi } from '../api';
import { AvisoFalhas } from '../componentes/AvisoFalhas';
import { CartaoEsqueleto, CartaoProduto } from '../componentes/CartaoProduto';
import { ResumoServicos } from '../componentes/ResumoServicos';
import { TituloSecao } from '../componentes/TituloSecao';
import { desconto, plural, tempo } from '../formatar';
import type { Navegar } from '../navegacao';
import type { Produto, RespostaBusca } from '../tipos';

type Estado =
  | { tipo: 'carregando' }
  | { tipo: 'erro'; mensagem: string }
  | { tipo: 'ok'; resposta: RespostaBusca };

type Ordem = 'relevancia' | 'menor' | 'economia';

const ORDENS: Record<Ordem, string> = {
  relevancia: 'Mais farmácias',
  menor: 'Menor preço',
  economia: 'Maior economia',
};

function ordenar(produtos: Produto[], ordem: Ordem): Produto[] {
  // O backend ja manda em "mais farmacias, depois mais barato".
  if (ordem === 'relevancia') return produtos;
  const semPreco = (p: Produto) => (p.menor_preco === null ? 1 : 0);
  return [...produtos].sort((a, b) =>
    ordem === 'menor'
      ? semPreco(a) - semPreco(b) || (a.menor_preco ?? 0) - (b.menor_preco ?? 0)
      : desconto(b.menor_preco, b.economia) - desconto(a.menor_preco, a.economia),
  );
}

/** Resultado da busca por ``termo``: refaz a consulta sempre que o termo muda. */
export function Busca({ termo, navegar }: { termo: string; navegar?: Navegar }) {
  const [estado, setEstado] = useState<Estado>({ tipo: 'carregando' });

  useEffect(() => {
    const controle = new AbortController();
    setEstado({ tipo: 'carregando' });
    buscar(termo, controle.signal).then(
      (resposta) => setEstado({ tipo: 'ok', resposta }),
      (erro: unknown) => {
        if (controle.signal.aborted) return;
        const mensagem = erro instanceof ErroApi ? erro.message : 'Erro inesperado na busca.';
        setEstado({ tipo: 'erro', mensagem });
      },
    );
    return () => controle.abort();
  }, [termo]);

  return (
    <div className="largura pagina-busca">
      <nav className="trilha" aria-label="Você está em">
        <button type="button" className="link" onClick={() => navegar?.({ tipo: 'inicio' })}>
          Início
        </button>
        <span aria-hidden="true"> › </span>
        <span>Busca</span>
      </nav>
      <TituloSecao chamada="Resultados para" titulo={`“${termo}”`} nivel={1} />

      <div aria-live="polite">
        {estado.tipo === 'carregando' && (
          <>
            <p className="carregando">Consultando as farmácias…</p>
            <div className="grade">
              {Array.from({ length: 10 }, (_, i) => (
                <CartaoEsqueleto key={i} />
              ))}
            </div>
          </>
        )}
        {estado.tipo === 'erro' && (
          <div className="aviso indisponivel" role="alert">
            <strong>Não foi possível concluir a busca.</strong>
            <p>{estado.mensagem}</p>
          </div>
        )}
        {estado.tipo === 'ok' && <Resultado resposta={estado.resposta} />}
      </div>
    </div>
  );
}

function Resultado({ resposta }: { resposta: RespostaBusca }) {
  const [ordem, setOrdem] = useState<Ordem>('relevancia');
  const produtos = useMemo(() => ordenar(resposta.produtos, ordem), [resposta, ordem]);
  const respondeu = resposta.servicos.filter((s) => s.status === 'sucesso').length;

  return (
    <>
      <AvisoFalhas resposta={resposta} />
      <div className="barra-resultado">
        <div>
          <p className="sumario">
            {plural(resposta.total, 'produto encontrado', 'produtos encontrados')} · {respondeu} de{' '}
            {resposta.servicos.length} farmácias responderam em {tempo(resposta.tempo_ms)}
          </p>
          <ResumoServicos servicos={resposta.servicos} />
        </div>
        {resposta.total > 1 && (
          <label className="ordenar">
            Ordenar por
            <select value={ordem} onChange={(e) => setOrdem(e.target.value as Ordem)}>
              {Object.entries(ORDENS).map(([id, rotulo]) => (
                <option key={id} value={id}>
                  {rotulo}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>
      {resposta.total === 0 && respondeu > 0 && (
        <p className="vazio">Nenhum produto encontrado. Tente outro nome ou menos palavras.</p>
      )}
      <div className="grade">
        {produtos.map((p) => (
          <CartaoProduto key={p.gtin ?? `${p.ofertas[0]?.servico}:${p.ofertas[0]?.sku}`} produto={p} />
        ))}
      </div>
    </>
  );
}
