import json
from sentence_transformers import SentenceTransformer

print("Carregando modelo RAG (384 dimensões)...")
model = SentenceTransformer("all-MiniLM-L6-v2")

print("Lendo a base velha (768 dimensões)...")
with open("data/vector_store.json", "r", encoding="utf-8") as f:
    data = json.load(f)

print(f"Recalculando embeddings para {len(data)} padrões...")
for item in data:
    if "texto" in item and item["texto"]:
        item["embedding"] = model.encode(item["texto"]).tolist()

# Salvar arquivo fixado
with open("data/vector_store.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print("✅ SUCESSO! vector_store.json atualizado para 384 dimensões.")

