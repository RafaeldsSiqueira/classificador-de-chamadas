#!/usr/bin/env python3
"""Reconstrói RAG rapidamente (apenas primeiros padrões)"""
import sys
sys.path.insert(0, 'src')

import os
import json
from faster_whisper import WhisperModel
import google.generativeai as genai
from dotenv import load_dotenv
import time

load_dotenv()

print("="*70)
print("🚀 RECONSTRUÇÃO RÁPIDA DO RAG (teste com 5 padrões)")
print("="*70)

print("\n1. Carregando Whisper...")
whisper = WhisperModel("small", device="cpu", compute_type="int8")
print("   ✅ Whisper carregado!")

print("\n2. Configurando Gemini...")
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
print("   ✅ Gemini configurado!")

base_path = "Audio de atendimento de padrão conhecido"
padroes = [d for d in os.listdir(base_path) 
          if os.path.isdir(os.path.join(base_path, d)) and d.startswith('padrao')][:5]

print(f"\n3. Processando {len(padroes)} padrões (teste)...")

rag_data = []

for i, padrao in enumerate(padroes, 1):
    print(f"\n[{i}/{len(padroes)}] Processando: {padrao}")
    padrao_path = os.path.join(base_path, padrao)
    
    audios = [f for f in os.listdir(padrao_path) if f.endswith('.WAV')][:1]  # Apenas 1 áudio
    
    if not audios:
        print(f"   ⏭️  Sem áudios, pulando...")
        continue
    
    audio_file = audios[0]
    audio_path = os.path.join(padrao_path, audio_file)
    
    print(f"   📝 Transcrevendo {audio_file}...", end=" ", flush=True)
    try:
        segments, info = whisper.transcribe(audio_path, language="pt")
        text = " ".join([seg.text for seg in segments]).strip()
        
        if not text or len(text) < 10:
            print("⏭️  Vazio")
            continue
        
        print(f"✅")
        print(f"      Texto: '{text[:60]}...'")
        
        print(f"   🧠 Gerando embedding...", end=" ", flush=True)
        result = genai.embed_content(
            model="models/text-embedding-004",
            content=text,
            task_type="retrieval_document"
        )
        print("✅")
        
        rag_data.append({
            'padrao': padrao,
            'texto': text,
            'embedding': result['embedding'],
            'origem': 'teste_rapido'
        })
        
        time.sleep(0.5)  # Rate limiting
        
    except Exception as e:
        print(f"❌ Erro: {e}")

print(f"\n{'='*70}")
print(f"💾 Salvando RAG...")

# Backup
if os.path.exists('vector_store.json'):
    os.rename('vector_store.json', 'vector_store.json.backup_old')

with open('vector_store.json', 'w') as f:
    json.dump(rag_data, f, indent=2)

print(f"✅ RAG salvo com {len(rag_data)} padrões!")
print(f"{'='*70}")
print(f"\n🎯 Próximo passo: Testar com 5 gravações")
print(f"   python3 tests/test_30_com_metadata.py")
