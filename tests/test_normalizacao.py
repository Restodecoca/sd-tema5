from sd_tema5.normalizacao import normalizar


def test_normaliza_maiusculas_e_acentos() -> None:
    assert normalizar("AÇÚCAR Refinado") == "acucar refinado"


def test_remove_espacos_extras() -> None:
    assert normalizar("  Arroz   Tipo 1  ") == "arroz tipo 1"


def test_texto_vazio_permanece_vazio() -> None:
    assert normalizar("   ") == ""


def test_preserva_numeros_e_hifen() -> None:
    assert normalizar("Dipirona 500mg - 20 comprimidos") == "dipirona 500mg - 20 comprimidos"
