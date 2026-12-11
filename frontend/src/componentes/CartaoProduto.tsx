import { linkSeguro, plural, reais } from '../formatar';
import type { Oferta, Produto } from '../tipos';

function Linha({ oferta, melhor }: { oferta: Oferta; melhor: boolean }) {
  const link = linkSeguro(oferta.url);
  return (
    <li className={melhor ? 'oferta melhor' : 'oferta'}>
      <span className="loja">{oferta.farmacia}</span>
      <span className="preco">{oferta.disponivel ? reais(oferta.preco) : 'Indisponível'}</span>
      <span className="selo">{melhor ? 'Menor preço' : ''}</span>
      {link ? (
        <a href={link} target="_blank" rel="noopener noreferrer">
          Ver na loja
        </a>
      ) : (
        <span />
      )}
    </li>
  );
}

export function CartaoProduto({ produto }: { produto: Produto }) {
  const lojas = produto.ofertas.length;
  const melhor = produto.ofertas.find(
    (o) => o.disponivel && o.preco !== null && o.preco === produto.menor_preco,
  );
  return (
    <article className="produto">
      <h3>{produto.nome}</h3>
      <p className="meta">
        {[produto.marca, produto.gtin ? `EAN ${produto.gtin}` : 'sem código de barras']
          .filter(Boolean)
          .join(' · ')}
      </p>
      {produto.menor_preco !== null && melhor ? (
        <p className="destaque">
          <strong>{reais(produto.menor_preco)}</strong> em {melhor.farmacia}
          {produto.economia > 0 && (
            <span className="economia">
              {' '}
              · economia de {reais(produto.economia)} em relação à mais cara
            </span>
          )}
        </p>
      ) : (
        <p className="destaque">Sem oferta disponível no momento</p>
      )}
      <ul className="ofertas" aria-label={`Ofertas em ${plural(lojas, 'farmácia', 'farmácias')}`}>
        {produto.ofertas.map((o) => (
          <Linha key={`${o.servico}-${o.sku}`} oferta={o} melhor={o === melhor} />
        ))}
      </ul>
    </article>
  );
}
