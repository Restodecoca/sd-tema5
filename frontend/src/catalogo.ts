import type { NomeIcone } from './componentes/Icone';

/** Atalhos da vitrine. Os termos sao os que os pipelines coletam (pipelines/termos.txt). */
export interface Departamento {
  rotulo: string;
  termo: string;
  icone: NomeIcone;
  cor: string;
}

export const DEPARTAMENTOS: Departamento[] = [
  { rotulo: 'Dor e febre', termo: 'dipirona', icone: 'termometro', cor: '#ffffff' },
  { rotulo: 'Relaxante muscular', termo: 'dorflex', icone: 'cruz', cor: '#ffffff' },
  { rotulo: 'Analgésicos', termo: 'paracetamol', icone: 'comprimido', cor: '#ffffff' },
  { rotulo: 'Anti-inflamatórios', termo: 'ibuprofeno', icone: 'capsula', cor: '#ffffff' },
  { rotulo: 'Pressão arterial', termo: 'losartana', icone: 'coracao', cor: '#ffffff' },
  { rotulo: 'Estômago', termo: 'omeprazol', icone: 'escudo', cor: '#ffffff' },
  { rotulo: 'Alergia', termo: 'loratadina', icone: 'folha', cor: '#ffffff' },
  { rotulo: 'Enxaqueca', termo: 'neosaldina', icone: 'raio', cor: '#ffffff' },
  { rotulo: 'Soro fisiológico', termo: 'soro fisiologico', icone: 'gota', cor: '#ffffff' },
];

export interface Destaque {
  chamada: string;
  titulo: string;
  termo: string;
  fundo: string;
  icone: NomeIcone;
}

/** Cartazes do topo da pagina inicial. */
export const DESTAQUES: Destaque[] = [
  { chamada: 'Compare agora', titulo: 'Dorflex', termo: 'dorflex', icone: 'cruz', fundo: 'linear-gradient(160deg,#662e8d,#8f55b8)' },
  { chamada: 'Dor e febre', titulo: 'Dipirona', termo: 'dipirona', icone: 'termometro', fundo: 'linear-gradient(160deg,#0083c3,#36c0fa)' },
  { chamada: 'Pressão alta', titulo: 'Losartana', termo: 'losartana', icone: 'coracao', fundo: 'linear-gradient(160deg,#3d1259,#662e8d)' },
  { chamada: 'Enxaqueca', titulo: 'Neosaldina', termo: 'neosaldina', icone: 'raio', fundo: 'linear-gradient(160deg,#0068a8,#0083c3)' },
  { chamada: 'Estômago', titulo: 'Omeprazol', termo: 'omeprazol', icone: 'escudo', fundo: 'linear-gradient(160deg,#f05a22,#ff8a3d)' },
];

export interface Prateleira {
  chamada: string;
  titulo: string;
  termo: string;
}

export const PRATELEIRAS: Prateleira[] = [
  { chamada: 'Aproveite as', titulo: 'Maiores Economias em Dorflex!', termo: 'dorflex' },
  { chamada: 'Aproveite', titulo: 'Dor e Febre: Compare a Dipirona', termo: 'dipirona' },
  { chamada: 'Cuide da sua', titulo: 'Pressão Arterial', termo: 'losartana' },
];
