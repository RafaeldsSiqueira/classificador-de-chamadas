    def extract_classification_from_rag_match(self, rag_match, transcription=""):
        """
        Extrai classificação específica de um match RAG.
        Analisa o texto do padrão para determinar o tipo específico.
        
        Returns:
            tuple: (classificacao_especifica, confianca_tipo)
        """
        if not rag_match:
            return None, 0.0
        
        texto_padrao = rag_match.get('texto', '').lower()
        
        # Palavras-chave por categoria (prioridade decrescente)
        keywords = {
            "caixa postal": [
                "caixa postal", "voicemail", "voice mail", "correio de voz",
                "deixe seu recado", "deixe o seu recado", "grave seu recado",
                "após o sinal", "após o bip", "after the beep"
            ],
            "atendimento eletrônico": [
                "pressione", "digite", "para falar com", "menu", "opções",
                "aguarde", "transferindo", "ura", "atendimento eletrônico",
                "departamento", "setor"
            ],
            "atendimento humano": [
                "alô", "oi", "bom dia", "boa tarde", "boa noite",
                "quem fala", "quem gostaria", "pois não", "sim",
                "posso ajudar", "em que posso"
            ],
            "anúncio de operadora": [
                "não existe", "inexistente", "fora de área", 
                "não foi possível", "temporariamente", "operadora",
                "número", "desligado", "bloqueado"
            ]
        }
        
        # Conta matches para cada categoria
        scores = {}
        for categoria, palavras in keywords.items():
            score = sum(1 for palavra in palavras if palavra in texto_padrao)
            if score > 0:
                scores[categoria] = score
        
        # Retorna a categoria com mais matches
        if scores:
            melhor_categoria = max(scores, key=scores.get)
            confianca = min(scores[melhor_categoria] / 3.0, 1.0)  # Normaliza para 0-1
            return melhor_categoria, confianca
        
        # Se não encontrou nenhuma palavra-chave, tenta inferir pela transcrição
        if transcription:
            for categoria, palavras in keywords.items():
                if any(palavra in transcription.lower() for palavra in palavras):
                    return categoria, 0.6  # Confiança média
        
        # Fallback: classifica como atendimento eletrônico (mais comum em padrões)
        return "atendimento eletrônico", 0.4
