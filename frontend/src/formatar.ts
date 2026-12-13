import type { Circuito, Situacao } from './tipos';

const moeda = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });

export function reais(valor: number | null): string {
  return valor === null ? '—' : moeda.format(valor);
}

export function tempo(ms: number): string {
  if (ms < 1000) return `${Math.round(ms)} ms`;
  return `${(ms / 1000).toFixed(1).replace('.', ',')} s`;
}

export function hora(iso: string): string {
  const data = new Date(iso);
  if (Number.isNaN(data.getTime())) return iso;
  const ms = String(data.getMilliseconds()).padStart(3, '0');
  return `${data.toLocaleTimeString('pt-BR')}.${ms}`;
}

export const ROTULO_SITUACAO: Record<Situacao, string> = {
  sucesso: 'respondeu',
  timeout: 'tempo esgotado',
  erro_conexao: 'sem conexão',
  erro_http: 'erro no serviço',
  recusada: 'pedido recusado',
  resposta_invalida: 'resposta inválida',
  circuito_aberto: 'chamadas suspensas (circuito aberto)',
};

export const ROTULO_CIRCUITO: Record<Circuito, string> = {
  fechado: 'Fechado',
  aberto: 'Aberto',
  meio_aberto: 'Em teste',
};

/** So links http(s) viram links: a URL vem de paginas coletadas de terceiros. */
export function linkSeguro(url: string): string | null {
  try {
    const { protocol } = new URL(url);
    return protocol === 'http:' || protocol === 'https:' ? url : null;
  } catch {
    return null;
  }
}

export function plural(n: number, singular: string, plural: string): string {
  return `${n} ${n === 1 ? singular : plural}`;
}

/** Preco mais alto entre as lojas que tem o produto: menor preco + diferenca. */
export function maiorPreco(menor: number | null, economia: number): number | null {
  return menor === null ? null : Math.round((menor + economia) * 100) / 100;
}

/** Quanto o menor preco fica abaixo do mais caro, em % inteiro (0 se nao ha diferenca). */
export function desconto(menor: number | null, economia: number): number {
  const maior = maiorPreco(menor, economia);
  if (maior === null || maior <= 0 || economia <= 0) return 0;
  return Math.round((economia / maior) * 100);
}

export function dataHora(iso: string | null): string | null {
  if (!iso) return null;
  const data = new Date(iso);
  if (Number.isNaN(data.getTime())) return null;
  return data.toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
}
