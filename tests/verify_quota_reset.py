
import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

# Pegando a primeira chave disponível
api_key = os.getenv("GEMINI_API_KEY")

print(f"Testando Cota de API com modelo 'gemini-2.5-flash'...")
genai.configure(api_key=api_key)

try:
    model = genai.GenerativeModel('gemini-2.5-flash')
    response = model.generate_content("Responda apenas 'COTA OK'.")
    print(f"✅ Resultado: {response.text.strip()}")
except Exception as e:
    print(f"❌ Erro ao testar cota: {e}")
