import { useEffect, useRef, useState } from 'react';
import { dataHora, desconto, linkSeguro, maiorPreco, plural, reais } from '../formatar';
import type { Oferta, Produto } from '../tipos';
import { Icone } from './Icone';

function melhorOferta(produto: Produto): Oferta | undefined {
  return produto.ofertas.find(
    (o) => o.disponivel && o.preco !== null && o.preco === produto.menor_preco,
  );
}

function comPreco(produto: Produto): number {
  return produto.ofertas.filter((o) => o.disponivel && o.preco !== null).length;
}

/** Foto vinda da loja; sem foto (ou se ela nao carregar) fica um desenho neutro. */
export function FotoProduto({ produto }: { produto: Produto }) {
  const endereco = produto.imagem ? linkSeguro(produto.imagem) : null;
  const [falhou, setFalhou] = useState(false);
  if (!endereco || falhou) {
    return (
      <span className="foto-vazia">
        <Icone nome="capsula" tamanho={36} />
      </span>
    );
  }
  return (
    <img
      src={endereco}
      alt=""
      loading="lazy"
      referrerPolicy="no-referrer"
      onError={() => setFalhou(true)}
    />
  );
}

function Selo({ produto }: { produto: Produto }) {
  const pct = desconto(produto.menor_preco, produto.economia);
  const lojas = comPreco(produto);
  if (pct > 0) return <span className="selo-topo">Economize até {pct}%</span>;
  if (lojas > 1) return <span className="selo-topo neutro">Mesmo preço em {lojas} lojas</span>;
  return null;
}

/** Cartao da vitrine: foto, menor preco, preco mais alto riscado e o botao que abre as ofertas. */
export function CartaoProduto({ produto }: { produto: Produto }) {
  const [aberto, setAberto] = useState(false);
  const melhor = melhorOferta(produto);
  const maior = maiorPreco(produto.menor_preco, produto.economia);
  const pct = desconto(produto.menor_preco, produto.economia);
  const lojas = produto.ofertas.length;
  const abrir = () => setAberto(true);

  return (
    <article className="cartao">
      <Selo produto={produto} />
      <button type="button" className="cartao-foto" onClick={abrir} tabIndex={-1} aria-hidden="true">
        <FotoProduto produto={produto} />
      </button>
      <h3 className="cartao-nome">
        <button type="button" onClick={abrir} title={produto.nome}>
          {produto.nome}
        </button>
      </h3>
      <div className="cartao-linha">
        <p className="cartao-marca">{produto.marca ?? ' '}</p>
        <button
          type="button"
          className="botao-redondo"
          onClick={abrir}
          aria-label={`Comparar ${plural(lojas, 'oferta', 'ofertas')} de ${produto.nome}`}
        >
          <Icone nome="mais" tamanho={18} />
        </button>
      </div>
      <div className="cartao-precos">
        {pct > 0 && maior !== null ? (
          <p className="preco-de">
            <s>{reais(maior)}</s>
            <span className="pct">↓ {pct}%</span>
          </p>
        ) : (
          <p className="preco-de" aria-hidden="true">
            {' '}
          </p>
        )}
        {melhor ? (
          <>
            <p className="preco-por">{reais(produto.menor_preco)}</p>
            <p className="preco-onde">
              em <b>{melhor.farmacia}</b>
            </p>
          </>
        ) : (
          <p className="preco-indisponivel">Indisponível no momento</p>
        )}
        <p className="preco-lojas">{plural(lojas, 'farmácia comparada', 'farmácias comparadas')}</p>
      </div>
      {aberto && <PainelOfertas produto={produto} aoFechar={() => setAberto(false)} />}
    </article>
  );
}

/** Janela com as ofertas de cada farmacia, da mais barata para a mais cara. */
export function PainelOfertas({ produto, aoFechar }: { produto: Produto; aoFechar: () => void }) {
  const fechar = useRef<HTMLButtonElement>(null);
  const melhor = melhorOferta(produto);

  useEffect(() => {
    const anterior = document.activeElement as HTMLElement | null;
    fechar.current?.focus();
    const tecla = (e: KeyboardEvent) => {
      if (e.key === 'Escape') aoFechar();
    };
    document.addEventListener('keydown', tecla);
    document.body.classList.add('sem-rolagem');
    return () => {
      document.removeEventListener('keydown', tecla);
      document.body.classList.remove('sem-rolagem');
      anterior?.focus();
    };
  }, [aoFechar]);

  return (
    <div className="painel-fundo" onClick={(e) => e.target === e.currentTarget && aoFechar()}>
      <div className="painel" role="dialog" aria-modal="true" aria-labelledby="painel-titulo">
        <button ref={fechar} type="button" className="painel-fechar" onClick={aoFechar} aria-label="Fechar">
          <Icone nome="fechar" />
        </button>
        <div className="painel-topo">
          <span className="painel-foto">
            <FotoProduto produto={produto} />
          </span>
          <div>
            <p className="painel-marca">{produto.marca}</p>
            <h2 id="painel-titulo">{produto.nome}</h2>
            <p className="painel-meta">
              {produto.gtin ? `Código de barras ${produto.gtin}` : 'Sem código de barras: oferta de uma só loja'}
            </p>
            {produto.economia > 0 && (
              <p className="painel-economia">
                Comprando em {melhor?.farmacia} você economiza <b>{reais(produto.economia)}</b> em relação à
                mais cara.
              </p>
            )}
          </div>
        </div>
        <ul className="ofertas" aria-label="Ofertas por farmácia">
          {produto.ofertas.map((o) => (
            <LinhaOferta key={`${o.servico}-${o.sku}`} oferta={o} melhor={o === melhor} />
          ))}
        </ul>
      </div>
    </div>
  );
}

function LinhaOferta({ oferta, melhor }: { oferta: Oferta; melhor: boolean }) {
  const link = linkSeguro(oferta.url);
  const coleta = dataHora(oferta.coletado_em);
  return (
    <li className={melhor ? 'oferta melhor' : 'oferta'}>
      <span className="oferta-loja">
        <Icone nome="loja" tamanho={18} />
        <span>
          <b>{oferta.farmacia}</b>
          {coleta && <small>preço de {coleta}</small>}
        </span>
      </span>
      <span className="oferta-selo">{melhor ? 'Menor preço' : ''}</span>
      <span className="oferta-preco">{oferta.disponivel ? reais(oferta.preco) : 'Indisponível'}</span>
      {link ? (
        <a className="oferta-link" href={link} target="_blank" rel="noopener noreferrer">
          Ver na loja <Icone nome="externo" tamanho={14} />
        </a>
      ) : (
        <span />
      )}
    </li>
  );
}

export function CartaoEsqueleto() {
  return (
    <div className="cartao esqueleto" aria-hidden="true">
      <span className="esq-foto" />
      <span className="esq-linha" />
      <span className="esq-linha curta" />
      <span className="esq-preco" />
    </div>
  );
}
