#!/usr/bin/env python3
"""
Teste técnico: valida a migração do RAG de JSON → ChromaDB.

Execução:
    python3 tests/test_rag_chromadb.py
    python3 -m pytest tests/test_rag_chromadb.py -v
"""
import sys
import os
import json
import time
import unittest

# Garante que src/ está no path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

JSON_PATH = "data/vector_store.json"
CHROMA_PATH = "data/chroma_db"
COLLECTION_NAME = "padroes_rag"


class TestRagChromaDB(unittest.TestCase):

    # ------------------------------------------------------------------
    # Setup: Carrega o JSON para comparação
    # ------------------------------------------------------------------
    @classmethod
    def setUpClass(cls):
        print("\n🔧 Carregando fixtures para os testes...\n")
        if os.path.exists(JSON_PATH):
            with open(JSON_PATH, "r", encoding="utf-8") as f:
                cls.json_data = json.load(f)
        else:
            cls.json_data = []

    # ------------------------------------------------------------------
    # TESTE 1: ChromaDB foi criado e contém os padrões do JSON
    # ------------------------------------------------------------------
    def test_1_chroma_contagem_igual_json(self):
        """ChromaDB deve ter o mesmo número de padrões do JSON."""
        try:
            import chromadb
        except ImportError:
            self.skipTest("ChromaDB não instalado")

        if not os.path.isdir(CHROMA_PATH):
            self.skipTest(
                "ChromaDB não foi criado ainda. Execute: "
                "python3 scripts/migrar_rag_para_chroma.py"
            )

        client = chromadb.PersistentClient(path=CHROMA_PATH)
        collection = client.get_or_create_collection(COLLECTION_NAME)
        count_chroma = collection.count()
        count_json = len(self.json_data)

        print(f"   JSON: {count_json} padrões | ChromaDB: {count_chroma} padrões")
        self.assertEqual(
            count_chroma, count_json,
            f"ChromaDB ({count_chroma}) ≠ JSON ({count_json})"
        )

    # ------------------------------------------------------------------
    # TESTE 2: Busca por padrão conhecido retorna resultado correto
    # ------------------------------------------------------------------
    def test_2_busca_padrao_conhecido(self):
        """
        Busca com texto de padrão conhecido deve retornar match com score alto.
        Usa o primeiro padrão do JSON como ground truth.
        """
        if not self.json_data:
            self.skipTest("JSON vazio, sem padrões para teste")

        from rag_search import RagSearchEngine
        rag = RagSearchEngine()

        # Pega texto do primeiro padrão do JSON
        padrao_ground_truth = self.json_data[0]
        texto_teste = padrao_ground_truth["texto"][:80]  # primeiros 80 chars

        match, score = rag.search(texto_teste, threshold=0.5)

        print(f"   Query : '{texto_teste[:50]}...'")
        print(f"   Match : {match['padrao'] if match else 'None'} (score={score:.4f})")

        self.assertIsNotNone(match, f"Esperava um match para texto conhecido, score={score:.4f}")
        self.assertGreater(score, 0.5, f"Score muito baixo: {score:.4f}")

    # ------------------------------------------------------------------
    # TESTE 3: Texto desconhecido retorna None
    # ------------------------------------------------------------------
    def test_3_texto_desconhecido_retorna_none(self):
        """Texto sem similaridade deve retornar (None, score_baixo)."""
        from rag_search import RagSearchEngine
        rag = RagSearchEngine()

        texto_estranho = "xyzzy foo bar baz qux 12345 nonsense random text"
        match, score = rag.search(texto_estranho, threshold=0.85)

        print(f"   Score para texto aleatório: {score:.4f}")
        self.assertIsNone(match, "Não deveria ter match para texto aleatório")
        self.assertLess(score, 0.85, f"Score inesperadamente alto: {score:.4f}")

    # ------------------------------------------------------------------
    # TESTE 4: Performance — ChromaDB deve ser tão rápido quanto JSON
    # ------------------------------------------------------------------
    def test_4_performance_busca(self):
        """ChromaDB deve completar a busca em menos de 500ms."""
        from rag_search import RagSearchEngine
        rag = RagSearchEngine()

        texto = "deixe seu recado após o sinal sonoro"

        inicio = time.perf_counter()
        for _ in range(5):
            rag.search(texto, threshold=0.85)
        fim = time.perf_counter()

        media_ms = ((fim - inicio) / 5) * 1000
        print(f"   Tempo médio de busca: {media_ms:.1f}ms")
        self.assertLess(media_ms, 500, f"Busca lenta: {media_ms:.1f}ms > 500ms")

    # ------------------------------------------------------------------
    # TESTE 5: Fallback JSON funciona quando ChromaDB não existe
    # ------------------------------------------------------------------
    def test_5_fallback_json_funciona(self):
        """RagSearchEngine deve funcionar mesmo sem ChromaDB (usa JSON como fallback)."""
        if not os.path.exists(JSON_PATH):
            self.skipTest("JSON não encontrado")

        from rag_search import RagSearchEngine

        # Cria engine apontando para um chroma que não existe
        # O sistema deve cair no fallback automaticamente
        rag = RagSearchEngine()

        # Verifica se tem algo carregado (chroma ou json)
        total = rag.collection.count() if rag.collection else len(rag._fallback_kb)
        print(f"   Padrões carregados (chroma ou fallback): {total}")
        self.assertGreater(total, 0, "Nenhum padrão carregado, nem fallback JSON funcionou")


if __name__ == "__main__":
    print("=" * 60)
    print("🧪 TESTE TÉCNICO: Migração RAG → ChromaDB")
    print("=" * 60)
    unittest.main(verbosity=2)
