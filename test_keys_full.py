
import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

keys = [
    ("KEY_1", os.getenv("GEMINI_API_KEY")),
    ("KEY_2", os.getenv("GEMINI_API_KEY_2")),
    ("KEY_3", os.getenv("GEMINI_API_KEY_3"))
]

print("🔍 Teste Extensivo de Modelos Disponíveis")
print("=" * 60)

for name, key in keys:
    if not key:
        continue
        
    print(f"\n🔑 Testando chave: {name} (...{key[-6:]})")
    genai.configure(api_key=key)
    
    # 1. Tenta listar modelos disponíveis
    print("  📜 Modelos suportados pela chave:")
    try:
        found_any = False
        for m in genai.list_models():
            if 'generateContent' in m.supported_generation_methods:
                print(f"     - {m.name}")
                found_any = True
        if not found_any:
            print("     (Nenhum modelo de geração encontrado)")
    except Exception as e:
        print(f"     ❌ Erro ao listar: {e}")
        continue

    # 2. Testa geração com modelos comuns
    models_to_test = ['gemini-pro', 'gemini-1.5-flash', 'gemini-1.5-pro-latest']
    
    for model_name in models_to_test:
        print(f"  ⚡ Tentando gerar com '{model_name}': ", end="")
        try:
            model = genai.GenerativeModel(model_name)
            response = model.generate_content("Oi")
            print(f"✅ OK")
        except Exception as e:
            if "429" in str(e):
                print(f"⚠️ COTA (429)")
            elif "404" in str(e):
                print(f"❌ Não encontrado (404)")
            else:
                print(f"❌ Erro: {str(e)[:50]}...")
