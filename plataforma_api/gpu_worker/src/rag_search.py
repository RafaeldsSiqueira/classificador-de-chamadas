
import os
import json
import numpy as np
import hashlib
import logging
from sentence_transformers import SentenceTransformer

# Inicializa Modelo Local (Global para evitar reload)
# all-MiniLM-L6-v2: 384 dimensões, rápido, ideal para RAG
print("RAG: Carregando modelo local (all-MiniLM-L6-v2)...")
local_model = SentenceTransformer("all-MiniLM-L6-v2")
print("RAG: Modelo carregado!")

# Paths
CHROMA_DB_PATH = "data/chroma_db"
JSON_FALLBACK_PATH = "data/vector_store.json"
COLLECTION_NAME = "padroes_rag"


class RagSearchEngine:
    def __init__(self, vector_store_path=None):
        """
        Motor RAG com backend ChromaDB persistente.
        Faz fallback automático para JSON legado se o ChromaDB não existir.

        :param vector_store_path: ignorado (mantido por compatibilidade), usa CHROMA_DB_PATH
        """
        self.chroma_client = None
        self.collection = None
        self._fallback_kb = []   # usado apenas no fallback JSON
        self._use_fallback = False
        self.cache_hits = 0
        self.cache_misses = 0

        self._load_kb()

    # ------------------------------------------------------------------
    # Carregamento
    # ------------------------------------------------------------------

    def _load_kb(self):
        """Tenta carregar ChromaDB; se não existir, cai para JSON legado."""
        # Tenta ChromaDB
        if os.path.isdir(CHROMA_DB_PATH):
            try:
                import chromadb
                self.chroma_client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
                self.collection = self.chroma_client.get_or_create_collection(
                    name=COLLECTION_NAME,
                    metadata={"hnsw:space": "cosine"},
                )
                count = self.collection.count()
                print(f"RAG: ChromaDB carregado com {count} padrões na memória.")
                self._use_fallback = False
                return
            except Exception as e:
                logging.warning(f"RAG: Falha ao carregar ChromaDB ({e}). Tentando JSON legado...")

        # Fallback para JSON
        if os.path.exists(JSON_FALLBACK_PATH):
            with open(JSON_FALLBACK_PATH, "r", encoding="utf-8") as f:
                self._fallback_kb = json.load(f)
            print(f"RAG: [LEGADO] JSON carregado com {len(self._fallback_kb)} padrões. "
                  "Execute scripts/migrar_rag_para_chroma.py para migrar.")
            self._use_fallback = True
        else:
            print("RAG: Base vetorial não encontrada. RAG inativo.")
            self._use_fallback = True

    # ------------------------------------------------------------------
    # Embeddings
    # ------------------------------------------------------------------

    def get_embedding(self, text: str):
        """Gera embedding via sentence-transformers (sem cache em disco)."""
        if not text:
            return None
        try:
            self.cache_misses += 1
            return local_model.encode(text).tolist()
        except Exception as e:
            print(f"RAG Embed Error: {e}")
            return None

    # ------------------------------------------------------------------
    # Busca principal
    # ------------------------------------------------------------------

    def search(self, text: str, threshold: float = 0.85):
        """
        Busca o padrão mais similar ao texto fornecido.

        :returns: (match_dict, score) ou (None, score)
        """
        if self._use_fallback:
            return self._search_json(text, threshold)
        return self._search_chroma(text, threshold)

    def _search_chroma(self, text: str, threshold: float):
        """Busca via ChromaDB (HNSW cosine)."""
        if self.collection is None or self.collection.count() == 0:
            return None, 0.0

        query_vec = self.get_embedding(text)
        if not query_vec:
            return None, 0.0

        results = self.collection.query(
            query_embeddings=[query_vec],
            n_results=1,
            include=["documents", "metadatas", "distances"],
        )

        if not results["ids"] or not results["ids"][0]:
            return None, 0.0

        # ChromaDB retorna distância cosine (0=idêntico, 2=oposto)
        # Convertemos para similaridade: score = 1 - (distance / 2)
        distance = results["distances"][0][0]
        score = float(1.0 - distance / 2.0)

        if score >= threshold:
            meta = results["metadatas"][0][0]
            doc = results["documents"][0][0]
            match = {
                "padrao": meta.get("padrao", ""),
                "texto": doc,
                "classificacao": meta.get("classificacao", ""),
                "origem": meta.get("origem", ""),
            }
            return match, score

        return None, score

    def _search_json(self, text: str, threshold: float):
        """Busca linear no JSON legado (brute-force, mantido para compatibilidade)."""
        if not self._fallback_kb:
            return None, 0.0

        query_vec = self.get_embedding(text)
        if not query_vec:
            return None, 0.0

        best_match = None
        best_score = -1.0
        vec_a = np.array(query_vec)
        norm_a = np.linalg.norm(vec_a)

        for item in self._fallback_kb:
            vec_b = np.array(item["embedding"])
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
    test_text = "Sua chamada está sendo encaminhada para a caixa postal"
    try:
        match, score = rag.search(test_text)
        print(f"Match: {match['padrao'] if match else 'None'} (Score: {score:.4f})")
    except Exception as e:
        print(f"Erro no teste: {e}")
