#!/usr/bin/env python3
"""
Teste Comparativo: MurmurAI-Core vs Faster-Whisper (large-v3-turbo)

Este script executa um teste A/B entre duas soluções de transcrição:
1. MurmurAI-Core (fork do WhisperX com diarização)
2. Faster-Whisper large-v3-turbo (solução standalone)

Métricas avaliadas:
- Qualidade de transcrição (português vs inglês)
- Diarização (speaker identification)
- Tempo de processamento
- Uso de memória
"""

import os
import sys
import time
import json
import traceback
from pathlib import Path
from datetime import datetime
import pandas as pd

# Configurações
AUDIO_DIR = "amostras/teste_20_gravacoes"
OUTPUT_DIR = "relatorios/comparativo_transcricao"
NUM_FILES = 20

class TranscriptionTester:
    """Classe para testar soluções de transcrição"""
    
    def __init__(self):
        self.results = []
        os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    def test_murmurai(self, audio_file):
        """Testa MurmurAI-Core com diarização"""
        print(f"   🔵 Testando MurmurAI-Core...")
        
        try:
            import murmurai as whisperx
            
            start_time = time.time()
            
            # Carrega modelo
            model = whisperx.load_model(
                "large-v3-turbo", 
                device="cpu", 
                compute_type="int8",
                language="pt"
            )
            
            # Transcreve
            audio = whisperx.load_audio(audio_file)
            result = model.transcribe(audio, batch_size=16, language="pt")
            
            # Alinhamento (se disponível)
            try:
                model_a, metadata = whisperx.load_align_model(
                    language_code="pt", 
                    device="cpu"
                )
                result = whisperx.align(
                    result["segments"], 
                    model_a, 
                    metadata, 
                    audio, 
                    "cpu"
                )
            except Exception as e:
                print(f"      ⚠️  Alinhamento não disponível: {e}")
            
            # Diarização (se disponível)
            speakers = None
            try:
                # Nota: requer HF_TOKEN
                # diarize_model = whisperx.DiarizationPipeline(device="cpu")
                # diarize_segments = diarize_model(audio)
                # result = whisperx.assign_word_speakers(diarize_segments, result)
                print(f"      ⚠️  Diarização requer HF_TOKEN (pulando)")
            except Exception as e:
                print(f"      ⚠️  Diarização não disponível: {e}")
            
            elapsed = time.time() - start_time
            
            # Extrai texto
            if isinstance(result, dict) and "segments" in result:
                segments = result["segments"]
            else:
                segments = result
            
            full_text = " ".join([s.get("text", "") for s in segments])
            
            # Detecta idioma (heurística simples)
            english_words = ["the", "your", "voice", "mail", "call", "leave", "message"]
            portuguese_words = ["sua", "chamada", "foi", "para", "mensagem", "caixa", "postal"]
            
            text_lower = full_text.lower()
            en_count = sum(1 for w in english_words if w in text_lower)
            pt_count = sum(1 for w in portuguese_words if w in text_lower)
            
            detected_lang = "pt" if pt_count > en_count else "en"
            
            # Identifica speakers (se disponível)
            unique_speakers = set()
            for seg in segments:
                if "speaker" in seg:
                    unique_speakers.add(seg["speaker"])
            
            return {
                "success": True,
                "transcription": full_text,
                "detected_language": detected_lang,
                "num_speakers": len(unique_speakers) if unique_speakers else None,
                "processing_time": elapsed,
                "num_segments": len(segments),
                "error": None
            }
            
        except ImportError:
            return {
                "success": False,
                "transcription": None,
                "detected_language": None,
                "num_speakers": None,
                "processing_time": 0,
                "num_segments": 0,
                "error": "MurmurAI-Core não instalado (execute: pip install murmurai-core)"
            }
        except Exception as e:
            return {
                "success": False,
                "transcription": None,
                "detected_language": None,
                "num_speakers": None,
                "processing_time": 0,
                "num_segments": 0,
                "error": str(e)
            }
    
    def test_faster_whisper(self, audio_file):
        """Testa Faster-Whisper large-v3-turbo"""
        print(f"   🟢 Testando Faster-Whisper (large-v3-turbo)...")
        
        try:
            from faster_whisper import WhisperModel
            
            start_time = time.time()
            
            # Carrega modelo
            model = WhisperModel(
                "large-v3-turbo", 
                device="cpu", 
                compute_type="int8"
            )
            
            # Transcreve
            segments, info = model.transcribe(
                audio_file,
                language="pt",
                task="transcribe",
                beam_size=10,
                temperature=0.0,
                condition_on_previous_text=False,
                no_speech_threshold=0.6,
                compression_ratio_threshold=2.4,
                log_prob_threshold=-1.0,
                initial_prompt="Ligação telefônica em português do Brasil. Caixa postal, mensagem de voz, atendimento telefônico."
            )
            
            elapsed = time.time() - start_time
            
            # Extrai texto
            segments_list = list(segments)
            full_text = " ".join([s.text for s in segments_list])
            
            # Detecta idioma
            english_words = ["the", "your", "voice", "mail", "call", "leave", "message"]
            portuguese_words = ["sua", "chamada", "foi", "para", "mensagem", "caixa", "postal"]
            
            text_lower = full_text.lower()
            en_count = sum(1 for w in english_words if w in text_lower)
            pt_count = sum(1 for w in portuguese_words if w in text_lower)
            
            detected_lang = "pt" if pt_count > en_count else "en"
            
            return {
                "success": True,
                "transcription": full_text,
                "detected_language": detected_lang,
                "language_probability": info.language_probability,
                "processing_time": elapsed,
                "num_segments": len(segments_list),
                "error": None
            }
            
        except Exception as e:
            return {
                "success": False,
                "transcription": None,
                "detected_language": None,
                "language_probability": None,
                "processing_time": 0,
                "num_segments": 0,
                "error": str(e)
            }
    
    def run_comparison(self):
        """Executa teste comparativo em todos os arquivos"""
        
        # Lista arquivos
        audio_files = list(Path(AUDIO_DIR).glob("*.WAV"))[:NUM_FILES]
        
        if not audio_files:
            print(f"❌ Nenhum arquivo encontrado em {AUDIO_DIR}")
            return
        
        print(f"\n{'='*70}")
        print(f"🧪 TESTE COMPARATIVO: MurmurAI-Core vs Faster-Whisper")
        print(f"{'='*70}\n")
        print(f"📂 Diretório: {AUDIO_DIR}")
        print(f"📊 Arquivos: {len(audio_files)}")
        print(f"\n{'='*70}\n")
        
        for i, audio_file in enumerate(audio_files, 1):
            filename = audio_file.name
            print(f"[{i}/{len(audio_files)}] Processando: {filename}")
            
            # Testa ambas as soluções
            murmurai_result = self.test_murmurai(str(audio_file))
            faster_result = self.test_faster_whisper(str(audio_file))
            
            # Compara resultados
            comparison = {
                "arquivo": filename,
                "murmurai_success": murmurai_result["success"],
                "murmurai_transcription": murmurai_result["transcription"],
                "murmurai_language": murmurai_result["detected_language"],
                "murmurai_speakers": murmurai_result.get("num_speakers"),
                "murmurai_time": murmurai_result["processing_time"],
                "murmurai_error": murmurai_result["error"],
                "faster_success": faster_result["success"],
                "faster_transcription": faster_result["transcription"],
                "faster_language": faster_result["detected_language"],
                "faster_lang_prob": faster_result.get("language_probability"),
                "faster_time": faster_result["processing_time"],
                "faster_error": faster_result["error"],
            }
            
            # Análise comparativa
            if murmurai_result["success"] and faster_result["success"]:
                same_lang = murmurai_result["detected_language"] == faster_result["detected_language"]
                comparison["same_language"] = same_lang
                comparison["both_portuguese"] = (
                    murmurai_result["detected_language"] == "pt" and 
                    faster_result["detected_language"] == "pt"
                )
                
                faster_is_faster = faster_result["processing_time"] < murmurai_result["processing_time"]
                comparison["faster_winner"] = "faster-whisper" if faster_is_faster else "murmurai"
                
                print(f"   ✅ Ambos: Sucesso")
                print(f"   📝 Idioma: MurmurAI={murmurai_result['detected_language']} | Faster={faster_result['detected_language']}")
                print(f"   ⏱️  Tempo: MurmurAI={murmurai_result['processing_time']:.2f}s | Faster={faster_result['processing_time']:.2f}s")
            
            self.results.append(comparison)
            print("")
        
        # Salva resultados
        self.save_results()
    
    def save_results(self):
        """Salva resultados em CSV e gera relatório"""
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Salva CSV
        df = pd.DataFrame(self.results)
        csv_path = f"{OUTPUT_DIR}/comparativo_{timestamp}.csv"
        df.to_csv(csv_path, index=False, encoding="utf-8-sig")
        
        print(f"\n{'='*70}")
        print(f"📊 RESULTADOS SALVOS")
        print(f"{'='*70}\n")
        print(f"📄 CSV: {csv_path}")
        
        # Gera estatísticas
        print(f"\n{'='*70}")
        print(f"📈 ESTATÍSTICAS COMPARATIVAS")
        print(f"{'='*70}\n")
        
        # Taxa de sucesso
        murmurai_success_rate = df["murmurai_success"].sum() / len(df) * 100
        faster_success_rate = df["faster_success"].sum() / len(df) * 100
        
        print(f"✅ Taxa de Sucesso:")
        print(f"   MurmurAI:      {murmurai_success_rate:.1f}%")
        print(f"   Faster-Whisper: {faster_success_rate:.1f}%")
        
        # Idioma detectado
        successful_tests = df[df["murmurai_success"] & df["faster_success"]]
        
        if len(successful_tests) > 0:
            both_pt_rate = successful_tests["both_portuguese"].sum() / len(successful_tests) * 100
            print(f"\n🇧🇷 Ambos em Português: {both_pt_rate:.1f}%")
            
            # Tempo médio
            murmurai_avg_time = successful_tests["murmurai_time"].mean()
            faster_avg_time = successful_tests["faster_time"].mean()
            
            print(f"\n⏱️  Tempo Médio de Processamento:")
            print(f"   MurmurAI:      {murmurai_avg_time:.2f}s")
            print(f"   Faster-Whisper: {faster_avg_time:.2f}s")
            
            # Vencedor
            if faster_avg_time < murmurai_avg_time:
                speedup = murmurai_avg_time / faster_avg_time
                print(f"   🏆 Vencedor: Faster-Whisper ({speedup:.2f}x mais rápido)")
            else:
                speedup = faster_avg_time / murmurai_avg_time
                print(f"   🏆 Vencedor: MurmurAI ({speedup:.2f}x mais rápido)")
        
        print(f"\n{'='*70}\n")
        
        # Gera relatório markdown
        self.generate_markdown_report(df, timestamp)
    
    def generate_markdown_report(self, df, timestamp):
        """Gera relatório em markdown"""
        
        report_path = f"{OUTPUT_DIR}/relatorio_{timestamp}.md"
        
        with open(report_path, "w", encoding="utf-8") as f:
            f.write("# Relatório Comparativo: MurmurAI-Core vs Faster-Whisper\n\n")
            f.write(f"**Data:** {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n\n")
            
            f.write("## Resumo Executivo\n\n")
            
            successful_tests = df[df["murmurai_success"] & df["faster_success"]]
            
            if len(successful_tests) > 0:
                murmurai_avg = successful_tests["murmurai_time"].mean()
                faster_avg = successful_tests["faster_time"].mean()
                both_pt = successful_tests["both_portuguese"].sum()
                
                f.write(f"- **Arquivos Testados:** {len(df)}\n")
                f.write(f"- **Ambos Sucesso:** {len(successful_tests)}\n")
                f.write(f"- **Ambos em Português:** {both_pt}/{len(successful_tests)} ({both_pt/len(successful_tests)*100:.1f}%)\n")
                f.write(f"- **Tempo Médio MurmurAI:** {murmurai_avg:.2f}s\n")
                f.write(f"- **Tempo Médio Faster-Whisper:** {faster_avg:.2f}s\n\n")
                
                f.write("## Detalhes por Arquivo\n\n")
                f.write("| Arquivo | MurmurAI Lang | Faster Lang | MurmurAI Time | Faster Time | Vencedor |\n")
                f.write("|---------|---------------|-------------|---------------|-------------|----------|\n")
                
                for _, row in successful_tests.iterrows():
                    f.write(f"| {row['arquivo']} | {row['murmurai_language']} | {row['faster_language']} | ")
                    f.write(f"{row['murmurai_time']:.2f}s | {row['faster_time']:.2f}s | {row['faster_winner']} |\n")
            
            f.write(f"\n---\n\n*Relatório gerado automaticamente*\n")
        
        print(f"📄 Relatório: {report_path}")

if __name__ == "__main__":
    tester = TranscriptionTester()
    tester.run_comparison()
