def money(value: float, currency: str = 'BRL', locale: str = 'pt_BR') -> str:
    """
    Formata valor monetário com símbolo correto baseado na moeda
    """
    # Mapear moeda para símbolo
    symbol_map = {
        'BRL': 'R$',
        'USD': '$',
        'EUR': '€'
    }
    
    symbol = symbol_map.get(currency, '$')
    value = float(value or 0.0)
    
    # Formatação baseada no locale
    if locale.startswith('pt'):
        # Formato brasileiro: R$ 1.000,50
        return f"{symbol} {value:,.2f}".replace(',', 'X').replace('.', ',').replace('X', '.')
    elif locale.startswith('en'):
        # Formato americano: $1,000.50
        return f"{symbol}{value:,.2f}"
    else:
        # Formato europeu: €1.000,50
        return f"{symbol} {value:,.2f}".replace(',', 'X').replace('.', ',').replace('X', '.')



