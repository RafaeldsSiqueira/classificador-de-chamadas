
import os
import csv
import json
import numpy as np
import google.generativeai as genai
from dotenv import load_dotenv
from tenacity import retry, wait_exponential, stop_after_attempt

load_dotenv()
import itertools
import time

load_dotenv()

# Carrega todas as chaves disponíveis
keys = [os.getenv("GEMINI_API_KEY"), os.getenv("GEMINI_API_KEY_2"), os.getenv("GEMINI_API_KEY_3")]
keys = [k for k in keys if k] # Remove vazias

if not keys:
    print("Erro: Nenhuma API KEY encontrada.")
    exit(1)

print(f"🔑 Chaves carregadas: {len(keys)}")
key_cycle = itertools.cycle(keys)

def configure_genai(key):
    genai.configure(api_key=key)

# Configura a primeira
current_key = next(key_cycle)
configure_genai(current_key)

class RagKnowledgeBase:
    def __init__(self, csv_path):
        self.csv_path = csv_path
        self.knowledge_base = [] 

    def get_embedding(self, text):
        global current_key
        # Tenta com a chave atual, se falhar, roda para a próxima
        max_retries = len(keys) * 2
        
        for attempt in range(max_retries):
            try:
                # Modelo atualizado para chaves novas (text-embedding-004)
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
                    time.sleep(1) # Pequena pausa na troca
                else:
                    raise e # Se for outro erro, estoura
        
        raise Exception("Todas as chaves falharam.")

    def build_index(self):
        print(f"Indexando padrões em: {self.csv_path} (Recursivo)")
        
        patterns_found = 0
        
        # Percorre recursivamente buscando CSVs
        for root, dirs, files in os.walk(self.csv_path):
            for file in files:
                if file.endswith(".csv") and "planilha" in file:
                    full_path = os.path.join(root, file)
                    # Tenta inferir a categoria pelo nome da pasta avó ou similar, 
                    # mas por enquanto vamos indexar o TEXTO e o NOME DO PADRÃO.
                    # A categoria (Humano/Máquina) precisaria vir de um de-para.
                    
                    print(f"Processando: {file}...")
                    
                    try:
                        # Tenta detectar delimitador ou forçar fallback
                        rows = []
                        try:
                            with open(full_path, 'r', encoding='utf-8') as f:
                                sample = f.read(1024)
                                f.seek(0)
                                try:
                                    dialect = csv.Sniffer().sniff(sample)
                                    reader = csv.DictReader(f, dialect=dialect)
                                    rows = list(reader)
                                except csv.Error:
                                    # Fallback 1: Ponto e vírgula (Comum BR)
                                    f.seek(0)
                                    reader = csv.DictReader(f, delimiter=';')
                                    rows = list(reader)
                                    if not rows or 'Sentença' not in rows[0]:
                                        raise Exception("Falha com ;")
                        except Exception:
                             # Fallback 2: Vírgula (Padrão US)
                             with open(full_path, 'r', encoding='utf-8') as f:
                                 reader = csv.DictReader(f, delimiter=',')
                                 rows = list(reader)  

                        if not rows:
                             print(f"⚠️ Arquivo vazio ou ilegível: {file}")
                             continue
                            
                        # Limita a 5 exemplos por padrão para não inflar demais com repetidos
                        # Pega os mais longos (geralmente melhores)
                        rows.sort(key=lambda x: len(x.get('Sentença', '')), reverse=True)
                        top_examples = rows[:5]
                        
                        pattern_name = os.path.basename(root) # Ex: padrao5
                        
                        for row in top_examples:
                            texto = row.get('Sentença', '').strip()
                            if not texto or len(texto) < 10: continue
                            
                            # Evita duplicatas exatas já indexadas
                            if any(x['texto'] == texto for x in self.knowledge_base):
                                continue

                            try:
                                vector = self.get_embedding(texto)
                                self.knowledge_base.append({
                                    "padrao": pattern_name,
                                    "texto": texto,
                                    "embedding": vector,
                                    "origem": file
                                })
                                patterns_found += 1
                                print(f"  + Indexado: {pattern_name} ({len(texto)} chars)")
                            except Exception as e:
                                print(f"  - Erro no embedding: {e}")
                                
                    except Exception as e:
                        print(f"Erro ao ler {file}: {e}")
                
        # Salva em JSON local
        output_file = "vector_store.json"
        with open(output_file, "w", encoding='utf-8') as f:
            json.dump(self.knowledge_base, f)
            
        print(f"\n✅ Base vetorial construída com {patterns_found} exemplos únicos!")
        print(f"💾 Salva em: {os.path.abspath(output_file)}")

if __name__ == "__main__":
    builder = RagKnowledgeBase("Audio de atendimento de padrão conhecido")
    builder.build_index()
