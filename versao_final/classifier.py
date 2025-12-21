import librosa
import numpy as np
from faster_whisper import WhisperModel
import argparse
import os
import csv
import subprocess
from datetime import datetime
from rag_search import RagSearchEngine

class CallClassifier:
    def __init__(self, model_size="small", device="cpu", compute_type="int8"):
        print(f"Carregando modelo Whisper: {model_size}...")
        self.model = WhisperModel(model_size, device=device, compute_type=compute_type)

        # Inicializa RAG (Busca Semântica)
        self.rag = RagSearchEngine()
        
        # Definição dos Gatilhos por Categoria
        self.triggers = {
            "ATENDIMENTO DE MÁQUINA": [
                "deixe seu recado", "após o sinal", "caixa postal", 
                "grave seu recado", "após o bip", "deixe o seu recado",
                "sua chamada está sendo encaminhada"
            ],
            "ANÚNCIO DE OPERADORA": [
                "número de telefone não existe", "chamada terminada", 
                "saldo insuficiente", "não foi possível completar",
                "não pode atender", "fora de área", "número inexistente",
                "este número não existe", "temporariamente indisponível"
            ]
        }
        
        # Padrões Conhecidos
        self.known_patterns = {}
        
        # Lista de Alucinações Comuns do Whisper (Stopwords de erro)
        self.hallucinations = [
            "amara.org", "legendas pela comunidade", "legendas por", 
            "sous-titres", "subtitles", "mbc", "bip", "beep", 
            "dê um like", "inscreva-se", "copyright", "oscar gaming"
        ]
        
        # Tenta carregar padrões automaticamente padrão
        default_patterns_file = "Audio de atendimento de padrão conhecido/resumo_padroes_identificados.csv"
        if os.path.exists(default_patterns_file):
            self.load_patterns_from_csv(default_patterns_file)

    def load_patterns_from_csv(self, csv_path):
        if not os.path.exists(csv_path):
            return
        
        print(f"Carregando padrões de: {csv_path}")
        try:
            with open(csv_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                loaded = 0
                for row in reader:
                    # Espera colunas: padrao, texto_mais_comum
                    if 'texto_mais_comum' in row and 'padrao' in row:
                        text = row['texto_mais_comum'].strip().lower()
                        name = row['padrao']
                        if text and len(text) > 5 and "sem transcricao" not in text:
                            self.known_patterns[text] = name
                            loaded += 1
            print(f"✅ {loaded} padrões de áudio carregados.")
        except Exception as e:
            print(f"Erro ao carregar padrões: {e}")

    def load_audio(self, file_path):
        try:
            # Uso FFmpeg via subprocess para robustez (suporta GSM WAV, etc.)
            cmd = [
                "ffmpeg",
                "-nostdin",
                "-threads", "0",
                "-i", file_path,
                "-f", "s16le",
                "-ac", "1",
                "-acodec", "pcm_s16le",
                "-ar", "16000",
                "-"
            ]
            out = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
            # Converte bytes para float32 normalizado (-1.0 a 1.0)
            return np.frombuffer(out, np.int16).flatten().astype(np.float32) / 32768.0, 16000
        except Exception as e:
            print(f"Erro ao carregar áudio {file_path} via FFmpeg: {e}")
            try:
                # Fallback para librosa
                y, sr = librosa.load(file_path, sr=16000)
                return y, sr
            except Exception as e2:
                print(f"Erro fallback librosa: {e2}")
                return None, None

    def detect_silence(self, y, threshold=0.005):
        rms = librosa.feature.rms(y=y)[0]
        media_rms = np.mean(rms)
        return media_rms < threshold, media_rms

    def detect_beep(self, y, sr):
        # Calcula RMS local para garantir que não é apenas ruído de fundo em silêncio
        rms = librosa.feature.rms(y=y)[0]
        max_rms = np.max(rms)
        
        # Se o volume máximo for muito baixo, não pode ser um beep de atendimento válido
        # Aumentando limiar de 0.02 para 0.05
        if max_rms < 0.05:
            print(f"DEBUG: RMS muito baixo ({max_rms:.4f}), ignorando possível beep.")
            return False, 0.0

        fourier = np.fft.fft(y)
        freqs = np.fft.fftfreq(len(y))
        magnitude = np.abs(fourier)
        
        # Ignora frequências muito baixas (DC component, rumble) para cálculo da média
        valid_indices = np.where(abs(freqs * sr) > 50)
        mean_val = np.mean(magnitude[valid_indices])
        
        peak_idx = np.argmax(magnitude)
        peak_freq = abs(freqs[peak_idx] * sr)
        peak_val = magnitude[peak_idx]
        
        is_tone_freq = 400 < peak_freq < 1500
        
        # Aumentamos a exigência de "pico" drasticamente para evitar falsos positivos em ruído de linha
        # Agora 600x a média e magnitude 15.0
        is_prominent = peak_val > (mean_val * 600)
        is_loud_enough = peak_val > 15.0
        
        if is_tone_freq and is_prominent and is_loud_enough:
            return True, peak_freq
            
        return False, 0.0

    def transcribe(self, file_path):
        import webrtcvad
        
        try:
            # 0. VAD Check (Otimização)
            vad = webrtcvad.Vad(2) # 2 = Agressivo
            
            cmd = [
                "ffmpeg", "-nostdin", "-i", file_path, 
                "-f", "s16le", "-ac", "1", "-ar", "16000", "-"
            ]
            raw_audio = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
            
            # Frames de 30ms @ 16kHz = 960 bytes
            frame_size = 960
            offset = 0
            voiced_frames = 0
            total_frames = 0
            
            while offset + frame_size < len(raw_audio):
                frame = raw_audio[offset:offset+frame_size]
                if vad.is_speech(frame, 16000):
                    voiced_frames += 1
                total_frames += 1
                offset += frame_size
                
            if total_frames > 10:
                ratio = voiced_frames / total_frames
                if ratio < 0.005: # < 0.5% de voz
                    # print(f"DEBUG VAD: Sem voz detec ({ratio:.1%}), skip Whisper.")
                    return ""
        except Exception:
            pass # Falha silenciosa no VAD, segue pro Whisper normal

        segments, _ = self.model.transcribe(file_path, language="pt")
        text = " ".join([s.text for s in segments]).strip().lower()
        return text

    def classify(self, file_path):
        print(f"Analisando: {os.path.basename(file_path)}")
        y, sr = self.load_audio(file_path)
        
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

        # 1. Detectar Ligação Muda (Silêncio Absoluto/Baixo RMS)
        is_silence, rms_val = self.detect_silence(y)
        duration = len(y) / sr
        
        if is_silence:
            # NOVA LÓGICA DE DURAÇÃO E RMS (Refinada v3.0)
            
            # 1. Silêncio Técnico/Absoluto (RMS < 0.002) -> LIGAÇÃO MUDA
            if rms_val < 0.002:
                 result["classificacao"] = "LIGAÇÃO MUDA"
                 result["detalhes"] = f"Silêncio Técnico (Sem áudio) - RMS: {rms_val:.5f}"
                 return result

            # 2. Lógica Temporal para Silêncio Ativo (0.002 < RMS < 0.05)
            # Existe "ar" na linha, mas ninguém fala.
            if duration <= 2.5:
                result["classificacao"] = "FALHA DE SINAL / REJEIÇÃO"
            elif 2.5 < duration < 8.0:
                 result["classificacao"] = "CLIENTE MUDO / DELAY"
            elif duration >= 9.5:
                 result["classificacao"] = "LINHA PRESA / PROBLEMA TÉCNICO"
            else:
                 result["classificacao"] = "CLIENTE MUDO" # Fallback (ex: 8.5s)
                 
            result["detalhes"] = f"RMS: {rms_val:.4f} - Dur: {duration:.1f}s"
            return result

        # 2. Detectar Atendimento de Máquina via Beep (Mas não retorna ainda!)
        # ... (código existente)
        is_beep, freq = self.detect_beep(y, sr)
        beep_details = ""
        if is_beep:
            beep_details = f"Beep detectado: {freq:.1f}Hz"

        # 3. Transcrever
        text = self.transcribe(file_path)
        result["transcricao"] = text
        
        # Limpeza básica para ignorar alucinações de silêncio do Whisper (ex: "..." ou ". .")
        clean_text = text.replace(".", "").replace(" ", "").strip()
        
        # FILTRO DE ALUCINAÇÕES (Novo)
        # Se o texto contiver frases de erro conhecidas, limpa o texto para forçar tratamento como silêncio/ruído
        if clean_text:
            for h in self.hallucinations:
                if h in text.lower():
                    # print(f"DEBUG: Alucinação detectada e removida: '{text}'")
                    clean_text = ""
                    break
        
        # DEBUG (Remover depois)
        # print(f"DEBUG [{os.path.basename(file_path)}]: Beep={is_beep}, Text='{text}', Clean='{clean_text}'")

        if not clean_text:
            # Tem áudio (não é silêncio absoluto), mas sem fala inteligível
             if is_beep:
                 # Vai ser tratado no bloco 4.2 abaixo
                 pass
             else:
                 # Sem beep e sem fala -> CLIENTE MUDO Clássico (ou Ruído)
                 if duration <= 2.5:
                    result["classificacao"] = "FALHA DE SINAL / REJEIÇÃO"
                 elif 2.5 < duration < 8.0:
                    result["classificacao"] = "CLIENTE MUDO / DELAY"
                 elif duration >= 9.5:
                    result["classificacao"] = "LINHA PRESA / PROBLEMA TÉCNICO"
                 else:
                    result["classificacao"] = "CLIENTE MUDO"
                 
                 result["detalhes"] = f"Mídia ativa sem fala detectada - Dur: {duration:.1f}s"
                 return result

        # 4. Analisar conteúdo textual
        
        # 4.1 Verificar Padrões Conhecidos (Prioridade MÁXIMA)
        
        # BUSCA SEMÂNTICA (RAG - NOVO)
        if len(text) > 5:
            rag_match, rag_score = self.rag.search(text, threshold=0.90)
            if rag_match and rag_score >= 0.90:
                 pattern_name = rag_match['padrao']
                 print(f"   🎯 RAG HIT: {pattern_name} (Score: {rag_score:.3f})")
                 result["classificacao"] = "ATENDIMENTO DE PADRÃO CONHECIDO"
                 result["detalhes"] = f"RAG Semantic Match: {pattern_name} (Conf: {rag_score:.2f})"
                 return result

        # Se der match aqui, sobrescreve qualquer beep
        for pattern_text, pattern_name in self.known_patterns.items():
            if pattern_text in text:
                result["classificacao"] = "ATENDIMENTO DE PADRÃO CONHECIDO"
                result["detalhes"] = f"Padrão identificado: {pattern_name}"
                return result

        # 4.2 Se não for padrão conhecido, mas tinha beep
        if is_beep:
            # print(f"DEBUG: Entering Step 4.2 block. Clean text len: {len(clean_text) if clean_text else 0}")
            
            # Reutiliza clean_text calculado anteriormente
            clean_text_check = clean_text 
            
            if clean_text_check and len(clean_text_check) > 5:
                # Tem fala e tem beep -> Provável Secretária Eletrônica falando
                result["classificacao"] = "ATENDIMENTO DE MÁQUINA"
                result["detalhes"] = f"{beep_details} + Texto: {text[:20]}..."
                return result
            else:
                # Tem Beep mas não tem fala relevante.
                # Assumimos que é sinalização de rede ou ruído tonal.
                
                # Garante que temos max_rms calculado
                local_rms = librosa.feature.rms(y=y)[0]
                local_max_rms = np.max(local_rms)
                
                # CÁLCULO DE DURAÇÃO DO ÁUDIO
                duration = len(y) / sr
                
                # LÓGICA DE CLASSIFICAÇÃO POR DURAÇÃO (Pedido do Usuário)
                # 0 - 2 seg -> FALHA DE SINAL / REJEIÇÃO
                # 3 - 7 seg -> CLIENTE MUDO / DELAY
                # +10 seg -> LINHA PRESA / PROBLEMA TÉCNICO
                
                # Default Logic (Silêncio / Low RMS)
                final_classification = "LIGAÇÃO MUDA"
                base_detail = "Beep Isolado (Sinalização)"
                
                # Se tiver volume considerável, pode ser Cliente Mudo
                if local_max_rms >= 0.05:
                     final_classification = "CLIENTE MUDO"
                     base_detail = "Mídia ativa com tom continuo"

                # Refinamento por Duração (Sobrescreve a classificação base)
                # Adicionando tolerâncias para evitar buracos (2.1s, 8.5s...)
                if duration <= 2.9: 
                    final_classification = "FALHA DE SINAL / REJEIÇÃO"
                elif 2.9 < duration < 9.0: 
                    final_classification = "CLIENTE MUDO / DELAY"
                elif duration >= 9.0: 
                    final_classification = "LINHA PRESA / PROBLEMA TÉCNICO"
                    
                result["classificacao"] = final_classification
                result["detalhes"] = f"{base_detail} - Sem fala útil - Dur: {duration:.1f}s"
                return result

        # 4.3 Verificar Gatilhos de Máquina e Operadora
        for category, triggers in self.triggers.items():
            for trigger in triggers:
                if trigger in text:
                    result["classificacao"] = category
                    result["detalhes"] = f"Gatilho: '{trigger}'"
                    return result

        if len(text.split()) > 10 and "alô" not in text:
             # Se texto longo sem saudação e não caiu em padrões acima, provavelmente é robô/máquina genérica
             result["classificacao"] = "ATENDIMENTO DE MÁQUINA"
             result["detalhes"] = "Texto longo sem saudação (Genérico)"
             # ---------------------------------------------------------
        # PÓS-PROCESSAMENTO / NORMALIZAÇÃO
        # ---------------------------------------------------------
        return self.normalize_result(result)

    def normalize_result(self, result):
        """
        Mapeia as categorias técnicas detalhadas para as 5 categorias canônicas do sistema legado.
        """
        cat = result.get("classificacao", "").upper()
        
        # Mapeamento de Normalização
        # LIGAÇÃO MUDA (RMS < 0.002 ou Falha Rápida)
        if "LIGAÇÃO MUDA" in cat or "FALHA DE SINAL" in cat or "REJEIÇÃO" in cat:
            result["classificacao"] = "ligação muda"
            
        # CLIENTE MUDO (Silêncio Ativo, Linha Presa, Delay)
        elif "CLIENTE MUDO" in cat or "LINHA PRESA" in cat or "PROBLEMA TÉCNICO" in cat:
            result["classificacao"] = "cliente mudo"
            
        # MÁQUINA (Beep, Voice Mail, Secretaria)
        elif "MÁQUINA" in cat or "MAQUINA" in cat:
            result["classificacao"] = "atendimento de maquina"
            
        # OPERADORA (Não existe, fora de área)
        elif "OPERADORA" in cat:
            result["classificacao"] = "anúncio_da_operadora"
            
        # PADRÃO CONHECIDO (RAG, Texto Exato)
        elif "PADRÃO" in cat or "PADRAO" in cat:
            result["classificacao"] = "atendimento de padrão conhecido"
            
        # HUMANO (Não mapeado nas 5 originais, mantemos ou jogamos para Padrão?)
        # Por segurança, mantemos como HUMANO para destaque, a não ser que o usuário peça para mudar.
        elif "HUMANO" in cat:
             result["classificacao"] = "HUMANO" # (Pode ser alterado para 'atendimento humano' se desejar)

        # Se chegou aqui, tem fala mas não caiu nas regras conhecidas.
        # Provavelmente humano ou algo não mapeado.
        elif "FALA DETECTADA" in cat:
            result["classificacao"] = "HUMANO"
            result["detalhes"] = "Humano ou Padrão Novo"

        return result

    def process_batch(self, input_path, output_csv="relatorios/relatorio_chamadas.csv"):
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

        # Garante que o diretório de saída existe
        output_dir = os.path.dirname(output_csv)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)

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
    parser.add_argument("--output", default="relatorios/relatorio_chamadas.csv", help="Nome do arquivo CSV de saída")
    args = parser.parse_args()

    if not os.path.exists(args.input_path):
        print("Entrada não encontrada.")
        exit(1)

    classifier = CallClassifier()
    classifier.process_batch(args.input_path, args.output)
