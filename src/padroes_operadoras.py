"""
Padrões de mensagens de operadoras brasileiras
Baseado em regulamentações da ANATEL e padrões de mercado
ATUALIZADO v3.1: Expandido com 20+ novos padrões
"""

PADROES_OPERADORAS = {
    # Mensagens de número inexistente/desligado
    # (Geralmente precedidas pelos tons SIT "Ti-To-Ta")
    "numero_inexistente": [
        "o número que você discou não existe",
        "este número de telefone não existe",
        "o número discado está incorreto",
        "não foi possível completar sua chamada",
        "informamos que o número chamado mudou",
        "este telefone não recebe chamadas ou não existe",
        "número inexistente",
        "número não existe",
        "this number does not exist",
        "número fora de serviço",
        "telefone desligado",
        "número desativado",
        "verifique o número discado",
        "verifique o número e tente novamente",
        "temporariamente fora de serviço",
        "atenção este número encontra-se",
    ],
    
    # Bloqueios e Restrições (Administrativo/Financeiro)
    # A chamada é rejeitada pela operadora ANTES de tocar no destino
    "bloqueio_restricao": [
        "este telefone está temporariamente programado para não receber chamadas",
        "este telefone encontra-se bloqueado",
        "chamada não autorizada",
        "seus créditos terminaram",
        "o saldo é insuficiente",
        "saldo insuficiente",
        "a validade dos seus créditos expirou",
        "faça uma recarga",
        "créditos expirou",
        "bloqueado para este tipo de chamada",
    ],
    
    # Falha de Rede ou Congestionamento
    # Erro sistêmico, não gera caixa postal
    "falha_rede": [
        "todas as linhas estão ocupadas",
        "a rede está ocupada",
        "no momento não é possível completar",
        "serviço indisponível no momento",
        "circuito não disponível",
        "tente novamente mais tarde",
        "sistema temporariamente indisponível",
        "aguarde e tente novamente",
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
    # ATUALIZADO v3.1: Expandido com 35+ padrões reais de operadoras brasileiras
    "voicemail": [
        # Padrões de encaminhamento
        "sua chamada está sendo encaminhada para a caixa postal",
        "sua chamada está sendo encaminhada para a caixa de mensagens",
        "sua chamada será encaminhada para a caixa postal",
        "sua chamada foi encaminhada",
        "sua ligação foi encaminhada",
        "ligação foi encaminhada",
        "encaminhada ao voice mail",
        "encaminhada ao voicemail",
        "encaminhada ao correio de voz",
        "encaminhada a caixa postal",
        "encaminhada para o sistema de gravação",
        
        # Padrões de "deixe recado"
        "deixe seu recado após o sinal",
        "deixe seu recado após o bip",
        "deixe seu recado",
        "deixe sua mensagem após o sinal",
        "deixe sua mensagem",
        "deixe um recado",
        "grave seu recado após o sinal",
        "grave seu recado",
        "grave sua mensagem",
        
        # Padrões informativos
        "a pessoa para quem você ligou não pode atender",
        "a pessoa que você ligou não está disponível",
        "o número chamado não atende",
        "o número discado não pode atender no momento",
        "o telefone está fora da área de cobertura ou desligado",
        "este telefone encontra-se desligado ou fora da área",
        "não é possível atender agora",
        "nenhum atendente está disponível",
        "o assinante chamado possui o serviço de caixa postal",
        "o assinante não pode atender",
        
        # Padrões de operadoras específicas
        "vivo recado",
        "claro recado",
        "caixa postal tim",
        "oi deixe seu recado",
        "correio de voz",
        
        # Saudações de caixa postal
        "bem-vindo à caixa postal",
        "bem-vindo ao serviço de mensagens",
        "caixa de mensagens",
        "você ligou para a caixa postal",
        "você ligou para o correio de voz",
        
        # Instruções de gravação
        "após o sinal",
        "após o bip",
        "aguarde o sinal e grave",
        "inicie a gravação após o bip",
        "para deixar um recado aguarde o sinal",
        "a cobrança terá início após o sinal",
        "estará sujeita a cobrança após o sinal",
        
        # Caixa cheia
        "a caixa postal está cheia",
        "a caixa de mensagens está cheia",
        "não pode receber novas mensagens",
        
        # Número ocupado com caixa postal
        "está ocupado deixe seu recado",
        "está em outra ligação deixe seu recado",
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
# ATUALIZADO v3.1: Novas categorias adicionadas
CLASSIFICACAO_POR_PADRAO = {
    # Anúncios de Operadora (antes do 200 OK)
    "numero_inexistente": "ANÚNCIO DE OPERADORA",
    "bloqueio_restricao": "ANÚNCIO DE OPERADORA",  # NOVO
    "falha_rede": "ANÚNCIO DE OPERADORA",  # NOVO
    "fora_de_area": "ANÚNCIO DE OPERADORA",
    "tente_mais_tarde": "ANÚNCIO DE OPERADORA",
    # Atendimento de Máquina (após 200 OK)
    "ocupado": "ATENDIMENTO DE MÁQUINA",
    "voicemail": "ATENDIMENTO DE MÁQUINA",  # Será "padrão conhecido" se via RAG
    "operadora_vivo": "ATENDIMENTO DE MÁQUINA",
    "operadora_claro": "ATENDIMENTO DE MÁQUINA",
    "operadora_tim": "ATENDIMENTO DE MÁQUINA",
    "operadora_oi": "ATENDIMENTO DE MÁQUINA",
    "ura_atendimento": "ATENDIMENTO DE MÁQUINA",
}

# ─────────────────────────────────────────────────────────────────────────────
# FONTE ÚNICA DE VERDADE: Triggers de Anúncio de Operadora
#
# Usada em DOIS pontos do classifier.py:
#   1. self.triggers["ANÚNCIO DE OPERADORA"]  → classificação heurística direta
#   2. FRASES_OPERADORA no Fator F3b          → veto sobre match RAG de voicemail
#
# Para adicionar um novo padrão de operadora, basta incluir aqui.
# A sincronização é automática nos dois pontos via import.
# ─────────────────────────────────────────────────────────────────────────────
TRIGGERS_ANUNCIO_OPERADORA = [
    # ── Número inexistente / incorreto ──────────────────────────────────────
    "não foi possível completar",
    "nao foi possivel completar",
    "número que você discou não existe",
    "este número de telefone não existe",
    "número de telefone não existe",
    "o número discado está incorreto",
    "não foi possível completar sua chamada",
    "número chamado mudou",
    "este telefone não recebe chamadas",
    "número inexistente",
    "numero inexistente",
    "número não existe",
    "numero nao existe",
    "este número não existe",
    "número fora de serviço",
    "numero fora de servico",
    "telefone desligado",
    "número desativado",
    "numero desativado",
    "verifique o número",
    "verifique o número discado",
    "verifique o número e tente novamente",
    "temporariamente fora de serviço",
    "temporariamente fora de servico",
    "atenção este número encontra-se",

    # ── Bloqueio / Restrição financeira ─────────────────────────────────────
    "temporariamente programado para não receber",
    "encontra-se bloqueado",
    "chamada não autorizada",
    "chamada terminada",
    "seus créditos terminaram",
    "saldo insuficiente",
    "o saldo é insuficiente",
    "validade dos seus créditos expirou",
    "faça uma recarga",
    "bloqueado para este tipo de chamada",

    # ── Falha de rede / Congestionamento ────────────────────────────────────
    "todas as linhas estão ocupadas",
    "a rede está ocupada",
    "no momento não é possível completar",
    "serviço indisponível no momento",
    "circuito não disponível",
    "sistema temporariamente indisponível",
    "aguarde e tente novamente",

    # ── Fora de área / Sem cobertura ────────────────────────────────────────
    "fora da área de cobertura",
    "fora de área",
    "fora de area",
    "indisponível no momento",
    "temporariamente indisponível",
    "sem cobertura",

    # ── Tente mais tarde ────────────────────────────────────────────────────
    "tente mais tarde",
    "tente novamente mais tarde",
    "ligue novamente mais tarde",
    "por favor tente mais tarde",

    # ── Assinante / Celular ─────────────────────────────────────────────────
    "assinante desligado",
    "assinante fora",
    "número inválido",
    "celular desligado",
    "não pode atender",

    # ── Frases ambíguas usadas apenas por operadoras (nunca por humanos) ────
    "aguarde enquanto",
    "o número que você",
    "o numero que voce",
    "fora de serviço",
    "fora de servico",
]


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
                classificacao = CLASSIFICACAO_POR_PADRAO.get(tipo_padrao, "ATENDIMENTO DE MÁQUINA")
                return tipo_padrao, classificacao
    
    return None, None
