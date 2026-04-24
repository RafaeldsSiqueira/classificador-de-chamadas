#!/usr/bin/env bash
# ==============================================================================
# instalar_modulo_importador.sh
# Script de instalação do Módulo de Importação da Plataforma de Monitoramento
# ==============================================================================
# Uso:
#   chmod +x scripts/instalar_modulo_importador.sh
#   bash scripts/instalar_modulo_importador.sh
# ==============================================================================

set -e  # Aborta em caso de erro

# Cores
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m' # No Color

log_ok()   { echo -e "${GREEN}✅ $1${NC}"; }
log_warn() { echo -e "${YELLOW}⚠️  $1${NC}"; }
log_err()  { echo -e "${RED}❌ $1${NC}"; }
log_info() { echo -e "${CYAN}ℹ️  $1${NC}"; }
log_step() { echo -e "\n${BOLD}${CYAN}── $1 ──${NC}"; }

# Diretório raiz do projeto (onde este script está)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

echo ""
echo -e "${BOLD}╔══════════════════════════════════════════════════════╗${NC}"
echo -e "${BOLD}║   CCT — Instalação do Módulo Importador v1.0.0      ║${NC}"
echo -e "${BOLD}╚══════════════════════════════════════════════════════╝${NC}"
echo ""

# ==============================================================================
# ETAPA 1: Verifica dependências do sistema
# ==============================================================================
log_step "Etapa 1/4: Verificando dependências do sistema"

# Python
if command -v python3 &>/dev/null; then
    PYTHON_VERSION=$(python3 --version)
    log_ok "Python encontrado: $PYTHON_VERSION"
else
    log_err "Python3 não encontrado. Instale com: sudo apt install python3"
    exit 1
fi

# pip
if command -v pip3 &>/dev/null || command -v pip &>/dev/null; then
    log_ok "pip encontrado"
else
    log_err "pip não encontrado. Instale com: sudo apt install python3-pip"
    exit 1
fi

# Docker (para o CCT)
if command -v docker &>/dev/null; then
    log_ok "Docker encontrado: $(docker --version)"
else
    log_warn "Docker não encontrado. O CCT requer Docker para rodar. Instale em: https://docs.docker.com/engine/install/"
fi

# google-chrome
if command -v google-chrome &>/dev/null; then
    log_ok "Google Chrome encontrado"
elif command -v chromium-browser &>/dev/null || command -v chromium &>/dev/null; then
    log_warn "Chromium encontrado (alternativa ao Chrome). O extrator deve funcionar."
else
    log_warn "Google Chrome não encontrado. Instale em: https://www.google.com/chrome/"
    log_info "Sem o Chrome, o extrator_helper.py não conseguirá capturar a sessão."
fi

# ==============================================================================
# ETAPA 2: Instala o Playwright e Chromium para o extrator_helper.py
# ==============================================================================
log_step "Etapa 2/4: Instalando Playwright no venv do projeto (biblioteca Python apenas)"
log_info "Não é necessário instalar o Chromium do Playwright — usamos o Google Chrome já instalado."

# Usa SEMPRE o pip do venv do projeto
if [ -f "$PROJECT_ROOT/venv/bin/pip" ]; then
    PIP_CMD="$PROJECT_ROOT/venv/bin/pip"
    PYTHON_CMD="$PROJECT_ROOT/venv/bin/python3"
    log_ok "Usando o venv do projeto: $PROJECT_ROOT/venv"
else
    log_warn "Venv não encontrado. Tente criar com: python3 -m venv venv"
    log_err "O projeto requer o venv. Crie-o antes de continuar."
    exit 1
fi

# Instala playwright (só a biblioteca Python — sem baixar nenhum browser)
if $PYTHON_CMD -c "import playwright" &>/dev/null 2>&1; then
    log_ok "Playwright já está instalado no venv."
else
    log_info "Instalando playwright no venv..."
    $PIP_CMD install playwright --quiet
    log_ok "Playwright instalado."
fi

# requests já está no requirements.txt — só confirma
if $PYTHON_CMD -c "import requests" &>/dev/null 2>&1; then
    log_ok "requests já disponível no venv."
else
    $PIP_CMD install requests --quiet
    log_ok "requests instalado."
fi

# ==============================================================================
# ETAPA 3: Verifica se os arquivos do módulo existem
# ==============================================================================
log_step "Etapa 3/4: Verificando arquivos do módulo"

FILES_OK=true

check_file() {
    local filepath="$1"
    local desc="$2"
    if [ -f "$filepath" ]; then
        log_ok "$desc: $(basename $filepath)"
    else
        log_err "$desc não encontrado: $filepath"
        FILES_OK=false
    fi
}

check_file "$SCRIPT_DIR/extrator_helper.py"                                    "Script extrator (local)"
check_file "$PROJECT_ROOT/plataforma_api/services/api/main.py"                 "API FastAPI (main.py)"
check_file "$PROJECT_ROOT/plataforma_api/frontend/app.py"                      "Frontend Streamlit (app.py)"

if [ "$FILES_OK" = false ]; then
    log_err "Alguns arquivos estão faltando. Verifique se o pull foi completo."
    exit 1
fi

# Verifica se os endpoints do importador existem no main.py
if grep -q "v1/importer/session" "$PROJECT_ROOT/plataforma_api/services/api/main.py"; then
    log_ok "Endpoints do importador presentes na API"
else
    log_err "Endpoints do importador NÃO encontrados em main.py"
    log_info "Execute novamente a instalação ou verifique o arquivo manualmente."
    FILES_OK=false
fi

# Verifica se a nova aba existe no frontend
if grep -q "Importar da Plataforma" "$PROJECT_ROOT/plataforma_api/frontend/app.py"; then
    log_ok "Aba 'Importar da Plataforma' presente no frontend"
else
    log_err "Aba 'Importar da Plataforma' NÃO encontrada em app.py"
    FILES_OK=false
fi

if [ "$FILES_OK" = false ]; then
    exit 1
fi

# ==============================================================================
# ETAPA 4: Reinicia os containers Docker para aplicar as mudanças
# ==============================================================================
log_step "Etapa 4/4: Reiniciando os containers Docker"

COMPOSE_FILE="$PROJECT_ROOT/plataforma_api/docker-compose.yml"

if [ ! -f "$COMPOSE_FILE" ]; then
    log_warn "docker-compose.yml não encontrado em $COMPOSE_FILE"
    log_info "Reinicie manualmente com: cd plataforma_api && docker compose up -d --build api frontend"
else
    log_info "Reconstruindo e reiniciando containers 'api' e 'frontend'..."
    
    cd "$PROJECT_ROOT/plataforma_api"
    
    if docker compose ps | grep -q "call-classifier"; then
        docker compose up -d --build --no-deps api frontend 2>&1 | grep -E "(Building|built|Started|done|error)" || true
        log_ok "Containers reconstruídos e reiniciados."
    else
        log_warn "Containers do CCT não estão rodando. Iniciando tudo..."
        docker compose up -d --build 2>&1 | grep -E "(Building|built|Started|done|error)" || true
        log_ok "Stack do CCT iniciada."
    fi
    
    cd "$PROJECT_ROOT"
fi

# ==============================================================================
# RESUMO FINAL
# ==============================================================================
echo ""
echo -e "${BOLD}${GREEN}╔══════════════════════════════════════════════════════╗${NC}"
echo -e "${BOLD}${GREEN}║           ✅ INSTALAÇÃO CONCLUÍDA!                  ║${NC}"
echo -e "${BOLD}${GREEN}╚══════════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "${BOLD}Como usar o módulo:${NC}"
echo ""
echo -e "  ${CYAN}Passo 1${NC} — Abra o Chrome com a porta de debug:"
echo -e "  ${YELLOW}  google-chrome --remote-debugging-port=9222 --user-data-dir=\"/tmp/chrome-temp\"${NC}"
echo ""
echo -e "  ${CYAN}Passo 2${NC} — Conecte-se à VPN, faça o login e gere o relatório na plataforma."
echo ""
echo -e "  ${CYAN}Passo 3${NC} — Rode o extrator:"
echo -e "  ${YELLOW}  python scripts/extrator_helper.py --api-url http://localhost:8000${NC}"
echo ""
echo -e "  ${CYAN}Passo 4${NC} — No CCT, acesse a aba ${BOLD}'📥 Importar da Plataforma'${NC}"
echo -e "           e clique em '▶️ Baixar e Classificar Tudo'."
echo ""
echo -e "  ${CYAN}CCT Dashboard:${NC}  http://localhost:8501"
echo -e "  ${CYAN}API Docs:${NC}       http://localhost:8000/docs  (ver endpoints /v1/importer/*)"
echo ""
