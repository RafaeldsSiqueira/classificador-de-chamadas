
from classifier import CallClassifier

def test_normalization():
    c = CallClassifier()
    
    test_cases = [
        # Casos da IA com prefixo
        {"classificacao": "IA: LINHA PRESA", "esperado": "cliente mudo"},
        {"classificacao": "IA: FALHA_SINAL", "esperado": "ligação muda"},
        {"classificacao": "IA: ATENDIMENTO_MAQUINA", "esperado": "atendimento de maquina"},
        {"classificacao": "IA: HUMANO", "esperado": "atendimento humano"},
        {"classificacao": "IA: ANUNCIO_OPERADORA", "esperado": "anúncio_da_operadora"},
        
        # Casos diretos do código (Uppercased)
        {"classificacao": "LIGAÇÃO MUDA", "esperado": "ligação muda"},
        {"classificacao": "FALHA DE SINAL / REJEIÇÃO", "esperado": "ligação muda"},
        {"classificacao": "CLIENTE MUDO / DELAY", "esperado": "cliente mudo"},
        {"classificacao": "ATENDIMENTO DE PADRÃO CONHECIDO", "esperado": "atendimento de padrão conhecido"},
        
        # Casos Edge
        {"classificacao": "IA: OUTRO", "transcricao": "deixe seu recado", "esperado": "atendimento de maquina"}, # Regra de fallback por texto
        {"classificacao": "IA: OUTRO", "transcricao": "", "esperado": "ligação muda"}, # Regra de fallback vazio
    ]
    
    print(f"{'INPUT':<40} | {'OUTPUT':<30} | {'STATUS'}")
    print("-" * 80)
    
    failures = 0
    for case in test_cases:
        inp = {"classificacao": case["classificacao"], "transcricao": case.get("transcricao", ""), "detalhes": ""}
        out = c.normalize_result(inp)
        res = out["classificacao"]
        
        status = "✅ OK" if res == case["esperado"] else f"❌ FALHA (Esperado: {case['esperado']})"
        if res != case["esperado"]: failures += 1
        
        print(f"{case['classificacao']:<40} | {res:<30} | {status}")
        
    print("-" * 80)
    if failures == 0:
        print("Toda a normalização está funcionando 100%!")
    else:
        print(f"{failures} casos falharam na normalização.")

if __name__ == "__main__":
    try:
        test_normalization()
    except Exception as e:
        print(f"Erro no teste: {e}")
