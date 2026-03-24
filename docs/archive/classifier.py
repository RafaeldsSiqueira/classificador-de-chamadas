import librosa
import numpy as np
from faster_whisper import WhisperModel
import argparse
import os
import csv
from datetime import datetime

class CallClassifier:
    def __init__(self, model_size="small", device="cpu", compute_type="int8"):
        print(f"Carregando modelo Whisper: {model_size}...")
        self.model = WhisperModel(model_size, device=device, compute_type=compute_type)
        self.ura_triggers = [
            "deixe seu recado", "após o sinal", "caixa postal", 
            "está sendo encaminhada", "não pode atender", 
            "número de telefone não existe", "chamada terminada", 
            "saldo insuficiente", "não foi possível completar",
            "grave seu recado", "após o bip"
        ]

    def load_audio(self, file_path):
        try:
            y, sr = librosa.load(file_path, sr=16000)
            return y, sr
        except Exception as e:
            print(f"Erro ao carregar áudio {file_path}: {e}")
            return None, None

    def detect_silence(self, y, threshold=0.005):
        rms = librosa.feature.rms(y=y)[0]
        media_rms = np.mean(rms)
        return media_rms < threshold, media_rms

    def detect_beep(self, y, sr):
        fourier = np.fft.fft(y)
        freqs = np.fft.fftfreq(len(y))
        magnitude = np.abs(fourier)
        peak_idx = np.argmax(magnitude)
        peak_freq = abs(freqs[peak_idx] * sr)
        
        is_tone_freq = 400 < peak_freq < 1500
        peak_val = magnitude[peak_idx]
        mean_val = np.mean(magnitude)
        is_prominent = peak_val > (mean_val * 100)
        
        return is_tone_freq and is_prominent, peak_freq

    def transcribe(self, file_path):
        segments, _ = self.model.transcribe(file_path, language="pt")
        text = " ".join([s.text for s in segments]).strip().lower()
        return text

    def classify(self, file_path):
        print(f"Analisando: {os.path.basename(file_path)}")
        y, sr = self.load_audio(file_path)
        
        # Agora salvamos o caminho completo para facilitar a checagem
        result = {
            "arquivo": os.path.basename(file_path),
            "caminho_completo": os.path.abspath(file_path),
            "classificacao": "ERRO",
            "detalhes": "",
            "transcricao": ""
        }

        if y is None:
            result["detalhes"] = "Falha ao carregar arquivo"
            return result

        # 1. Detectar Silêncio/Muda
        is_silence, rms_val = self.detect_silence(y)
        if is_silence:
            result["classificacao"] = "MUDA"
            result["detalhes"] = f"RMS: {rms_val:.4f}"
            return result

        # 2. Detectar Beep
        is_beep, freq = self.detect_beep(y, sr)
        if is_beep:
            result["classificacao"] = "BEEP"
            result["detalhes"] = f"Freq: {freq:.1f}Hz"
            return result

        # 3. Transcrever
        text = self.transcribe(file_path)
        result["transcricao"] = text

        if not text:
            result["classificacao"] = "RUÍDO"
            result["detalhes"] = "Sem fala detectada"
            return result

        # 4. Analisar conteúdo
        if any(trigger in text for trigger in self.ura_triggers):
            result["classificacao"] = "CAIXA POSTAL / URA"
            result["detalhes"] = "Gatilho encontrado no texto"
            return result

        if len(text.split()) > 10 and "alô" not in text:
             result["classificacao"] = "ALÔ GRAVADO / ROBÔ"
             result["detalhes"] = "Texto longo sem saudação"
             return result

        # Se chegou aqui, tem fala mas não caiu nas regras de robô/URA.
        # Classificamos como "FALA (Revisar)" para indicar que precisa de checagem humana
        # ou que é um atendimento humano válido.
        result["classificacao"] = "FALA DETECTADA (Revisar)"
        result["detalhes"] = "Não classificado como Robô/URA"
        return result

    def process_batch(self, input_path, output_csv="relatorio_chamadas.csv"):
        results = []
        files = []
        
        if os.path.isdir(input_path):
            files = [os.path.join(input_path, f) for f in os.listdir(input_path) if f.lower().endswith(('.wav', '.mp3', '.ogg'))]
        else:
            files = [input_path]

        print(f"Iniciando processamento de {len(files)} arquivos...")
        
        for f in files:
            res = self.classify(f)
            results.append(res)

        # Gerar CSV
        with open(output_csv, 'w', newline='', encoding='utf-8') as csvfile:
            # Adicionado 'caminho_completo' ao CSV
            fieldnames = ['arquivo', 'classificacao', 'detalhes', 'transcricao', 'caminho_completo']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            writer.writeheader()
            for data in results:
                writer.writerow(data)
        
        print(f"\nProcessamento concluído! Relatório salvo em: {output_csv}")
        
        # Resumo no terminal
        print("\n--- RESUMO ---")
        counts = {}
        for r in results:
            cat = r['classificacao']
            counts[cat] = counts.get(cat, 0) + 1
        
        for cat, count in counts.items():
            print(f"{cat}: {count}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Classificador de Chamadas")
    parser.add_argument("input_path", help="Arquivo de áudio ou PASTA com áudios para analisar")
    parser.add_argument("--output", default="relatorio_chamadas.csv", help="Nome do arquivo CSV de saída")
    args = parser.parse_args()

    if not os.path.exists(args.input_path):
        print("Entrada não encontrada.")
        exit(1)

    classifier = CallClassifier()
    classifier.process_batch(args.input_path, args.output)
