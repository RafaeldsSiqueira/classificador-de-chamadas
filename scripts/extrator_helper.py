#!/usr/bin/env python3
"""
extrator_helper.py — Módulo de Importação da Plataforma de Monitoramento
=========================================================================
Versão: 1.0.0

COMO USAR:
  1. Abra o Chrome com a porta de debug:
     google-chrome --remote-debugging-port=9222 --user-data-dir="/tmp/chrome-temp"

  2. Conecte à VPN, faça login (2FA), filtre as gravações e clique em "Gerar Relatório".
     Aguarde a tabela aparecer.

  3. Neste terminal, rode (use o venv do projeto):
     venv/bin/python scripts/extrator_helper.py

     Ou apontando para uma API remota:
     venv/bin/python scripts/extrator_helper.py --api-url http://meu-servidor:8000

O script vai extrair os dados e enviá-los ao CCT automaticamente.
A partir daí, tudo é feito pela interface do CCT (aba "📥 Importar da Plataforma").
"""

import argparse
import sys
import os
import json
import requests
from urllib.parse import urlparse

# ==============================================================================
# Auto-ativação do venv (Se existir e não estiver ativo)
# ==============================================================================
# Garante que o script está usando o python que tem o Playwright instalado
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)
venv_python = os.path.join(project_root, "venv", "bin", "python")

if os.path.exists(venv_python) and os.path.abspath(sys.executable) != os.path.abspath(venv_python):
    print("🔄 Mudando para o Python do Venv do projeto...")
    try:
        os.execv(venv_python, [venv_python] + sys.argv)
    except Exception as e:
        print(f"⚠️  Falha ao mudar para o venv: {e}")

# Suprime avisos de SSL para IPs de VPN sem certificado válido
requests.packages.urllib3.disable_warnings()


# ==============================================================================
# CONFIGURAÇÕES PADRÃO (não precisa alterar)
# ==============================================================================
CDP_URL      = "http://localhost:9222"   # Porta do Chrome em modo debug
CCT_API_URL  = "http://localhost:8000"  # URL da API do CCT (sobrescrito pelo argumento --api-url)
URL_ESPERADA = "list_monitor_files"     # Fragmento da URL que identifica a tela correta


def extrair_e_enviar(api_url: str, api_key: str = "", debug: bool = False, args: object = None):
    """Conecta ao Chrome, extrai dados da tabela e envia para a API do CCT."""

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("❌ Playwright não encontrado. Instale com:")
        print("   pip install playwright && playwright install chromium")
        sys.exit(1)

    with sync_playwright() as p:
        # ── 1. Conecta ao Chrome aberto pelo analista ──────────────────────────
        print("🔌 Conectando ao Chrome via CDP (porta 9222)...")
        try:
            navegador = p.chromium.connect_over_cdp(CDP_URL)
        except Exception as e:
            print(f"\n❌ Não foi possível conectar ao Chrome!")
            print("   Certifique-se de que o Chrome foi aberto com o comando:")
            print('   google-chrome --remote-debugging-port=9222 --user-data-dir="/tmp/chrome-temp"')
            print(f"\n   Detalhe técnico: {e}")
            sys.exit(1)

        contexto = navegador.contexts[0]
        pagina   = contexto.pages[0]
        url_atual = pagina.url

        print(f"📍 Página ativa: {url_atual}")

        # ── 2. Trava de segurança: verifica se está na tela correta ─────────────
        if URL_ESPERADA not in url_atual:
            print(f"\n⚠️  ALERTA: Você não está na tela de resultados!")
            print(f"   A URL deve conter '{URL_ESPERADA}'.")
            print(f"   Por favor, faça o filtro, clique em 'Gerar Relatório' e rode este script novamente.")
            navegador.close()
            sys.exit(1)

        # ── 3. Extrai o host/IP da VPN automaticamente da URL ───────────────────
        parsed   = urlparse(url_atual)
        base_url = f"{parsed.scheme}://{parsed.netloc}"
        print(f"🌐 Host detectado automaticamente: {base_url}")

        # ── 4. Aguarda a tabela carregar e renderizar JS ─────────────────────────
        gravacoes = []
        sem_link  = 0
        pagina_atual = 1

        while True:
            print(f"\n📊 Processando página {pagina_atual}...")
            try:
                pagina.wait_for_selector("table", timeout=8000)
                pagina.wait_for_timeout(3000) # Importante: Os botões de áudio carregam via AJAX!
            except Exception:
                print("❌ Tabela não encontrada na página.")
                if pagina_atual == 1:
                    print("   Certifique-se de que a lista de gravações está visível na tela.")
                    navegador.close()
                    sys.exit(1)
                break

            # ── 5. Lê as linhas da tabela ─────────────────────────────────────────────
            linhas = pagina.query_selector_all("table tr")
            total  = len(linhas) - 1  # Desconta o cabeçalho

            if total <= 0:
                print("ℹ️  Nenhuma gravação encontrada na tabela desta página.")
                break

            print(f"🔍 {total} gravação(ões) detectada(s) na página {pagina_atual}. Extraindo links...")

            for i, linha in enumerate(linhas[1:]):
                tds = linha.query_selector_all("td")
                conteudo = [t.inner_text().strip() for t in tds]
                
                uniqueid = ""
                import re
                for texto in conteudo:
                    if re.match(r'^1[6-9]\d{8}\.\d+$', texto):
                        uniqueid = texto
                        break
                
                if not uniqueid:
                    if debug:
                        print(f"   ⚠️  Linha {i+1}: 'uniqueid' não encontrado.")
                    sem_link += 1
                    continue

                id_audio = ""
                try:
                    checkbox = tds[0].query_selector("input[type='checkbox']")
                    if checkbox:
                        id_audio = checkbox.get_attribute("value") or ""
                except Exception:
                    pass
                
                if not id_audio:
                    html_linha = linha.inner_html()
                    match = re.search(r'data-id="(\d+)"', html_linha)
                    if not match: match = re.search(r'id="modal_(\d+)"', html_linha)
                    if not match: match = re.search(r'monitor_file_id=(\d+)', html_linha)
                    if match: id_audio = match.group(1)

                if not id_audio:
                    print(f"   ⚠️  Linha {i+1}: ID do TotalIP não encontrado. Pulando...")
                    continue
                    
                gravacoes.append({"id": id_audio, "uniqueid": uniqueid})
                if debug:
                    print(f"   [+] Linha {i+1}: Extraído -> id='{id_audio}' / uniqueid='{uniqueid}'")

            # ── 5.1 Busca o Botão Próximo ─────────────────────────────────────────────
            # Seleciona algo que tenha o texto 'Próximo' (case insensitive) e que seja link ou botão
            try:
                proximo_btn = pagina.query_selector("a:has-text('Próximo'), button:has-text('Próximo')")
                if proximo_btn:
                    # Verifica se tem classe disabled no elemento ou no seu parent (<li> comum em paginações)
                    is_disabled = proximo_btn.evaluate("""el => {
                        if (el.disabled) return true;
                        if (el.classList.contains('disabled')) return true;
                        if (el.parentElement && el.parentElement.classList.contains('disabled')) return true;
                        return false;
                    }""")
                    
                    if is_disabled:
                        print("✅ Fim das páginas alcançado (botão Próximo desativado).")
                        break
                    else:
                        print("➡️  Navegando para a próxima página...")
                        proximo_btn.evaluate("el => el.click()")
                        pagina_atual += 1
                        # O loop voltará para o topo e fará o wait_for_timeout para o AJAX carregar
                else:
                    print("✅ Botão 'Próximo' não encontrado. Extração finalizada.")
                    break
            except Exception as e:
                print(f"⚠️ Erro ao tentar navegar para a próxima página: {e}")
                break

        # ── 6. Captura os cookies da sessão ──────────────────────────────────────
        print("🍪 Capturando cookies da sessão autenticada...")
        cookies_sessao = {c["name"]: c["value"] for c in contexto.cookies()}

        # Fecha a conexão SEM fechar o Chrome (analista pode continuar usando)
        navegador.close()

        if not gravacoes:
            print("❌ Nenhum link de gravação extraído. Verifique se a tabela tem dados.")
            sys.exit(1)

        print(f"✅ {len(gravacoes)} gravações extraídas ({sem_link} linhas sem link ignoradas).")

        if getattr(args, 'local', False):
            # ===== MODO LOCAL =====
            print(f"\n📥 MODO LOCAL: Baixando {len(gravacoes)} gravações diretamente para a sua máquina.")
            output_dir = os.path.join(os.path.expanduser("~"), "Downloads", "downloads_plataforma")
            os.makedirs(output_dir, exist_ok=True)
            
            sucessos = 0
            for i, grav in enumerate(gravacoes):
                id_audio = grav.get("id", "")
                uniqueid = grav.get("uniqueid", "")
                
                download_url = f"{base_url}/application/audio_download?id={id_audio}&uniqueid={uniqueid}"
                filename = os.path.join(output_dir, f"{uniqueid}.wav")
                
                print(f"   [{i+1}/{len(gravacoes)}] Baixando {uniqueid} ...", end="", flush=True)
                try:
                    resp = requests.get(download_url, cookies=cookies_sessao, verify=False, timeout=30, stream=True)
                    if resp.status_code == 200:
                        import shutil
                        with open(filename, "wb") as f:
                            shutil.copyfileobj(resp.raw, f)
                        print(" OK")
                        sucessos += 1
                    else:
                        print(f" ERRO HTTP {resp.status_code}")
                except Exception as e:
                    print(f" FALHA: {e}")
            
            print(f"\n🎉 Download Local concluído! {sucessos} de {len(gravacoes)} baixados.")
            print(f"   📂 Salvo na pasta local: ~/Downloads/downloads_plataforma")
            sys.exit(0)
            
        else:
            # ===== MODO API (CCT) =====
            endpoint = f"{api_url.rstrip('/')}/v1/importer/session"
            payload  = {
                "base_url":  base_url,
                "cookies":   cookies_sessao,
                "gravacoes": gravacoes,
            }

            headers = {"Content-Type": "application/json"}
            if api_key:
                headers["X-API-Key"] = api_key

            print(f"\n📡 Enviando para o CCT: {endpoint}")
            try:
                resp = requests.post(endpoint, json=payload, headers=headers, timeout=15, verify=False)
                resp.raise_for_status()
                data = resp.json()
                print(f"\n🎉 Dados enviados com sucesso!")
                print(f"   {data.get('message', 'OK')}")
                print(f"\n   👉 Abra o CCT e acesse a aba '📥 Importar da Plataforma' para continuar.")
            except requests.exceptions.ConnectionError:
                print(f"\n❌ Não foi possível conectar à API do CCT em: {endpoint}")
                print("   Verifique se o Docker Compose está rodando e a porta está acessível.")
            except requests.exceptions.HTTPError as e:
                print(f"\n❌ Erro na API: {e.response.status_code} — {e.response.text}")
            except Exception as e:
                print(f"\n❌ Erro inesperado ao enviar dados: {e}")


def main():
    parser = argparse.ArgumentParser(
        description="Extrator de links de gravações → Envia para o CCT"
    )
    parser.add_argument(
        "--api-url",
        default=CCT_API_URL,
        help=f"URL da API do CCT (padrão: {CCT_API_URL})"
    )
    parser.add_argument(
        "--api-key",
        default="",
        help="Chave de API do CCT (X-API-Key), se configurada"
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Ativa logs detalhados de cada gravação extraída"
    )
    parser.add_argument(
        "--local",
        action="store_true",
        help="Baixa os áudios diretamente para sua máquina na pasta ~/Downloads/downloads_plataforma/"
    )
    args = parser.parse_args()

    print("=" * 60)
    print("  CCT — Extrator de Gravações da Plataforma")
    print("=" * 60)
    extrair_e_enviar(api_url=args.api_url, api_key=args.api_key, debug=args.debug, args=args)


if __name__ == "__main__":
    main()
