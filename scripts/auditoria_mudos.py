import os
import csv
import sys
import numpy as np
# Add src to path to import classifier
sys.path.append(os.path.join(os.path.dirname(__file__), '../src'))
from classifier import CallClassifier

def auditar_mudos(csv_path):
    print(f"🔍 Auditando arquivos 'LIGAÇÃO MUDA' em: {csv_path}")
    
    # Inicializa classificador
    classifier = CallClassifier(device="cpu")
    
    files_to_audit = []
    
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row['classificacao'] == 'LIGAÇÃO MUDA':
                # Tenta usar caminho completo, se não tiver, tenta construir
                path = row.get('caminho_completo')
                if not path or not os.path.exists(path):
                    # Tenta achar o arquivo pelo nome na pasta original (hardcoded para este teste)
                    base_dir = "/home/rafael/meu_classificador/relatorios/arquivos_classificados_20260207_132627/LIGAÇÃO MUDA"
                    path = os.path.join(base_dir, os.path.basename(row['arquivo']))
                
                if os.path.exists(path):
                    files_to_audit.append(path)
    
    print(f"📄 Encontrados {len(files_to_audit)} arquivos para auditoria.\n")
    print(f"{'ARQUIVO':<30} | {'RMS':<8} | {'TRANSCRICÃO RAW':<40} | {'HALLUCINATION?':<15} | {'MOTIVO'}")
    print("-" * 120)

    for file_path in files_to_audit:
        filename = os.path.basename(file_path)
        
        # 1. Analisa RMS
        y, sr = classifier.load_audio(file_path)
        rms = np.sqrt(np.mean(y**2))
        
        # 2. Força Transcrição (Bypassing filters inside classify, using transcribe directly)
        # O método transcribe já tem o filtro de alucinação, vamos capturar o que ele retorna
        # Mas para auditar, queremos ver o texto *antes* do filtro se possível.
        # O método classifier.transcribe retorna string vazia se for alucinação.
        # Então vamos usar o whisper diretamente ou modificar a chamada para debug?
        # A melhor forma é chamar transcribe e ver se volta vazio.
        # Se voltar vazio, e o RMS não for ZERO, provavelmente foi filtrado.
        
        # Hack: Vamos chamar transcrição e se voltar vazio, tentamos inferir se foi hallucination
        # Recriando logica interna simplificada
        segments, _ = classifier.model.transcribe(
            y, 
            beam_size=5, 
            language="pt", 
            condition_on_previous_text=False,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=500)
        )
        
        full_text = " ".join([seg.text for seg in segments]).strip()
        
        is_hallucination = classifier.is_hallucination(full_text)
        
        msg_motivo = ""
        if rms < 0.001:
            msg_motivo = "Silêncio Absoluto (RMS < 0.001)"
        elif not full_text:
            msg_motivo = "Vazio (Sem fala detectada)"
        elif is_hallucination:
            msg_motivo = "ALUCINAÇÃO FILTRADA"
        else:
            msg_motivo = "?? (Deveria ter sido classificado)"

        print(f"{filename[:28]:<30} | {rms:.6f} | {full_text[:38]:<40} | {str(is_hallucination):<15} | {msg_motivo}")

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        csv_file = sys.argv[1]
    else:
        csv_file = "relatorios/resultado_lote_20260207_175708.csv"
        
    if not os.path.exists(csv_file):
        print(f"Erro: O arquivo '{csv_file}' não foi encontrado.")
        print("Uso: python scripts/auditoria_mudos.py <caminho_para_o_csv>")
        sys.exit(1)
        
    auditar_mudos(csv_file)
