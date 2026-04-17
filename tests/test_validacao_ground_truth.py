#!/usr/bin/env python3
"""
Validação do Sistema com Ground Truth

Este script valida a acurácia do classificador comparando suas predições
com classificações manuais (ground truth) organizadas em pastas.

Estrutura esperada:
    gravações tratadas para comparativo/
        thd_-_ligação_muda/
            arquivo1.WAV
            arquivo2.WAV
        thd_-_atendimento_de_máquina/
            arquivo3.WAV
            ...

Métricas geradas:
- Acurácia Global
- Precisão por Classe
- Recall por Classe
- F1-Score por Classe
- Matriz de Confusão
"""

import os
import sys
import pandas as pd
from pathlib import Path
from datetime import datetime
import json

# Adiciona src ao path
sys.path.insert(0, 'src')
from classifier_llm import SmartCallClassifier

# Mapeamento de categorias
CATEGORY_MAPPING = {
    "thd_-_anúncio_da_operadora": "anuncio da operadora",
    "thd_-_atendimento_de_máquina": "atendimento de maquina",
    "thd_-_atendimento_de_padrão_conhecido": "atendimento de padrão conhecido",
    "thd_-_cliente_mudo": "cliente mudo",
    "thd_-_ligação_muda": "ligação muda",
    "thd_-_atendimento_humano": "atendimento humano",          # ← NOVO
    "thd_-_atendimento_de_humano": "atendimento humano",       # ← alias
}

# Normalização dos labels preditos → ground truth equivalente
# Cobre variações como 'IA: ATENDIMENTO HUMANO', 'ATENDIMENTO HUMANO', etc.
PREDICTED_NORMALIZATION = {
    "atendimento humano": "atendimento humano",
    "ia: atendimento humano": "atendimento humano",
    "humano": "atendimento humano",
    "atendimento de maquina": "atendimento de maquina",
    "ia: atendimento de maquina": "atendimento de maquina",
    "atendimento de máquina": "atendimento de maquina",
    "maquina": "atendimento de maquina",
    "atendimento de padrão conhecido": "atendimento de padrão conhecido",
    "padrão conhecido": "atendimento de padrão conhecido",
    "anuncio da operadora": "anuncio da operadora",
    "anúncio da operadora": "anuncio da operadora",
    "cliente mudo": "cliente mudo",
    "ligação muda": "ligação muda",
    "ligacao muda": "ligação muda",
}

class GroundTruthValidator:
    """Valida classificador contra ground truth"""
    
    def __init__(self, ground_truth_dir):
        self.ground_truth_dir = Path(ground_truth_dir)
        self.classifier = None
        self.results = []
        
    def load_ground_truth(self):
        """Carrega arquivos e suas classificações corretas"""
        
        ground_truth = []
        
        for category_dir in self.ground_truth_dir.iterdir():
            if not category_dir.is_dir():
                continue
                
            category_name = CATEGORY_MAPPING.get(category_dir.name)
            if not category_name:
                print(f"⚠️  Categoria desconhecida: {category_dir.name}")
                continue
            
            # Lista arquivos WAV
            audio_files = list(category_dir.glob("*.WAV")) + list(category_dir.glob("*.wav"))
            
            for audio_file in audio_files:
                ground_truth.append({
                    "arquivo": audio_file.name,
                    "caminho": str(audio_file),
                    "ground_truth": category_name
                })
        
        return ground_truth
    
    def run_validation(self, max_files=None):
        """Executa validação completa"""
        
        print("="*70)
        print("🧪 VALIDAÇÃO DO SISTEMA COM GROUND TRUTH")
        print("="*70)
        
        # Carrega ground truth
        print("\n📂 Carregando ground truth...")
        ground_truth = self.load_ground_truth()
        
        if max_files:
            ground_truth = ground_truth[:max_files]
        
        print(f"✅ {len(ground_truth)} arquivos carregados\n")
        
        # Mostra distribuição
        df_gt = pd.DataFrame(ground_truth)
        print("📊 Distribuição do Ground Truth:")
        print(df_gt['ground_truth'].value_counts().to_string())
        print()
        
        # Inicializa classificador
        print("🤖 Inicializando classificador...")
        self.classifier = SmartCallClassifier()
        print()
        
        # Processa cada arquivo
        print("="*70)
        print("🔄 PROCESSANDO ARQUIVOS")
        print("="*70)
        print()
        
        for i, item in enumerate(ground_truth, 1):
            arquivo = item["arquivo"]
            caminho = item["caminho"]
            gt_category = item["ground_truth"]
            
            print(f"[{i}/{len(ground_truth)}] {arquivo}")
            print(f"   Ground Truth: {gt_category}")
            
            try:
                # Classifica
                result = self.classifier.classify(caminho)
                predicted_raw = result.get("classificacao", "error")

                # Normaliza label predito para comparar com ground truth
                predicted = PREDICTED_NORMALIZATION.get(
                    predicted_raw.lower().strip(), predicted_raw.lower().strip()
                )

                print(f"   Predição (raw): {predicted_raw}")
                print(f"   Predição (norm): {predicted}")

                # Verifica acerto
                is_correct = (predicted == gt_category)
                status = "✅ CORRETO" if is_correct else "❌ ERRO"
                print(f"   {status}")
                
                # Salva resultado
                self.results.append({
                    "arquivo": arquivo,
                    "ground_truth": gt_category,
                    "predicted": predicted,
                    "correct": is_correct,
                    "transcricao": result.get("transcricao", ""),
                    "rms": result.get("rms", 0),
                    "duracao": result.get("duracao", 0)
                })
                
            except Exception as e:
                print(f"   ❌ ERRO: {e}")
                self.results.append({
                    "arquivo": arquivo,
                    "ground_truth": gt_category,
                    "predicted": "error",
                    "correct": False,
                    "transcricao": "",
                    "rms": 0,
                    "duracao": 0
                })
            
            print()
        
        # Gera relatório
        self.generate_report()
    
    def generate_report(self):
        """Gera relatório de validação com métricas"""
        
        df = pd.DataFrame(self.results)
        
        print("="*70)
        print("📊 RESULTADOS DA VALIDAÇÃO")
        print("="*70)
        print()
        
        # Acurácia global
        accuracy = df['correct'].sum() / len(df) * 100
        print(f"🎯 ACURÁCIA GLOBAL: {accuracy:.2f}%")
        print(f"   Corretos: {df['correct'].sum()}/{len(df)}")
        print()
        
        # Métricas por classe
        print("="*70)
        print("📈 MÉTRICAS POR CLASSE")
        print("="*70)
        print()
        
        classes = sorted(df['ground_truth'].unique())
        
        metrics_data = []
        
        for cls in classes:
            # True Positives: Predito corretamente como esta classe
            tp = len(df[(df['ground_truth'] == cls) & (df['predicted'] == cls)])
            
            # False Positives: Predito como esta classe mas era outra
            fp = len(df[(df['ground_truth'] != cls) & (df['predicted'] == cls)])
            
            # False Negatives: Ground truth é esta classe mas predito como outra
            fn = len(df[(df['ground_truth'] == cls) & (df['predicted'] != cls)])
            
            # True Negatives: Não é esta classe e não foi predito como esta classe
            tn = len(df[(df['ground_truth'] != cls) & (df['predicted'] != cls)])
            
            # Precisão: De todos que predissemos como X, quantos % eram realmente X?
            precision = tp / (tp + fp) * 100 if (tp + fp) > 0 else 0
            
            # Recall: De todos que eram X, quantos % conseguimos identificar?
            recall = tp / (tp + fn) * 100 if (tp + fn) > 0 else 0
            
            # F1-Score: Média harmônica de precisão e recall
            f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
            
            metrics_data.append({
                "Classe": cls,
                "Total": tp + fn,
                "Acertos": tp,
                "Precisão": f"{precision:.1f}%",
                "Recall": f"{recall:.1f}%",
                "F1-Score": f"{f1:.1f}%"
            })
            
            print(f"{cls}:")
            print(f"   Total no Ground Truth: {tp + fn}")
            print(f"   Acertos (TP): {tp}")
            print(f"   Precisão: {precision:.1f}%")
            print(f"   Recall: {recall:.1f}%")
            print(f"   F1-Score: {f1:.1f}%")
            print()
        
        # Matriz de Confusão
        print("="*70)
        print("🔢 MATRIZ DE CONFUSÃO")
        print("="*70)
        print()
        
        confusion_matrix = pd.crosstab(
            df['ground_truth'], 
            df['predicted'], 
            rownames=['Ground Truth'], 
            colnames=['Predito'],
            margins=True
        )
        print(confusion_matrix)
        print()
        
        # Análise de Erros
        print("="*70)
        print("❌ ANÁLISE DE ERROS")
        print("="*70)
        print()
        
        errors = df[df['correct'] == False].copy()
        
        if len(errors) > 0:
            print(f"Total de Erros: {len(errors)}")
            print()
            
            # Erros mais comuns
            error_pairs = errors.groupby(['ground_truth', 'predicted']).size().reset_index(name='count')
            error_pairs = error_pairs.sort_values('count', ascending=False)
            
            print("Confusões Mais Frequentes:")
            for _, row in error_pairs.head(10).iterrows():
                print(f"   {row['ground_truth']} → {row['predicted']}: {row['count']} vezes")
            print()
        else:
            print("🎉 Nenhum erro! Acurácia perfeita!")
            print()
        
        # Salva relatórios
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # CSV detalhado
        csv_path = f"relatorios/validacao_ground_truth_{timestamp}.csv"
        df.to_csv(csv_path, index=False, encoding="utf-8-sig")
        print(f"💾 Relatório detalhado: {csv_path}")
        
        # Métricas resumidas
        metrics_df = pd.DataFrame(metrics_data)
        metrics_path = f"relatorios/metricas_validacao_{timestamp}.csv"
        metrics_df.to_csv(metrics_path, index=False, encoding="utf-8-sig")
        print(f"💾 Métricas por classe: {metrics_path}")
        
        # Matriz de confusão
        confusion_path = f"relatorios/matriz_confusao_{timestamp}.csv"
        confusion_matrix.to_csv(confusion_path, encoding="utf-8-sig")
        print(f"💾 Matriz de confusão: {confusion_path}")
        
        # JSON summary
        summary = {
            "timestamp": timestamp,
            "total_files": len(df),
            "accuracy": float(accuracy),
            "correct": int(df['correct'].sum()),
            "errors": int((~df['correct']).sum()),
            "metrics": metrics_data
        }
        
        json_path = f"relatorios/summary_validacao_{timestamp}.json"
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        print(f"💾 Resumo JSON: {json_path}")
        
        print()
        print("="*70)
        print("✅ VALIDAÇÃO CONCLUÍDA")
        print("="*70)

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Valida classificador com ground truth')
    parser.add_argument('--max-files', type=int, help='Máximo de arquivos para testar')
    args = parser.parse_args()
    
    validator = GroundTruthValidator("gravações tratadas para comparativo")
    validator.run_validation(max_files=args.max_files)
