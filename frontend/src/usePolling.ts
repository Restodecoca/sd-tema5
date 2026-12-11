import { useEffect, useRef, useState } from 'react';

export interface Leitura<T> {
  dados: T | null;
  erro: string | null;
}

/** Repete ``ler`` a cada ``intervaloMs``, sem sobrepor chamadas, enquanto ``ativo``. */
export function usePolling<T>(
  ler: (sinal: AbortSignal) => Promise<T>,
  intervaloMs: number,
  ativo = true,
  chave: unknown = null,
): Leitura<T> {
  const [leitura, setLeitura] = useState<Leitura<T>>({ dados: null, erro: null });
  const lerAtual = useRef(ler);
  lerAtual.current = ler;

  useEffect(() => {
    if (!ativo) return;
    const controle = new AbortController();
    let temporizador: ReturnType<typeof setTimeout> | undefined;

    const ciclo = async () => {
      try {
        const dados = await lerAtual.current(controle.signal);
        setLeitura({ dados, erro: null });
      } catch (erro) {
        if (controle.signal.aborted) return;
        // Mantem o ultimo dado conhecido: um erro passageiro nao deve esvaziar a tela.
        const mensagem = erro instanceof Error ? erro.message : 'erro desconhecido';
        setLeitura((anterior) => ({ dados: anterior.dados, erro: mensagem }));
      }
      if (!controle.signal.aborted) temporizador = setTimeout(ciclo, intervaloMs);
    };
    void ciclo();

    return () => {
      controle.abort();
      clearTimeout(temporizador);
    };
  }, [intervaloMs, ativo, chave]);

  return leitura;
}
