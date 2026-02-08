import sys
import os
import random
import glob
from pathlib import Path
import time
import pandas as pd

# Adiciona diretório src ao path
sys.path.insert(0, 'src')

from classifier import CallClassifier

def run_test():
    print("="*70)
    print("🧪 VALIDAÇÃO: ATENDIMENTO DE PADRÃO CONHECIDO (20 arquivos)")
    print("="*70)
    
    # Configuração
    pasta_origem = "gravações tratadas para comparativo/thd_-_atendimento_de_padrão_conhecido"
    ground_truth = "atendimento de padrão conhecido"
    
    # Verifica diretório
    if not os.path.exists(pasta_origem):
        print(f"❌ Erro: Diretório não encontrado: {pasta_origem}")
        return

    # Lista todos os arquivos .WAV
    arquivos_wav = sorted(glob.glob(os.path.join(pasta_origem, "*.WAV")))
    total_arquivos = len(arquivos_wav)
    
    if total_arquivos == 0:
        print("❌ Nenhum arquivo .WAV encontrado.")
        return
        
    print(f"📂 Pasta: {pasta_origem}")
    print(f"📊 Total disponível: {total_arquivos} arquivos")
    print(f"🎲 Selecionando 20 primeiros arquivos para teste...")
    print("-" * 70)

    # Seleciona os 20 primeiros (para reprodutibilidade inicial)
    # Se quiser aleatório: random.sample(arquivos_wav, 20)
    amostra = arquivos_wav[:20] 

    # Inicializa classificador
    clf = CallClassifier()
    
    results = []
    
    for i, arquivo_path in enumerate(amostra, 1):
        arquivo_nome = os.path.basename(arquivo_path)
        print(f"[{i}/20] {arquivo_nome}")
        print(f"Analisando: {arquivo_nome}")
        
        try:
            # Classifica
            result = clf.classify(arquivo_path)
            
            predicted = result["classificacao"].lower()
            is_correct = (predicted == ground_truth)
            
            # Feedback visual
            if is_correct:
                print(f"   ✅ CORRETO: {predicted}")
                if result.get('padrao_identificado'):
                    print(f"      📝 Padrão: {result['padrao_identificado']}")
                if result.get('requer_auditoria'):
                    print(f"      🚨 AUDITORIA: {result['motivo_auditoria']}")
            else:
                print(f"   ❌ ERRO: Esperado '{ground_truth}', obteve '{predicted}'")
                if result.get('padrao_identificado'):
                    print(f"      📝 Padrão: {result['padrao_identificado']}")
                if result.get('requer_auditoria'):
                    print(f"      🚨 AUDITORIA: {result['motivo_auditoria']}")
                
            results.append({
                'arquivo': arquivo_nome,
                'ground_truth': ground_truth,
                'predicted': predicted,
                'correct': is_correct,
                'padrao_identificado': result.get('padrao_identificado', ''),
                'transcricao': result.get('transcricao', ''),
                'rms': result.get('rms', 0.0),
                'duracao': result.get('duracao', 0.0),
                'beep': result.get('is_beep', False),
                'detalhes': result.get('detalhes', ''),
                'requer_auditoria': result.get('requer_auditoria', False),
                'motivo_auditoria': result.get('motivo_auditoria', '')
            })
            
        except Exception as e:
            print(f"   ❌ ERRO DE EXECUÇÃO: {e}")
            results.append({
                'arquivo': arquivo_nome,
                'ground_truth': ground_truth,
                'predicted': 'erro',
                'correct': False,
                'transcricao': '',
                'rms': 0,
                'duracao': 0,
                'beep': False,
                'detalhes': str(e),
                'requer_auditoria': False,
                'motivo_auditoria': 'Erro de execução'
            })
            
    # Consolida resultados
    df = pd.DataFrame(results)
    accuracy = df['correct'].mean() * 100
    
    print("=" * 70)
    print("📊 RESULTADOS FINAIS")
    print("=" * 70)
    print(f"🎯 ACURÁCIA: {accuracy:.2f}%")
    print(f"   ✅ Corretos: {df['correct'].sum()}/20")
    print(f"   ❌ Erros: {(~df['correct']).sum()}/20")
    
    if accuracy < 100:
        print("\n❌ ANÁLISE DOS ERROS:")
        print("-" * 70)
        erros = df[~df['correct']]
        for _, row in erros.iterrows():
            print(f"📄 {row['arquivo']}")
            print(f"   Esperado: {row['ground_truth']}")
            print(f"   Obtido:   {row['predicted']}")
            print(f"   Detalhes: {row['detalhes']}")
            print(f"   Transcrição: {row['transcricao']}")
            print("-" * 30)
            
    # Salva relatório
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    report_path = f"relatorios/validacao_padrao_conhecido_20_{timestamp}.csv"
    os.makedirs("relatorios", exist_ok=True)
    df.to_csv(report_path, index=False)
    print(f"\n💾 Relatório salvo: {report_path}")
    print("=" * 70)

if __name__ == "__main__":
    run_test()
