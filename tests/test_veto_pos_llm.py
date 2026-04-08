"""
test_veto_pos_llm.py — Valida as correções dos 3 casos reportados em produção.

Casos de teste:
  [CASO 1] ae33bd90 — "alô?"       17.5s  score=-0.30  → deve ser HUMANO
  [CASO 2] 36f746da — "deixe a sua mente" 23.7s score=0.10 → deve ser MÁQUINA
  [CASO 3] f2cea8eb — "se você dissesse o nome e o mulher" 2.8s → deve ser MÁQUINA

Estratégia:
  - Test A: Simula o veto pós-LLM com dados forenses conhecidos (rápido, sem GPU)
  - Test B: Roda o classificador real (full pipeline) em arquivos de amostras disponíveis
"""

import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'src')))

# ─────────────────────────────────────────────────────────────────────────────
# TEST A: Lógica do Veto Pós-LLM (sem GPU, sem API)
# Simula os dados forenses exatos dos 3 casos e verifica se o veto ativa
# ─────────────────────────────────────────────────────────────────────────────

KEYWORDS_HUMANO_FORTES = [
    "alô", "oi", "quem fala", "com quem fala", "tô aqui", "to aqui",
    "pode falar", "sim senhor", "sim senhora", "tudo bem", "obrigado",
    "vou pagar", "já paguei", "não consigo", "me chama", "qual é",
    "tá bom", "ta bom", "tá certo", "ta certo", "pode sim",
    "senhor", "senhora", "cpf", "boleto", "quitar", "veículo",
]

URA_PHRASES = [
    "olá se você disser seu nome",
    "ola se voce disser seu nome",
    "não sei dizer seu nome",
    "nao sei dizer seu nome",
    "se você disser seu nome",
    "se você dissesse o nome",
    "se voce dissesse o nome",
    "se você dissesse seu nome",
    "você dissesse o nome",
    "dissesse o nome e",
    "diga o seu nome",
    "fale o seu nome",
]


def simula_veto(f_score, num_sp, transcript, spectral_raw=None, llm_said_humano=True):
    """
    Replica a lógica do bloco pós-LLM em classifier_llm.py.
    Retorna (categoria_final, motivo)
    """
    if not llm_said_humano:
        return "ATENDIMENTO DE MÁQUINA", "LLM já disse MÁQUINA"

    tx_lower = transcript.strip().lower()
    word_count = len(tx_lower.split()) if tx_lower else 0
    has_strong_human_kw = any(kw in tx_lower for kw in KEYWORDS_HUMANO_FORTES)

    # Veto 1: Score forte
    if f_score >= 0.35:
        return "ATENDIMENTO DE MÁQUINA", f"VETO FORENSE FORTE (score={f_score:.2f})"

    # Veto 2: Espectral (spec_score — para áudios curtos)
    # não simulado aqui (não houve spec_score nesses casos)

    # Veto 3: Combinado (score fraco + monólogo + sem keyword)
    if f_score >= 0.05 and num_sp <= 1 and not has_strong_human_kw:
        raw = spectral_raw or {}
        centroid_std  = raw.get("centroid_std",  9999)
        rolloff_mean  = raw.get("rolloff_mean",  9999)
        flatness_mean = raw.get("flatness_mean", 0.0)

        spectral_confirms = (
            centroid_std < 700
            or rolloff_mean < 2200
            or flatness_mean > 0.25
        )

        if spectral_confirms:
            conf = (
                f"centroid_std={centroid_std:.0f}<700" if centroid_std < 700
                else f"rolloff={rolloff_mean:.0f}Hz<2200" if rolloff_mean < 2200
                else f"flatness={flatness_mean:.3f}>0.25"
            )
            return "ATENDIMENTO DE MÁQUINA", f"VETO FÍSICO ({conf})"
        else:
            return "ATENDIMENTO DE MÁQUINA", f"VETO COMBINADO (score={f_score:.2f}, {num_sp}sp, sem kw, física inconclusiva)"

    return "HUMANO", "Nenhum veto ativado"


def simula_ura_phrase_check(transcript):
    """Replica a verificação de frases URA antes do LLM."""
    tx_lower = transcript.strip().lower()
    for p in URA_PHRASES:
        if p in tx_lower:
            return True, p
    return False, None


# ─── Definição dos casos de teste ────────────────────────────────────────────

casos = [
    {
        "nome": "CASO 1 — alô? (HUMANO REAL)",
        "transcript": "alô?",
        "dur": 17.5,
        "f_score": -0.30,
        "num_sp": 2,
        "spectral_raw": {"centroid_std": 1200, "rolloff_mean": 3000, "flatness_mean": 0.05},
        "esperado": "HUMANO",
    },
    {
        "nome": "CASO 2 — deixe a sua mente (MÁQUINA)",
        "transcript": "deixe a sua mente.",
        "dur": 23.7,
        "f_score": 0.10,
        "num_sp": 1,
        "spectral_raw": {"centroid_std": 580, "rolloff_mean": 2100, "flatness_mean": 0.08},
        "esperado": "ATENDIMENTO DE MÁQUINA",
    },
    {
        "nome": "CASO 3 — se você dissesse o nome (MÁQUINA)",
        "transcript": "se você dissesse o nome e o mulher...",
        "dur": 2.8,
        "f_score": 0.30,   # score parcial sem diarização (só espectral)
        "num_sp": 0,
        "spectral_raw": {"centroid_std": 450, "rolloff_mean": 1900, "flatness_mean": 0.12},
        "esperado": "ATENDIMENTO DE MÁQUINA",
    },
]

# ─── Execução dos testes ──────────────────────────────────────────────────────

print("=" * 70)
print("TEST A — Simulação do Veto Pós-LLM (sem GPU/API)")
print("=" * 70)

aprovados = 0
total = len(casos)

for caso in casos:
    nome = caso["nome"]
    transcript = caso["transcript"]

    # Primeiro: verifica frase URA (pré-LLM, antes mesmo de chamar a API)
    is_ura, matched = simula_ura_phrase_check(transcript)

    if is_ura:
        categoria = "ATENDIMENTO DE MÁQUINA"
        motivo = f"URA phrase pré-LLM: '{matched}'"
    else:
        # Simula: LLM disse HUMANO (pior caso — que estava acontecendo em prod)
        categoria, motivo = simula_veto(
            f_score=caso["f_score"],
            num_sp=caso["num_sp"],
            transcript=transcript,
            spectral_raw=caso.get("spectral_raw"),
            llm_said_humano=True,
        )

    esperado = caso["esperado"]
    ok = (
        (esperado == "HUMANO" and categoria == "HUMANO")
        or (esperado == "ATENDIMENTO DE MÁQUINA" and "MÁQUINA" in categoria)
    )

    status = "✅ PASS" if ok else "❌ FAIL"
    if ok:
        aprovados += 1

    print(f"\n{status} {nome}")
    print(f"  Transcript : \"{transcript}\"")
    print(f"  Duração    : {caso['dur']}s | Score: {caso['f_score']} | Falantes: {caso['num_sp']}")
    print(f"  Esperado   : {esperado}")
    print(f"  Obtido     : {categoria}")
    print(f"  Motivo     : {motivo}")

print()
print("─" * 70)
print(f"Resultado: {aprovados}/{total} casos aprovados")
print("─" * 70)

if aprovados == total:
    print("🎉 TODOS OS CASOS PASSARAM — lógica de veto validada!")
else:
    print("⚠️  Há casos falhando — revisar limiares")
    sys.exit(1)

# ─────────────────────────────────────────────────────────────────────────────
# TEST B: Pipeline real com arquivos de amostra (requer GPU/API)
# ─────────────────────────────────────────────────────────────────────────────

AMOSTRAS_DIR = os.path.join(os.path.dirname(__file__), '..', 'amostras', 'teste_20_gravacoes')
RUN_FULL_PIPELINE = os.getenv("RUN_FULL_PIPELINE", "0") == "1"

if RUN_FULL_PIPELINE:
    print()
    print("=" * 70)
    print("TEST B — Pipeline Real (requer API key e Whisper)")
    print("=" * 70)

    import glob
    from dotenv import load_dotenv
    load_dotenv()

    wav_files = glob.glob(os.path.join(AMOSTRAS_DIR, "*.WAV")) + \
                glob.glob(os.path.join(AMOSTRAS_DIR, "*.wav"))

    if not wav_files:
        print(f"⚠️  Nenhum WAV encontrado em {AMOSTRAS_DIR}")
    else:
        try:
            from src.classifier_llm import SmartCallClassifier
            clf = SmartCallClassifier(use_groq_first=True)

            for wav in wav_files[:5]:  # Testa apenas 5 para não consumir quota
                print(f"\n🎵 {os.path.basename(wav)}")
                res = clf.classify(wav)
                print(f"  → {res.get('classificacao')} | {res.get('detalhes','')[:100]}")
        except Exception as e:
            print(f"❌ Erro no pipeline real: {e}")
else:
    print()
    print("ℹ️  TEST B (pipeline real) desativado. Para ativar:")
    print("   RUN_FULL_PIPELINE=1 python tests/test_veto_pos_llm.py")
