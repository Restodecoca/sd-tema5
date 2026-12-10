"""Pipeline de monitoramento de precos das Drogarias Pacheco (VTEX legado)."""

from pipelines.vtex.coleta import SiteVtex

SITE = SiteVtex(nome="drogariaspacheco", host="www.drogariaspacheco.com.br", porta_padrao=9202)
