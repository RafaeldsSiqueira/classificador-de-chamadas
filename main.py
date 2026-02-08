#!/usr/bin/env python3
"""
Sistema de Classificação de Chamadas com IA (v3.3)
==================================================

Ponto de entrada principal simplificado.
Este script é um wrapper para o processamento paralelo em lote (scripts/processamento_lote.py),
que é o método recomendado para produção.

Uso:
    python main.py --pasta "/caminho/para/audios" [opções]

Exemplos:
    # Processar pasta (automático N-1 workers)
    python main.py --pasta "audios/" --organize

    # Com workers definidos
    python main.py --pasta "audios/" --workers 4

    # Ajuda completa
    python main.py --help
"""

import sys
import os

# Adiciona diretório scripts ao path
sys.path.append(os.path.join(os.path.dirname(__file__), 'scripts'))

try:
    from processamento_lote import main
except ImportError:
    print("❌ Erro: Script 'scripts/processamento_lote.py' não encontrado.")
    sys.exit(1)

if __name__ == "__main__":
    # Verifica argumentos básicos para facilitar uso
    if len(sys.argv) < 2:
        print("Uso: python main.py --pasta <diretorio> [opções]")
        print("\nPara mais opções: python main.py --help")
        sys.exit(1)
        
    main()
