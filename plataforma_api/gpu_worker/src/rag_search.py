import os
import json
import time
import hashlib
import logging
import threading
import numpy as np
from typing import Optional, Tuple, List, Dict, Any
from functools import lru_cache
from collections import OrderedDict

logger = logging.getLogger(__name__)

CHROMA_DB_PATH = "data/chroma_db"
JSON_FALLBACK_PATH = "data/vector_store.json"
COLLECTION_NAME = "padroes_rag"

CACHE_MAX_SIZE = 512
CACHE_TTL_SECONDS = 3600


class SemanticChunker:
    """
    Estratégia de particionamento semântico para documentos de áudio/transcrição.

    Em vez de chunks fixos por caractere, usa janelas deslizantes com sobreposição
    contextual e preservação de sentenças para embeddings mais coesos.
    """

    SENTENCE_SEPARATORS = [". ", "! ", "? ", "\n", "; ", ", "]

    def __init__(
        self,
        chunk_size: int = 256,
        chunk_overlap: int = 64,
        min_chunk_length: int = 20,
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.min_chunk_length = min_chunk_length

    def _split_sentences(self, text: str) -> List[str]:
        sentences = [text]
        for sep in self.SENTENCE_SEPARATORS:
            new_sentences = []
            for s in sentences:
                parts = s.split(sep)
                for i, part in enumerate(parts):
                    cleaned = part.strip()
                    if cleaned:
                        new_sentences.append(cleaned + (sep if i < len(parts) - 1 else ""))
            sentences = new_sentences
        return [s.strip() for s in sentences if s.strip()]

    def chunk(self, text: str, metadata: Optional[Dict] = None) -> List[Dict[str, Any]]:
        if not text or len(text.strip()) < self.min_chunk_length:
            return [{"text": text.strip(), "chunk_index": 0, "total_chunks": 1, **(metadata or {})}]

        sentences = self._split_sentences(text)
        chunks = []
        current_chunk = []
        current_len = 0
        chunk_index = 0

        for sent in sentences:
            sent_len = len(sent)

            if current_len + sent_len > self.chunk_size and current_chunk:
                chunk_text = " ".join(current_chunk).strip()
                if len(chunk_text) >= self.min_chunk_length:
                    chunks.append({
                        "text": chunk_text,
                        "chunk_index": chunk_index,
                        **(metadata or {})
                    })
                    chunk_index += 1

                overlap_words = " ".join(current_chunk).split()
                overlap_text = " ".join(overlap_words[-self.chunk_overlap // 4:])
                current_chunk = [overlap_text] if overlap_text else []
                current_len = len(overlap_text)

            current_chunk.append(sent)
            current_len += sent_len

        if current_chunk:
            chunk_text = " ".join(current_chunk).strip()
            if len(chunk_text) >= self.min_chunk_length:
                chunks.append({
                    "text": chunk_text,
                    "chunk_index": chunk_index,
                    **(metadata or {})
                })

        total = len(chunks)
        for c in chunks:
            c["total_chunks"] = total

        return chunks if chunks else [{"text": text.strip(), "chunk_index": 0, "total_chunks": 1, **(metadata or {})}]

    def build_rich_representation(self, text: str, padrao: str = "", classificacao: str = "") -> str:
        """
        Constrói uma representação semântica enriquecida para melhor embedding.
        Prefixos contextuais aumentam a precisão da busca vetorial.
        """
        parts = []
        if classificacao:
            parts.append(f"[{classificacao.upper()}]")
        if padrao:
            parts.append(f"Padrão: {padrao}.")
        if text:
            normalized = text.strip()
            normalized = " ".join(normalized.split())
            parts.append(normalized)
        return " ".join(parts)


class LRUCache:
    """
    Cache LRU com TTL para consultas de embedding e busca.
    Thread-safe para uso em ambiente de múltiplos workers.
    """

    def __init__(self, max_size: int = CACHE_MAX_SIZE, ttl: int = CACHE_TTL_SECONDS):
        self.max_size = max_size
        self.ttl = ttl
        self._cache: OrderedDict = OrderedDict()
        self._timestamps: Dict[str, float] = {}
        self._lock = threading.RLock()
        self.hits = 0
        self.misses = 0

    def _make_key(self, text: str, prefix: str = "") -> str:
        raw = f"{prefix}:{text}"
        return hashlib.md5(raw.encode("utf-8")).hexdigest()

    def get(self, text: str, prefix: str = "") -> Optional[Any]:
        key = self._make_key(text, prefix)
        with self._lock:
            if key not in self._cache:
                self.misses += 1
                return None
            if time.time() - self._timestamps[key] > self.ttl:
                del self._cache[key]
                del self._timestamps[key]
                self.misses += 1
                return None
            self._cache.move_to_end(key)
            self.hits += 1
            return self._cache[key]

    def set(self, text: str, value: Any, prefix: str = "") -> None:
        key = self._make_key(text, prefix)
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
            else:
                if len(self._cache) >= self.max_size:
                    oldest_key, _ = self._cache.popitem(last=False)
                    self._timestamps.pop(oldest_key, None)
                self._cache[key] = value
            self._timestamps[key] = time.time()

    def stats(self) -> Dict[str, Any]:
        total = self.hits + self.misses
        hit_rate = (self.hits / total * 100) if total > 0 else 0.0
        return {
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate_pct": round(hit_rate, 2),
            "cached_items": len(self._cache),
            "max_size": self.max_size,
            "ttl_seconds": self.ttl,
        }

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()
            self._timestamps.clear()
            self.hits = 0
            self.misses = 0


_embedding_cache = LRUCache(max_size=CACHE_MAX_SIZE, ttl=CACHE_TTL_SECONDS)
_query_cache = LRUCache(max_size=256, ttl=600)

_model_lock = threading.Lock()
_local_model = None


def _get_model():
    global _local_model
    if _local_model is None:
        with _model_lock:
            if _local_model is None:
                from sentence_transformers import SentenceTransformer
                logger.info("RAG: Carregando modelo paraphrase-multilingual-MiniLM-L12-v2...")
                _local_model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
                logger.info("RAG: Modelo multilingual carregado (384d, suporte PT-BR nativo).")
    return _local_model


class RagSearchEngine:
    """
    Motor RAG otimizado com:
    - Chunking semântico (SemanticChunker)
    - Cache LRU com TTL para embeddings e queries
    - Backend ChromaDB com HNSW cosine
    - Busca híbrida (dense + metadata filtering)
    - Fallback automático para JSON legado
    """

    def __init__(self, vector_store_path=None):
        self.chroma_client = None
        self.collection = None
        self._fallback_kb: List[Dict] = []
        self._use_fallback = False
        self.chunker = SemanticChunker(chunk_size=256, chunk_overlap=64, min_chunk_length=20)
        self._load_kb()

    def _load_kb(self):
        if os.path.isdir(CHROMA_DB_PATH):
            try:
                import chromadb
                self.chroma_client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
                self.collection = self.chroma_client.get_or_create_collection(
                    name=COLLECTION_NAME,
                    metadata={
                        "hnsw:space": "cosine",
                        "hnsw:construction_ef": 200,
                        "hnsw:M": 32,
                    },
                )
                count = self.collection.count()
                logger.info(f"RAG: ChromaDB carregado com {count} entradas (HNSW ef=200, M=32).")
                self._use_fallback = False
                return
            except Exception as e:
                logger.warning(f"RAG: ChromaDB indisponível ({e}). Usando JSON legado.")

        if os.path.exists(JSON_FALLBACK_PATH):
            with open(JSON_FALLBACK_PATH, "r", encoding="utf-8") as f:
                self._fallback_kb = json.load(f)
            logger.info(f"RAG: [LEGADO] JSON com {len(self._fallback_kb)} padrões. Migre via scripts/migrar_rag_para_chroma.py")
            self._use_fallback = True
        else:
            logger.warning("RAG: Base vetorial não encontrada. RAG inativo.")
            self._use_fallback = True

    def get_embedding(self, text: str) -> Optional[List[float]]:
        if not text or not text.strip():
            return None

        cached = _embedding_cache.get(text, prefix="emb")
        if cached is not None:
            return cached

        try:
            model = _get_model()
            vec = model.encode(text, normalize_embeddings=True).tolist()
            _embedding_cache.set(text, vec, prefix="emb")
            return vec
        except Exception as e:
            logger.error(f"RAG: Erro ao gerar embedding: {e}")
            return None

    def get_embeddings_batch(self, texts: List[str]) -> List[Optional[List[float]]]:
        """Gera embeddings em batch para maior eficiência (evita overhead por texto)."""
        results = [None] * len(texts)
        to_encode_idx = []
        to_encode_texts = []

        for i, text in enumerate(texts):
            cached = _embedding_cache.get(text, prefix="emb")
            if cached is not None:
                results[i] = cached
            else:
                to_encode_idx.append(i)
                to_encode_texts.append(text)

        if to_encode_texts:
            try:
                model = _get_model()
                vecs = model.encode(to_encode_texts, normalize_embeddings=True, batch_size=32).tolist()
                for idx, vec, text in zip(to_encode_idx, vecs, to_encode_texts):
                    results[idx] = vec
                    _embedding_cache.set(text, vec, prefix="emb")
            except Exception as e:
                logger.error(f"RAG: Erro no batch encoding: {e}")

        return results

    def search(self, text: str, threshold: float = 0.82, n_results: int = 3) -> Tuple[Optional[Dict], float]:
        """
        Busca semântica com cache de query.

        Estratégia:
        1. Verifica cache de query (resultado completo em cache por 10 min)
        2. Gera representação enriquecida para busca
        3. Busca no ChromaDB com HNSW otimizado
        4. Re-ranking por score + metadados

        :returns: (match_dict, score) ou (None, score)
        """
        if not text or not text.strip():
            return None, 0.0

        cache_key = f"{text[:200]}|thr={threshold}"
        cached_result = _query_cache.get(cache_key, prefix="qry")
        if cached_result is not None:
            return cached_result

        if self._use_fallback:
            result = self._search_json(text, threshold)
        else:
            result = self._search_chroma(text, threshold, n_results)

        _query_cache.set(cache_key, result, prefix="qry")
        return result

    def _search_chroma(self, text: str, threshold: float, n_results: int = 3) -> Tuple[Optional[Dict], float]:
        if self.collection is None:
            return None, 0.0

        try:
            if self.collection.count() == 0:
                return None, 0.0

            enriched_text = self.chunker.build_rich_representation(text)
            query_vec = self.get_embedding(enriched_text)
            
            if not query_vec:
                return None, 0.0

            actual_n = min(n_results, self.collection.count())
            results = self.collection.query(
                query_embeddings=[query_vec],
                n_results=actual_n,
                include=["documents", "metadatas", "distances"],
            )
        except Exception as e:
            err_str = str(e).lower()
            # Erro típico após rebuild: coleção foi recriada com novo UUID
            if "does not exist" in err_str or "collection" in err_str:
                logger.warning(f"RAG: Coleção inválida ({e}). Reconectando ao ChromaDB...")
                try:
                    import chromadb
                    self.chroma_client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
                    self.collection = self.chroma_client.get_or_create_collection(
                        name=COLLECTION_NAME,
                        metadata={"hnsw:space": "cosine"},
                    )
                    _query_cache.clear()
                    logger.info(f"RAG: Reconectado com sucesso ({self.collection.count()} entradas).")
                    # Retenta a busca com a nova conexão
                    if self.collection.count() > 0:
                        enriched_retry = self.chunker.build_rich_representation(text)
                        qvec_retry = self.get_embedding(enriched_retry)
                        if qvec_retry:
                            n_retry = min(n_results, self.collection.count())
                            return self._parse_chroma_results(
                                self.collection.query(
                                    query_embeddings=[qvec_retry],
                                    n_results=n_retry,
                                    include=["documents", "metadatas", "distances"],
                                ),
                                threshold
                            )
                except Exception as reconnect_err:
                    logger.error(f"RAG: Falha ao reconectar ({reconnect_err}). Caindo para JSON.")
                    self._load_kb()
            return None, 0.0

        if not results["ids"] or not results["ids"][0]:
            return None, 0.0

        best_match = None
        best_score = -1.0

        for i in range(len(results["ids"][0])):
            distance = results["distances"][0][i]
            score = float(1.0 - distance / 2.0)

            if score > best_score:
                best_score = score
                if score >= threshold:
                    meta = results["metadatas"][0][i] or {}
                    doc = results["documents"][0][i]
                    best_match = {
                        "padrao": meta.get("padrao", ""),
                        "texto": doc,
                        "classificacao": meta.get("classificacao", ""),
                        "origem": meta.get("origem", ""),
                        "score": score,
                    }

        return best_match, best_score

    def _parse_chroma_results(self, results, threshold: float) -> Tuple[Optional[Dict], float]:
        """Extrai o melhor match de um resultado bruto do ChromaDB."""
        if not results["ids"] or not results["ids"][0]:
            return None, 0.0

        best_match = None
        best_score = -1.0

        for i in range(len(results["ids"][0])):
            distance = results["distances"][0][i]
            score = float(1.0 - distance / 2.0)

            if score > best_score:
                best_score = score
                if score >= threshold:
                    meta = results["metadatas"][0][i] or {}
                    doc = results["documents"][0][i]
                    best_match = {
                        "padrao": meta.get("padrao", ""),
                        "texto": doc,
                        "classificacao": meta.get("classificacao", ""),
                        "origem": meta.get("origem", ""),
                        "score": score,
                    }

        return best_match, best_score

    def _search_json(self, text: str, threshold: float) -> Tuple[Optional[Dict], float]:
        if not self._fallback_kb:
            return None, 0.0

        query_vec = self.get_embedding(text)
        if not query_vec:
            return None, 0.0

        best_match = None
        best_score = -1.0
        vec_a = np.array(query_vec, dtype=np.float32)

        for item in self._fallback_kb:
            vec_b = np.array(item["embedding"], dtype=np.float32)
            score = float(np.dot(vec_a, vec_b))
            if score > best_score:
                best_score = score
                best_match = item

        if best_score >= threshold:
            return best_match, best_score
        return None, best_score

    def cache_stats(self) -> Dict[str, Any]:
        return {
            "embedding_cache": _embedding_cache.stats(),
            "query_cache": _query_cache.stats(),
        }

    def clear_cache(self) -> None:
        _embedding_cache.clear()
        _query_cache.clear()
        logger.info("RAG: Caches limpos.")

    def chunk_and_index(
        self,
        text: str,
        padrao: str,
        classificacao: str,
        origem: str = "",
        classificacao_esperada: str = "",
    ) -> List[str]:
        """
        Chunking semântico + indexação no ChromaDB.
        Retorna lista de IDs indexados.

        :param classificacao_esperada: Ground truth / rótulo supervisionado do exemplo.
            Use para exemplos confirmados manualmente (ex: 'HUMANO CONFIRMADO',
            'ATENDIMENTO DE MÁQUINA CONFIRMADO'). Permite ao sistema saber se um
            match RAG é um padrão positivo ou um contraexemplo negativo.
        """
        if self._use_fallback or self.collection is None:
            logger.warning("RAG: Chunk+Index disponível apenas com ChromaDB.")
            return []

        chunks = self.chunker.chunk(
            text,
            metadata={"padrao": padrao, "classificacao": classificacao,
                      "origem": origem, "classificacao_esperada": classificacao_esperada}
        )

        ids = []
        docs = []
        metas = []
        embeddings = []

        chunk_texts = [c["text"] for c in chunks]
        rich_texts = [
            self.chunker.build_rich_representation(c["text"], padrao, classificacao)
            for c in chunks
        ]
        vecs = self.get_embeddings_batch(rich_texts)

        for i, (chunk, vec) in enumerate(zip(chunks, vecs)):
            if vec is None:
                continue
            chunk_id = hashlib.md5(
                f"{padrao}:{chunk['chunk_index']}:{chunk['text'][:50]}".encode()
            ).hexdigest()
            ids.append(chunk_id)
            docs.append(chunk["text"])
            metas.append({
                "padrao": padrao,
                "classificacao": classificacao,
                "classificacao_esperada": classificacao_esperada,
                "origem": origem,
                "chunk_index": chunk.get("chunk_index", 0),
                "total_chunks": chunk.get("total_chunks", 1),
            })
            embeddings.append(vec)

        if ids:
            try:
                self.collection.upsert(ids=ids, documents=docs, metadatas=metas, embeddings=embeddings)
                _query_cache.clear()
                logger.info(
                    f"RAG: {len(ids)} chunks indexados para padrão '{padrao}'"
                    + (f" [esperado: {classificacao_esperada}]" if classificacao_esperada else "")
                )
            except Exception as e:
                logger.error(f"RAG: Erro ao indexar chunks: {e}")

        return ids


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    rag = RagSearchEngine()
    test_text = "Sua chamada está sendo encaminhada para a caixa postal"
    match, score = rag.search(test_text)
    print(f"Match: {match['padrao'] if match else 'None'} (Score: {score:.4f})")
    print("Cache stats:", rag.cache_stats())
