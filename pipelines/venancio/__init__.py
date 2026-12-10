"""Pipeline de monitoramento de precos da Drogaria Venancio (VTEX)."""

from pipelines.vtex.coleta import SiteVtex

SITE = SiteVtex(nome="venancio", host="www.drogariavenancio.com.br", porta_padrao=9203)
