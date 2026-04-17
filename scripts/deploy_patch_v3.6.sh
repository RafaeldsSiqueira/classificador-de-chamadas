#!/bin/bash
# ==============================================================================
# deploy_patch_v3.6.sh
# Envia os arquivos modificados nesta sessão para a máquina remota
# e executa a sequência de manutenção do RAG.
#
# Uso:
#   chmod +x scripts/deploy_patch_v3.6.sh
#   ./scripts/deploy_patch_v3.6.sh
#
# Para sobrescrever o host padrão:
#   ./scripts/deploy_patch_v3.6.sh outrouser@outro.host
# ==============================================================================
set -e

# ── Destino de produção ───────────────────────────────────────────────────────
REMOTE="${1:-classificadorchamadas@172.29.20.70}"
REMOTE_DIR="/home/classificadorchamadas/Documentos/classificador-de-chamadas"
SSH_OPTS="-o StrictHostKeyChecking=no"

echo ""
echo "╔══════════════════════════════════════════════════════════╗"
echo "║   DEPLOY PATCH v3.6 — RAG Early Exit Fix               ║"
echo "╠══════════════════════════════════════════════════════════╣"
echo "║  Destino : ${REMOTE}"
echo "║  Caminho : ${REMOTE_DIR}"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""

# ── 1. Envia os 4 arquivos modificados ────────────────────────────────────────
echo "📤 [1/3] Enviando arquivos modificados..."

echo "   → src/classifier.py"
scp $SSH_OPTS src/classifier.py "${REMOTE}:${REMOTE_DIR}/src/classifier.py"

echo "   → src/forensic_analyzer.py"
scp $SSH_OPTS src/forensic_analyzer.py "${REMOTE}:${REMOTE_DIR}/src/forensic_analyzer.py"

echo "   → src/rag_search.py"
scp $SSH_OPTS src/rag_search.py "${REMOTE}:${REMOTE_DIR}/src/rag_search.py"

echo "   → scripts/reconstruir_rag.py"
scp $SSH_OPTS scripts/reconstruir_rag.py "${REMOTE}:${REMOTE_DIR}/scripts/reconstruir_rag.py"

echo "   → scripts/indexar_humanos_rag.py  (NOVO)"
scp $SSH_OPTS scripts/indexar_humanos_rag.py "${REMOTE}:${REMOTE_DIR}/scripts/indexar_humanos_rag.py"

echo "   ✅ Arquivos enviados."
echo ""

# ── 2. Valida sintaxe Python na máquina remota ────────────────────────────────
echo "🔍 [2/3] Validando sintaxe Python no servidor..."

ssh $SSH_OPTS "${REMOTE}" bash -c "
  cd ${REMOTE_DIR}
  python3 -m py_compile src/classifier.py       && echo '   ✅ classifier.py OK' || { echo '   ❌ classifier.py ERRO!'; exit 1; }
  python3 -m py_compile src/forensic_analyzer.py       && echo '   ✅ forensic_analyzer.py OK' || { echo '   ❌ forensic_analyzer.py ERRO!'; exit 1; }
  python3 -m py_compile src/rag_search.py       && echo '   ✅ rag_search.py OK' || { echo '   ❌ rag_search.py ERRO!'; exit 1; }
  python3 -m py_compile scripts/reconstruir_rag.py  && echo '   ✅ reconstruir_rag.py OK' || { echo '   ❌ reconstruir_rag.py ERRO!'; exit 1; }
  python3 -m py_compile scripts/indexar_humanos_rag.py && echo '   ✅ indexar_humanos_rag.py OK' || { echo '   ❌ indexar_humanos_rag.py ERRO!'; exit 1; }
"
echo ""

# ── 3. Instruções para a manutenção do RAG (interativo - não auto-executa) ────
echo "╔══════════════════════════════════════════════════════════╗"
echo "║   PRÓXIMOS PASSOS MANUAIS na máquina remota             ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""
echo "  Conecte-se ao servidor:"
echo "    ssh ${REMOTE}"
echo "    cd ${REMOTE_DIR}"
echo ""
echo "  Passo 1 — Limpeza do RAG (dry-run primeiro):"
echo "    python3 scripts/mass_cleanup.py --dry-run"
echo "    # revise o relatório em relatorios/"
echo "    python3 scripts/mass_cleanup.py"
echo ""
echo "  Passo 2 — Reconstrução do RAG:"
echo "    python3 scripts/reconstruir_rag.py"
echo ""
echo "  Passo 3 — Indexar os 20 humanos como contraexemplos:"
echo "    python3 scripts/indexar_humanos_rag.py"
echo "    # pasta padrão: ~/Documentos/classificador-de-chamadas/.. (ajuste com --pasta se necessário)"
echo "    # Para testar sem gravar: --dry-run"
echo ""
echo "  Passo 4 — Recarregar o worker (mata o processo / redeploy):"
echo "    # Se for Kubernetes/Minikube:"
echo "    kubectl rollout restart deployment/gpu-worker"
echo "    # Se for processo direto:"
echo "    pkill -f 'worker_redis.py' && nohup python3 scripts/worker_redis.py &"
echo ""
echo "  Passo 5 — Limpar cache RAG em memória:"
echo "    curl -s -X POST http://localhost:8000/v1/admin/rag/cache/clear && echo 'Cache limpo'"
echo ""
echo "✅ Deploy concluído. Siga os passos acima para finalizar."
