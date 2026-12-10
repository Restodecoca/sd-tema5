"""Pipeline de monitoramento de precos da Pague Menos (VTEX)."""

from pipelines.vtex.coleta import SiteVtex

SITE = SiteVtex(nome="paguemenos", host="www.paguemenos.com.br", porta_padrao=9200)
