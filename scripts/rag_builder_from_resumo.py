#!/usr/bin/env python3
"""
Script para reconstruir o RAG usando textos transcritos do CSV de resumo.
Substitui o vector_store.json atual (que tem frequências DTMF) por um com textos reais.
"""

import os
import csv
import json
import google.generativeai as genai
from dotenv import load_dotenv
import itertools
import time

load_dotenv()

# Carrega todas as chaves disponíveis
keys = [os.getenv("GEMINI_API_KEY"), os.getenv("GEMINI_API_KEY_2"), os.getenv("GEMINI_API_KEY_3")]
keys = [k for k in keys if k]  # Remove vazias

if not keys:
    print("❌ Erro: Nenhuma API KEY encontrada.")
    exit(1)

print(f"🔑 Chaves carregadas: {len(keys)}")
key_cycle = itertools.cycle(keys)

def configure_genai(key):
    genai.configure(api_key=key)

# Configura a primeira
current_key = next(key_cycle)
configure_genai(current_key)

def get_embedding(text):
    """Gera embedding para um texto, com rotação de chaves"""
    global current_key
    max_retries = len(keys) * 2
    
    for attempt in range(max_retries):
        try:
            result = genai.embed_content(
                model="models/text-embedding-004",
                content=text,
                task_type="retrieval_document",
                title="Padrão de Chamada"
            )
            return result['embedding']
        except Exception as e:
            if "ResourceExhausted" in str(e) or "429" in str(e):
                print(f"⚠️ Cota excedida na chave ...{current_key[-4:]}. Trocando...")
                current_key = next(key_cycle)
                configure_genai(current_key)
                time.sleep(1)
            else:
                raise e
    
    raise Exception("Todas as chaves falharam.")

def build_rag_from_resumo():
    """Constrói o RAG usando o CSV de resumo com textos transcritos"""
    
    csv_path = "Audio de atendimento de padrão conhecido/resumo_padroes_identificados.csv"
    
    if not os.path.exists(csv_path):
        print(f"❌ Arquivo não encontrado: {csv_path}")
        return
    
    print(f"📄 Lendo CSV de resumo: {csv_path}")
    print("=" * 70)
    
    knowledge_base = []
    patterns_found = 0
    
    try:
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            
            for row in reader:
                padrao = row.get('padrao', '').strip()
                texto_mais_comum = row.get('texto_mais_comum', '').strip()
                
                if not padrao or not texto_mais_comum:
                    continue
                
                # Pula se for muito curto ou se contiver "sem transcricao"
                if len(texto_mais_comum) < 10:
                    continue
                
                if "sem transcricao" in texto_mais_comum.lower():
                    continue
                
                # Verifica se já foi indexado (evita duplicatas)
                if any(item['texto'] == texto_mais_comum and item['padrao'] == padrao 
                       for item in knowledge_base):
                    continue
                
                print(f"📝 Processando: {padrao}")
                print(f"   Texto: {texto_mais_comum[:60]}...")
                
                try:
                    # Gera embedding do texto
                    vector = get_embedding(texto_mais_comum)
                    
                    knowledge_base.append({
                        "padrao": padrao,
                        "texto": texto_mais_comum,
                        "embedding": vector,
                        "origem": "resumo_padroes_identificados.csv"
                    })
                    
                    patterns_found += 1
                    print(f"   ✅ Indexado com sucesso!")
                    print()
                    
                    # Pequena pausa para não sobrecarregar API
                    time.sleep(0.5)
                    
                except Exception as e:
                    print(f"   ❌ Erro ao gerar embedding: {e}")
                    print()
    
    except Exception as e:
        print(f"❌ Erro ao ler CSV: {e}")
        return
    
    if not knowledge_base:
        print("❌ Nenhum padrão válido encontrado no CSV!")
        return
    
    # Faz backup do vector_store.json atual se existir
    backup_path = "vector_store.json.backup"
    if os.path.exists("vector_store.json"):
        import shutil
        shutil.copy2("vector_store.json", backup_path)
        print(f"💾 Backup do vector_store.json criado: {backup_path}")
    
    # Salva novo vector_store.json
    output_file = "vector_store.json"
    with open(output_file, "w", encoding='utf-8') as f:
        json.dump(knowledge_base, f, ensure_ascii=False, indent=2)
    
    print("=" * 70)
    print(f"✅ Base vetorial reconstruída com {patterns_found} padrões de texto!")
    print(f"💾 Salva em: {os.path.abspath(output_file)}")
    print()
    print("📊 Resumo:")
    padroes_unicos = set(item['padrao'] for item in knowledge_base)
    print(f"   - Padrões únicos: {len(padroes_unicos)}")
    print(f"   - Total de exemplos: {len(knowledge_base)}")
    print()
    print("🎯 Próximos passos:")
    print("   1. Testar busca semântica com textos reais")
    print("   2. Validar threshold 0.75 para classificação direta")
    print("   3. Validar threshold 0.65 para Few-Shot RAG")

if __name__ == "__main__":
    print("=" * 70)
    print("🔨 RECONSTRUÇÃO DO RAG COM TEXTOS TRANSCRITOS")
    print("=" * 70)
    print()
    build_rag_from_resumo()




