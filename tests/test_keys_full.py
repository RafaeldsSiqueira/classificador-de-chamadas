
import os
from google import genai
import time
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
        print(f"❌ {name}: Chave não encontrada")
        continue
        
    print(f"\n🔑 Testando chave: {name} (...{key[-6:]})")
    
    try:
        client = genai.Client(api_key=key)
        
        # 1. Tenta listar modelos disponíveis
        print("  📜 Modelos suportados pela chave:")
        try:
            found_any = False
            # Listagem básica para validar acesso
            for m in client.models.list():
                # Filtra apenas alguns para não poluir
                if "gemini" in m.name:
                    print(f"     - {m.name}")
                    found_any = True
            
            if not found_any:
                print("     (Nenhum modelo Gemini encontrado nesta lista)")
        except Exception as e:
            print(f"     ⚠️ Aviso ao listar modelos: {e}")

        # 2. Testa geração com modelo padrão
        model_name = 'gemini-2.0-flash'
        print(f"  ⚡ Tentando gerar com '{model_name}': ", end="")
        start_time = time.time()
        
        try:
            response = client.models.generate_content(
                model=model_name,
                contents='Responda apenas com a palavra "OK".'
            )
            
            duration = time.time() - start_time
            if response.text and "OK" in response.text.upper():
                print(f"✅ SUCESSO! (Tempo: {duration:.2f}s)")
            else:
                print(f"⚠️ Resposta inesperada: {response.text}")
                
        except Exception as e:
            if "429" in str(e):
                print(f"⚠️ COTA EXCEDIDA (429)")
            elif "404" in str(e):
                print(f"❌ Modelo não encontrado (404)")
            else:
                print(f"❌ Erro na geração: {e}")

    except Exception as e:
        print(f"❌ Erro fatal com a chave: {e}")
