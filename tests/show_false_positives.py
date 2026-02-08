
import os
import csv
import sys

def normalize_folder_name(folder_name):
    # Converte thd_-_atendimento_de_máquina -> ATENDIMENTO DE MÁQUINA
    name = folder_name.replace("thd_-_", "").replace("_", " ").upper()
    return name

def main():
    ground_truth_dir = "/home/rafael/meu_classificador/gravações tratadas para comparativo"
    my_report_csv = "relatorios/relatorio_gravacoes_analise.csv"
    
    # 1. Carregar Ground Truth
    truth_map = {}
    if os.path.exists(ground_truth_dir):
        folders = [f for f in os.listdir(ground_truth_dir) if os.path.isdir(os.path.join(ground_truth_dir, f))]
        for folder in folders:
            normalized_cat = normalize_folder_name(folder)
            folder_path = os.path.join(ground_truth_dir, folder)
            files = os.listdir(folder_path)
            for f in files:
                truth_map[f] = normalized_cat

    # 2. Carregar Previsões e Filtrar Erros
    print(f"{'Arquivo'.ljust(45)} | {'Real'.ljust(20)} | {'Detalhes Detectados (Por que errou?)'}")
    print("-" * 100)
    
    count = 0
    with open(my_report_csv, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            fname = row['arquivo']
            pred_class = row['classificacao'].upper()
            details = row['detalhes']
            
            # Se não temos a verdade para esse arquivo, pula
            if fname not in truth_map:
                continue
                
            true_class = truth_map[fname]
            
            # Critério: Previu MAQUINA, mas era MUDA/CLIENTE MUDO
            if "MÁQUINA" in pred_class and ("MUDA" in true_class or "CLIENTE" in true_class):
                print(f"{fname.ljust(45)} | {true_class.ljust(20)} | {details}")
                count += 1
                if count >= 10:
                    break

if __name__ == "__main__":
    main()
