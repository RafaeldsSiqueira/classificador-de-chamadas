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
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv
import time

load_dotenv()

class RAGBuilder:
    def __init__(self):
        print("Inicializando RAG Builder...")
        
        # Whisper para transcrição
        print("Carregando Whisper...")
        self.whisper = WhisperModel("small", device="cpu", compute_type="int8")
        
        # Sentence Transformers (Local) - ALINHADO COM O rag_search.py
        print("Configurando Sentence Transformers (Local)...")
        self.embedding_model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
        self.dim_esperada = 384
        print("✅ Embeddings Locais prontos!")
        
        self.rag_data = []
        self._carregar_base_existente()
        
    def _carregar_base_existente(self, json_path="data/vector_store.json"):
        """Carrega dados já existentes no RAG para que a reconstrução seja INCREMENTAL"""
        if os.path.exists(json_path):
            try:
                with open(json_path, 'r', encoding='utf-8') as f:
                    self.rag_data = json.load(f)
                
                print(f"📦 Base existente carregada: {len(self.rag_data)} padrões na memória externa!")
                
                # Validação e Correção de Embeddings Legados (Evita o Inconsistent Dimensions no Chroma)
                corrigidos = 0
                for item in self.rag_data:
                    vec = item.get("embedding", [])
                    # Se não tem embedding, tem tamanho errado, ou vamos forçar recálculo por segurança
                    # O text pode existir e a gente gera um novo na hora para parear com o modelo atual
                    if not vec or len(vec) != self.dim_esperada:
                        if item.get("texto"):
                            item["embedding"] = self.gerar_embedding(item["texto"])
                            corrigidos += 1
                if corrigidos > 0:
                    print(f"🔧 Recalculados {corrigidos} embeddings (incompatibilidade com modelo atual detectada).")
                    
            except Exception as e:
                print(f"⚠️ Erro ao carregar base existente (iniciando do zero): {e}")
    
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
        """Gera embedding localmente"""
        try:
            # Retorna lista float32 (conversão para list serializável)
            return self.embedding_model.encode(text).tolist()
        except Exception as e:
            print(f"   ❌ Erro ao gerar embedding: {e}")
            return None

    def processar_pasta_padrao(self, padrao_path, padrao_nome, force_padrao=None):
        """Processa todos os áudios de um padrão"""
        # Se for o padrão especificamente forçado pela API, remove da memória para obrigar a recalcular e pegar nova Categoria
        if force_padrao and padrao_nome == force_padrao:
             self.rag_data = [item for item in self.rag_data if item.get('padrao') != padrao_nome]
        else:
             # Verifica se o padrão já existe na memória para pular transcrição pesada
             if any(item.get('padrao') == padrao_nome for item in self.rag_data):
                 print(f"   ⏭️  Padrão '{padrao_nome}' já existente. Pulando transcrição...")
                 return True
            
        print(f"\n📁 Processando NOVO padrão: {padrao_nome}")
        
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
            print(f"   🧐 Gerando embedding...")
            
            # Tenta ler categoria e classificacao_esperada enviadas via API Frontend ou metadata.json
            classificacao = ""
            classificacao_esperada = ""
            meta_path = os.path.join(padrao_path, "metadata.json")
            if os.path.exists(meta_path):
                try:
                    with open(meta_path, "r", encoding="utf-8") as fm:
                         meta = json.load(fm)
                         classificacao = meta.get("categoria", "")
                         classificacao_esperada = meta.get("classificacao_esperada", "")
                except Exception:
                    pass
            
            embedding = self.gerar_embedding(texto_combinado)
            if embedding:
                novo_item = {
                    'padrao': padrao_nome,
                    'texto': texto_combinado,
                    'embedding': embedding,
                    'classificacao': classificacao,
                    'classificacao_esperada': classificacao_esperada,
                    'origem': 'audios_organizados'
                }
                
                # Substitui se já existe, ou mescla
                self.rag_data = [item for item in self.rag_data if item.get('padrao') != padrao_nome]
                self.rag_data.append(novo_item)
                
                print(f"   ✅ Padrão adicionado/atualizado ao RAG!")
                time.sleep(0.5)  # Rate limiting
                return True
        
        print(f"   ⚠️  Padrão não adicionado (sem transcrições válidas)")
        return False
    
    def construir_de_pasta(self, base_path, force_padrao=None):
        """Constrói RAG a partir da pasta com padrões organizados"""
        print("="*70)
        print("🚀 CONSTRUINDO RAG A PARTIR DOS ÁUDIOS ORGANIZADOS")
        print("="*70)
        
        # Lista todas as pastas de padrões
        padroes = [d for d in os.listdir(base_path) 
                  if os.path.isdir(os.path.join(base_path, d)) and not d.startswith('.')]
        
        padroes.sort()
        print(f"\n📊 Encontrados {len(padroes)} padrões")
        
        sucesso = 0
        falhas = 0
        
        for padrao in padroes:
            padrao_path = os.path.join(base_path, padrao)
            if self.processar_pasta_padrao(padrao_path, padrao, force_padrao=force_padrao):
                sucesso += 1
            else:
                falhas += 1
        
        print("\n" + "="*70)
        print(f"✅ Padrões adicionados: {sucesso}")
        print(f"❌ Padrões falhados: {falhas}")
        print("="*70)
    
    def adicionar_manual(self, padrao_nome, texto_exemplo, classificacao, classificacao_esperada=""):
        """Adiciona padrão manualmente"""
        print(f"\n➕ Adicionando padrão manual: {padrao_nome}")
        print(f"   Texto: {texto_exemplo}")
        print(f"   Classificação: {classificacao}")
        if classificacao_esperada:
            print(f"   Expected: {classificacao_esperada}")
        
        embedding = self.gerar_embedding(texto_exemplo)
        if embedding:
            novo_item = {
                'padrao': padrao_nome,
                'texto': texto_exemplo,
                'embedding': embedding,
                'classificacao': classificacao,
                'classificacao_esperada': classificacao_esperada,
                'origem': 'manual'
            }
            
            # Sobrescreve padrão do mesmo nome se já existir, mantendo os demais
            self.rag_data = [item for item in self.rag_data if item.get('padrao') != padrao_nome]
            self.rag_data.append(novo_item)
            
            print(f"   ✅ Padrão adicionado/atualizado!")
            return True
        else:
            print(f"   ❌ Falha ao gerar embedding")
            return False
    
    def salvar(self, output_path="data/vector_store.json"):
        """Salva RAG no ChromaDB persistente e gera backup em JSON."""
        chroma_path = "data/chroma_db"
        print(f"\n💾 Salvando RAG no ChromaDB: {chroma_path}/")

        try:
            import chromadb
            client = chromadb.PersistentClient(path=chroma_path)
            # Recria a collection para garantir dados limpos
            try:
                client.delete_collection("padroes_rag")
            except Exception:
                pass
            collection = client.create_collection(
                name="padroes_rag",
                metadata={"hnsw:space": "cosine"},
            )

            ids, embeddings, documents, metadatas = [], [], [], []
            for item in self.rag_data:
                padrao = item.get("padrao", "desconhecido")
                ids.append(padrao)
                embeddings.append(item["embedding"])
                documents.append(item.get("texto", ""))
                metadatas.append({
                    "padrao": padrao,
                    "classificacao": item.get("classificacao", ""),
                    "classificacao_esperada": item.get("classificacao_esperada", ""),
                    "origem": item.get("origem", "reconstruido"),
                })

            if ids:
                collection.upsert(ids=ids, embeddings=embeddings,
                                  documents=documents, metadatas=metadatas)

            print(f"   ✅ ChromaDB salvo com {collection.count()} padrões!")

        except ImportError:
            print("   ⚠️  ChromaDB não instalado. Salvando apenas em JSON.")
        except Exception as e:
            print(f"   ⚠️  Erro ao salvar no ChromaDB: {e}. Salvando apenas em JSON.")

        # Backup JSON sempre gerado
        print(f"   📦 Backup JSON: {output_path}")
        if os.path.exists(output_path):
            os.rename(output_path, output_path + ".backup")
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(self.rag_data, f, ensure_ascii=False, indent=2)
        print(f"   ✅ Backup JSON salvo com {len(self.rag_data)} padrões!")

        # Estatísticas
        origens = {}
        for entry in self.rag_data:
            origem = entry.get("origem", "desconhecida")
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
    
    # Base já foi carregada no __init__ do Builder!
    if len(builder.rag_data) > 0:
         print(f"✅ Trabalhando de forma INCRMENTAL. Sua base tem {len(builder.rag_data)} padrões.")
    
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
    parser.add_argument('--force_padrao', default=None,
                       help='Invalida e força recálculo de um padrão com esse exato diretório')
    
    args = parser.parse_args()
    
    if args.modo == 'manual':
        modo_interativo()
    else:
        builder = RAGBuilder()
        
        if not os.path.exists(args.pasta):
            print(f"⚠️ Pasta de áudios não encontrada: {args.pasta}")
            print("⚠️ Reconstruindo o banco de alta performance (ChromaDB) apenas a partir do backup JSON existente...")
        else:
            builder.construir_de_pasta(args.pasta, force_padrao=args.force_padrao)
        
        builder.salvar(args.output)
        
        print("\n" + "="*70)
        print("🎉 RAG RECONSTRUÍDO COM SUCESSO!")
        print("="*70)
        print(f"\n📄 Arquivo: {args.output}")
        print(f"📊 Total de padrões: {len(builder.rag_data)}")
        print("\n💡 Próximos passos:")
        print("   1. Testar: python3 tests/test_30_com_metadata.py")
        print("   2. Adicionar mais: python3 scripts/reconstruir_rag.py --modo manual")

