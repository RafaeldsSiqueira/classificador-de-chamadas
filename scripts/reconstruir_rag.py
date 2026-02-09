#!/usr/bin/env python3
"""
Reconstrói o banco vetorial RAG a partir dos áudios organizados por padrão
E permite adicionar novos padrões manualmente
"""
import sys
sys.path.insert(0, 'src')

import os
import json
import shutil
from faster_whisper import WhisperModel
from google import genai
from google.genai import types
from dotenv import load_dotenv
import time

load_dotenv()

class RAGBuilder:
    def __init__(self):
        print("Inicializando RAG Builder...")
        
        # Whisper para transcrição
        print("Carregando Whisper...")
        self.whisper = WhisperModel("small", device="cpu", compute_type="int8")
        
        # Google Gemini para embeddings
        print("Configurando Gemini...")
        self.api_key = os.getenv("GEMINI_API_KEY")
        if self.api_key:
            self.client = genai.Client(api_key=self.api_key)
        else:
            print("❌ GEMINI_API_KEY não encontrada!")
            self.client = None
        
        self.rag_data = []
    
    def transcrever_audio(self, audio_path):
        """Transcreve áudio usando Whisper"""
        try:
            segments, info = self.whisper.transcribe(audio_path, language="pt")
            text = " ".join([seg.text for seg in segments]).strip()
            return text if text else None
        except Exception as e:
            print(f"   ❌ Erro ao transcrever: {e}")
            return None
    
    def gerar_embedding(self, text):
        """Gera embedding usando Google Gemini"""
        if not self.client:
            return None
            
        try:
            result = self.client.models.embed_content(
                model="gemini-embedding-001",
                contents=text,
                config=types.EmbedContentConfig(output_dimensionality=768)
            )
            return result.embeddings[0].values
        except Exception as e:
            print(f"   ❌ Erro ao gerar embedding: {e}")
            return None
    
    def processar_pasta_padrao(self, padrao_path, padrao_nome):
        """Processa todos os áudios de um padrão"""
        print(f"\n📁 Processando padrão: {padrao_nome}")
        
        audios = [f for f in os.listdir(padrao_path) if f.endswith('.WAV')]
        print(f"   Encontrados: {len(audios)} áudios")
        
        transcricoes = []
        
        for i, audio in enumerate(audios[:3], 1):  # Pega apenas 3 exemplos por padrão
            audio_path = os.path.join(padrao_path, audio)
            print(f"   [{i}/3] Transcrevendo {audio}...", end=" ")
            
            text = self.transcrever_audio(audio_path)
            if text and len(text) > 10:  # Mínimo 10 caracteres
                transcricoes.append(text)
                print(f"✅ '{text[:50]}...'")
            else:
                print("⏭️  Pulado (vazio ou muito curto)")
        
        # Combina todas as transcrições do padrão
        if transcricoes:
            texto_combinado = " ".join(transcricoes)
            print(f"   🧠 Gerando embedding...")
            
            embedding = self.gerar_embedding(texto_combinado)
            if embedding:
                self.rag_data.append({
                    'padrao': padrao_nome,
                    'texto': texto_combinado,
                    'embedding': embedding,
                    'origem': 'audios_organizados'
                })
                print(f"   ✅ Padrão adicionado ao RAG!")
                time.sleep(0.5)  # Rate limiting
                return True
        
        print(f"   ⚠️  Padrão não adicionado (sem transcrições válidas)")
        return False
    
    def construir_de_pasta(self, base_path):
        """Constrói RAG a partir da pasta com padrões organizados"""
        print("="*70)
        print("🚀 CONSTRUINDO RAG A PARTIR DOS ÁUDIOS ORGANIZADOS")
        print("="*70)
        
        # Lista todas as pastas de padrões
        padroes = [d for d in os.listdir(base_path) 
                  if os.path.isdir(os.path.join(base_path, d)) and d.startswith('padrao')]
        
        padroes.sort()
        print(f"\n📊 Encontrados {len(padroes)} padrões")
        
        sucesso = 0
        falhas = 0
        
        for padrao in padroes:
            padrao_path = os.path.join(base_path, padrao)
            if self.processar_pasta_padrao(padrao_path, padrao):
                sucesso += 1
            else:
                falhas += 1
        
        print("\n" + "="*70)
        print(f"✅ Padrões adicionados: {sucesso}")
        print(f"❌ Padrões falhados: {falhas}")
        print("="*70)
    
    def adicionar_manual(self, padrao_nome, texto_exemplo, classificacao):
        """Adiciona padrão manualmente"""
        print(f"\n➕ Adicionando padrão manual: {padrao_nome}")
        print(f"   Texto: {texto_exemplo}")
        print(f"   Classificação: {classificacao}")
        
        embedding = self.gerar_embedding(texto_exemplo)
        if embedding:
            self.rag_data.append({
                'padrao': padrao_nome,
                'texto': texto_exemplo,
                'embedding': embedding,
                'classificacao': classificacao,
                'origem': 'manual'
            })
            print(f"   ✅ Padrão adicionado!")
            return True
        else:
            print(f"   ❌ Falha ao gerar embedding")
            return False
    
    def salvar(self, output_path="data/vector_store.json"):
        """Salva RAG no arquivo"""
        print(f"\n💾 Salvando RAG em: {output_path}")
        
        # Backup do existente
        if os.path.exists(output_path):
            backup_path = output_path + ".backup"
            os.rename(output_path, backup_path)
            print(f"   📦 Backup criado: {backup_path}")
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.rag_data, f, ensure_ascii=False, indent=2)
        
        print(f"   ✅ RAG salvo com {len(self.rag_data)} padrões!")
        
        # Estatísticas
        origens = {}
        for entry in self.rag_data:
            origem = entry.get('origem', 'desconhecida')
            origens[origem] = origens.get(origem, 0) + 1
        
        print(f"\n   📊 Por origem:")
        for origem, count in origens.items():
            print(f"      • {origem}: {count}")


def modo_interativo():
    """Modo interativo para adicionar padrões manualmente"""
    builder = RAGBuilder()
    
    print("\n" + "="*70)
    print("🎯 MODO INTERATIVO - Adicionar Padrões Manualmente")
    print("="*70)
    print("\nDigite 'sair' a qualquer momento para finalizar\n")
    
    # Carrega RAG existente se houver
    if os.path.exists('data/vector_store.json'):
        try:
            with open('data/vector_store.json', 'r') as f:
                builder.rag_data = json.load(f)
            print(f"✅ RAG existente carregado ({len(builder.rag_data)} padrões)")
        except:
            print("⚠️  RAG existente não pôde ser carregado (começando do zero)")
    
    while True:
        print("\n" + "-"*70)
        padrao_nome = input("Nome do padrão (ex: padrao_meu_novo): ").strip()
        if padrao_nome.lower() == 'sair':
            break
        
        texto = input("Texto de exemplo: ").strip()
        if texto.lower() == 'sair':
            break
        
        print("\nClassificações disponíveis:")
        print("1. caixa postal")
        print("2. atendimento eletrônico")
        print("3. atendimento humano")
        print("4. anúncio de operadora")
        print("5. ligação muda")
        print("6. cliente mudo")
        
        opcao = input("\nEscolha (1-6): ").strip()
        
        classificacoes = {
            '1': 'caixa postal',
            '2': 'atendimento eletrônico',
            '3': 'atendimento humano',
            '4': 'anúncio de operadora',
            '5': 'ligação muda',
            '6': 'cliente mudo'
        }
        
        classificacao = classificacoes.get(opcao)
        if not classificacao:
            print("❌ Opção inválida!")
            continue
        
        builder.adicionar_manual(padrao_nome, texto, classificacao)
    
    if builder.rag_data:
        builder.salvar()
        print("\n✅ Padrões salvos com sucesso!")
    else:
        print("\n⚠️  Nenhum padrão foi adicionado")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Reconstrói banco vetorial RAG')
    parser.add_argument('--modo', choices=['auto', 'manual'], default='auto',
                       help='Modo: auto (a partir dos áudios) ou manual (interativo)')
    parser.add_argument('--pasta', default='Audio de atendimento de padrão conhecido',
                       help='Pasta com os áudios organizados por padrão')
    parser.add_argument('--output', default='data/vector_store.json',
                       help='Arquivo de saída')
    
    args = parser.parse_args()
    
    if args.modo == 'manual':
        modo_interativo()
    else:
        if not os.path.exists(args.pasta):
            print(f"❌ Pasta não encontrada: {args.pasta}")
            sys.exit(1)
        
        builder = RAGBuilder()
        builder.construir_de_pasta(args.pasta)
        builder.salvar(args.output)
        
        print("\n" + "="*70)
        print("🎉 RAG RECONSTRUÍDO COM SUCESSO!")
        print("="*70)
        print(f"\n📄 Arquivo: {args.output}")
        print(f"📊 Total de padrões: {len(builder.rag_data)}")
        print("\n💡 Próximos passos:")
        print("   1. Testar: python3 tests/test_30_com_metadata.py")
        print("   2. Adicionar mais: python3 scripts/reconstruir_rag.py --modo manual")

