/** Telas do site. A busca fica em ?q= e as telas tecnicas no #, para links e o botao voltar funcionarem. */
export type Tela =
  | { tipo: 'inicio' }
  | { tipo: 'busca'; termo: string }
  | { tipo: 'servicos' }
  | { tipo: 'registros' };

export type Navegar = (tela: Tela) => void;

export function telaDaUrl(local: Location = window.location): Tela {
  const marca = local.hash.slice(1);
  if (marca === 'servicos' || marca === 'registros') return { tipo: marca };
  const termo = new URLSearchParams(local.search).get('q')?.trim();
  if (termo) return { tipo: 'busca', termo };
  return { tipo: 'inicio' };
}

export function urlDaTela(tela: Tela): string {
  const url = new URL(window.location.href);
  url.hash = '';
  url.search = '';
  if (tela.tipo === 'busca') url.searchParams.set('q', tela.termo);
  if (tela.tipo === 'servicos' || tela.tipo === 'registros') url.hash = tela.tipo;
  return url.toString();
}
