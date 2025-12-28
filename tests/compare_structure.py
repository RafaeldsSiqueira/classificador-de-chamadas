
import os
import csv
import sys

def normalize_folder_name(folder_name):
    # Converte 'thd_-_atendimento_de_máquina' -> 'ATENDIMENTO DE MÁQUINA'
    name = folder_name.replace("thd_-_", "").replace("_", " ").upper()
    return name

def normalize_classification(class_name):
    # Remove prefixos de IA e caracteres extras
    name = class_name.replace("IA: ", "").strip().upper()
    return name

def main():
    ground_truth_dir = "/home/rafael/meu_classificador/gravações tratadas para comparativo"
    my_report_csv = "relatorios/relatorio_gravacoes_analise.csv"
    
    # 1. Carregar Ground Truth (Validado)
    truth_map = {} # filename -> category
    
    if not os.path.exists(ground_truth_dir):
        print("Diretório comparativo não encontrado.")
        return

    print("--- Carregando Ground Truth (Pastas) ---")
    file_count_gt = 0
    folders = [f for f in os.listdir(ground_truth_dir) if os.path.isdir(os.path.join(ground_truth_dir, f))]
    
    for folder in folders:
        normalized_cat = normalize_folder_name(folder)
        # Mapeamento manual de correções se necessário
        if "PADRÃO CONHECIDO" in normalized_cat:
             normalized_cat = "ATENDIMENTO DE PADRÃO CONHECIDO"
        
        folder_path = os.path.join(ground_truth_dir, folder)
        files = os.listdir(folder_path)
        for f in files:
            truth_map[f] = normalized_cat
            file_count_gt += 1
            
    print(f"Carregados {file_count_gt} arquivos de referência em {len(folders)} categorias.\n")

    # 2. Carregar Minhas Previsões
    pred_map = {} # filename -> category
    
    if not os.path.exists(my_report_csv):
        print("Relatório de análise não encontrado.")
        return

    print("--- Carregando Previsões do Classificador ---")
    with open(my_report_csv, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            fname = row['arquivo']
            raw_class = row['classificacao']
            
            # Normalização (ex: "IA: HUMANO" -> "HUMANO")
            clean_class = normalize_classification(raw_class)
            
            # Tratamentos Especiais de Equivalência
            # Se classifiquei como "FALA DETECTADA", pode ser um "PADRÃO CONHECIDO" que não mapeei ou "HUMANO"
            # Vamos manter o clean_class original para comparar
            
            pred_map[fname] = clean_class

    print(f"Carregadas {len(pred_map)} previsões.\n")

    # 3. Comparação
    matches = 0
    mismatches = 0
    not_found = 0
    
    # Para matriz de confusão: keys = (Truth, Prediction) -> count
    confusion_matrix = {}
    
    # Lista de divergências
    divergencias = []

    for filename, true_cat in truth_map.items():
        if filename not in pred_map:
            not_found += 1
            continue
            
        pred_cat = pred_map[filename]
        
        # Ajuste Fino de Equivalência para cálculo de acurácia
        is_match = (pred_cat == true_cat)
        
        # Exemplo: Se verdade é Padrão Conhecido, mas eu disse Máquina, é erro ou acerto parcial?
        # Vamos ser rígidos: tem que bater a categoria.
        
        # Exception: "FALA DETECTADA (NÃO CLASSIFICADO)" vs "HUMANO" -> Talvez a pasta GT não tenha Humano?
        # A pasta GT tem: Anuncio, Maquina, Padrao, Cliente Mudo, Ligacao Muda.
        # Se eu classifiquei como HUMANO (IA), e a pasta é outra coisa, é erro.
        
        if is_match:
            matches += 1
        else:
            mismatches += 1
            divergencias.append((filename, true_cat, pred_cat))
            
        # Matriz
        key = (true_cat, pred_cat)
        confusion_matrix[key] = confusion_matrix.get(key, 0) + 1

    # 4. Relatório
    total_compared = matches + mismatches
    accuracy = (matches / total_compared * 100) if total_compared > 0 else 0
    
    print("--- RESULTADOS DA COMPARAÇÃO ---")
    print(f"Total Comparado: {total_compared}")
    print(f"ACERTOS: {matches}")
    print(f"ERROS: {mismatches}")
    print(f"Não processados: {not_found}")
    print(f"ACURÁCIA: {accuracy:.2f}%")
    
    print("\n--- MATRIZ DE CONFUSÃO (Real -> Previsto) ---")
    # Pega todas as categorias unicas para exibir bonito
    all_cats = sorted(list(set([k[0] for k in confusion_matrix.keys()] + [k[1] for k in confusion_matrix.keys()])))
    
    for truth in sorted(list(set([k[0] for k in confusion_matrix.keys()]))):
        print(f"\nREAL: {truth}")
        for pred in sorted(list(set([k[1] for k in confusion_matrix.keys() if k[0] == truth]))):
            count = confusion_matrix.get((truth, pred), 0)
            print(f"   -> Previsto: {pred.ljust(30)}: {count}")

    print("\n--- DIVERGÊNCIAS (Primeiras 20) ---")
    print(f"{'Arquivo'.ljust(40)} | {'Real'.ljust(30)} | {'Previsto'}")
    for d in divergencias[:20]:
         print(f"{d[0][:40].ljust(40)} | {d[1].ljust(30)} | {d[2]}")

if __name__ == "__main__":
    main()
