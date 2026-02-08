#!/usr/bin/env python3
"""
Sistema de Classificação de Chamadas com IA
============================================

Este é o ponto de entrada principal da aplicação.
Use este script para processar gravações de áudio e classificá-las automaticamente.

Uso:
    python main.py <pasta_de_gravacoes> [opções]

Exemplos:
    # Processar todas as gravações da pasta
    python main.py /caminho/para/gravacoes --organize
    
    # Processar com relatório customizado
    python main.py /caminho/para/gravacoes --output relatorios/meu_relatorio.csv --organize
    
    # Ver todas as opções disponíveis
    python main.py --help

Para mais informações, consulte a documentação em docs/
"""

import sys
import os

# Adiciona o diretório src ao path para importar os módulos
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from classifier_llm import main

if __name__ == "__main__":
    main()

