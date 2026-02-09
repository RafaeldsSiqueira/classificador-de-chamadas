
import json
import numpy as np
import os
import hashlib
from google import genai
from google.genai import types
from dotenv import load_dotenv
import itertools
import time

# Carrega ambiente
load_dotenv()

# Carrega chaves com rotação
keys = [os.getenv("GEMINI_API_KEY"), os.getenv("GEMINI_API_KEY_2"), os.getenv("GEMINI_API_KEY_3")]
keys = [k for k in keys if k]
key_cycle = itertools.cycle(keys)

# Client global (será atualizado na rotação)
current_client = None
current_key = None

def get_next_client():
    global current_client, current_key
    if not keys:
        return None
    current_key = next(key_cycle)
    try:
        current_client = genai.Client(api_key=current_key)
        return current_client
    except Exception as e:
        print(f"Erro ao configurar client GenAI: {e}")
        return None

# Inicializa primeiro client
if keys:
    get_next_client()

# Cache directory
CACHE_DIR = "cache/embeddings"

class RagSearchEngine:
    def __init__(self, vector_store_path="data/vector_store.json"):
        self.vector_store_path = vector_store_path
        self.kb = []
        self.cache_hits = 0
        self.cache_misses = 0
        self.load_kb()
        
        # Cria diretório de cache se não existir
        os.makedirs(CACHE_DIR, exist_ok=True)

    def load_kb(self):
        if os.path.exists(self.vector_store_path):
            with open(self.vector_store_path, 'r', encoding='utf-8') as f:
                self.kb = json.load(f)
            print(f"RAG: Carregado {len(self.kb)} padrões na memória.")
        else:
            print("RAG: Base vetorial não encontrada. RAG inativo.")

    def _get_cache_path(self, text):
        """Gera path do cache baseado no hash do texto"""
        text_hash = hashlib.md5(text.encode()).hexdigest()
        return os.path.join(CACHE_DIR, f"{text_hash}.json")

    def get_embedding(self, text):
        """Obtém embedding com cache local"""
        global current_client
        if not keys: return None
        
        # Verifica cache primeiro
        cache_path = self._get_cache_path(text)
        if os.path.exists(cache_path):
            try:
                with open(cache_path, 'r') as f:
                    cached = json.load(f)
                self.cache_hits += 1
                return cached['embedding']
            except:
                pass  # Cache corrompido, recalcula
        
        self.cache_misses += 1

        max_retries = len(keys) * 2
        for attempt in range(max_retries):
            try:
                if not current_client:
                    get_next_client()
                    
                # Modelo atualizado (SDK v1+) com MRL para 768 dimensões
                result = current_client.models.embed_content(
                    model="gemini-embedding-001",
                    contents=text,
                    config=types.EmbedContentConfig(output_dimensionality=768)
                )
                
                # Extrai embedding do novo formato de resposta
                if result.embeddings:
                    embedding = result.embeddings[0].values
                else:
                    return None
                
                # Salva no cache
                try:
                    with open(cache_path, 'w') as f:
                        json.dump({
                            'text': text[:100],  # Primeiros 100 chars para referência
                            'embedding': embedding
                        }, f)
                except:
                    pass  # Falha silenciosa no cache
                
                return embedding
            except Exception as e:
                error_msg = str(e)
                if "429" in error_msg or "ResourceExhausted" in error_msg:
                    print(f"⚠️ RAG Search: Cota excedida na chave. Trocando...")
                    get_next_client()
                    time.sleep(1)
                else:
                    print(f"RAG Embed Error: {e}")
                    return None
        return None

    def search(self, text, threshold=0.85):
        if not self.kb:
            return None, 0.0

        query_vec = self.get_embedding(text)
        if not query_vec:
            return None, 0.0
            
        best_match = None
        best_score = -1.0
        
        # Busca linear (Brute force - rápido para N < 10.000)
        vec_a = np.array(query_vec)
        norm_a = np.linalg.norm(vec_a)
        
        for item in self.kb:
            vec_b = np.array(item['embedding'])
            norm_b = np.linalg.norm(vec_b)
            
            if norm_a == 0 or norm_b == 0:
                continue
                
            score = np.dot(vec_a, vec_b) / (norm_a * norm_b)
            
            if score > best_score:
                best_score = score
                best_match = item
                
        if best_score >= threshold:
            return best_match, float(best_score)
            
        return None, float(best_score)

# Teste rápido se rodar direto
if __name__ == "__main__":
    rag = RagSearchEngine()
    # Simula uma frase que não é exata mas é parecida com algum padrão
    test_text = "Sua chamada está sendo encaminhada para a caixa postal 13" 
    try:
        match, score = rag.search(test_text)
        print(f"Match: {match['padrao'] if match else 'None'} (Score: {score:.4f})")
    except Exception as e:
        print(f"Erro no teste: {e}")
