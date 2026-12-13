import { buscar } from './api';
import type { RespostaBusca } from './tipos';

const VALIDADE_MS = 5 * 60 * 1000;
const guardadas = new Map<string, { em: number; resposta: Promise<RespostaBusca> }>();

/** Cartazes e prateleiras repetem termos: guarda a resposta por alguns minutos para nao refazer a busca. */
export function buscarVitrine(termo: string): Promise<RespostaBusca> {
  const guardada = guardadas.get(termo);
  if (guardada && Date.now() - guardada.em < VALIDADE_MS) return guardada.resposta;
  const resposta = buscar(termo);
  guardadas.set(termo, { em: Date.now(), resposta });
  resposta.catch(() => guardadas.delete(termo));
  return resposta;
}

export function limparVitrine() {
  guardadas.clear();
}
