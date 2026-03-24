import csv
import os
import shutil
import sys
import unicodedata

def organize_from_csv(csv_path, output_dir=None):
    print(f"📂 Organizando arquivos com base em: {csv_path}")
    
    if not os.path.exists(csv_path):
        print(f"❌ Arquivo não encontrado: {csv_path}")
        return

    # Diretório base para organizar
    if output_dir:
        base_output_dir = output_dir
    else:
        base_output_dir = os.path.join(os.path.dirname(csv_path), "arquivos_organizados")

    if not os.path.exists(base_output_dir):
        os.makedirs(base_output_dir)
        print(f"📁 Criou diretório base: {base_output_dir}")

    # Diretório especial para LLM
    agente_llm_dir = os.path.join(base_output_dir, "CLASSIFICADOS_PELO_AGENTE_LLM")

    count = 0
    errors = 0
    
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            file_path = row.get('caminho_completo') or row.get('arquivo')
            if not file_path:
                print("⚠️ Linha sem caminho do arquivo, pulando.")
                continue
                
            # Verifica se o caminho no CSV é absoluto ou relativo
            # Se o arquivo não existir, tenta achar relativo ao diretório atual ou do CSV ??
            # Por enquanto assume que o CSV tem caminhos corretos (absolutos ou relativos validos)
            if not os.path.exists(file_path):
                # Tenta corrigir path relativo se necessário (assumindo rodar na raiz)
                # Mas o script anterior salva caminho absoluto geralmente se input foi abs
                print(f"⚠️ Arquivo não encontrado no disco: {file_path}")
                errors += 1
                continue

            classification = row.get('classificacao', 'OUTRO')
            detalhes = row.get('detalhes', '')
            
            # Lógica de nomes de pasta (Copiada do classifier_llm.py)
            is_ia_classification = classification.startswith("IA:")
            is_llm_used = is_ia_classification or "IA Raw" in detalhes or "Gemini" in detalhes or "Groq" in detalhes

            if is_ia_classification:
                category = classification[3:].strip()
            else:
                category = classification.strip()
            
            if not category: category = "ERRO"

            # Normaliza nome da pasta
            folder_name = category.lower().replace(" ", "_").replace("/", "_").replace("\\", "_").replace("-", "_")
            folder_name = unicodedata.normalize('NFD', folder_name)
            folder_name = ''.join([c for c in folder_name if unicodedata.category(c) != 'Mn'])
            folder_name = "".join([c for c in folder_name if c.isalnum() or c == "_"]).strip()
            while "__" in folder_name: folder_name = folder_name.replace("__", "_")

            # Define destino
            if is_llm_used:
                target_dir = os.path.join(agente_llm_dir, folder_name)
            else:
                target_dir = os.path.join(base_output_dir, folder_name)

            if not os.path.exists(target_dir):
                os.makedirs(target_dir, exist_ok=True)
                # Recria README se for LLM (simplificado)
                if is_llm_used:
                    with open(os.path.join(target_dir, "README_AGENTE_LLM.txt"), 'w') as rf:
                        rf.write("Classificado via Agente LLM.\n")

            # Copia o arquivo
            file_name = os.path.basename(file_path)
            target_path = os.path.join(target_dir, file_name)
            
            try:
                shutil.copy2(file_path, target_path)
                count += 1
                if count % 100 == 0:
                    print(f"   ✅ {count} arquivos copiados...")
            except Exception as e:
                print(f"❌ Erro ao copiar {file_name}: {e}")
                errors += 1

    print(f"\n🎉 Concluído!")
    print(f"📦 Total Organizados: {count}")
    print(f"⚠️  Erros/Não encontrados: {errors}")
    print(f"📍 Local: {base_output_dir}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python scripts/organizar_arquivos_por_csv.py <caminho_csv>")
    else:
        organize_from_csv(sys.argv[1])
