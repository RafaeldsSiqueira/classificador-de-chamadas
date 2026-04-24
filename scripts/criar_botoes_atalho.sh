#!/bin/bash
# Script para criar atalhos clicáveis no Linux (Ubuntu/Mint, etc)

DIR_ATALHOS="${HOME}/Desktop"
DIR_APPS="${HOME}/.local/share/applications"
PROJECT_ROOT="$(pwd)"

echo "Criando atalhos em: $DIR_ATALHOS"

# 1. Atalho para o Chrome em modo debug
cat << DESKTOP > "$DIR_ATALHOS/CCT_Chrome_Debug.desktop"
[Desktop Entry]
Version=1.0
Name=1. Abrir Chrome (Modo Monitor)
Comment=Abre aba do Chrome preparatória para o CCT extrator
Exec=google-chrome --remote-debugging-port=9222 --user-data-dir="/tmp/chrome-temp"
Icon=google-chrome
Terminal=false
Type=Application
Categories=Utility;
DESKTOP

# 2. Atalho para rodar extrator e mandar pro APP (Abre um terminal rapidinho pra mostrar log e fecha)
cat << DESKTOP > "$DIR_ATALHOS/CCT_Extrair_Plataforma.desktop"
[Desktop Entry]
Version=1.0
Name=2. CCT - Enviar p/ App
Comment=Extrai arquivos da tela atual do chrome e manda pro App
Exec=gnome-terminal -- bash -c "cd '$PROJECT_ROOT' && venv/bin/python scripts/extrator_helper.py --api-url http://localhost:8000; echo ''; read -p 'Pressione Enter para fechar...'"
Icon=utilities-terminal
Terminal=false
Type=Application
Categories=Utility;
DESKTOP

# 3. Atalho para Download Local 
cat << DESKTOP > "$DIR_ATALHOS/CCT_Download_Local.desktop"
[Desktop Entry]
Version=1.0
Name=3. CCT - Baixar na Maquina Local
Comment=Extrai da tela e já baixa na pasta Downloads
Exec=gnome-terminal -- bash -c "cd '$PROJECT_ROOT' && venv/bin/python scripts/extrator_helper.py --local; echo ''; read -p 'Pressione Enter para fechar...'"
Icon=system-software-install
Terminal=false
Type=Application
Categories=Utility;
DESKTOP

# Dar permissão de execução
chmod +x "$DIR_ATALHOS"/CCT_*.desktop
cp "$DIR_ATALHOS"/CCT_*.desktop "$DIR_APPS/"

echo "✅ 3 Botões (Atalhos) criados com sucesso no seu Desktop e no Menu Executar!"

