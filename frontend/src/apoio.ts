import type { RespostaBusca, SituacaoServico } from './tipos';

export function servico(
  id: string,
  extra: Partial<SituacaoServico> = {},
): SituacaoServico {
  return {
    servico: id,
    farmacia: `Loja ${id.toUpperCase()}`,
    status: 'sucesso',
    situacao: 'sucesso',
    erro: null,
    tempo_ms: 12,
    tentativas: 1,
    circuito: 'fechado',
    total: 1,
    ...extra,
  };
}

/** Busca parcial: a loja B ficou sem responder, a A trouxe um produto. */
export const BUSCA_PARCIAL: RespostaBusca = {
  status: 'parcial',
  consulta: 'dorflex',
  requisicao: 'abc',
  tempo_ms: 6606,
  servicos: [
    servico('a'),
    servico('b', {
      status: 'erro',
      situacao: 'timeout',
      erro: 'sem resposta em 2 s',
      tempo_ms: 6605,
      tentativas: 3,
      total: 0,
    }),
  ],
  total: 1,
  produtos: [
    {
      gtin: '7891058017507',
      nome: 'Dorflex 36 Comprimidos',
      marca: 'Dorflex',
      imagem: null,
      menor_preco: 19.95,
      economia: 0,
      ofertas: [
        {
          servico: 'a',
          farmacia: 'Loja A',
          sku: '1',
          nome: 'Dorflex 36 Comprimidos',
          preco: 19.95,
          disponivel: true,
          url: 'https://a.exemplo.com.br/p',
          coletado_em: null,
        },
      ],
    },
  ],
};

export function responderJson(corpo: unknown, status = 200): Response {
  return new Response(JSON.stringify(corpo), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}
