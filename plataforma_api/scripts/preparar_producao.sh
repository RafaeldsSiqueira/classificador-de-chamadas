#!/bin/bash

# ==============================================================================
# SCRIPT DE PREPARAÇÃO PARA PRODUÇÃO (v4.0)
# ==============================================================================
# Este script empacota apenas os arquivos estritamente necessários para
# rodar o Classificador de Chamadas (API + Worker + Frontend) em um novo
# servidor, deixando de fora lixo, caches pesados e ambientes virtuais.
# ==============================================================================

PASTA_DESTINO="build_producao"
ARQUIVO_ZIP="classificador_producao_$(date +%Y%m%d).zip"

echo "🚀 Iniciando preparação do pacote de produção..."

# 1. Cria ou limpa a pasta de destino
if [ -d "$PASTA_DESTINO" ]; then
    echo "🧹 Limpando pasta de build anterior..."
    rm -rf "$PASTA_DESTINO"
fi
mkdir -p "$PASTA_DESTINO"

# 2. Copia as pastas essenciais (Código, Scripts e Docker)
echo "📁 Copiando código fonte (src/)..."
cp -r src/ "$PASTA_DESTINO/"

echo "📁 Copiando scripts de automação (scripts/)..."
cp -r scripts/ "$PASTA_DESTINO/"

echo "📁 Copiando infraestrutura da API e K8s (plataforma_api/)..."
cp -r plataforma_api/ "$PASTA_DESTINO/"

# 3. Copia a base de conhecimento (Cérebro do RAG)
echo "🧠 Copiando Cérebro do RAG (data/)..."
mkdir -p "$PASTA_DESTINO/data"
if [ -f "data/vector_store.json" ]; then
    cp data/vector_store.json "$PASTA_DESTINO/data/"
else
    echo "⚠️ AVISO: data/vector_store.json não encontrado. O RAG começará vazio."
fi

# 4. Copia os arquivos de configuração cruciais
echo "📄 Copiando configurações (.env.example, requirements.txt, docs)..."
cp .env.example "$PASTA_DESTINO/"
cp requirements.txt "$PASTA_DESTINO/"
cp -r docs/ "$PASTA_DESTINO/"

# 5. Cria pastas vazias que o sistema espera encontrar
echo "📂 Criando pastas de trabalho padrão..."
mkdir -p "$PASTA_DESTINO/temp_uploads"
mkdir -p "$PASTA_DESTINO/relatorios_cliente"

# 6. Empacotando tudo em um arquivo ZIP limpo
echo "📦 Compactando tudo no arquivo: $ARQUIVO_ZIP..."
cd "$PASTA_DESTINO" || exit
zip -r "../$ARQUIVO_ZIP" ./* > /dev/null
cd ..

echo "✅ SUCESSO! O pacote de produção está pronto: $ARQUIVO_ZIP"
echo " "
echo "Para instalar no novo servidor:"
echo "1. Envie o arquivo $ARQUIVO_ZIP para o servidor."
echo "2. Descompacte: unzip $ARQUIVO_ZIP -d meu_classificador"
echo "3. Crie e preencha o arquivo .env: cp .env.example .env"
echo "4. ESCOLHA SEU DEPLOY:"
echo "   🚀 Opção A (Docker - Simples):"
echo "      cd plataforma_api && docker compose up -d"
echo " "
echo "   🚢 Opção B (Kubernetes - Enterprise/Clusters):"
echo "      ./scripts/deploy_minikube.sh"
echo " "
echo "Leia o docs/GUIA_MIGRACAO_PRODUCAO.md para mais detalhes."
