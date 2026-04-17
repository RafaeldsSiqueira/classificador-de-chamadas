#!/usr/bin/env python3
"""
indexar_humanos_rag.py
======================
Indexa ligações humanas confirmadas como contraexemplos no RAG ChromaDB.

Uso:
    python3 scripts/indexar_humanos_rag.py [--pasta /caminho/para/pasta] [--dry-run]

Por padrão, usa /home/rafael/gravações_para_analise/humano/

O que faz:
1. Transcreve cada WAV da pasta com Whisper
2. Indexa no ChromaDB com:
   - padrao = "HumanoConfirmado"
   - classificacao = "HUMANO"
3. Impede que o RAG confunda essas transcrições com padrões de máquina

IMPORTANTE: Rodar após o script reconstruir_rag.py para que os
            contraexemplos não sejam apagados pelo rebuild.
"""

import os
import sys
import json
import hashlib
import argparse
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# ─── Paths ────────────────────────────────────────────────────────────────────
DEFAULT_PASTA_HUMANOS = "/home/rafael/gravações_para_analise/humano"
CHROMA_DB_PATH = "data/chroma_db"
COLLECTION_NAME = "padroes_rag"
PADRAO_HUMANO = "HumanoConfirmado"
CLASSIFICACAO_HUMANO = "HUMANO"


def get_transcriber():
    """Carrega o Whisper diretamente — sem dependências pesadas (pyannote, torchcodec)."""
    try:
        from faster_whisper import WhisperModel
        logger.info("Carregando Whisper (faster-whisper small)...")
        model = WhisperModel("small", device="cpu", compute_type="int8")
        logger.info("✅ Whisper carregado.")
        return model
    except ImportError:
        logger.error("faster-whisper não instalado. Rode: pip install faster-whisper")
        return None
    except Exception as e:
        logger.error(f"Falha ao carregar Whisper: {e}")
        return None


def transcrever(model, arquivo: str) -> str:
    """Transcreve um WAV com faster-whisper e retorna o texto."""
    try:
        segments, _ = model.transcribe(arquivo, language="pt")
        return " ".join(seg.text for seg in segments).strip()
    except Exception as e:
        logger.error(f"  Erro ao transcrever {os.path.basename(arquivo)}: {e}")
        return ""


def get_rag():
    """Conecta ao ChromaDB RAG."""
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
    try:
        from rag_search import RagSearchEngine
        rag = RagSearchEngine()
        if rag._use_fallback:
            logger.warning("⚠️  ChromaDB não disponível — usando fallback JSON. Contraexemplos não serão indexados no ChromaDB.")
            return None
        count = rag.collection.count()
        logger.info(f"✅ ChromaDB conectado — {count} entradas existentes.")
        return rag
    except Exception as e:
        logger.error(f"Falha ao conectar ao RAG: {e}")
        return None


def listar_wavs(pasta: str):
    """Lista todos os arquivos WAV na pasta."""
    if not os.path.isdir(pasta):
        logger.error(f"Pasta não encontrada: {pasta}")
        return []
    wavs = [
        os.path.join(pasta, f)
        for f in os.listdir(pasta)
        if f.lower().endswith('.wav')
    ]
    wavs.sort()
    return wavs


def gerar_id_chunk(texto: str, index: int) -> str:
    """Gera ID único para o chunk baseado no texto."""
    raw = f"{PADRAO_HUMANO}:{index}:{texto[:80]}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def ja_indexado(rag, texto: str) -> bool:
    """Verifica se esse texto já está indexado com o padrão HUMANO."""
    try:
        chunk_id = gerar_id_chunk(texto, 0)
        result = rag.collection.get(ids=[chunk_id])
        return bool(result and result.get("ids"))
    except Exception:
        return False


def indexar_arquivo(rag, model, arquivo: str, dry_run: bool = False) -> dict:
    """
    Transcreve o arquivo e indexa no RAG como contraexemplo humano.
    Retorna dict com resultado.
    """
    nome = os.path.basename(arquivo)
    resultado = {"arquivo": nome, "status": "", "transcricao": ""}

    # 1. Transcreve com faster-whisper diretamente
    texto = transcrever(model, arquivo)

    if not texto or len(texto.strip()) < 5:
        resultado["status"] = "SEM_TRANSCRICAO"
        resultado["transcricao"] = texto or ""
        logger.warning(f"  [{nome}] Transcrição vazia — pulando.")
        return resultado

    resultado["transcricao"] = texto

    if dry_run:
        resultado["status"] = "DRY_RUN_OK"
        logger.info(f"  [DRY-RUN] [{nome}] → '{texto[:80]}...'")
        return resultado

    # 2. Verifica se já está indexado
    if ja_indexado(rag, texto):
        resultado["status"] = "JA_INDEXADO"
        logger.info(f"  [{nome}] Já indexado — pulando.")
        return resultado

    # 3. Indexa no ChromaDB como HUMANO
    # classificacao_esperada = "HUMANO CONFIRMADO" é o rótulo supervisionado
    # que informa ao sistema: "este padrão é um contraexemplo — NÃO é máquina"
    try:
        ids = rag.chunk_and_index(
            text=texto,
            padrao=PADRAO_HUMANO,
            classificacao=CLASSIFICACAO_HUMANO,
            origem=arquivo,
            classificacao_esperada="HUMANO CONFIRMADO",
        )
        if ids:
            resultado["status"] = f"INDEXADO ({len(ids)} chunks)"
            resultado["ids"] = ids
            logger.info(f"  ✅ [{nome}] Indexado com {len(ids)} chunk(s) — '{texto[:60]}...'")
        else:
            resultado["status"] = "ERRO_INDEXACAO"
            logger.error(f"  [{nome}] chunk_and_index não retornou IDs.")
    except Exception as e:
        resultado["status"] = f"ERRO_INDEXACAO: {e}"
        logger.error(f"  [{nome}] Erro ao indexar: {e}")

    return resultado


def main():
    parser = argparse.ArgumentParser(
        description="Indexa ligações humanas confirmadas como contraexemplos no RAG."
    )
    parser.add_argument(
        "--pasta",
        default=DEFAULT_PASTA_HUMANOS,
        help=f"Pasta com os WAVs humanos (default: {DEFAULT_PASTA_HUMANOS})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulação: transcreve mas NÃO indexa no ChromaDB",
    )
    args = parser.parse_args()

    pasta = args.pasta
    dry_run = args.dry_run

    logger.info("=" * 60)
    logger.info("  INDEXADOR DE CONTRAEXEMPLOS HUMANOS v1.0")
    logger.info("=" * 60)
    logger.info(f"Pasta  : {pasta}")
    logger.info(f"Padrão : {PADRAO_HUMANO} / {CLASSIFICACAO_HUMANO}")
    logger.info(f"Modo   : {'DRY-RUN (sem gravação)' if dry_run else 'REAL (irá indexar no ChromaDB)'}")
    logger.info("")

    # Carrega dependências
    wavs = listar_wavs(pasta)
    if not wavs:
        logger.error("Nenhum arquivo WAV encontrado. Encerrando.")
        sys.exit(1)

    logger.info(f"📁 {len(wavs)} arquivo(s) WAV encontrado(s).")
    logger.info("")

    model = get_transcriber()
    if model is None:
        sys.exit(1)

    rag = None
    if not dry_run:
        rag = get_rag()
        if rag is None:
            logger.error("RAG indisponível. Use --dry-run para apenas transcrever.")
            sys.exit(1)

    # Processa
    resultados = []
    ok = erros = pulados = 0

    for i, wav in enumerate(wavs, 1):
        logger.info(f"[{i}/{len(wavs)}] {os.path.basename(wav)}")
        res = indexar_arquivo(rag, model, wav, dry_run=dry_run)
        resultados.append(res)

        status = res.get("status", "")
        if "ERRO" in status:
            erros += 1
        elif "JA_INDEXADO" in status or "SEM_TRANSCRICAO" in status:
            pulados += 1
        else:
            ok += 1

    # Relatório
    logger.info("")
    logger.info("=" * 60)
    logger.info(f"  CONCLUÍDO: {ok} indexados | {pulados} pulados | {erros} erros")
    logger.info("=" * 60)

    # Salva relatório em JSON
    relatorio_path = os.path.join(
        os.path.dirname(__file__), '..', 'relatorios',
        'indexacao_humanos_rag.json'
    )
    os.makedirs(os.path.dirname(relatorio_path), exist_ok=True)
    with open(relatorio_path, "w", encoding="utf-8") as f:
        json.dump(resultados, f, ensure_ascii=False, indent=2)
    logger.info(f"  Relatório salvo: {relatorio_path}")

    if not dry_run and ok > 0:
        logger.info("")
        logger.info("⚠️  ATENÇÃO: Limpe o cache do RAG para que os novos contraexemplos")
        logger.info("   tenham efeito imediato no worker em produção:")
        logger.info("   curl -X POST http://localhost:8000/v1/admin/rag/cache/clear")


if __name__ == "__main__":
    main()
