#!/usr/bin/env python3
"""
Migra o banco vetorial RAG do formato JSON legado para ChromaDB persistente.

Uso:
    python3 scripts/migrar_rag_para_chroma.py
    python3 scripts/migrar_rag_para_chroma.py --json data/vector_store.json --chroma data/chroma_db
"""
import sys
import os
import json
import argparse

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

DEFAULT_JSON = "data/vector_store.json"
DEFAULT_CHROMA = "data/chroma_db"
COLLECTION_NAME = "padroes_rag"


def migrar(json_path: str, chroma_path: str, force: bool = False):
    # ------------------------------------------------------------------ #
    # Validações
    # ------------------------------------------------------------------ #
    if not os.path.exists(json_path):
        print(f"❌ JSON não encontrado: {json_path}")
        sys.exit(1)

    try:
        import chromadb
    except ImportError:
        print("❌ ChromaDB não instalado. Execute: pip install chromadb")
        sys.exit(1)

    # ------------------------------------------------------------------ #
    # Carrega JSON
    # ------------------------------------------------------------------ #
    print(f"📂 Lendo JSON: {json_path}")
    with open(json_path, "r", encoding="utf-8") as f:
        dados = json.load(f)
    print(f"   ✅ {len(dados)} padrões encontrados.")

    # ------------------------------------------------------------------ #
    # Abre (ou cria) ChromaDB
    # ------------------------------------------------------------------ #
    print(f"\n🗄️  Conectando ao ChromaDB: {chroma_path}")
    client = chromadb.PersistentClient(path=chroma_path)
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    existing = collection.count()
    if existing > 0 and not force:
        print(f"⚠️  ChromaDB já contém {existing} padrões.")
        print("   Use --force para sobrescrever. Saindo sem alterar.")
        sys.exit(0)

    if force and existing > 0:
        print(f"   ♻️  --force ativado: limpando {existing} padrões existentes...")
        client.delete_collection(COLLECTION_NAME)
        collection = client.create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    # ------------------------------------------------------------------ #
    # Carrega o modelo atual de geração de embeddings (384 dims)
    # ------------------------------------------------------------------ #
    print("🧠 Carregando modelo local para recalcular embeddings (all-MiniLM-L6-v2)...")
    from sentence_transformers import SentenceTransformer
    local_model = SentenceTransformer("all-MiniLM-L6-v2")

    # ------------------------------------------------------------------ #
    # Importa em lotes
    # ------------------------------------------------------------------ #
    print(f"\n⬆️  Importando e recalculando padrões para ChromaDB...")
    BATCH = 50
    total = len(dados)
    importados = 0
    erros = 0

    for i in range(0, total, BATCH):
        lote = dados[i : i + BATCH]
        ids, embeddings, documents, metadatas = [], [], [], []

        for item in lote:
            padrao = item.get("padrao", f"desconhecido_{i}")
            texto = item.get("texto", "")

            if not texto:
                erros += 1
                continue

            # RECALCULA O EMBEDDING usando o modelo atual 
            # (isso corrige a inconsistência de 768 para 384 dimensões)
            emb = local_model.encode(texto).tolist()

            ids.append(padrao)
            embeddings.append(emb)
            documents.append(texto)
            metadatas.append({
                "padrao": padrao,
                "classificacao": item.get("classificacao", ""),
                "origem": item.get("origem", "legado_json"),
            })

        if ids:
            collection.upsert(
                ids=ids,
                embeddings=embeddings,
                documents=documents,
                metadatas=metadatas,
            )
            importados += len(ids)
            print(f"   [{importados}/{total}] {len(ids)} padrões inseridos (lote {i//BATCH + 1})")

    # ------------------------------------------------------------------ #
    # Validação final
    # ------------------------------------------------------------------ #
    final_count = collection.count()
    print(f"\n{'='*60}")
    print(f"✅ Migração concluída!")
    print(f"   JSON original  : {total} padrões")
    print(f"   ChromaDB final : {final_count} padrões")
    if erros:
        print(f"   ⚠️  Erros/ignorados: {erros}")
    print(f"   📁 Localização : {chroma_path}/")
    print(f"{'='*60}")

    if final_count < total - erros:
        print("\n❌ ATENÇÃO: Número de padrões no ChromaDB menor que o esperado!")
        sys.exit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Migra RAG de JSON para ChromaDB")
    parser.add_argument("--json", default=DEFAULT_JSON, help="Caminho do JSON legado")
    parser.add_argument("--chroma", default=DEFAULT_CHROMA, help="Diretório do ChromaDB")
    parser.add_argument("--force", action="store_true", help="Sobrescreve ChromaDB existente")
    args = parser.parse_args()

    migrar(args.json, args.chroma, args.force)

