
import os
import glob
import sys
import pandas as pd
from datetime import datetime

# Adiciona src ao path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))
from classifier_llm import SmartCallClassifier

TARGET_FILES = [
    "60023_055991895144_2025_10_27_16_3_58_245038432.WAV",
    "60007_011916721919_2025_11_4_17_0_32_246168356.WAV",
    "60068_037999141740_2025_10_27_12_49_58_244959158.WAV",
    "70015_016991851372_2025_11_4_10_47_25_246035979.WAV",
    "60007_012997977987_2025_10_30_15_57_53_245624383.WAV",
    "70035_016994402534_2025_10_27_15_34_42_245012451.WAV",
    "60043_031982725716_2025_11_5_15_27_21_246314828.WAV",
    "70015_01239367633_2025_11_10_9_45_57_246618947.WAV",
    "60023_011994472997_2025_10_28_14_29_42_245356833.WAV",
    "60058_03132714788_2025_10_28_9_50_27_245174148.WAV",
    "70074_015981255580_2025_10_30_10_34_36_245546990.WAV",
    "60062_985641659_2025_10_28_11_30_52_245194914.WAV",
    "60023_011953027339_2025_11_5_14_46_5_246286558.WAV",
    "60042_053999736845_2025_11_7_17_22_7_246605599.WAV",
    "60058_019991291686_2025_11_11_12_33_58_246810803.WAV",
    "70035_013974224331_2025_10_30_15_33_26_245601331.WAV",
    "60042_012997280613_2025_10_27_17_26_11_245107770.WAV",
    "60068_019993039177_2025_10_29_10_38_45_245468148.WAV",
    "60042_031992003224_2025_11_10_15_59_49_246737069.WAV",
    "70029_017992085807_2025_11_6_9_46_46_246339835.WAV",
    "60023_019999655482_2025_11_4_15_31_46_246089538.WAV",
    "60007_035998154698_2025_11_4_15_31_38_246089361.WAV",
    "60062_017996252397_2025_11_3_14_10_59_245845950.WAV",
    "60070_01636274150_2025_10_31_11_34_6_245637918.WAV",
    "60023_055991895144_2025_10_27_16_3_58_245038432.WAV"
]

def find_files_recursive(filenames):
    found = []
    # Busca em todo o diretório do projeto
    base_dir = "/home/rafael/meu_classificador"
    print(f"Buscando {len(filenames)} arquivos recursivamente em {base_dir}...")
    
    # Cria mapa para O(1)
    target_set = set(filenames)
    found_map = {}
    
    # Varredura completa
    for root, dirs, files in os.walk(base_dir):
        # Otimização: Pular pastas muito grandes/inúteis
        if "venv" in root or ".git" in root or "node_modules" in root:
            continue
            
        for f in files:
            if f in target_set:
                found_map[f] = os.path.join(root, f)
                
    # Reconstrói lista na ordem solicitada
    for target in filenames:
        if target in found_map:
            found.append(found_map[target])
        else:
            print(f"⚠️ Aviso: Arquivo não encontrado: {target}")
            
    return found

def main():
    files_to_process = find_files_recursive(TARGET_FILES)
    
    # Remove duplicatas de caminho (caso o user tenha pedido o mesmo arquivo 2x)
    # Mas mantemos arquivos diferentes com mesmo nome (improvável aqui, mas ok)
    files_to_process = list(dict.fromkeys(files_to_process))
    
    print(f"Encontrados {len(files_to_process)} caminhos únicos.")
    
    classifier = SmartCallClassifier(model_size="large-v3-turbo")
    
    results = []
    start_time_all = datetime.now()
    
    for i, file_path in enumerate(files_to_process):
        print(f"\n[{i+1}/{len(files_to_process)}] Analisando: {os.path.basename(file_path)}")
        start_time = datetime.now()
        
        try:
            res = classifier.classify(file_path)
        except Exception as e:
            print(f"❌ Erro ao processar {file_path}: {e}")
            res = {"arquivo": os.path.basename(file_path), "erro": str(e)}
            
        elapsed = (datetime.now() - start_time).total_seconds()
        print(f"   ⏱️ Tempo: {elapsed:.2f}s | Class: {res.get('classificacao','')} | Detalhes: {res.get('detalhes','')}")
        results.append(res)
        
    total_elapsed = (datetime.now() - start_time_all).total_seconds()
    print(f"\n⏱️ Tempo Total: {total_elapsed:.2f}s (Média: {total_elapsed/len(files_to_process):.2f}s/arq)")

    # Salva relatório
    if results:
        df = pd.DataFrame(results)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = f"relatorios/bateria_teste_25_otimizado_{timestamp}.csv"
        
        # Ordena colunas
        cols = ['arquivo', 'classificacao', 'transcricao', 'detalhes', 'num_speakers', 'trocas_turno', 'duracao', 'rms']
        for c in cols:
            if c not in df.columns:
                df[c] = ""
        
        df[cols].to_csv(output_file, index=False)
        print(f"\n✅ Relatório salvo em: {output_file}")

if __name__ == "__main__":
    main()
