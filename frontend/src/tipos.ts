// Formatos das respostas do backend (ver backend/README.md).

export type Situacao =
  | 'sucesso'
  | 'timeout'
  | 'erro_conexao'
  | 'erro_http'
  | 'recusada'
  | 'resposta_invalida'
  | 'circuito_aberto';

export type Circuito = 'fechado' | 'aberto' | 'meio_aberto';

export interface SituacaoServico {
  servico: string;
  farmacia: string;
  status: 'sucesso' | 'erro';
  situacao: Situacao;
  erro: string | null;
  tempo_ms: number;
  tentativas: number;
  circuito: Circuito;
  total: number;
}

export interface Oferta {
  servico: string;
  farmacia: string;
  sku: string;
  nome: string;
  preco: number | null;
  disponivel: boolean;
  url: string;
  coletado_em: string | null;
}

export interface Produto {
  gtin: string | null;
  nome: string;
  marca: string | null;
  /** Foto do produto em alguma das lojas (ausente em servicos antigos). */
  imagem?: string | null;
  menor_preco: number | null;
  economia: number;
  ofertas: Oferta[];
}

export type StatusBusca = 'completo' | 'parcial' | 'indisponivel';

export interface RespostaBusca {
  status: StatusBusca;
  consulta: string;
  requisicao: string;
  tempo_ms: number;
  servicos: SituacaoServico[];
  total: number;
  produtos: Produto[];
}

export interface EstadoServico {
  servico: string;
  farmacia: string;
  url: string;
  circuito: Circuito;
  falhas_seguidas: number;
  nova_tentativa_em_s: number | null;
  consultas: number;
  sucessos: number;
  falhas: number;
  timeouts: number;
  novas_tentativas: number;
  bloqueadas_pelo_circuito: number;
  disponibilidade_pct: number | null;
  tempo_medio_ms: number | null;
  ultima_situacao: string | null;
  ultima_em: string | null;
}

export interface Politica {
  timeout_s: number;
  tentativas: number;
  intervalo_s: number;
  limite_falhas: number;
  tempo_aberto_s: number;
}

export interface RespostaServicos {
  politica: Politica;
  servicos: EstadoServico[];
}

export interface Tentativa {
  numero: number;
  situacao: Situacao;
  tempo_ms: number;
  detalhe: string | null;
}

export interface EventoConsulta {
  tipo: 'consulta';
  momento: string;
  requisicao: string;
  servico: string;
  termo: string;
  situacao: Situacao;
  tempo_ms: number;
  tentativas: Tentativa[];
  circuito: Circuito;
}

export interface EventoCircuito {
  tipo: 'circuito';
  momento: string;
  servico: string;
  de: Circuito;
  para: Circuito;
  motivo: string;
}

export type Evento = EventoConsulta | EventoCircuito;

export type ModoFalha = 'normal' | 'atraso' | 'indisponivel' | 'intermitente';

export interface FalhaSimulada {
  modo: ModoFalha;
  atraso_ms: number;
  falhas_restantes: number;
  expira_em_s: number | null;
}

export interface PedidoFalha {
  modo: ModoFalha;
  atraso_ms?: number;
  falhas?: number;
  duracao_s?: number;
}
