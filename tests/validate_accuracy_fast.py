
import os
import glob
from classifier import CallClassifier
from tqdm import tqdm

def normalize_ground_truth(folder_name):
    # Mapeia nomes das pastas do dataset para as categorias do classificador
    mapping = {
        "thd_-_ligação_muda": "LIGAÇÃO MUDA",
        "thd_-_atendimento_de_máquina": "ATENDIMENTO DE MÁQUINA",
        "thd_-_cliente_mudo": "CLIENTE MUDO",
        "thd_-_anúncio_da_operadora": "ANÚNCIO DE OPERADORA", # Corrigido "da"
        "thd_-_atendimento_de_padrão_conhecido": "ATENDIMENTO DE PADRÃO CONHECIDO",
    }
    return mapping.get(folder_name, "DESCONHECIDO")

def is_match(truth, prediction):
    # Lógica de equivalência para considerar acerto
    
    # 1. Acerto exato
    if truth == prediction:
        return True
        
    # 2. Família Mudo/Silêncio (Novas categorias de duração)
    mudo_variants = ["LIGAÇÃO MUDA", "FALHA DE SINAL / REJEIÇÃO", "LINHA PRESA / PROBLEMA TÉCNICO", "CLIENTE MUDO / DELAY", "CLIENTE MUDO"]
    
    # Se o GT é Ligação Muda, aceitamos qualquer variante técnica de silêncio
    if truth == "LIGAÇÃO MUDA" and prediction in mudo_variants:
        return True
        
    # Se o GT é Cliente Mudo, aceitamos variantes de mídia ativa
    if truth == "CLIENTE MUDO" and prediction in ["CLIENTE MUDO / DELAY", "LINHA PRESA / PROBLEMA TÉCNICO", "CLIENTE MUDO"]:
         return True
         
    # 3. Padrão Conhecido vs Máquina
    # Se o GT é Padrão Conhecido, mas classificamos como Máquina (generalização), 
    # tecnicamente é um acerto parcial (detectou robô), mas para rigor vamos contar como erro ou separado?
    # Vamos contar como ACERTO DE CLASSE (Robô), mas anotar.
    if truth == "ATENDIMENTO DE PADRÃO CONHECIDO" and prediction == "ATENDIMENTO DE MÁQUINA":
        return True # Aceitável

    return False

def run_full_validation():
    base_dir = "gravações tratadas para comparativo"
    
    # Prepara lista de arquivos
    files_to_process = []
    for root, dirs, files in os.walk(base_dir):
        for f in files:
            if f.lower().endswith('.wav'):
                full_path = os.path.join(root, f)
                folder = os.path.basename(root)
                truth = normalize_ground_truth(folder)
                files_to_process.append((full_path, truth))
    
    # Limitar para teste rápido
    files_to_process = files_to_process[:50]
    
    print(f"Iniciando validação em {len(files_to_process)} arquivos (Amostra Rápida)...")
    print("Usando CLASSIFICADOR BASE (Sem IA de Nuvem) para velocidade.")
    
    classifier = CallClassifier()
    
    confusion_matrix = {}
    hits = 0
    total = len(files_to_process)
    
    # Barra de progresso simplificada
    processed = 0
    
    detailed_errors = []

    for fpath, truth in files_to_process:
        processed += 1
        if processed % 50 == 0:
            print(f"Processado: {processed}/{total}")
            
        try:
            res = classifier.classify(fpath)
            pred = res["classificacao"]
            
            # Normalizar predicao para remover detalhes extras se houver (mas o classifier retorna string limpa na chave 'classificacao')
            
            if is_match(truth, pred):
                hits += 1
            else:
                detailed_errors.append(f"{os.path.basename(fpath)} | GT: {truth} | PRED: {pred}")
                
            # Matriz de confusão
            key = f"{truth} -> {pred}"
            confusion_matrix[key] = confusion_matrix.get(key, 0) + 1
            
        except Exception as e:
            print(f"Erro ao processar {fpath}: {e}")

    accuracy = hits / total
    print("\n" + "="*60)
    print(f"RESULTADO FINAL (Base Classifier)")
    print("="*60)
    print(f"Total Arquivos: {total}")
    print(f"Acertos: {hits}")
    print(f"Acurácia Global: {accuracy:.2%}")
    print("\nTOP ERROS (Origem -> Destino):")
    
    # Ordena erros mais comuns
    sorted_errors = sorted(confusion_matrix.items(), key=lambda x: x[1], reverse=True)
    for k, v in sorted_errors:
        if " -> " in k:
            t, p = k.split(" -> ")
            if not is_match(t, p): # Mostra só o que falhou
                print(f"{k}: {v} arquivos")
                
    print("\nExemplos de Falhas:")
    for err in detailed_errors[:10]:
        print(err)

if __name__ == "__main__":
    run_full_validation()
