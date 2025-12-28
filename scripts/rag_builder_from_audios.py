#!/usr/bin/env python3
"""
Script para construir/enriquecer o RAG transcrevendo áudios da pasta de padrões conhecidos.
Percorre os áudios, transcreve, e adiciona ao banco vetorial.
"""

import os
import csv
import json
import google.generativeai as genai
from dotenv import load_dotenv
import itertools
import time
from faster_whisper import WhisperModel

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

def transcribe_audio(file_path, whisper_model):
    """Transcreve um arquivo de áudio usando Whisper"""
    try:
        segments, _ = whisper_model.transcribe(file_path, language="pt")
        text = " ".join([s.text for s in segments]).strip().lower()
        return text
    except Exception as e:
        print(f"      ⚠️ Erro na transcrição: {e}")
        return None

def build_rag_from_audios(base_dir="Audio de atendimento de padrão conhecido", 
                          max_audios_per_pattern=5,
                          use_existing_csv=True):
    """
    Constrói o RAG transcrevendo áudios da pasta de padrões conhecidos.
    
    Args:
        base_dir: Pasta base com os padrões
        max_audios_per_pattern: Máximo de áudios por padrão para transcrever
        use_existing_csv: Se True, começa com padrões do CSV de resumo
    """
    
    print("=" * 70)
    print("🔨 CONSTRUÇÃO DO RAG A PARTIR DE ÁUDIOS")
    print("=" * 70)
    print()
    
    # Carrega padrões existentes do CSV se disponível
    knowledge_base = []
    existing_texts = set()
    
    if use_existing_csv:
        csv_path = os.path.join(base_dir, "resumo_padroes_identificados.csv")
        if os.path.exists(csv_path):
            print(f"📄 Carregando padrões existentes do CSV...")
            with open(csv_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    padrao = row.get('padrao', '').strip()
                    texto = row.get('texto_mais_comum', '').strip()
                    
                    if padrao and texto and len(texto) > 10:
                        if "sem transcricao" not in texto.lower():
                            existing_texts.add((padrao, texto.lower()))
                            knowledge_base.append({
                                "padrao": padrao,
                                "texto": texto,
                                "origem": "resumo_padroes_identificados.csv",
                                "embedding": None  # Será gerado depois
                            })
            print(f"   ✅ {len(knowledge_base)} padrões carregados do CSV")
            print()
    
    # Inicializa Whisper para transcrição
    print("🔄 Carregando modelo Whisper para transcrição...")
    whisper_model = WhisperModel("small", device="cpu", compute_type="int8")
    print("   ✅ Whisper carregado!")
    print()
    
    # Percorre as pastas de padrões
    print(f"📁 Procurando áudios em: {base_dir}")
    print("=" * 70)
    
    patterns_processed = {}
    audios_transcribed = 0
    audios_skipped = 0
    
    for root, dirs, files in os.walk(base_dir):
        # Identifica nome do padrão (nome da pasta)
        rel_path = os.path.relpath(root, base_dir)
        if rel_path == ".":
            continue
            
        pattern_name = os.path.basename(root)
        
        # Pula se não for uma pasta de padrão (ex: ignora arquivos na raiz)
        if not any(f.lower().endswith(('.wav', '.mp3', '.ogg')) for f in files):
            continue
        
        if pattern_name not in patterns_processed:
            patterns_processed[pattern_name] = 0
        
        print(f"\n📂 Padrão: {pattern_name}")
        
        # Coleta áudios nesta pasta
        audio_files = [f for f in files if f.lower().endswith(('.wav', '.mp3', '.ogg', '.WAV'))]
        
        if not audio_files:
            print(f"   ⚠️ Nenhum áudio encontrado")
            continue
        
        # Limita quantidade por padrão (se especificado)
        if max_audios_per_pattern < 1000:  # 1000 = processar todos
            audio_files = audio_files[:max_audios_per_pattern]
            print(f"   🎵 {len(audio_files)} áudios para processar (de {len([f for f in files if f.lower().endswith(('.wav', '.mp3', '.ogg', '.WAV'))])} disponíveis)")
        else:
            print(f"   🎵 {len(audio_files)} áudios para processar (TODOS)")
        
        for audio_file in audio_files:
            audio_path = os.path.join(root, audio_file)
            
            # Transcreve áudio
            print(f"      🎤 Transcrevendo: {audio_file[:40]}...", end=" ", flush=True)
            text = transcribe_audio(audio_path, whisper_model)
            
            if not text or len(text) < 10:
                print("⏭️ (texto muito curto ou vazio)")
                audios_skipped += 1
                continue
            
            # Verifica se já existe (evita duplicatas)
            text_lower = text.lower().strip()
            if any(existing[0] == pattern_name and existing[1] == text_lower for existing in existing_texts):
                print("⏭️ (já existe)")
                audios_skipped += 1
                continue
            
            # Adiciona à base de conhecimento
            knowledge_base.append({
                "padrao": pattern_name,
                "texto": text,
                "origem": audio_file,
                "embedding": None  # Será gerado depois
            })
            
            existing_texts.add((pattern_name, text_lower))
            patterns_processed[pattern_name] += 1
            audios_transcribed += 1
            
            print(f"✅ ({len(text)} chars)")
        
        print(f"   📊 Total para {pattern_name}: {patterns_processed[pattern_name]} transcrições")
    
    print()
    print("=" * 70)
    print(f"📊 TRANSCRIÇÕES CONCLUÍDAS")
    print("=" * 70)
    print(f"✅ Transcrições adicionadas: {audios_transcribed}")
    print(f"⏭️ Áudios pulados: {audios_skipped}")
    print(f"📁 Padrões processados: {len(patterns_processed)}")
    print()
    
    if not knowledge_base:
        print("❌ Nenhum texto para processar!")
        return
    
    # Gera embeddings
    print("=" * 70)
    print("🔄 GERANDO EMBEDDINGS")
    print("=" * 70)
    
    # Separa itens que precisam de embedding
    items_need_embedding = [item for item in knowledge_base if item.get("embedding") is None]
    items_with_embedding = [item for item in knowledge_base if item.get("embedding") is not None]
    
    total = len(items_need_embedding)
    print(f"📊 Itens que precisam de embedding: {total}")
    print(f"📊 Itens com embedding existente: {len(items_with_embedding)}")
    print()
    
    embeddings_generated = 0
    embeddings_failed = 0
    
    for i, item in enumerate(items_need_embedding, 1):
        print(f"[{i}/{total}] Gerando embedding para: {item['padrao']}")
        print(f"    Texto: {item['texto'][:60]}...")
        
        try:
            embedding = get_embedding(item['texto'])
            item['embedding'] = embedding
            embeddings_generated += 1
            print(f"    ✅ Embedding gerado!")
            time.sleep(0.5)  # Pausa para não sobrecarregar API
        except Exception as e:
            print(f"    ❌ Erro: {e}")
            embeddings_failed += 1
            # Mantém item mas marca como falho (será removido depois)
            item['embedding'] = "FAILED"
    
    # Remove itens que falharam
    knowledge_base = [item for item in knowledge_base if item.get("embedding") not in [None, "FAILED"]]
    
    print()
    print(f"✅ Embeddings gerados: {embeddings_generated}")
    if embeddings_failed > 0:
        print(f"❌ Embeddings falhados: {embeddings_failed}")
    
    # Salva resultado
    print()
    print("=" * 70)
    print("💾 SALVANDO RESULTADOS")
    print("=" * 70)
    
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
    
    print(f"✅ Base vetorial salva: {output_file}")
    print(f"📊 Total de padrões: {len(knowledge_base)}")
    print()
    
    # Estatísticas finais
    padroes_unicos = set(item['padrao'] for item in knowledge_base)
    print("📈 ESTATÍSTICAS:")
    print(f"   - Padrões únicos: {len(padroes_unicos)}")
    print(f"   - Total de exemplos: {len(knowledge_base)}")
    print(f"   - Transcrições novas: {audios_transcribed}")
    print()
    
    # Lista padrões
    from collections import Counter
    pattern_counts = Counter(item['padrao'] for item in knowledge_base)
    print("📋 PADRÕES INDEXADOS:")
    for pattern, count in sorted(pattern_counts.items(), key=lambda x: x[1], reverse=True):
        print(f"   {pattern}: {count} exemplos")
    
    print()
    print("=" * 70)
    print("✅ PROCESSO CONCLUÍDO!")
    print("=" * 70)

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Constrói RAG transcrevendo áudios de padrões conhecidos",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos:
  # Processar TODOS os áudios (recomendado para produção)
  python rag_builder_from_audios.py
  
  # Processar apenas alguns por padrão (para testes rápidos)
  python rag_builder_from_audios.py --max-audios 3
  
  # Processar todos os áudios sem limite
  python rag_builder_from_audios.py --max-audios 1000
        """
    )
    parser.add_argument("--base-dir", default="Audio de atendimento de padrão conhecido",
                       help="Pasta base com os padrões")
    parser.add_argument("--max-audios", type=int, default=1000,
                       help="Máximo de áudios por padrão para transcrever (padrão: 1000 = todos)")
    parser.add_argument("--skip-csv", action="store_true",
                       help="Não carregar padrões do CSV (começar do zero)")
    
    args = parser.parse_args()
    
    print("💡 DICA: Para máxima eficiência do RAG, processe TODOS os áudios (padrão).")
    print(f"   Serão processados até {args.max_audios} áudios por padrão.")
    print()
    
    build_rag_from_audios(
        base_dir=args.base_dir,
        max_audios_per_pattern=args.max_audios,
        use_existing_csv=not args.skip_csv
    )

