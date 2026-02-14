
import os
import shutil
import argparse
import pandas as pd
import numpy as np
import librosa
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from tqdm import tqdm
import sys
import logging

# Adiciona diretório raiz e src ao path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

# Importa módulos internos
# O classifier_llm é OPCIONAL (depende de google-genai que pode não estar instalado)
# Se não estiver disponível, o script roda sem transcrição Whisper e sem dupla checagem LLM
SmartCallClassifier = None
try:
    from classifier_llm import SmartCallClassifier
except ImportError as e:
    logging.warning(f"classifier_llm não disponível ({e}). Script rodará sem LLM/Whisper.")

try:
    from diarization import SpeakerDiarizer
except ImportError as e:
    print(f"Erro CRÍTICO: Módulo diarization não encontrado: {e}")
    sys.exit(1)

# Importa o novo módulo forense
try:
    from src import forensic_analyzer
except ImportError:
    logging.error("Módulo src.forensic_analyzer não encontrado!")
    sys.exit(1)

# Configuração de Logs
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Funções auxiliares movidas para src/forensic_analyzer.py

def analyze_file(file_path, classifier, diarizer):
    """
    Analisa um arquivo usando Lógica Forense Modular (6 Camadas).
    """
    result = {
        "arquivo": os.path.basename(file_path),
        "caminho_completo": file_path,
        "classificacao_original": "ROBÔ/URA", # Assumido pois está na quarentena
        "nova_classificacao": None,
        "motivo": "",
        "transcricao": "",
        "score_sintetico": 0.0,
        "num_speakers": 0,
        "overlap_ratio": 0.0,
        "spectral_rolloff": 0.0,
        "spectral_flatness": 0.0,
        "spectral_centroid_std": 0.0
    }

    try:
        # 1. Análise Espectral (Física) - Via Módulo
        spectral = forensic_analyzer.analyze_spectral_features(file_path)
        if spectral:
            result["spectral_rolloff"] = spectral["rolloff_mean"]
            result["spectral_flatness"] = spectral["flatness_mean"]
            result["spectral_centroid_std"] = spectral["centroid_std"]
        
        # 2. Diarização (Comportamental/Contagem)
        num_speakers = 0
        turns = 0
        overlap_ratio = 0.0
        is_likely_human_dialogue = False
        
        # Diarização
        try:
            diar_result = diarizer.process_file(file_path)
            
            # Se a diarização retornou erro crítico (ex: arquivo corrompido), aborta e marca erro
            if diar_result.get("error", "").startswith("CORRUPTED_FILE"):
                result["nova_classificacao"] = "ERRO"
                result["motivo"] = diar_result["error"]
                return result
            
            if "error" in diar_result:
                logging.warning(f"Erro diarização: {diar_result['error']}")
            else:
                num_speakers = diar_result.get("num_speakers", 0)
                turns = diar_result.get("turns", 0)
                overlap_ratio = diar_result.get("overlap_ratio", 0.0)
                is_likely_human_dialogue = diar_result.get("is_likely_human_dialogue", False)
                
        except Exception as e:
            logging.error(f"Erro ao rodar diarização: {e}")
            # Define um diar_result padrão para que o script continue
            diar_result = {
                "num_speakers": 0, "turns": 0, "speakers": [], 
                "overlap_duration": 0.0, "speaking_duration": 0.0,
                "total_duration": 0.0, "overlap_ratio": 0.0,
                "is_likely_human_dialogue": False
            }

        result["num_speakers"] = num_speakers
        result["overlap_ratio"] = overlap_ratio

        # 3. Transcrição (Semântica) - Opcional
        transcricao = ""
        if classifier is not None:
            try:
                # Usa o transcribe do classifier se disponível
                if hasattr(classifier, 'transcribe'):
                    transcricao = classifier.transcribe(file_path)
                else:
                    transcricao = "(Transcribe method missing)"
            except Exception:
                transcricao = ""
        else:
            transcricao = "(Whisper indisponível)"
            
        result["transcricao"] = transcricao

        # 4. Cálculo do Score Forense - Via Módulo
        score, details = forensic_analyzer.compute_forensic_score(
            overlap_ratio, turns, spectral, num_speakers, transcricao, is_likely_human_dialogue
        )
        
        result["score_sintetico"] = score

        # 5. Decisão Final (com Tira-Teima LLM)
        # Limiares: <= -0.2 (Humano), >= 0.4 (Robô), Entre = Incerto
        if score <= -0.2:
            result["nova_classificacao"] = "HUMANO"
            details.append("Score Baixo (Evidência Humana Forte)")
        elif score >= 0.4:
            result["nova_classificacao"] = "ROBÔ/URA" 
            details.append("Score Alto (Evidência Robô Forte)")
        else:
            # Zona Cinza: Aciona o "Juiz" (LLM)
            if classifier is not None:
                logging.info(f"⚖️ Score incerto ({score:.2f}), acionando LLM para tira-teima...")
                veredicto, justificativa = forensic_analyzer.forensic_llm_check(
                    classifier, transcricao, score, details, spectral, num_speakers, overlap_ratio
                )
                
                if veredicto == "HUMANO":
                    result["nova_classificacao"] = "HUMANO (LLM)"
                    details.append(f"LLM: Humano ({justificativa})")
                elif veredicto == "ROBO":
                    result["nova_classificacao"] = "ROBÔ/URA (LLM)"
                    details.append(f"LLM: Robô ({justificativa})")
                else:
                    result["nova_classificacao"] = "INCERTO (LLM)"
                    details.append(f"LLM: Indeciso ({justificativa})")
            else:
                result["nova_classificacao"] = "INCERTO (SEM LLM)"
                details.append("Score Incerto e LLM indisponível")

        result["motivo"] = ", ".join(details)

    except Exception as e:
        logging.error(f"Erro geral ao analisar {file_path}: {e}")
        traceback.print_exc()
        result["motivo"] = f"Erro: {str(e)}"
        result["nova_classificacao"] = "ERRO"

    return result

def move_to_error_quarantine(file_path, error_msg, base_folder):
    """
    Move arquivos corrompidos ou com erro crítico para uma pasta de quarentena.
    Isso evita que erros passem despercebidos, mas mantém o fluxo principal rodando.
    """
    try:
        error_dir = os.path.join(os.path.dirname(base_folder), "quarentena_erros")
        os.makedirs(error_dir, exist_ok=True)
        
        target_path = os.path.join(error_dir, os.path.basename(file_path))
        shutil.move(file_path, target_path)
        
        # Salva o motivo do erro num arquivo de texto ao lado
        with open(target_path + ".txt", "w") as f:
            f.write(f"Arquivo: {file_path}\n")
            f.write(f"Data: {datetime.now()}\n")
            f.write(f"Erro: {error_msg}\n")
            
        logging.warning(f"🚫 Arquivo movido para quarentena de ERROS: {target_path}")
        return True
    except Exception as e:
        logging.error(f"Falha ao mover para quarentena de erros: {e}")
        return False

def process_folder(folder_path, dry_run=False):
    """
    Processa uma pasta de padrões.
    """
    print(f"\n🔍 Analisando pasta: {folder_path}")
    print(f"Modo: {'SIMULAÇÃO (DRY-RUN)' if dry_run else 'EXECUÇÃO REAL'}")
    
    # Inicializa modelos
    classifier = None
    if SmartCallClassifier is not None:
        try:
            # Configura Gemini como Principal, e Groq como Fallback "Sticky" (se Gemini falhar, muda pra Groq e fica)
            classifier = SmartCallClassifier(device="cpu", use_groq_first=False)  # Whisper
        except Exception as e:
            logging.warning(f"Não foi possível inicializar o classificador LLM: {e}")
    
    if classifier is None:
        logging.info("Rodando SEM transcrição Whisper e SEM dupla checagem LLM.")
    
    diarizer = SpeakerDiarizer()  # Pyannote (Community + Overlap)
    
    # Lista arquivos WAV/MP3
    files = [os.path.join(folder_path, f) for f in os.listdir(folder_path) 
             if f.lower().endswith(('.wav', '.mp3'))]
    
    print(f"Encontrados {len(files)} arquivos.")
    
    results = []
    quarentena_dir = os.path.join(os.path.dirname(folder_path), "quarentena_humanos", os.path.basename(folder_path))
    
    # Define report_path antes do loop para salvamento parcial
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    os.makedirs("relatorios", exist_ok=True)
    report_path = f"relatorios/limpeza_espectral_{os.path.basename(folder_path)}_{timestamp}.csv"
    
    for i, f in enumerate(tqdm(files, desc="Processando")):
        res = analyze_file(f, classifier, diarizer)
        results.append(res)
        
        # Hardening: Se deu erro (ex: arquivo corrompido), move para quarentena de ERROS
        if res["nova_classificacao"] == "ERRO":
            if not dry_run:
                move_to_error_quarantine(f, res["motivo"], folder_path)
            logging.error(f"⚠️ Falha em {os.path.basename(f)}: {res['motivo']}")
            continue

        if res["nova_classificacao"] == "HUMANO":
            if not dry_run:
                os.makedirs(quarentena_dir, exist_ok=True)
                try:
                    shutil.move(f, os.path.join(quarentena_dir, os.path.basename(f)))
                except Exception as e:
                    print(f"Erro ao mover {f}: {e}")

        # Salva Relatório Parcial a cada 10 arquivos (Segurança contra interrupção)
        if len(results) % 10 == 0:
            pd.DataFrame(results).to_csv(report_path, index=False)

    # Gera Relatório Final
    df = pd.DataFrame(results)
    
    os.makedirs("relatorios", exist_ok=True)
    if not df.empty:
        df.to_csv(report_path, index=False)
    
    print(f"\n✅ Concluído!")
    print(f"📄 Relatório salvo em: {report_path}")
    
    humanos = df[df["nova_classificacao"] == "HUMANO"].shape[0] if not df.empty else 0
    robos = df[df["nova_classificacao"] == "ROBÔ/URA"].shape[0] if not df.empty else 0
    
    print(f"📊 Resumo:")
    print(f"   👤 Detectados Humanos (Movidos): {humanos}")
    print(f"   🤖 Confirmados Robôs (Mantidos): {robos}")
    if humanos > 0 and not dry_run:
        print(f"   📁 Arquivos movidos para: {quarentena_dir}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Limpeza de Padrões com Análise Espectral e Overlap")
    parser.add_argument("folder", help="Pasta do padrão a ser limpo (ex: padrao123)")
    parser.add_argument("--dry-run", action="store_true", help="Simula sem mover arquivos")
    
    args = parser.parse_args()
    
    target_folder = args.folder
    # Se passar apenas o nome da pasta (ex: padrao123), procura no diretório de padrões
    if not os.path.isabs(target_folder) and not os.path.exists(target_folder):
        possible_path = os.path.join("Audio de atendimento de padrão conhecido", target_folder)
        if os.path.exists(possible_path):
            target_folder = possible_path
    
    if not os.path.exists(target_folder):
        print(f"❌ Pasta não encontrada: {target_folder}")
        sys.exit(1)
        
    process_folder(target_folder, dry_run=args.dry_run)
