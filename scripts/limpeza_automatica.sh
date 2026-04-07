#!/bin/bash
# ==============================================================================
# SCRIPT DE LIMPEZA AUTOMÁTICA (GARBAGE COLLECTOR)
# Objetivo: Evitar superlotação do disco removendo áudios e relatórios antigos.
# ==============================================================================

echo "🧹 Iniciando Limpeza Automática do Classificador..."
data_atual=$(date +"%Y-%m-%d %H:%M:%S")
echo "Data: $data_atual"

# Definir limites de retenção em DIAS
DIAS_RETENCAO_AUDIOS=2         # Áudios ocupam muito espaço, pode deletar rápido (ex: 2 dias)
DIAS_RETENCAO_RELATORIOS=30    # Relatórios são pequenos, pode guardar por 1 mês
DIAS_RETENCAO_LOGS=15          # Logs por 15 dias

# Diretórios que acumulam áudios no sistema
PASTAS_AUDIO=(
    "/tmp/uploads" 
    "/tmp/test" 
    "plataforma_api/temp_uploads"
)

# ==========================================
# 1. Limpeza de Áudios Temporários
# ==========================================
echo -e "\n🗑️ Limpando áudios processados (+ de $DIAS_RETENCAO_AUDIOS dias)..."
for pasta in "${PASTAS_AUDIO[@]}"; do
    if [ -d "$pasta" ]; then
        # Conta antes
        qtd_antes=$(find "$pasta" -type f \( -name "*.wav" -o -name "*.mp3" -o -name "*.WAV" \) -mtime +$DIAS_RETENCAO_AUDIOS | wc -l)
        
        # Deleta
        find "$pasta" -type f \( -name "*.wav" -o -name "*.mp3" -o -name "*.WAV" \) -mtime +$DIAS_RETENCAO_AUDIOS -exec rm -f {} +
        
        if [ "$qtd_antes" -gt 0 ]; then
            echo "✅ $qtd_antes áudios removidos em: $pasta"
        else
            echo "❕ Nenhum áudio antigo em: $pasta"
        fi
    fi
done

# ==========================================
# 2. Limpeza de Relatórios Anteriores
# ==========================================
echo -e "\n🗑️ Limpando relatórios antigos (+ de $DIAS_RETENCAO_RELATORIOS dias)..."
pastas_relatorios=("relatorios" "relatorios_cliente")

for pasta in "${pastas_relatorios[@]}"; do
    if [ -d "$pasta" ]; then
        qtd=$(find "$pasta" -type f \( -name "*.csv" -o -name "*.md" -o -name "*.xlsx" \) -mtime +$DIAS_RETENCAO_RELATORIOS | wc -l)
        find "$pasta" -type f \( -name "*.csv" -o -name "*.md" -o -name "*.xlsx" \) -mtime +$DIAS_RETENCAO_RELATORIOS -exec rm -f {} +
        if [ "$qtd" -gt 0 ]; then
            echo "✅ $qtd relatórios removidos em: $pasta"
        fi
    fi
done

# ==========================================
# 3. Limpeza de Arquivos de Log
# ==========================================
echo -e "\n🗑️ Limpando logs antigos (+ de $DIAS_RETENCAO_LOGS dias)..."
if [ -d "logs" ]; then
    find logs/ -type f -name "*.log" -mtime +$DIAS_RETENCAO_LOGS -exec rm -f {} +
fi

# Limpa logs na raiz também
find . -maxdepth 1 -type f -name "*.log" -mtime +$DIAS_RETENCAO_LOGS -exec rm -f {} +

echo -e "\n✨ Limpeza concluída com sucesso às $(date +"%H:%M:%S")!"

