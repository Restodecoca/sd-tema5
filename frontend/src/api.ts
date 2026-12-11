import type {
  Evento,
  FalhaSimulada,
  PedidoFalha,
  RespostaBusca,
  RespostaServicos,
} from './tipos';

export class ErroApi extends Error {
  readonly codigo: number | null;

  constructor(mensagem: string, codigo: number | null = null) {
    super(mensagem);
    this.name = 'ErroApi';
    this.codigo = codigo;
  }
}

interface Resposta {
  codigo: number;
  corpo: Record<string, unknown> | null;
}

async function pedir(caminho: string, init: RequestInit = {}): Promise<Resposta> {
  let resposta: Response;
  try {
    resposta = await fetch(caminho, init);
  } catch (erro) {
    if (erro instanceof DOMException && erro.name === 'AbortError') throw erro;
    throw new ErroApi('Não foi possível falar com o backend. Ele está no ar?');
  }
  let corpo: Record<string, unknown> | null = null;
  try {
    const lido: unknown = await resposta.json();
    if (typeof lido === 'object' && lido !== null) corpo = lido as Record<string, unknown>;
  } catch {
    // Corpo vazio ou nao JSON (por exemplo, a pagina de erro de um proxy): tratado abaixo.
  }
  return { codigo: resposta.status, corpo };
}

function erroDe({ codigo, corpo }: Resposta): ErroApi {
  const mensagem = typeof corpo?.erro === 'string' ? corpo.erro : null;
  if (mensagem) return new ErroApi(mensagem, codigo);
  return new ErroApi(`O backend não respondeu como esperado (HTTP ${codigo}).`, codigo);
}

/** Busca nas farmacias. Com todas fora do ar o backend responde 503, mas com o corpo normal. */
export async function buscar(
  nome: string,
  sinal?: AbortSignal,
): Promise<RespostaBusca> {
  const consulta = new URLSearchParams({ nome, limite: '30' });
  const resposta = await pedir(`/api/busca?${consulta}`, { signal: sinal ?? null });
  if (Array.isArray(resposta.corpo?.servicos)) return resposta.corpo as unknown as RespostaBusca;
  throw erroDe(resposta);
}

export async function listarServicos(sinal?: AbortSignal): Promise<RespostaServicos> {
  const resposta = await pedir('/api/servicos', { signal: sinal ?? null });
  if (resposta.codigo !== 200 || !resposta.corpo) throw erroDe(resposta);
  return resposta.corpo as unknown as RespostaServicos;
}

export interface Historico {
  eventos: Evento[];
  fonte: 'postgres' | 'memoria';
  aviso: string | null;
}

export async function listarRegistros(
  apenasFalhas: boolean,
  sinal?: AbortSignal,
): Promise<Historico> {
  const consulta = new URLSearchParams({ limite: '100', apenas_falhas: String(apenasFalhas) });
  const resposta = await pedir(`/api/registros?${consulta}`, { signal: sinal ?? null });
  if (resposta.codigo !== 200 || !Array.isArray(resposta.corpo?.eventos)) throw erroDe(resposta);
  return {
    eventos: resposta.corpo.eventos as Evento[],
    fonte: resposta.corpo.fonte === 'postgres' ? 'postgres' : 'memoria',
    aviso: typeof resposta.corpo.aviso === 'string' ? resposta.corpo.aviso : null,
  };
}

function cabecalhos(token: string): Record<string, string> {
  return token ? { 'X-Admin-Token': token, 'Content-Type': 'application/json' } : {
    'Content-Type': 'application/json',
  };
}

export async function lerFalha(
  servico: string,
  token: string,
  sinal?: AbortSignal,
): Promise<FalhaSimulada> {
  const resposta = await pedir(`/api/servicos/${encodeURIComponent(servico)}/falhas`, {
    headers: cabecalhos(token),
    signal: sinal ?? null,
  });
  if (resposta.codigo !== 200 || !resposta.corpo?.falha) throw erroDe(resposta);
  return resposta.corpo.falha as FalhaSimulada;
}

export async function definirFalha(
  servico: string,
  pedido: PedidoFalha,
  token: string,
): Promise<FalhaSimulada> {
  const resposta = await pedir(`/api/servicos/${encodeURIComponent(servico)}/falhas`, {
    method: 'PUT',
    headers: cabecalhos(token),
    body: JSON.stringify(pedido),
  });
  if (resposta.codigo !== 200 || !resposta.corpo?.falha) throw erroDe(resposta);
  return resposta.corpo.falha as FalhaSimulada;
}
