#!/bin/bash
# Monitor de Processamento - Classificador de Chamadas

RELATORIO_ATUAL="/home/rafael/meu_classificador/relatorios/resultado_lote_20260208_152803.csv"
INTERVALO=30  # segundos entre verificações

echo "🔍 Iniciando monitoramento do processamento..."
echo "📊 Relatório: $RELATORIO_ATUAL"
echo "⏱️  Verificando a cada ${INTERVALO}s"
echo ""

contador=0
ultima_contagem=0

while true; do
    # Verifica se o processo principal ainda está rodando
    if ! pgrep -f "venv/bin/python main.py --pasta" > /dev/null; then
        echo ""
        echo "✅ PROCESSAMENTO FINALIZADO!"
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        
        if [ -f "$RELATORIO_ATUAL" ]; then
            total_arquivos=$(wc -l < "$RELATORIO_ATUAL")
            total_processados=$((total_arquivos - 1))  # Remove header
            echo "📊 Total processado: $total_processados arquivos"
            echo "📁 Relatório: $RELATORIO_ATUAL"
            
            # Mostra estatísticas rápidas
            echo ""
            echo "📈 Classificações:"
            tail -n +2 "$RELATORIO_ATUAL" | cut -d',' -f2 | sort | uniq -c | sort -rn | head -5
        fi
        
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        break
    fi
    
    # Conta arquivos processados
    if [ -f "$RELATORIO_ATUAL" ]; then
        total=$(wc -l < "$RELATORIO_ATUAL")
        processados=$((total - 1))
        
        # Calcula taxa de processamento
        if [ $ultima_contagem -gt 0 ]; then
            novos=$((processados - ultima_contagem))
            taxa=$(echo "scale=1; $novos * 60 / $INTERVALO" | bc 2>/dev/null || echo "N/A")
        else
            novos=0
            taxa="N/A"
        fi
        
        contador=$((contador + 1))
        timestamp=$(date '+%H:%M:%S')
        
        echo "[$timestamp] 📊 Processados: $processados arquivos | Novos: +$novos | Taxa: ${taxa}/min"
        
        ultima_contagem=$processados
    fi
    
    sleep $INTERVALO
done

echo ""
echo "🎉 Monitoramento concluído!"
