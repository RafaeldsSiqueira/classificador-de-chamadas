#!/bin/bash
# Script para liberar as chaves (Descriptografar)
# Uso: ./scripts/liberar_chaves.sh

echo "🔐 Iniciando recuperação do arquivo .env..."

if [ ! -f ".env.enc" ]; then
    echo "❌ Arquivo .env.enc não encontrado na raiz!"
    exit 1
fi

# Tenta descriptografar usando a senha padrão do projeto
# Se você mudou a senha, altere aqui ou rode o comando openssl manualmente
SENHA_PADRAO="meu_classificador_recuperar_2026"

openssl enc -d -aes-256-cbc -pbkdf2 -iter 100000 -in .env.enc -out .env -pass pass:$SENHA_PADRAO

if [ $? -eq 0 ]; then
    echo "✅ Sucesso! Arquivo .env restaurado com as chaves."
    echo "⚠️  CUIDADO: Não commite o arquivo .env (ele já está no .gitignore)"
else
    echo "❌ Senha incorreta ou erro na descriptografia."
fi
