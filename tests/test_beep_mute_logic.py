"""
Teste unitário isolado para validar a lógica de prioridade das regras de mute/beep
Não importa módulos pesados (Whisper, Librosa, etc.)
"""

def simular_normalize(cat, is_beep=False, beep_type=None, transcricao="", rms=0.0, sil=0.0):
    """Simula a lógica de normalize_result do classifier.py"""
    result = {
        "classificacao": cat,
        "metodo": "Heuristica",
        "detalhes": "",
        "is_beep": is_beep,
        "beep_type": beep_type,
        "transcricao": transcricao,
        "rms": rms,
        "silence_duration": sil,
        "force_llm": False,
    }
    cat_u = cat.upper()

    # 1️⃣ Ligação Muda (prioridade máxima)
    if "LIGAÇÃO MUDA" in cat_u or "FALHA DE SINAL" in cat_u or "REJEIÇÃO" in cat_u:
        result["classificacao"] = "LIGAÇÃO MUDA"
        return result

    # 2️⃣ Cliente Mudo com limiares
    if "CLIENTE MUDO" in cat_u or "LINHA PRESA" in cat_u:
        rms_v = rms or 0
        sil_v = sil or 0
        if rms_v > 0.005 and sil_v > 3:
            result["classificacao"] = "CLIENTE MUDO"
            return result
        else:
            result["classificacao"] = "VERIFICAR(RMS/Sil insuf)"
            return result

    # 3️⃣ Regra de Beep (após mute)
    if result.get("is_beep"):
        tv = not result.get("transcricao", "").strip() or result.get("transcricao", "") == "Sem transcrição."
        if result.get("beep_type") == "CAIXA" and not tv:
            result["classificacao"] = "ATENDIMENTO DE MÁQUINA"
            result["metodo"] = "Beep Caixa"
            return result
        if tv:
            result["classificacao"] = "DESCONHECIDO"
            result["force_llm"] = True
            return result
        result["classificacao"] = "ATENDIMENTO DE MÁQUINA"
        return result

    return result


# ===========================================================================
# Casos de teste
# ===========================================================================
testes = [
    {
        "descricao": "C1 - Beep de toque, sem fala, rms>0.005, sil>3s → CLIENTE MUDO",
        "entrada": dict(cat="CLIENTE MUDO", is_beep=True, beep_type="TOQUE", transcricao="", rms=0.006, sil=4.0),
        "esperado_cat": "CLIENTE MUDO",
        "esperado_force_llm": False,
    },
    {
        "descricao": "C2 - Beep de caixa-postal com texto → ATENDIMENTO DE MÁQUINA",
        "entrada": dict(cat="ATENDIMENTO DE MÁQUINA", is_beep=True, beep_type="CAIXA", transcricao="Para deixar recado aperte 1", rms=0.001, sil=0.0),
        "esperado_cat": "ATENDIMENTO DE MÁQUINA",
        "esperado_force_llm": False,
    },
    {
        "descricao": "C3 - Beep ambíguo sem transcrição → DESCONHECIDO, force_llm=True",
        "entrada": dict(cat="DESCONHECIDO", is_beep=True, beep_type="TOQUE", transcricao="", rms=0.001, sil=0.5),
        "esperado_cat": "DESCONHECIDO",
        "esperado_force_llm": True,
    },
    {
        "descricao": "C4 - Ligação Muda com beep → LIGAÇÃO MUDA (beep ignorado)",
        "entrada": dict(cat="LIGAÇÃO MUDA", is_beep=True, beep_type="TOQUE", transcricao="", rms=0.001, sil=0.0),
        "esperado_cat": "LIGAÇÃO MUDA",
        "esperado_force_llm": False,
    },
    {
        "descricao": "C5 - Cliente Mudo com rms BAIXO → não classifica como mudo (VERIFICAR)",
        "entrada": dict(cat="CLIENTE MUDO", is_beep=False, beep_type=None, transcricao="", rms=0.002, sil=4.0),
        "esperado_cat": "VERIFICAR(RMS/Sil insuf)",
        "esperado_force_llm": False,
    },
    {
        "descricao": "C6 - Beep de toque sem fala mas rms BAIXO → DESCONHECIDO force_llm=True",
        "entrada": dict(cat="DESCONHECIDO", is_beep=True, beep_type="TOQUE", transcricao="", rms=0.001, sil=0.5),
        "esperado_cat": "DESCONHECIDO",
        "esperado_force_llm": True,
    },
]

falhas = 0
for t in testes:
    r = simular_normalize(**t["entrada"])
    ok = r["classificacao"] == t["esperado_cat"] and r["force_llm"] == t["esperado_force_llm"]
    status = "✅ PASSOU" if ok else "❌ FALHOU"
    if not ok:
        falhas += 1
    print(f'{status} | {t["descricao"]}')
    if not ok:
        print(f'       Esperado: cat={t["esperado_cat"]} force_llm={t["esperado_force_llm"]}')
        print(f'       Obtido:   cat={r["classificacao"]} force_llm={r["force_llm"]}')

print()
if falhas == 0:
    print("🎉 TODOS OS TESTES PASSARAM!")
else:
    print(f"⚠️  {falhas} teste(s) falharam.")
