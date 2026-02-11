
import os
from google import genai
from dotenv import load_dotenv

load_dotenv()

print("Teste de Validade das Chaves API do Gemini")
print("-" * 50)

def test_key(key_name):
    api_key = os.getenv(key_name)
    if not api_key:
        print(f"❌ {key_name}: Não configurada/Encontrada")
        return

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model='gemini-2.0-flash',
            contents='Teste de conexão.'
        )
        print(f"✅ {key_name}: Funcionando! (Resposta: {response.text.strip()})")
    except Exception as e:
        print(f"❌ {key_name}: FALHOU. Erro: {e}")
    print("-" * 50)

test_key("GEMINI_API_KEY")
test_key("GEMINI_API_KEY_2")
test_key("GEMINI_API_KEY_3")
