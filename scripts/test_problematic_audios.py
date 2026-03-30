import sys
import time
import os

# Adiciona o diretório correto ao path para conseguir importar o worker
sys.path.append(os.path.join(os.getcwd(), 'plataforma_api', 'gpu_worker', 'src'))

try:
    from classifier_llm import SmartCallClassifier
except ImportError as e:
    print(f"Erro ao importar o classificador: {e}")
    print("Por favor, execute este script da raiz do projeto (onde fica a pasta plataforma_api)")
    sys.exit(1)

def run_ab_test(audio_paths):
    print("⏳ Carregando Modelos Whisper e Inteligência... (Pode demorar uns segundos)")
    classifier = SmartCallClassifier()
    results = []
    
    print(f"\n🚀 Iniciando Validação em Lote (Regression Test) em {len(audio_paths)} áudios problemáticos...\n")
    
    for idx, path in enumerate(audio_paths, 1):
        filename = os.path.basename(path)
        print(f"[{idx}/{len(audio_paths)}] Processando: {filename}...")
        
        if not os.path.exists(path):
            print(f"   ❌ ERRO: Arquivo não encontrado no disco: {path}")
            continue
            
        try:
            res = classifier.classify(path)
            duracao = res.get('duracao', 0)
            classif = res.get('classificacao', 'ERRO')
            detalhes = res.get('detalhes', '')
            transcricao = res.get('transcricao', '')
            
            print(f"   -> O Veredito é: {classif}")
            print(f"   -> Transcrição : '{transcricao}'")
            print(f"   -> Detalhes    : {detalhes}\n")
            
            results.append({
                "arquivo": filename,
                "classificacao": classif,
                "duracao": duracao,
                "detalhes": detalhes
            })
        except Exception as e:
            print(f"   ❌ Erro ao analisar: {e}\n")
            
    print("\n================== 📊 RESUMO FINAL DA AVALIAÇÃO ==================")
    for r in results:
        print(f"✅ [{r['classificacao']}] -> {r['arquivo']} | {r['detalhes']}")

if __name__ == "__main__":
    import glob
    pasta_audios = "/home/rafael/gravações_para_analise/validação_maquian"
    
    AUDIOS_PROBLEMATICOS = glob.glob(os.path.join(pasta_audios, "*.WAV")) + glob.glob(os.path.join(pasta_audios, "*.wav"))
    
    if not AUDIOS_PROBLEMATICOS:
         print(f"❌ Nenhum áudio encontrado na pasta: {pasta_audios}")
    else:
         run_ab_test(sorted(AUDIOS_PROBLEMATICOS))
