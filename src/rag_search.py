import json
import numpy as np
import os
import hashlib
from sentence_transformers import SentenceTransformer
import time

# Cache directory
CACHE_DIR = "cache/embeddings"

class RagSearchEngine:
    def __init__(self, vector_store_path="data/vector_store.json"):
        self.vector_store_path = vector_store_path
        self.kb = []
        self.cache_hits = 0
        self.cache_misses = 0
        self.model = None
        self.load_kb()
        
        os.makedirs(CACHE_DIR, exist_ok=True)
        
    def _init_model(self):
        """Lazy load do modelo local (384-D)"""
        if self.model is None:
            print("RAG: Carregando modelo local all-MiniLM-L6-v2...")
            self.model = SentenceTransformer("all-MiniLM-L6-v2")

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
        """Obtém embedding com modelo local"""
        if not text: return None
        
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
        
        # Usa o modelo SentenceTransformer local
        self._init_model()
        try:
            # Gera embedding (numpy array) e converte para lista
            embedding_np = self.model.encode(text)
            embedding = [float(x) for x in embedding_np]
            
            # Salva no cache
            try:
                with open(cache_path, 'w') as f:
                    json.dump({
                        'text': text[:100],
                        'embedding': embedding,
                        'model': 'all-MiniLM-L6-v2' # Registra modelo no cache
                    }, f)
            except:
                pass
            
            return embedding

        except Exception as e:
            print(f"RAG Embed Error (Modelo Local falhou): {e}")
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
    test_text = "Sua chamada está sendo encaminhada para a caixa postal 13" 
    try:
        match, score = rag.search(test_text)
        print(f"Match: {match['padrao'] if match else 'None'} (Score: {score:.4f})")
    except Exception as e:
        print(f"Erro: {e}")
