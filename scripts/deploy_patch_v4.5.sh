#!/bin/bash
# ==============================================================================
# deploy_patch_v4.5.sh
# Envia as correções da versão 4.5 (Filtro PABX, Keywords e Frequências THD)
# para a máquina de produção.
#
# Uso:
#   chmod +x scripts/deploy_patch_v4.5.sh
#   ./scripts/deploy_patch_v4.5.sh
# ==============================================================================
set -e

# Destino de produção (via VPN)
REMOTE="classificadorchamadas@172.29.20.70"
REMOTE_DIR="/home/classificadorchamadas/Documentos/classificador-de-chamadas"
SSH_OPTS="-o StrictHostKeyChecking=no"

echo ""
echo "╔══════════════════════════════════════════════════════════╗"
echo "║   DEPLOY PATCH v4.5 — Filtro PABX e Atualização THD      ║"
echo "╠══════════════════════════════════════════════════════════╣"
echo "║  Destino : ${REMOTE} (VPN)"
echo "║  Caminho : ${REMOTE_DIR}"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""

echo "📤 Enviando arquivos modificados..."

# Modulo Core (API/Worker)
echo "   → src/classifier.py"
scp $SSH_OPTS src/classifier.py "${REMOTE}:${REMOTE_DIR}/src/classifier.py"

echo "   → src/forensic_analyzer.py"
scp $SSH_OPTS src/forensic_analyzer.py "${REMOTE}:${REMOTE_DIR}/src/forensic_analyzer.py"

echo "   → src/thd/thd_engine.py"
scp $SSH_OPTS src/thd/thd_engine.py "${REMOTE}:${REMOTE_DIR}/src/thd/thd_engine.py"

# Modulo GPU Worker 
echo "   → plataforma_api/gpu_worker/src/forensic_analyzer.py"
scp $SSH_OPTS plataforma_api/gpu_worker/src/forensic_analyzer.py "${REMOTE}:${REMOTE_DIR}/plataforma_api/gpu_worker/src/forensic_analyzer.py"

echo "   → plataforma_api/gpu_worker/src/thd/thd_engine.py"
scp $SSH_OPTS plataforma_api/gpu_worker/src/thd/thd_engine.py "${REMOTE}:${REMOTE_DIR}/plataforma_api/gpu_worker/src/thd/thd_engine.py"

echo ""
echo "✅ Arquivos enviados com sucesso!"
echo ""
echo "⚠️  ATENÇÃO: Não se esqueça de reiniciar os containers em produção para aplicar o código:"
echo "    ssh ${REMOTE}"
echo "    cd ${REMOTE_DIR}"
echo "    docker compose restart call-classifier-api call-classifier-worker"
echo "    (e se houver compose separado para o gpu_worker, reinicie-o também)"
echo "============================================================================"
