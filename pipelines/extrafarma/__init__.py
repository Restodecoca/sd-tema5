"""Pipeline de monitoramento de precos da Extrafarma (VTEX)."""

from pipelines.vtex.coleta import SiteVtex

SITE = SiteVtex(nome="extrafarma", host="www.extrafarma.com.br", porta_padrao=9201)
