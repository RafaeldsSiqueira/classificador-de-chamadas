
import os
import csv
import librosa
from faster_whisper import WhisperModel
import argparse
from collections import Counter

class PatternAnalyzer:
    def __init__(self, model_size="small", device="cpu", compute_type="int8"):
        print(f"Carregando modelo Whisper: {model_size}...")
        self.model = WhisperModel(model_size, device=device, compute_type=compute_type)

    def transcribe(self, file_path):
        try:
            segments, _ = self.model.transcribe(file_path, language="pt")
            text = " ".join([s.text for s in segments]).strip().lower()
            return text
        except Exception as e:
            print(f"Erro ao transcrever {file_path}: {e}")
            return ""

    def process_directory(self, root_path, output_csv="relatorios/resultado_analise_padroes.csv"):
        results = []
        
        # Encontra todas as subpastas (padraoXXX)
        subdirs = [d for d in os.listdir(root_path) if os.path.isdir(os.path.join(root_path, d)) and d.startswith("padrao")]
        subdirs.sort()

        print(f"Encontradas {len(subdirs)} pastas de padrões.")

        for folder in subdirs:
            folder_path = os.path.join(root_path, folder)
            files = [f for f in os.listdir(folder_path) if f.lower().endswith(('.wav', '.mp3', '.ogg'))]
            
            print(f"Processando {folder} ({len(files)} arquivos) - Limitando a 3 amostras...")
            
            for file_name in files[:3]:
                file_path = os.path.join(folder_path, file_name)
                
                # Transcreve
                print(f"   Transcrevendo: {file_name}")
                text = self.transcribe(file_path)
                
                results.append({
                    "padrao": folder,
                    "arquivo": file_name,
                    "transcricao": text
                })

        # Salva resultados detalhados
        with open(output_csv, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['padrao', 'arquivo', 'transcricao']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            for row in results:
                writer.writerow(row)
        
        print(f"\nAnálise detalhada salva em {output_csv}")
        
        # Gera resumo
        self.generate_summary(results, root_path)

    def generate_summary(self, results, root_path):
        summary_path = os.path.join(root_path, "resumo_padroes_identificados.csv")
        
        summary_data = {}
        for row in results:
            padrao = row['padrao']
            text = row['transcricao']
            if padrao not in summary_data:
                summary_data[padrao] = []
            if text:
                summary_data[padrao].append(text)
        
        with open(summary_path, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['padrao', 'frequencia_audios', 'texto_mais_comum', 'variacoes_unicas']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            
            for padrao, texts in summary_data.items():
                if not texts:
                    writer.writerow({
                        'padrao': padrao,
                        'frequencia_audios': 0,
                        'texto_mais_comum': "SEM TRANSCRICAO",
                        'variacoes_unicas': 0
                    })
                    continue

                counter = Counter(texts)
                most_common = counter.most_common(1)[0][0]
                unique_texts = len(set(texts))
                
                writer.writerow({
                    'padrao': padrao,
                    'frequencia_audios': len(texts), # contagem de transcrições não vazias
                    'texto_mais_comum': most_common,
                    'variacoes_unicas': unique_texts
                })
        
        print(f"Resumo salvo em {summary_path}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analisador de Padrões de Áudio")
    parser.add_argument("input_path", help="Pasta raiz contendo as pastas 'padraoXXX'")
    args = parser.parse_args()

    if not os.path.exists(args.input_path):
        print("Caminho não encontrado.")
        exit(1)

    analyzer = PatternAnalyzer()
    analyzer.process_directory(args.input_path)
