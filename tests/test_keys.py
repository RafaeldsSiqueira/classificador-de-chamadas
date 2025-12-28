
import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

keys = [
    ("KEY_1", os.getenv("GEMINI_API_KEY")),
    ("KEY_2", os.getenv("GEMINI_API_KEY_2")),
    ("KEY_3", os.getenv("GEMINI_API_KEY_3"))
]

print("Teste de Validade das Chaves API do Gemini")
print("-" * 50)

for name, key in keys:
    if not key:
        print(f"❌ {name}: Não configurada.")
        continue
        
    print(f"Testando {name} (...{key[-6:]})...")
    genai.configure(api_key=key)
    
    try:
        model = genai.GenerativeModel('gemini-1.5-flash')
        response = model.generate_content("Responda apenas 'OK'.")
        print(f"✅ {name}: SUCESSO! Resposta: {response.text.strip()}")
    except Exception as e:
        print(f"❌ {name}: FALHOU. Erro: {e}")
    print("-" * 50)
