"""
Padrões de mensagens de operadoras brasileiras
Baseado em regulamentações da ANATEL e padrões de mercado
"""

PADROES_OPERADORAS = {
    # Mensagens de número inexistente/desligado
    "numero_inexistente": [
        "o número que você discou não existe",
        "número inexistente",
        "número não existe",
        "this number does not exist",
        "número fora de serviço",
        "telefone desligado",
        "número desativado",
    ],
    
    # Mensagens de fora de área/cobertura
    "fora_de_area": [
        "fora da área de cobertura",
        "fora de área",
        "não está disponível no momento",
        "indisponível no momento",
        "temporariamente fora de serviço",
        "sem cobertura",
        "na área de cobertura",  # transcrição comum do Whisper
    ],
    
    # Mensagens de ocupado
    "ocupado": [
        "a pessoa não pode atender",
        "não pode atender no momento",
        "está em outra chamada",
        "linha ocupada",
    ],
    
    # Mensagens de tente mais tarde
    "tente_mais_tarde": [
        "por favor tente mais tarde",
        "tente mais tarde",
        "tente novamente mais tarde",
        "ligue novamente mais tarde",
    ],
    
    # Mensagens de caixa postal / voicemail
    "voicemail": [
        "sua ligação foi encaminhada",
        "ligação foi encaminhada",
        "encaminhada ao voice mail",
        "encaminhada ao voicemail",
        "encaminhada ao correio de voz",
        "encaminhada a caixa postal",
        "deixe seu recado",
        "deixe sua mensagem",
        "grave seu recado",
        "após o sinal",
        "após o bip",
    ],
    
    # Mensagens de operadoras específicas
    "operadora_vivo": [
        "você ligou para vivo",
        "bem-vindo a vivo",
    ],
    
    "operadora_claro": [
        "você ligou para claro",
        "bem-vindo a claro",
    ],
    
    "operadora_tim": [
        "obrigado por ligar para tim",
        "você ligou para tim",
        "bem-vindo a tim",
    ],
    
    "operadora_oi": [
        "você ligou para oi",
        "bem-vindo a oi",
    ],
    
    # URAs comuns
    "ura_atendimento": [
        "pressione 1",
        "digite 1",
        "para falar com",
        "menu de opções",
        "aguarde para ser transferido",
        "você será transferido",
    ],
}

# Mapeamento de padrões para classificações
CLASSIFICACAO_POR_PADRAO = {
    "numero_inexistente": "anúncio da operadora",
    "fora_de_area": "anúncio da operadora",
    "ocupado": "atendimento de maquina",
    "tente_mais_tarde": "anúncio da operadora",
    "voicemail": "atendimento de maquina",  # Será "padrão conhecido" se via RAG
    "operadora_vivo": "atendimento de maquina",
    "operadora_claro": "atendimento de maquina",
    "operadora_tim": "atendimento de maquina",
    "operadora_oi": "atendimento de maquina",
    "ura_atendimento": "atendimento de maquina",
}

def detectar_padrao_operadora(transcricao):
    """
    Detecta se a transcrição corresponde a algum padrão conhecido de operadora.
    
    Returns:
        tuple: (tipo_padrao, classificacao) ou (None, None) se não detectado
    """
    if not transcricao:
        return None, None
    
    transcricao_lower = transcricao.lower()
    
    for tipo_padrao, frases in PADROES_OPERADORAS.items():
        for frase in frases:
            if frase in transcricao_lower:
                classificacao = CLASSIFICACAO_POR_PADRAO.get(tipo_padrao, "atendimento de maquina")
                return tipo_padrao, classificacao
    
    return None, None
