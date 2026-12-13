import type { NomeIcone } from './componentes/Icone';

/** Atalhos da vitrine. Os termos sao os que os pipelines coletam (pipelines/termos.txt). */
export interface Departamento {
  rotulo: string;
  termo: string;
  icone: NomeIcone;
  cor: string;
}

export const DEPARTAMENTOS: Departamento[] = [
  { rotulo: 'Dor e febre', termo: 'dipirona', icone: 'termometro', cor: '#e8f6f1' },
  { rotulo: 'Relaxante muscular', termo: 'dorflex', icone: 'cruz', cor: '#e6f3fb' },
  { rotulo: 'Analgésicos', termo: 'paracetamol', icone: 'comprimido', cor: '#fdf1e4' },
  { rotulo: 'Anti-inflamatórios', termo: 'ibuprofeno', icone: 'capsula', cor: '#f1ecfb' },
  { rotulo: 'Pressão arterial', termo: 'losartana', icone: 'coracao', cor: '#fdeaea' },
  { rotulo: 'Estômago', termo: 'omeprazol', icone: 'escudo', cor: '#eaf4e4' },
  { rotulo: 'Alergia', termo: 'loratadina', icone: 'folha', cor: '#fbf6dd' },
  { rotulo: 'Enxaqueca', termo: 'neosaldina', icone: 'raio', cor: '#e9eefb' },
  { rotulo: 'Soro fisiológico', termo: 'soro fisiologico', icone: 'gota', cor: '#e4f6fa' },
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
  { chamada: 'Compare agora', titulo: 'Dorflex', termo: 'dorflex', icone: 'cruz', fundo: 'linear-gradient(160deg,#0a7d5f,#0f9e7a)' },
  { chamada: 'Dor e febre', titulo: 'Dipirona', termo: 'dipirona', icone: 'termometro', fundo: 'linear-gradient(160deg,#0d6fa8,#1894d6)' },
  { chamada: 'Pressão alta', titulo: 'Losartana', termo: 'losartana', icone: 'coracao', fundo: 'linear-gradient(160deg,#b4412f,#e0664f)' },
  { chamada: 'Enxaqueca', titulo: 'Neosaldina', termo: 'neosaldina', icone: 'raio', fundo: 'linear-gradient(160deg,#5c3fa3,#7d5fd0)' },
  { chamada: 'Estômago', titulo: 'Omeprazol', termo: 'omeprazol', icone: 'escudo', fundo: 'linear-gradient(160deg,#c77a0a,#eba02a)' },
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
