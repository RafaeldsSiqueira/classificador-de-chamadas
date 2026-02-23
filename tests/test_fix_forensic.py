import sys
import os

# Adiciona diretório raiz e src ao path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

from src import forensic_analyzer

def test_score_calculation():
    print("🚀 Teste Unitário: Cálculo de Score Forense (Caso 20225)")
    
    # Dados reais do arquivo 20225...
    # Overlap 3.3%
    overlap_ratio = 0.0335
    turns = 10 # Estimado, mas > 2
    
    # Spectral: Rolloff 572, Centroid STD 322
    spectral = {
        "rolloff_mean": 571.68,
        "centroid_std": 321.93,
        "flatness_mean": 0.000008,
        "centroid_mean": 1000 # Irrelevante para o score atual
    }
    
    num_speakers = 2
    
    # Adicionando keywords que sabemos estarem lá
    transcricao = "alô, eu quero quitar o veículo, e o cpf é 123"
    
    is_likely_human_dialogue = True
    
    score, details = forensic_analyzer.compute_forensic_score(
        overlap_ratio, turns, spectral, num_speakers, transcricao, is_likely_human_dialogue
    )
    
    print(f"\n📊 Resultado:")
    print(f"Score: {score:.2f}")
    print("Detalhes:")
    for d in details:
        print(f" - {d}")
        
    # Verificações
    if score <= -0.2:
        print("\n✅ SUCESSO: Classificado como HUMANO (Score <= -0.2)")
    elif score >= 0.4:
        print("\n❌ FALHA: Classificado como ROBÔ (Score >= 0.4)")
    else:
        print(f"\n⚠️ INCERTO: Score {score} (Zona Cinza)")

if __name__ == "__main__":
    test_score_calculation()
