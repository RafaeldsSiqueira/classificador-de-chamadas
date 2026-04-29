import streamlit as st
import requests
import os
import pandas as pd
import time
import plotly.express as px
import plotly.graph_objects as go
import glob

# Configuração da Página
st.set_page_config(
    page_title="CCT - Call Classification Tool",
    page_icon="🟣",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Configurações de API e Caminhos
API_URL = os.getenv("API_URL", "http://api:8000")
API_SECRET_KEY = os.getenv("API_SECRET_KEY", "")
DATA_DIR = "/app/data" # Volume montado
RELATORIOS_DIR = "/app/relatorios"

# Inicialização de Estado Global
if 'active_jobs' not in st.session_state:
    st.session_state['active_jobs'] = [] # Lista de dicionários: {'job_id': str, 'filename': str, 'status': str, 'batch': str}

def update_job_list(job_id, filename, status, batch="Lote_Unico"):
    """Adiciona ou atualiza um job na lista de acompanhamento global."""
    for job in st.session_state['active_jobs']:
        if job['job_id'] == job_id:
            job['status'] = status
            return
    st.session_state['active_jobs'].insert(0, {
        'job_id': job_id, 
        'filename': filename, 
        'status': status, 
        'batch': batch,
        'time': time.strftime("%H:%M:%S")
    })
    # Limita a lista de histórico recente a 20 itens
    if len(st.session_state['active_jobs']) > 20:
        st.session_state['active_jobs'].pop()

def api_headers():
    """Retorna os headers HTTP com a chave de autenticação configurada."""
    h = {}
    if API_SECRET_KEY:
        h["X-API-Key"] = API_SECRET_KEY
    return h

# --- THEME & CSS (Cyber-Forensics Premium) ---
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&family=JetBrains+Mono:wght@400;700&display=swap');

    /* Main Background & Fonts */
    .stApp {
        background-color: #050505; /* Blacker background */
        color: #B0B0B0;
        font-family: 'Outfit', sans-serif;
    }
    
    /* Monospace for technical data */
    code, pre, .stMarkdown code {
        font-family: 'JetBrains Mono', monospace !important;
    }

    /* Sidebar - Command Station Style */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0A0A0A 0%, #110B1F 100%);
        border-right: 1px solid rgba(112, 0, 255, 0.2);
    }
    
    /* Modern Glassmorphism Cards */
    .metric-card {
        background: rgba(18, 18, 25, 0.8);
        backdrop-filter: blur(12px);
        border: 1px solid rgba(255, 255, 255, 0.05);
        border-right: 2px solid rgba(112, 0, 255, 0.3);
        border-bottom: 2px solid rgba(112, 0, 255, 0.3);
        border-radius: 12px;
        padding: 24px;
        transition: all 0.4s cubic-bezier(0.175, 0.885, 0.32, 1.275);
    }
    .metric-card:hover {
        transform: translateY(-5px) scale(1.02);
        background: rgba(25, 25, 35, 0.9);
        border-color: rgba(112, 0, 255, 0.6);
        box-shadow: 0 10px 30px rgba(0,0,0,0.5), 0 0 15px rgba(112,0,255,0.2);
    }
    
    /* Buttons - Cyberpunk Accent */
    .stButton>button {
        width: 100%;
        border-radius: 6px;
        height: 3.2em;
        background: transparent;
        color: #7000FF;
        border: 1px solid #7000FF;
        font-weight: 800;
        text-transform: uppercase;
        letter-spacing: 2px;
        transition: all 0.3s ease;
        font-family: 'Outfit', sans-serif;
    }
    .stButton>button:hover {
        background: #7000FF;
        color: white;
        box-shadow: 0 0 20px rgba(112, 0, 255, 0.6);
        border-color: #7000FF;
    }
    
    /* Primary buttons */
    .stButton>button[kind="primary"] {
        background: #7000FF;
        color: white;
        border: none;
    }
    .stButton>button[kind="primary"]:hover {
        background: #8A2BE2;
        box-shadow: 0 0 25px rgba(138, 43, 226, 0.8);
    }

    /* Headings */
    h1, h2, h3 {
        color: #FFFFFF !important;
        font-family: 'Outfit', sans-serif;
        font-weight: 800 !important;
        letter-spacing: -1px;
    }
    
    /* Custom Scrollbar */
    ::-webkit-scrollbar {
        width: 8px;
    }
    ::-webkit-scrollbar-track {
        background: #111;
    }
    ::-webkit-scrollbar-thumb {
        background: #7000FF;
        border-radius: 10px;
    }

    /* Selection Color */
    ::selection {
        background: rgba(112, 0, 255, 0.4);
        color: white;
    }

    /* Inputs Modernization */
    div[data-baseweb="input"] {
        background-color: #0A0A0A !important;
        border-radius: 8px !important;
        border: 1px solid #333 !important;
    }
    
    /* Expander Style */
    .streamlit-expanderHeader {
        background-color: transparent !important;
        color: #7000FF !important;
        font-weight: 600 !important;
    }
</style>
""", unsafe_allow_html=True)

# Sidebar
st.sidebar.markdown(
    """
    <div style='text-align: center; padding-bottom: 20px;'>
        <h1 style='color: #FFFFFF; font-family: "Outfit", sans-serif; font-weight: 800; margin-bottom: 0;'>CCT</h1>
        <p style='color: #7000FF; font-family: "JetBrains Mono", monospace; font-size: 11px; margin-top: 5px; text-transform: uppercase; letter-spacing: 2px;'>Call Classification Tool</p>
    </div>
    """, 
    unsafe_allow_html=True
)
st.sidebar.markdown("---")

page = st.sidebar.radio("", [
    "Dashboard Operacional", 
    "Processamento (Upload)", 
    "📥 Importar da Plataforma",
    "Auditoria & Player",
    "Gestão de Conhecimento (RAG)",
    "Relatórios IA & Qualidade"
])

st.sidebar.markdown("---")
status_col1, status_col2 = st.sidebar.columns([1,4])
with status_col1:
    st.markdown("<h3>🟢</h3>", unsafe_allow_html=True)
with status_col2:
    st.markdown(f"<span style='color: white; font-size: 14px;'>**Sistema Online**</span><br><span style='color: #AAAAAA; font-size: 12px;'>`{API_URL}`</span>", unsafe_allow_html=True)

# --- HELPER FUNCTIONS ---
def clean_plot(fig):
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#E0E0E0"),
        margin=dict(t=30, b=0, l=40, r=40),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )
    fig.update_xaxes(showgrid=False, zeroline=False)
    fig.update_yaxes(showgrid=True, gridcolor="#333", zeroline=False)
    return fig

# --- PAGES ---

def show_dashboard():
    st.title("📊 Dashboard Operacional")
    st.markdown("Visão consolidada da performance de classificação.")
    
    try:
        response = requests.get(f"{API_URL}/v1/metrics", headers=api_headers(), timeout=5)
        metrics = response.json() if response.status_code == 200 else {}
    except:
        metrics = {}

    total = metrics.get("total_processed", 0)
    cats = metrics.get("categories", {})
    padroes = metrics.get("rag_patterns", {})
    
    # Agrupa todas as variações de Humano (inclusive as com prefixo "IA: ")
    humano = sum(v for k, v in cats.items() if "HUMANO" in k.upper())
    # O restante é considerado improdutivo (Máquina, Caixa Postal, Mudo, etc)
    maquina = total - humano
    
    pct_humano = (humano / total * 100) if total > 0 else 0
    pct_maquina = (maquina / total * 100) if total > 0 else 0
    total_padroes_usados = len(padroes)

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(f"""
        <div class="metric-card">
            <p style="margin:0; font-family:'JetBrains Mono'; font-size:11px; color:#7000FF; text-transform:uppercase;">Total Processado</p>
            <h1 style="margin:0; font-size:42px;">{total}</h1>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown(f"""
        <div class="metric-card" style="border-bottom-color: #00FF41;">
            <p style="margin:0; font-family:'JetBrains Mono'; font-size:11px; color:#00FF41; text-transform:uppercase;">Eficácia Humana</p>
            <h1 style="margin:0; font-size:42px;">{pct_humano:.1f}%</h1>
        </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown(f"""
        <div class="metric-card" style="border-bottom-color: #FF3131;">
            <p style="margin:0; font-family:'JetBrains Mono'; font-size:11px; color:#FF3131; text-transform:uppercase;">Improdutivos</p>
            <h1 style="margin:0; font-size:42px;">{pct_maquina:.1f}%</h1>
        </div>
        """, unsafe_allow_html=True)
    with col4:
        st.markdown(f"""
        <div class="metric-card" style="border-bottom-color: #FFFFFF;">
            <p style="margin:0; font-family:'JetBrains Mono'; font-size:11px; color:#B0B0B0; text-transform:uppercase;">Base Vetorial (RAG)</p>
            <h1 style="margin:0; font-size:42px;">{total_padroes_usados}</h1>
        </div>
        """, unsafe_allow_html=True)
    
    st.markdown("---")
    
    with st.expander("🛠️ Ferramentas Administrativas (Avançado)"):
        st.caption("Use estas opções para resetar o ambiente de testes ou limpar a fila de processamento atual.")
        col_btn1, col_btn2 = st.columns(2)
        with col_btn1:
            if st.button("🗑️ Zerar Gráficos e Registros (Dashboard + Auditoria)", type="secondary", use_container_width=True):
                try:
                    res = requests.delete(f"{API_URL}/v1/admin/records", headers=api_headers(), timeout=10)
                    if res.status_code == 200:
                        st.success("Registros apagados com sucesso! Atualize a página.")
                    else:
                        st.error(f"Erro: {res.text}")
                except Exception as e:
                    st.error(f"Falha de conexão: {e}")
        
        with col_btn2:
            if st.button("🛑 Parar Processamento (Esvaziar fila)", type="secondary", use_container_width=True):
                try:
                    res = requests.delete(f"{API_URL}/v1/admin/queue", headers=api_headers(), timeout=10)
                    if res.status_code == 200:
                        st.success(res.json().get("message", "Fila esvaziada!"))
                    else:
                        st.error(f"Erro: {res.text}")
                except Exception as e:
                    st.error(f"Falha de conexão: {e}")
    
    st.markdown("---")
    
    # 2. Charts Area
    c1, c2 = st.columns(2)
    
    with c1:
        st.subheader("Distribuição por Categoria")
        if not cats:
            st.info("Nenhum áudio classificado ainda. Aguardando novos processamentos.")
        else:
            df_dist = pd.DataFrame({
                'Categoria': list(cats.keys()),
                'Quantidade': list(cats.values())
            })
            
            # Encurtando os nomes das categorias para caberem melhor no gráfico de pizza
            nome_curto = {
                'ATENDIMENTO DE MÁQUINA': 'Máquina',
                'ATENDIMENTO DE PADRÃO CONHECIDO': 'Padrão Conhecido',
                'PADRÃO CONHECIDO': 'Padrão Conhecido',
                'MÁQUINA (Voicemail/URA)': 'URA/Voicemail',
                'HUMANO': 'Humano',
                'HUMANO (Atendimento)': 'Atendimento Humano',
                'CLIENTE MUDO': 'Cliente Mudo',
                'LIGAÇÃO MUDA': 'Ligação Muda',
                'ANÚNCIO DE OPERADORA': 'Anúncio Op.',
                'ANÚNCIO OPERADORA': 'Anúncio Op.',
                'DESCONHECIDO': 'Outros'
            }
            df_dist['Categoria'] = df_dist['Categoria'].map(lambda x: nome_curto.get(x, x))
        
            # Cores ajustadas para os nomes curtos
            colors = {
                'Máquina': '#663399',   
                'URA/Voicemail': '#5D00A3', 
                'Padrão Conhecido': '#9370DB',
                'Humano': '#00C851',                  
                'Atendimento Humano': '#007E33',     
                'Cliente Mudo': '#FFBB33',            
                'Ligação Muda': '#33B5E5',             
                'Anúncio Op.': '#FF4444',     
                'Outros': '#888888'
            }
            
            fig = px.pie(df_dist, values='Quantidade', names='Categoria', hole=0.5,
                         color='Categoria', color_discrete_map=colors, height=350)
            
            # Force percentages inside and horizontal, place legend at the bottom
            fig.update_traces(
                textposition='inside', 
                textinfo='percent',
                insidetextorientation='horizontal',
                textfont=dict(size=14, color='white')
            )
            fig.update_layout(
                showlegend=True, 
                legend=dict(
                    orientation="h", 
                    yanchor="top", 
                    y=-0.1, 
                    xanchor="center", 
                    x=0.5, 
                    font=dict(size=11, color="white")
                ),
                margin=dict(t=20, b=50, l=20, r=20),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)"
            )
            st.plotly_chart(fig, use_container_width=True)
        
    with c2:
        top_rag = metrics.get("top_rag_patterns", {})
        if not top_rag:
            st.info("Nenhum padrão RAG identificado.")
        else:
            df_rag = pd.DataFrame({
                'Padrão': list(top_rag.keys()),
                'Recorrência': list(top_rag.values())
            })
            
            fig2 = px.bar(df_rag, x='Recorrência', y='Padrão', orientation='h', height=350,
                          color='Recorrência', color_continuous_scale=['#4B0082', '#9370DB'])
            
            fig2.update_layout(yaxis={'categoryorder':'total ascending'}, coloraxis_showscale=False)
            st.plotly_chart(clean_plot(fig2), use_container_width=True)
def show_upload():
    st.title("🚀 Central de Processamento")
    
    tab1, tab2, tab3 = st.tabs(["📁 Upload de Arquivos", "⚙️ Status da Fila", "📂 Pasta no Servidor"])
    
    with tab1:
        st.markdown("##### Envio para Classificação em Lote")
        st.caption("💡 **Dica:** Selecione múltiplos arquivos de uma vez com Ctrl+A no seletor de arquivos.")
        
        batch_name = st.text_input("Nome Mestre do Lote (Agrupador)", value="Lote_Unico", help="Agrupe esses arquivos processados sob um único lote (ex: Lote_Recuperacao_01)")
        uploaded_files = st.file_uploader("Arraste seus áudios (.wav, .mp3)", accept_multiple_files=True)
        
        if st.button("Iniciar Processamento", type="primary"):
            if uploaded_files:
                total = len(uploaded_files)

                # ── FASE 1: Upload rápido de TODOS os arquivos ────────────────
                st.markdown(f"**📤 Fase 1: Enfileirando {total} arquivo(s)...**")
                progress_upload = st.progress(0)
                upload_status = st.empty()

                jobs = []  # [{'job_id': str, 'filename': str, 'status': str}]
                erros_upload = 0

                for i, f in enumerate(uploaded_files):
                    upload_status.caption(f"Enviando {i+1}/{total}: `{f.name}`")
                    try:
                        files_payload = {"file": (f.name, f.getvalue(), f.type or "audio/wav")}
                        data = {"batch_name": batch_name}
                        resp = requests.post(
                            f"{API_URL}/v1/classify",
                            files=files_payload, data=data,
                            headers=api_headers(), timeout=30
                        )
                        if resp.status_code in (200, 202):
                            job_id = resp.json().get("job_id")
                            jobs.append({"job_id": job_id, "filename": f.name, "status": "pending"})
                            update_job_list(job_id, f.name, "Na Fila", batch_name)
                        else:
                            erros_upload += 1
                            st.error(f"❌ Erro ao enviar `{f.name}`: {resp.text}")
                    except Exception as e:
                        erros_upload += 1
                        st.error(f"❌ Falha ao enviar `{f.name}`: {str(e)}")
                    progress_upload.progress((i + 1) / total)

                upload_status.empty()
                enviados = len(jobs)
                if erros_upload:
                    st.warning(f"⚠️ {enviados} enfileirados, {erros_upload} falharam no upload.")
                else:
                    st.success(f"✅ Todos os {enviados} arquivos enfileirados com sucesso!")

                # ── FASE 2: Polling simultâneo de todos os jobs ───────────────
                if jobs:
                    st.markdown(f"**⏳ Fase 2: Aguardando processamento de {enviados} arquivo(s)...**")
                    progress_total = st.progress(0)
                    status_text = st.empty()

                    max_wait = 120  # 10 minutos máximo total (120 × 5s)
                    for tick in range(max_wait):
                        time.sleep(5)

                        pending = [j for j in jobs if j["status"] in ("pending", "processing")]
                        if not pending:
                            break

                        for job in pending:
                            try:
                                res = requests.get(
                                    f"{API_URL}/v1/jobs/{job['job_id']}",
                                    headers=api_headers(), timeout=5
                                )
                                if res.status_code == 200:
                                    state = res.json().get("status")
                                    if state == "completed":
                                        job["status"] = "completed"
                                        update_job_list(job["job_id"], job["filename"], "Concluído", batch_name)
                                    elif state == "failed":
                                        job["status"] = "failed"
                                        update_job_list(job["job_id"], job["filename"], "Falha", batch_name)
                                    elif state == "processing":
                                        job["status"] = "processing"
                                        update_job_list(job["job_id"], job["filename"], "Processando", batch_name)
                            except Exception:
                                pass

                        concluidos = sum(1 for j in jobs if j["status"] == "completed")
                        falhas     = sum(1 for j in jobs if j["status"] == "failed")
                        done       = concluidos + falhas

                        progress_total.progress(done / enviados)
                        icon_map = {"completed": "✅", "failed": "❌", "processing": "🔄", "pending": "⏳"}
                        linhas = " | ".join(f"{icon_map.get(j['status'], '⏳')} {j['filename'][:30]}" for j in jobs)
                        status_text.text(f"✅ {concluidos}  ❌ {falhas}  ⏳ {enviados - done} processando\n{linhas}")

                    # Resultado final
                    concluidos = sum(1 for j in jobs if j["status"] == "completed")
                    falhas     = sum(1 for j in jobs if j["status"] == "failed")
                    pendentes  = enviados - concluidos - falhas
                    st.write("---")
                    if falhas == 0 and pendentes == 0:
                        st.success(f"🎉 Todos os {concluidos} arquivos classificados com sucesso!")
                    elif concluidos > 0:
                        st.warning(f"⚠️ {concluidos} concluídos, {falhas} falhas, {pendentes} ainda processando.")
                    else:
                        st.error("⏱️ Timeout: arquivos ainda processando. Acompanhe pelo Dashboard.")
            else:
                st.warning("Por favor, selecione pelo menos um arquivo de áudio primeiro.")

    with tab2:
        st.markdown("##### Status da Fila Redis")
        try:
            # Tenta conectar explicitamente na porta 6379 com timeout baixo para não travar UI
            import redis as redis_lib
            import os
            
            redis_host = os.environ.get("REDIS_HOST", "redis")
            redis_port = int(os.environ.get("REDIS_PORT", 6379))
            
            r = redis_lib.Redis(host=redis_host, port=redis_port, db=0, socket_connect_timeout=1)
            # Testa conexão
            r.ping()
            fila_len = r.llen("filas:processamento")
            st.metric("Jobs na Fila", fila_len, help="Número de áudios aguardando processamento")
            if fila_len == 0:
                st.success("✅ Fila vazia — Worker em standby.")
            else:
                st.info(f"⏳ {fila_len} áudio(s) aguardando processamento na fila Redis.")
            
            st.markdown("---")
            st.markdown("##### 🕵️ Acompanhamento de Processamento (Jobs Reais)")
            st.caption("Abaixo você vê o status dos últimos arquivos enviados, mesmo que mude de aba.")
            
            if not st.session_state['active_jobs']:
                st.write("Nenhum job recente no histórico desta sessão.")
            else:
                for job in st.session_state['active_jobs']:
                    c_job1, c_job2, c_job3 = st.columns([2, 5, 2])
                    with c_job1:
                        st.write(f"`{job['time']}`")
                    with c_job2:
                        st.write(f"**{job['filename']}**")
                        st.caption(f"Lote: {job['batch']} | ID: {job['job_id'][:8]}...")
                    with c_job3:
                        if job['status'] == "Processando":
                            st.warning("⏳ Processando")
                        elif job['status'] == "Concluído":
                            st.success("✅ Concluído")
                        elif job['status'] == "Falha":
                            st.error("❌ Falha")
                        else:
                            st.info(f"⚪ {job['status']}")
                
                if st.button("🔄 Atualizar Status de Todos", type="secondary"):
                    for job in st.session_state['active_jobs']:
                        if job['status'] not in ["Concluído", "Falha"]:
                            try:
                                s_res = requests.get(f"{API_URL}/v1/jobs/{job['job_id']}", headers=api_headers(), timeout=2)
                                if s_res.status_code == 200:
                                    s_data = s_res.json()
                                    state = s_data.get("status")
                                    if state == "completed": job['status'] = "Concluído"
                                    elif state == "failed": job['status'] = "Falha"
                                    elif state == "processing": job['status'] = "Processando"
                            except: pass
                    st.rerun()

        except Exception as e:
            st.warning("⚠️ Não foi possível conectar ao Redis a partir da interface.")
            st.metric("Sistema de Enfileiramento", "Offline p/ Leitura", "Background OK")

    with tab3:
        st.markdown("##### Processar Pasta Local (Servidor)")
        st.warning("⚠️ O caminho da pasta fornecido abaixo deve ser acessível pelo container Docker do Frontend.")
        folder_path = st.text_input("Caminho absoluto da pasta montada no container:", "/app/gravações_para_analise/teste_humano")
        batch_name_folder = st.text_input("Nome Mestre do Lote (Para Exportação):", value="Lote_Servidor", help="Defina o nome de identificação desta carga de arquivos.")
        
        if st.button("Processar Pasta Inteira", type="primary"):
            if not folder_path or not os.path.isdir(folder_path):
                st.error("Por favor, informe um caminho de pasta válido no servidor.")
            else:
                audio_files = [f for f in os.listdir(folder_path) if f.lower().endswith(('.wav', '.mp3'))]
                if not audio_files:
                    st.warning("Nenhum arquivo .wav ou .mp3 encontrado na pasta.")
                else:
                    st.info(f"Encontrados {len(audio_files)} arquivos. Iniciando envio para a fila...")
                    progress = st.progress(0)
                    status = st.empty()
                    sucesso = 0
                    erros = 0
                    
                    for i, filename in enumerate(audio_files):
                        filepath = os.path.join(folder_path, filename)
                        status.caption(f"Enviando: `{filename}`")
                        
                        try:
                            with open(filepath, "rb") as f:
                                files = {"file": (filename, f, "audio/wav")}
                                data = {"batch_name": batch_name_folder}
                                response = requests.post(f"{API_URL}/v1/classify", files=files, data=data, headers=api_headers(), timeout=30)
                                if response.status_code in (200, 202):
                                    sucesso += 1
                                else:
                                    erros += 1
                                    st.error(f"Erro ao enviar {filename}: {response.text}")
                        except Exception as e:
                            erros += 1
                            st.error(f"Falha de conexão: {str(e)}")
                            
                        progress.progress((i+1)/len(audio_files))
                        
                    if erros == 0:
                        st.success(f"✅ {sucesso} arquivos da pasta enviados para a fila!")
                    else:
                        st.warning(f"⚠️ {sucesso} enviados, {erros} falharam.")
                        
                    time.sleep(3)
                    status.empty()
                    progress.empty()


def show_audit():
    st.title("🎧 Auditoria & Player")
    
    # Filtros Top Bar — capturamos os valores para usar abaixo
    c1, c2, c3 = st.columns([1, 1, 2])
    with c1:
        filtro_cat = st.selectbox("Filtrar Categoria", ["Todas", "HUMANO", "MÁQUINA", "CLIENTE MUDO", "LIGAÇÃO MUDA", "ANÚNCIO", "DESCONHECIDO"])
    with c2:
        ordenar_por = st.selectbox("Ordenar por", ["Mais Recente", "Duração (Decrescente)", "Confiança (Crescente)"])
    with c3:
        busca = st.text_input("Buscar (ID, Arquivo, Transcrição)", placeholder="Digite para buscar...").strip().lower()

    # Main Layout (col_player mantido para compatib. futura)
    col_list, col_player = st.columns([1, 2])
    
    # Busca chamadas
    try:
        response = requests.get(f"{API_URL}/v1/calls?limit=800", headers=api_headers(), timeout=5)
        calls = response.json() if response.status_code == 200 else []
    except:
        calls = []

    # ── APLICAR FILTROS ──────────────────────────────────────────
    # 1. Filtro de categoria
    if filtro_cat != "Todas":
        calls = [c for c in calls if filtro_cat.upper() in c.get('cat', '').upper()]

    # 2. Busca textual (ID, filename, transcrição str segura)
    if busca:
        calls = [c for c in calls if
                 busca in str(c.get('id', '') or '').lower() or
                 busca in str(c.get('filename', '') or '').lower() or
                 busca in str(c.get('transcript', '') or '').lower()]

    # 3. Ordenação
    if ordenar_por == "Duração (Decrescente)":
        calls = sorted(calls, key=lambda x: float(x.get('dur', '0s').replace('s', '') or 0), reverse=True)
    elif ordenar_por == "Confiança (Crescente)":
        calls = sorted(calls, key=lambda x: float(x.get('confidence', 0)))
    # "Mais Recente" → ordem padrão da API (já invertida)
    # ─────────────────────────────────────────────────────────────

    st.markdown(f"##### 🎙️ Chamadas Recentes — **{len(calls)}** resultado(s)")
    if not calls:
        st.info("Nenhuma chamada encontrada com os filtros aplicados.")
    else:
        call_map = {}
        options = ["— Selecione uma chamada —"]
        for c in calls:
            cat = c.get('cat', 'DESCONHECIDO')
            icon = "🤖" if "MÁQUINA" in cat else "👤" if "HUMANO" in cat else "😶" if "MUDO" in cat else "📚" if "PADRÃO" in cat else "❓"
            
            # Corta nomes muito longos mas anexa os ultimos 4 digitos do ID para garantir unicidade na lista
            short_name = c.get('filename', c.get('id', 'N/A'))
            if '_' in short_name and len(short_name) > 36:
                short_name = short_name[37:]
                
            caller_id = c.get('id', '')[-4:]
            label = f"{icon} {short_name[:40]} | {cat} • {c.get('dur', 'N/A')} [{caller_id}]"
            
            call_map[label] = c
            options.append(label)

        # O Streamlit guarda o estado magicamente via 'key=', não precisamos bater cabeça calculando índice forçado (que trava a UI)
        selected_label = st.selectbox(
            "", 
            options, 
            key="audit_selectbox",
            label_visibility="collapsed"
        )
        
        # Atualiza a chamada selecionada
        if selected_label and selected_label != "— Selecione uma chamada —":
            st.session_state['active_call'] = call_map[selected_label]
        else:
            if 'active_call' in st.session_state:
                del st.session_state['active_call']

    # Player area — full width below the dropdown
    if 'active_call' in st.session_state and st.session_state['active_call']:
        c = st.session_state['active_call']
        filename_display = c.get('filename', c.get('id', 'N/A'))
        if '_' in filename_display and len(filename_display) > 36:
            filename_display = filename_display[37:]
        st.markdown(
            f"<p style='color:#9370DB; font-size:14px; font-weight:600; margin-bottom:8px;'>"
            f"📂 Visualizando: <code style='color:#E0E0E0; font-size:13px;'>{filename_display}</code></p>",
            unsafe_allow_html=True
        )

        # Metadata Row — Classificação em HTML para não truncar, demais como metric
        cat_display = c.get('cat', 'N/A')
        conf_display = f"{c.get('confidence', 0.0):.1f}%"
        dur_display  = c.get('dur', 'N/A')
        id_display   = c.get('id', 'N/A')   # ID completo, sem corte

        def mini_card(label, value):
            return (
                f"<div style='background:rgba(20, 20, 30, 0.4); border:1px solid rgba(112,0,255,0.1); border-left:3px solid #7000FF; border-radius:4px; padding:10px; height:100%;'>"
                f"<p style='color:#7000FF; font-family:\"JetBrains Mono\"; font-size:10px; text-transform:uppercase; margin:0 0 4px 0;'>{label}</p>"
                f"<p style='color:#FFFFFF; font-size:14px; font-weight:600; margin:0; line-height:1.2; word-break:break-all;'>{value}</p>"
                f"</div>"
            )

        m1, m2, m3, m4 = st.columns(4)
        with m1:
            st.markdown(mini_card("Classificação", cat_display), unsafe_allow_html=True)
        with m2:
            st.markdown(mini_card("Confiança", conf_display), unsafe_allow_html=True)
        with m3:
            st.markdown(mini_card("Duração", dur_display), unsafe_allow_html=True)
        with m4:
            st.markdown(mini_card("ID", id_display), unsafe_allow_html=True)

        st.markdown("##### 🎵 Player de Áudio")
        audio_filename = c.get('filename')
        if audio_filename:
            try:
                # Extrai apenas o nome do arquivo (sem caminho completo) para o endpoint da API
                import base64
                audio_basename = os.path.basename(audio_filename)
                # Busca o áudio via API (server-side usando headers válidos de Auth)
                audio_res = requests.get(f"{API_URL}/v1/audio/play/{audio_basename}", headers=api_headers(), timeout=30)
                if audio_res.status_code == 200:
                    # Converte o buffer do wav recebido para base64, contornando qualquer problema de CORS
                    b64_audio = base64.b64encode(audio_res.content).decode('utf-8')
                    audio_html = f'''
                        <audio src="data:audio/wav;base64,{b64_audio}" controls style="width: 100%; height: 40px; margin-bottom: 10px;" preload="auto">
                            Seu navegador não suporta o elemento de áudio.
                        </audio>
                    '''
                    st.markdown(audio_html, unsafe_allow_html=True)
                else:
                    st.warning(f"⚠️ Arquivo de áudio não encontrado no servidor ({audio_basename}). Pode ter sido apagado após o processamento.")
            except Exception as e:
                st.error(f"Erro ao carregar o player de áudio: {str(e)}")
        else:
            st.warning("⚠️ Arquivo de áudio não registrado para esta chamada.")
        
        st.markdown("---")

        # Transcript Card
        st.markdown("##### 📝 Transcrição")
        
        transcript = c.get('transcript', 'Sem transcrição.')
        if transcript and transcript != "Sem transcrição.":
            # Formata a transcrição simples para HTML
            lines = transcript.split('\n')
            html_lines = []
            for line in lines:
                if "Atendente:" in line or "Agente:" in line or "SPEAKER_00" in line:
                    color = "#00C851"
                else:
                    color = "#FFBB33"
                html_lines.append(f'<span style="color: {color};">{line}</span><br>')
                
            transcript_html = "".join(html_lines)
        else:
            transcript_html = "<span style='color: #888;'>Nenhum diálogo detectado ou áudio muito curto.</span>"
            
        transcript_box = f"""
        <div style="background-color: #050505; padding: 20px; border-radius: 8px; border: 1px solid rgba(112,0,255,0.1); border-right: 3px solid #7000FF; max-height: 400px; overflow-y: auto; font-family: 'Outfit', sans-serif;">
            {transcript_html}
        </div>
        """
        st.markdown(transcript_box, unsafe_allow_html=True)
        
        # JSON Toggler (Sem nome dinâmico para não quebrar o Virtual DOM do React do Streamlit)
        with st.expander("🔍 Metadados Técnicos (JSON)"):
            import json
            # st.code renderizando uma string recém-criada garante que o cache do painel ignore e atualize 100% das vezes sem quebrar
            st.code(json.dumps(c, ensure_ascii=False, indent=4), language="json")
            
    else:
        st.info("👈 Selecione uma chamada na lista para auditar.")

def show_rag_manager():
    st.markdown("""
    <div class="page-header">
        <div class="page-header-eyebrow">Gestão de Conhecimento</div>
        <div class="page-title">Base RAG</div>
        <div class="page-subtitle">Gerenciamento da memória vetorial do sistema de classificação</div>
    </div>
    """, unsafe_allow_html=True)

    tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
        "📋 Padrões Ativos",
        "🔬 Busca Sandbox",
        "➕ Adicionar Padrão",
        "🧹 Higienização",
        "🔨 Reconstrução",
        "🗑️ Zerar Base",
        "⚡ Cache / Stats",
    ])

    # ─────────────────────────────────────────────
    # ABA 1: Padrões Ativos
    # ─────────────────────────────────────────────
    with tab1:
        st.markdown('<div class="rag-tab-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title" style="margin-bottom:16px;">Padrões Ativos no ChromaDB</div>', unsafe_allow_html=True)

        col_refresh, col_info = st.columns([1, 3])
        with col_refresh:
            refresh = st.button("🔄 Atualizar Lista", use_container_width=True)

        try:
            res = requests.get(f"{API_URL}/v1/admin/rag/patterns", headers=api_headers(), timeout=15)
            if res.status_code == 200:
                data = res.json()
                patterns = data.get("patterns", [])
                backend = data.get("backend", "desconhecido")

                with col_info:
                    st.markdown(
                        f'<span class="meta-chip">Backend: <strong>{backend}</strong></span>'
                        f'&nbsp;<span class="meta-chip">Total de Padrões: <strong>{data.get("total", 0)}</strong></span>',
                        unsafe_allow_html=True,
                    )

                if patterns:
                    df_patterns = pd.DataFrame(patterns)
                    df_patterns.columns = [c.capitalize() for c in df_patterns.columns]
                    if "Vetores" in df_patterns.columns:
                        df_patterns = df_patterns.sort_values("Vetores", ascending=False)
                    st.dataframe(df_patterns, use_container_width=True, hide_index=True, height=320)

                    # ── Zona de Exclusão de Padrão Específico ──
                    st.markdown('<div class="divider"></div>', unsafe_allow_html=True)
                    st.markdown('<div class="danger-zone" style="margin-top:16px;">', unsafe_allow_html=True)
                    st.markdown('<div class="section-title" style="margin-bottom:8px;color:#f87171;">⚠️ Excluir Padrão Específico</div>', unsafe_allow_html=True)
                    st.markdown('<div style="font-size:13px;color:#94a3b8;margin-bottom:16px;">Remove todos os vetores deste padrão do ChromaDB imediatamente, sem necessidade de reconstrução. O padrão some das buscas na próxima classificação.</div>', unsafe_allow_html=True)

                    nomes_padrao = [p.get("padrao") or p.get("Padrao", "") for p in patterns]
                    nomes_padrao = [n for n in nomes_padrao if n]

                    col_del1, col_del2, col_del3 = st.columns([3, 2, 1])
                    with col_del1:
                        padrao_para_excluir = st.selectbox(
                            "Selecione o Padrão",
                            options=["— Selecione —"] + sorted(nomes_padrao),
                            key="del_padrao_select",
                        )
                    with col_del2:
                        confirmacao_del = st.text_input(
                            "Digite o nome para confirmar",
                            placeholder="nome_exato_do_padrao",
                            key="del_padrao_confirm",
                        )
                    with col_del3:
                        st.markdown("<br>", unsafe_allow_html=True)
                        btn_del = st.button("🗑️ Excluir", type="primary", use_container_width=True, key="btn_del_padrao")

                    can_delete = (
                        padrao_para_excluir != "— Selecione —"
                        and confirmacao_del.strip() == padrao_para_excluir
                    )

                    if btn_del:
                        if can_delete:
                            with st.spinner(f"Removendo padrão '{padrao_para_excluir}'..."):
                                try:
                                    import urllib.parse
                                    nome_encoded = urllib.parse.quote(padrao_para_excluir, safe="")
                                    res_del = requests.delete(
                                        f"{API_URL}/v1/admin/rag/pattern/{nome_encoded}",
                                        headers=api_headers(),
                                        timeout=15,
                                    )
                                    payload_del = res_del.json()
                                    if res_del.status_code == 200 and payload_del.get("status") == "success":
                                        st.success(payload_del.get("message"))
                                        st.rerun()
                                    else:
                                        st.error(payload_del.get("message", res_del.text))
                                except Exception as e:
                                    st.error(f"Falha: {e}")
                        elif padrao_para_excluir == "— Selecione —":
                            st.warning("Selecione um padrão antes de excluir.")
                        else:
                            st.error("O nome digitado não corresponde ao padrão selecionado. Confirme digitando o nome exato.")

                    st.markdown("</div>", unsafe_allow_html=True)

                else:
                    st.markdown('<div class="empty-state"><div class="empty-state-icon">📭</div><div class="empty-state-text">Nenhum padrão encontrado. Adicione padrões na aba "Adicionar Padrão".</div></div>', unsafe_allow_html=True)
            else:
                st.error(f"Erro ao carregar padrões: {res.text}")
        except Exception as e:
            st.error(f"Falha de conexão: {e}")

        st.markdown("</div>", unsafe_allow_html=True)


    # ─────────────────────────────────────────────
    # ABA 2: Busca Sandbox
    # ─────────────────────────────────────────────
    with tab2:
        st.markdown('<div class="rag-tab-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title" style="margin-bottom:8px;">Sandbox de Busca Semântica</div>', unsafe_allow_html=True)
        st.markdown('<div style="font-size:13px;color:#94a3b8;margin-bottom:16px;">Cole uma transcrição e veja quais padrões do ChromaDB são ativados com seus scores de similaridade.</div>', unsafe_allow_html=True)

        texto_teste = st.text_area(
            "Transcrição para Testar",
            placeholder="Ex: Olá, você ligou para a caixa postal de ...",
            height=350,
            key="rag_sandbox_text",
        )

        col_thresh, col_n, col_btn = st.columns([2, 1, 1])
        with col_thresh:
            threshold = st.slider("Threshold de Similaridade", 0.60, 0.99, 0.82, 0.01)
        with col_n:
            n_results = st.number_input("Top N resultados", 1, 10, 3, key="sandbox_n")
        with col_btn:
            st.markdown("<br>", unsafe_allow_html=True)
            btn_test = st.button("🔍 Testar", type="primary", use_container_width=True)

        if btn_test:
            if texto_teste.strip():
                with st.spinner("Calculando similaridade..."):
                    try:
                        payload = {"text": texto_teste, "threshold": threshold, "n_results": int(n_results)}
                        res = requests.post(f"{API_URL}/v1/admin/rag/test_search", headers=api_headers(), json=payload, timeout=120)
                        if res.status_code == 200:
                            data = res.json()
                            matches = data.get("matches", [])
                            best_score = data.get("best_score", 0.0)
                            acima = data.get("acima_threshold", [])

                            # Indicador de score
                            score_pct = int(best_score * 100)
                            cor_score = "#34d399" if best_score >= threshold else "#f87171" if best_score < 0.65 else "#fbbf24"
                            st.markdown(f"""
                            <div style="display:flex;align-items:center;gap:16px;padding:16px;background:#0f172a;border-radius:10px;margin:16px 0;">
                                <div style="font-size:36px;font-weight:800;color:{cor_score};">{score_pct}%</div>
                                <div>
                                    <div style="font-size:12px;color:#94a3b8;">Melhor Score de Similaridade</div>
                                    <div style="font-size:13px;color:#e2e8f0;">
                                        {"✅ Padrão ativado (acima do threshold)" if acima else "⚠️ Nenhum padrão ativado com score suficiente"}
                                    </div>
                                </div>
                            </div>
                            """, unsafe_allow_html=True)

                            if matches:
                                df_matches = pd.DataFrame(matches)
                                df_matches["score"] = df_matches["score"].apply(lambda x: f"{x:.4f}")
                                df_matches.columns = ["Padrão", "Classificação", "Score", "Trecho do Chunk"]
                                st.dataframe(df_matches, use_container_width=True, hide_index=True)
                            else:
                                st.info("Nenhum match retornado. Verifique se a base RAG está populada.")
                        else:
                            st.error(f"Erro da API: {res.text}")
                    except Exception as e:
                        st.error(f"Falha: {e}")
            else:
                st.warning("Digite ou cole uma transcrição para testar.")

        st.markdown("</div>", unsafe_allow_html=True)

    # ─────────────────────────────────────────────
    # ABA 3: Adicionar Padrão
    # ─────────────────────────────────────────────
    with tab3:
        st.markdown('<div class="rag-tab-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title" style="margin-bottom:16px;">Inserção Incremental na Base</div>', unsafe_allow_html=True)

        # Tenta buscar padrões existentes
        padroes_existentes = []
        try:
            res_p = requests.get(f"{API_URL}/v1/admin/rag/patterns", headers=api_headers(), timeout=5)
            if res_p.status_code == 200:
                padroes_existentes = sorted([p.get("padrao") or p.get("Padrao", "") for p in res_p.json().get("patterns", []) if p])
        except:
            pass

        tipo_insercao = st.radio("Tipo de Ação", ["Reforçar Padrão Existente", "Criar Novo Padrão"], horizontal=True)
        
        col_nome, col_cat = st.columns(2)
        with col_nome:
            if tipo_insercao == "Reforçar Padrão Existente":
                if padroes_existentes:
                    nome_padrao = st.selectbox("Selecione o Padrão", padroes_existentes)
                else:
                    st.warning("Nenhum padrão encontrado. Mude para 'Criar Novo Padrão'.")
                    nome_padrao = ""
            else:
                nome_padrao = st.text_input("Nome do Novo Padrão", placeholder="Ex: ura_santander_nova")
        with col_cat:
            categoria = st.selectbox(
                "Classificação Esperada",
                [
                    "ATENDIMENTO DE MÁQUINA",
                    "ATENDIMENTO HUMANO",        # ← NOVO: diálogos humanos reais
                    "ANÚNCIO DE OPERADORA",
                    "CLIENTE MUDO",
                ],
                help="Selecione o tipo correto do padrão que está sendo cadastrado."
            )
            
        st.markdown("<br>", unsafe_allow_html=True)    
        files_add = st.file_uploader("Áudios de Exemplo (Arraste aqui)", type=["wav", "mp3"], accept_multiple_files=True, key="rag_add_uploader")

        if st.button("Injetar na Base RAG", type="primary", use_container_width=True):
            if nome_padrao and files_add:
                with st.spinner("Enviando áudios e atualizando base..."):
                    try:
                        data_form = {
                            "nome_padrao": nome_padrao,
                            "categoria": categoria
                        }
                        files_data = [("files", (f.name, f.getvalue(), "audio/wav")) for f in files_add]
                        res = requests.post(f"{API_URL}/v1/admin/rag/add", headers=api_headers(), data=data_form, files=files_data, timeout=300)
                        if res.status_code == 200:
                            data = res.json()
                            if data.get("status") == "success":
                                st.success(f"{data.get('message')}")
                                
                                import time
                                status_placeholder = st.empty()
                                
                                # Faz o polling do status até a API terminar a variável global "is_building"
                                processado_com_sucesso = False
                                for _ in range(150): # máx 5 minutos de espera
                                    time.sleep(2)
                                    try:
                                        s_res = requests.get(f"{API_URL}/v1/admin/rag/job_status", timeout=2)
                                        if s_res.status_code == 200:
                                            s_data = s_res.json()
                                            if not s_data.get("is_building", False):
                                                if s_data.get("last_return_code") == 0:
                                                    status_placeholder.success("✅ Padrão Acústico Vetorizado! A base RAG foi atualizada com sucesso.")
                                                elif s_data.get("last_return_code") is not None:
                                                    status_placeholder.warning("⚠️ O processo finalizou, mas relatou avisos. Padrão pode ter sido salvo.")
                                                processado_com_sucesso = True
                                                break
                                            else:
                                                status_placeholder.info("⏳ O motor RAG ainda está transcrevendo e extraindo métricas matemáticas do áudio... (Não feche)")
                                    except Exception:
                                        pass
                                
                                if processado_com_sucesso:
                                     # Esperar 1s e recarregar a tela para atualizar a tabela "Padrões Ativos"
                                     time.sleep(1.5)
                                     st.rerun()
                                else:
                                     status_placeholder.error("O acompanhamento expirou, confira nos logs se a vetorização travou.")
                            else:
                                st.error(f"Falha ao injetar padrão: {data.get('message', 'Erro desconhecido')}")
                        else:
                            st.error(f"Erro do Servidor HTTP {res.status_code}: {res.text}")
                    except Exception as e:
                        st.error(f"Falha de conexão com a API: {e}")
            else:
                st.error("Preencha o nome do padrão e selecione arquivos de áudio.")

        st.markdown("</div>", unsafe_allow_html=True)

    # ─────────────────────────────────────────────
    # ABA 4: Higienização
    # ─────────────────────────────────────────────
    with tab4:
        st.markdown('<div class="rag-tab-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title" style="margin-bottom:8px;">Auditoria e Limpeza de Contaminações</div>', unsafe_allow_html=True)
        st.markdown('<div style="font-size:13px;color:#94a3b8;margin-bottom:16px;">Arraste os arquivos WAV identificados como falsos positivos para removê-los da base vetorial.</div>', unsafe_allow_html=True)

        files_to_clean = st.file_uploader(
            "Áudios Contaminados",
            type=["wav", "mp3"],
            accept_multiple_files=True,
            key="clean_wav_upload",
        )

        if st.button("Iniciar Higienização", type="primary"):
            if files_to_clean:
                with st.spinner("Localizando e isolando arquivos contaminados..."):
                    try:
                        files_data = [("files", (f.name, f.getvalue(), "audio/wav")) for f in files_to_clean]
                        res = requests.post(f"{API_URL}/v1/admin/rag/clean", headers=api_headers(), files=files_data, timeout=300)
                        if res.status_code == 200 and res.json().get("status") == "success":
                            payload = res.json()
                            st.success(payload.get("message", "Limpeza concluída!"))
                            st.warning("Para aplicar as mudanças, execute a Reconstrução Completa na aba ao lado.")

                            exilados = payload.get("exilados", [])
                            nao_encontrados = payload.get("nao_encontrados", [])
                            data_report = []
                            for item in exilados:
                                arquivo = item.get("arquivo", item) if isinstance(item, dict) else item
                                origem = item.get("origem", "Desconhecida") if isinstance(item, dict) else "Desconhecida"
                                data_report.append({"Arquivo": arquivo, "Ação": f"Exilado de: {origem}"})
                            for f in nao_encontrados:
                                data_report.append({"Arquivo": f, "Ação": "Não encontrado na base"})

                            if data_report:
                                df_report = pd.DataFrame(data_report)
                                st.dataframe(df_report, use_container_width=True, hide_index=True)
                                csv = df_report.to_csv(index=False).encode("utf-8")
                                st.download_button(
                                    "Baixar Relatório CSV",
                                    data=csv,
                                    file_name="relatorio_higienizacao_RAG.csv",
                                    mime="text/csv",
                                    type="primary",
                                )
                        else:
                            st.error(f"Erro: {res.text}")
                    except Exception as e:
                        st.error(f"Falha: {e}")
            else:
                st.warning("Envie pelo menos 1 arquivo .wav antes de prosseguir.")

        st.markdown("</div>", unsafe_allow_html=True)

    # ─────────────────────────────────────────────
    # ABA 5: Reconstrução Completa
    # ─────────────────────────────────────────────
    with tab5:
        col_rebuild, col_rollback = st.columns(2)

        with col_rebuild:
            st.markdown('<div class="danger-zone">', unsafe_allow_html=True)
            st.markdown('<div class="section-title" style="margin-bottom:8px;">Reconstrução Completa</div>', unsafe_allow_html=True)
            st.markdown('<div style="font-size:13px;color:#f87171;margin-bottom:12px;">Apaga o índice atual e recria lendo TODOS os arquivos físicos das pastas de padrões. Um backup automático é criado.</div>', unsafe_allow_html=True)
            confirmacao_str = st.text_input("Digite **reconstruir** para confirmar:", key="rag_rebuild_confirmacao")
            btn_disabled = confirmacao_str.strip().lower() != "reconstruir"

            if st.button("Iniciar Reconstrução", type="primary", disabled=btn_disabled):
                with st.spinner("Reconstruindo base vetorial... isso pode levar alguns minutos."):
                    try:
                        res = requests.post(f"{API_URL}/v1/admin/rag/rebuild", headers=api_headers(), timeout=300)
                        if res.status_code == 200:
                            data = res.json()
                            if data.get("status") == "success":
                                st.success("Base reconstruída ou ressincronizada com sucesso! Backup anterior preservado.")
                                with st.expander("Ver Logs da Operação"):
                                    st.code(data.get("logs", "Sem logs."))
                            else:
                                st.error(f"⚠️ Houve problemas na execução do script: {data.get('message')}")
                                with st.expander("Ver Logs do Erro (Para Diagnóstico)"):
                                    st.code(data.get("logs", "Sem logs detalhados."))
                        else:
                            st.error(f"Erro HTTP {res.status_code}: {res.text}")
                    except Exception as e:
                        st.error(f"Falha: {e}")

            st.markdown("</div>", unsafe_allow_html=True)

        with col_rollback:
            st.markdown('<div class="rag-tab-card">', unsafe_allow_html=True)
            st.markdown('<div class="section-title" style="margin-bottom:8px;">Restaurar Backup</div>', unsafe_allow_html=True)
            st.markdown('<div style="font-size:13px;color:#94a3b8;margin-bottom:16px;">Se a última reconstrução danificou a base, restaure o backup imediatamente anterior.</div>', unsafe_allow_html=True)

            if st.button("Rollback para Backup Anterior", type="secondary", use_container_width=True):
                with st.spinner("Restaurando backup..."):
                    try:
                        res = requests.post(f"{API_URL}/v1/admin/rag/rollback", headers=api_headers(), timeout=30)
                        if res.status_code == 200 and res.json().get("status") == "success":
                            st.success(res.json().get("message"))
                        else:
                            st.error(res.json().get("message"))
                    except Exception as e:
                        st.error(f"Falha: {e}")

            st.markdown("</div>", unsafe_allow_html=True)

    # ─────────────────────────────────────────────
    # ABA 6: Zerar Base
    # ─────────────────────────────────────────────
    with tab6:
        st.markdown('<div class="danger-zone">', unsafe_allow_html=True)
        st.markdown('<div class="section-title" style="margin-bottom:8px;">Zerar Base Vetorial Completa</div>', unsafe_allow_html=True)
        st.markdown('<div style="font-size:13px;color:#f87171;margin-bottom:16px;">Remove TODOS os vetores do ChromaDB. Use apenas quando a base estiver irrecuperável e você precisar começar do zero. Esta ação não pode ser desfeita.</div>', unsafe_allow_html=True)

        col_z1, col_z2 = st.columns(2)
        with col_z1:
            confirmacao_reset = st.text_input("Digite **zerar** para confirmar:", key="rag_reset_confirmacao")
        btn_reset_disabled = confirmacao_reset.strip().lower() != "zerar"

        if st.button("🗑️ Zerar Base Vetorial", type="primary", disabled=btn_reset_disabled):
            with st.spinner("Zerando base vetorial..."):
                try:
                    res = requests.delete(f"{API_URL}/v1/admin/rag/reset", headers=api_headers(), timeout=30)
                    if res.status_code == 200 and res.json().get("status") == "success":
                        st.success(res.json().get("message"))
                        st.warning("Execute a Reconstrução Completa na aba anterior para recriar a base.")
                    else:
                        st.error(res.json().get("message", res.text))
                except Exception as e:
                    st.error(f"Falha: {e}")

        st.markdown("</div>", unsafe_allow_html=True)

    # ─────────────────────────────────────────────
    # ABA 7: Cache / Stats
    # ─────────────────────────────────────────────
    with tab7:
        st.markdown('<div class="rag-tab-card">', unsafe_allow_html=True)
        st.markdown('<div class="section-title" style="margin-bottom:16px;">Monitor do Cache LRU</div>', unsafe_allow_html=True)

        col_cs1, col_cs2 = st.columns([3, 1])
        with col_cs2:
            if st.button("🔄 Atualizar Stats", use_container_width=True):
                st.rerun()
            if st.button("🧹 Limpar Cache", type="primary", use_container_width=True):
                with st.spinner("Limpando cache..."):
                    try:
                        res = requests.post(f"{API_URL}/v1/admin/rag/cache_clear", headers=api_headers(), timeout=10)
                        if res.status_code == 200:
                            st.success(res.json().get("message"))
                            st.rerun()
                        else:
                            st.error(res.text)
                    except Exception as e:
                        st.error(f"Falha: {e}")

        try:
            res = requests.get(f"{API_URL}/v1/admin/rag/cache_stats", headers=api_headers(), timeout=10)
            if res.status_code == 200:
                stats = res.json()
                with col_cs1:
                    taxa = stats.get("taxa_hit_%", 0.0)
                    hits = stats.get("hits", 0)
                    misses = stats.get("misses", 0)
                    cor_taxa = "#34d399" if taxa >= 70 else "#fbbf24" if taxa >= 40 else "#f87171"

                    st.markdown(f"""
                    <div style="display:flex;gap:16px;flex-wrap:wrap;margin-bottom:20px;">
                        <div style="background:#0f172a;border-radius:10px;padding:16px;flex:1;min-width:140px;">
                            <div style="font-size:11px;color:#94a3b8;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px;">Taxa de Acerto</div>
                            <div style="font-size:32px;font-weight:800;color:{cor_taxa};">{taxa}%</div>
                        </div>
                        <div style="background:#0f172a;border-radius:10px;padding:16px;flex:1;min-width:140px;">
                            <div style="font-size:11px;color:#94a3b8;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px;">Cache Hits</div>
                            <div style="font-size:32px;font-weight:800;color:#34d399;">{hits}</div>
                        </div>
                        <div style="background:#0f172a;border-radius:10px;padding:16px;flex:1;min-width:140px;">
                            <div style="font-size:11px;color:#94a3b8;text-transform:uppercase;letter-spacing:1px;margin-bottom:6px;">Cache Misses</div>
                            <div style="font-size:32px;font-weight:800;color:#f87171;">{misses}</div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)

                # Detalhes por cache
                emb = stats.get("cache_embeddings", {})
                qry = stats.get("cache_buscas", {})

                c_emb, c_qry = st.columns(2)
                with c_emb:
                    st.markdown("**Cache de Embeddings**")
                    st.markdown(f"""
                    <div style="background:#0f172a;border-radius:8px;padding:12px;font-size:13px;">
                        <div style="display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px solid #1e293b;"><span style="color:#94a3b8;">Entradas em uso</span><strong>{emb.get("tamanho",0)} / {emb.get("capacidade",512)}</strong></div>
                        <div style="display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px solid #1e293b;"><span style="color:#94a3b8;">TTL</span><strong>{emb.get("ttl_s",3600)}s</strong></div>
                        <div style="display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px solid #1e293b;"><span style="color:#94a3b8;">Hits</span><strong style="color:#34d399;">{emb.get("hits",0)}</strong></div>
                        <div style="display:flex;justify-content:space-between;padding:4px 0;"><span style="color:#94a3b8;">Hit Rate</span><strong>{emb.get("hit_rate_pct",0)}%</strong></div>
                    </div>
                    """, unsafe_allow_html=True)
                with c_qry:
                    st.markdown("**Cache de Buscas**")
                    st.markdown(f"""
                    <div style="background:#0f172a;border-radius:8px;padding:12px;font-size:13px;">
                        <div style="display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px solid #1e293b;"><span style="color:#94a3b8;">Entradas em uso</span><strong>{qry.get("tamanho",0)} / {qry.get("capacidade",256)}</strong></div>
                        <div style="display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px solid #1e293b;"><span style="color:#94a3b8;">TTL</span><strong>{qry.get("ttl_s",600)}s</strong></div>
                        <div style="display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px solid #1e293b;"><span style="color:#94a3b8;">Hits</span><strong style="color:#34d399;">{qry.get("hits",0)}</strong></div>
                        <div style="display:flex;justify-content:space-between;padding:4px 0;"><span style="color:#94a3b8;">Hit Rate</span><strong>{qry.get("hit_rate_pct",0)}%</strong></div>
                    </div>
                    """, unsafe_allow_html=True)
            else:
                st.error(f"Erro ao buscar stats: {res.text}")
        except Exception as e:
            st.error(f"Falha de conexão: {e}")

        st.markdown("</div>", unsafe_allow_html=True)


def show_reports():
    st.title("📈 Relatórios IA & Qualidade")
    st.markdown("Gere insights executivos usando Gemini/Llama sobre os lotes processados.")
    
    # Nova seção para Consolidar Lote Aberto
    with st.expander("📥 Salvar / Consolidar Novo Lote", expanded=False):
        st.markdown("Após processar seus áudios no painel de **Upload**, digite o nome do Lote fornecido para consolidar as análises num novo CSV para download e revisão.")
        c1, c2 = st.columns([3, 1])
        with c1:
            export_batch_name = st.text_input("Nome Mestre do Lote para Exportação:", value="Lote_Unico", key="export_batch_input")
        with c2:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("Gerar CSV do Lote", type="primary", use_container_width=True):
                with st.spinner("Buscando processamentos e gerando CSV..."):
                    try:
                        res = requests.post(f"{API_URL}/v1/reports/export_csv?batch_name={export_batch_name}", headers=api_headers(), timeout=30)
                        if res.status_code == 200 and res.json().get("status") == "success":
                            st.success(f"✅ {res.json().get('message')}")
                            time.sleep(1) # Aguarda gravação em disco e remonta seletor
                            st.rerun()
                        else:
                            st.error(f"Erro: {res.json().get('message', res.text)}")
                    except Exception as e:
                        st.error(f"Falha de conexão com a API: {e}")
    
    st.markdown("---")
    
    # Pegando a lista de arquivos reais da pasta do cliente (volume compartilhado ou criado dinamicamente)
    if os.path.exists(RELATORIOS_DIR):
        csv_files = sorted(
            [os.path.basename(f) for f in glob.glob(f"{RELATORIOS_DIR}/*.csv")],
            reverse=True  # Mais recentes primeiro (ordem alfabética descendente por data)
        )
    else:
        csv_files = []

    PLACEHOLDER = "— Selecione um Relatório (CSV) —"
    csv_options = [PLACEHOLDER] + csv_files

    # Gerencia reset da seleção via session_state
    if 'relatorio_selecionado' not in st.session_state:
        st.session_state['relatorio_selecionado'] = PLACEHOLDER

    col_sel, col_clear = st.columns([4, 1])
    with col_sel:
        selected_csv = st.selectbox(
            "Selecione o Lote Processado (CSV)",
            csv_options,
            index=csv_options.index(st.session_state['relatorio_selecionado'])
            if st.session_state['relatorio_selecionado'] in csv_options else 0,
            key="selectbox_csv"
        )
        st.session_state['relatorio_selecionado'] = selected_csv

    with col_clear:
        st.markdown("<br>", unsafe_allow_html=True)  # Alinha verticalmente com o selectbox
        if st.button("🗑️ Limpar", use_container_width=True, help="Limpar seleção atual"):
            st.session_state['relatorio_selecionado'] = PLACEHOLDER
            if 'selectbox_csv' in st.session_state:
                del st.session_state['selectbox_csv']
            st.rerun()

    if selected_csv and selected_csv != PLACEHOLDER:
        csv_path = os.path.join(RELATORIOS_DIR, selected_csv)

        # Botão de download do CSV selecionado
        if os.path.exists(csv_path):
            with open(csv_path, "rb") as csv_file:
                st.download_button(
                    label="⬇️ Baixar CSV Selecionado",
                    data=csv_file,
                    file_name=selected_csv,
                    mime="text/csv",
                    use_container_width=True
                )

        st.markdown("---")

        # Cria colunas para organizar os botões de ação
        btn_col1, btn_col2 = st.columns(2)
        
        with btn_col1:
            if st.button("🤖 Gerar Relatório Executivo (AI Reviewer)", use_container_width=True):
                with st.spinner(f"Solicitando análise com IA Reviewer (Gemini) para o lote {selected_csv}..."):
                    try:
                        res = requests.post(
                            f"{API_URL}/v1/admin/relatorios/review?csv_name={selected_csv}",
                            headers=api_headers(), timeout=300
                        )
                        if res.status_code == 200:
                            st.success("✅ Análise Concluída! Relatórios gerados com sucesso.")
                            with st.expander("Ver Logs do AI Reviewer"):
                                st.code(res.json().get("logs", "Nenhum log retornado."))
                            import re
                            # Procura a mensagem de sucesso do Python retornando o caminho real do QA Report
                            logs = res.json().get("logs", "")
                            match = re.search(r'Relatório QA gerado com sucesso: .*[/\\](.*\.md)', logs)
                            
                            ai_report_name = match.group(1) if match else selected_csv.replace(".csv", "_relatorio_ia.md")
                            
                            ai_report_path = os.path.join(RELATORIOS_DIR, ai_report_name)
                            if os.path.exists(ai_report_path):
                                with open(ai_report_path, "rb") as ai_file:
                                    st.download_button(
                                        "⬇️ Baixar Relatório Executivo (MD)",
                                        data=ai_file,
                                        file_name=ai_report_name,
                                        mime="text/markdown"
                                    )
                            else:
                                st.warning(f"Não foi possível localizar o arquivo gerado: {ai_report_name}")
                        else:
                            st.error(f"Erro ao processar relatório IA: {res.text}")
                    except Exception as e:
                        st.error(f"Falha de conexão: {e}")
                            
        with btn_col2:
            if st.button("📊 Gerar Tabela de Auditoria (Excel)", use_container_width=True):
                with st.spinner("Gerando planilha Excel para auditoria humana..."):
                    import subprocess
                    try:
                        result = subprocess.run(
                            ["python3", "/app/generate_report.py", csv_path],
                            capture_output=True, text=True, check=True
                        )
                        st.success("✅ Excel gerado com sucesso!")
                        with st.expander("Ver Logs de Geração"):
                            st.code(result.stdout)
                        import re
                        # Pega o caminho/nome do arquivo que o script imprimiu
                        match = re.search(r'Relatório Excel gerado com sucesso: .*[/\\](.*\.xlsx)', result.stdout)
                        excel_name = match.group(1) if match else selected_csv.replace(".csv", "_auditoria.xlsx")
                        
                        excel_path = os.path.join(RELATORIOS_DIR, excel_name)
                        if os.path.exists(excel_path):
                            with open(excel_path, "rb") as excel_file:
                                st.download_button(
                                    "⬇️ Baixar Excel de Auditoria",
                                    data=excel_file,
                                    file_name=excel_name,
                                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                                )
                        else:
                            st.warning(f"Arquivo não localizado localmente em: {excel_path}")
                    except subprocess.CalledProcessError as e:
                        st.error(f"Erro ao gerar Excel: {e}")
                        with st.expander("Ver Logs de Erro"):
                            st.code(e.stderr)

        st.markdown("---")
        st.markdown("### 📄 Relatório Executivo (IA)")
        st.info("Clique em **Gerar Relatório Executivo** acima para criar e baixar o relatório com insights do Gemini.")
        st.markdown("### 🛠 Tabela de Auditoria (Excel)")
        st.info("Clique em **Gerar Tabela de Auditoria** acima para criar e baixar a planilha Excel com todos os dados.")
    else:
        st.info("👆 Selecione um relatório CSV processado para começar.")

# ==============================================================================
# PÁGINA: Importar da Plataforma
# ==============================================================================

def show_importer():
    st.title("📥 Importar da Plataforma de Monitoramento")
    st.markdown(
        "Importe gravações diretamente da plataforma de monitoramento sem precisar baixar manualmente. "
        "O extrator captura a sessão autenticada do seu Chrome e envia os links para o CCT fazer tudo automaticamente."
    )

    # ── Instruções de uso ──────────────────────────────────────────────────────
    with st.expander("📋 Como usar — Passo a passo", expanded=False):
        st.markdown("""
        **Pré-requisito:** `playwright` instalado na máquina (`pip install playwright && playwright install chromium`)

        **Passo 1 — Abra o Chrome com a porta de debug:**
        ```bash
        google-chrome --remote-debugging-port=9222 --user-data-dir="/tmp/chrome-temp"
        ```

        **Passo 2 — Na janela do Chrome que abriu:**
        - Conecte-se à VPN
        - Faça o login normalmente (usuário + senha + 2FA)
        - Aplique os filtros de data/campanha
        - Clique em **Gerar Relatório** e aguarde a tabela aparecer

        **Passo 3 — No terminal, rode o extrator:**
        ```bash
        python scripts/extrator_helper.py --api-url http://localhost:8000
        ```
        *(Ajuste a URL se o CCT estiver em outro servidor)*

        **Passo 4 — Nesta tela:**
        - Clique em **🔄 Verificar Sessão** para confirmar que os dados chegaram
        - Defina um nome de lote e clique em **▶️ Baixar e Classificar Tudo**
        """)

    st.markdown("---")

    # ── Área principal: status da sessão ──────────────────────────────────────
    col_status, col_action = st.columns([3, 2])

    with col_status:
        st.markdown("##### 📡 Status da Sessão")

        if st.button("🔄 Verificar Sessão", use_container_width=True):
            st.session_state["importer_status"] = None  # Força refresh

        # Busca o status da sessão na API
        if "importer_status" not in st.session_state:
            st.session_state["importer_status"] = None

        try:
            res = requests.get(f"{API_URL}/v1/importer/status", headers=api_headers(), timeout=5)
            importer_data = res.json() if res.status_code == 200 else {}
        except Exception as e:
            importer_data = {}
            st.error(f"Erro ao conectar com a API: {e}")

        status = importer_data.get("status", "empty")
        total  = importer_data.get("total", 0)
        base_url_detectado = importer_data.get("base_url", "")
        recebido_em = importer_data.get("recebido_em", "")
        expira_em   = importer_data.get("expira_em_segundos", 0)

        if status == "ready" and total > 0:
            minutos = expira_em // 60
            st.markdown(f"""
            <div style="background:rgba(0,200,81,0.1);border:1px solid #00C851;border-radius:8px;padding:16px;">
                <p style="color:#00C851;font-weight:800;font-size:18px;margin:0;">✅ {total} gravações prontas para importar</p>
                <p style="color:#AAAAAA;font-size:13px;margin:4px 0 0 0;">Host: <code>{base_url_detectado}</code></p>
                <p style="color:#AAAAAA;font-size:13px;margin:4px 0 0 0;">Recebido: {recebido_em[:19].replace('T',' ')}</p>
                <p style="color:#FFBB33;font-size:12px;margin:4px 0 0 0;">⏱️ Sessão expira em ~{minutos} minutos</p>
            </div>
            """, unsafe_allow_html=True)
        elif status == "empty":
            st.markdown("""
            <div style="background:rgba(112,0,255,0.08);border:1px solid rgba(112,0,255,0.3);border-radius:8px;padding:16px;">
                <p style="color:#9370DB;font-weight:600;font-size:16px;margin:0;">⏳ Aguardando dados do extrator</p>
                <p style="color:#AAAAAA;font-size:13px;margin:8px 0 0 0;">Execute o <code>extrator_helper.py</code> na sua máquina seguindo o passo a passo acima.</p>
            </div>
            """, unsafe_allow_html=True)
        else:
            st.warning("Status desconhecido. Tente verificar novamente.")

    with col_action:
        st.markdown("##### ⚙️ Configurar e Iniciar")
        batch_name = st.text_input(
            "Nome do Lote",
            value="Importacao_Plataforma",
            help="Nome para agrupar estas gravações nos relatórios",
            key="importer_batch_name"
        )

        pode_iniciar = status == "ready" and total > 0

        if st.button(
            f"▶️ Baixar e Classificar {total} gravações" if pode_iniciar else "▶️ Baixar e Classificar",
            type="primary",
            disabled=not pode_iniciar,
            use_container_width=True,
            key="importer_start_btn"
        ):
            with st.spinner(f"Iniciando download de {total} gravações..."):
                try:
                    resp = requests.post(
                        f"{API_URL}/v1/importer/start",
                        params={"batch_name": batch_name},
                        headers=api_headers(),
                        timeout=15
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        st.success(f"🚀 {data.get('message', 'Processo iniciado!')}")
                        st.info("Acompanhe o progresso na aba **Auditoria & Player** — os resultados aparecem conforme o Worker classifica.")
                    else:
                        st.error(f"Erro ao iniciar: {resp.text}")
                except Exception as e:
                    st.error(f"Falha de conexão: {e}")

    # ── Preview das gravações detectadas ──────────────────────────────────────
    if status == "ready" and total > 0:
        st.markdown("---")
        st.markdown(f"##### 📋 Prévia das {total} gravações detectadas")

        gravacoes = importer_data.get("gravacoes", [])
        status_jobs = importer_data.get("status_jobs", {})

        if gravacoes:
            df_preview = pd.DataFrame([
                {
                    "#": i + 1,
                    "UniqueID": g.get("uniqueid", ""),
                    "ID Audio": g.get("id", ""),
                    "Status": status_jobs.get(g.get("uniqueid", ""), {}).get("status", "⏳ Aguardando")
                }
                for i, g in enumerate(gravacoes)
            ])
            st.dataframe(df_preview, use_container_width=True, hide_index=True, height=350)

            # Mostra resumo de status após download iniciado
            if status_jobs:
                n_queued = sum(1 for v in status_jobs.values() if v.get("status") == "queued")
                n_errors = sum(1 for v in status_jobs.values() if "erro" in str(v.get("status", "")))
                c1, c2 = st.columns(2)
                with c1:
                    st.metric("✅ Enfileiradas", n_queued)
                with c2:
                    st.metric("❌ Erros de Download", n_errors)


# Roteamento
if page == "Dashboard Operacional":
    show_dashboard()
elif page == "Processamento (Upload)":
    show_upload()
elif page == "📥 Importar da Plataforma":
    show_importer()
elif page == "Auditoria & Player":
    show_audit()
elif page == "Gestão de Conhecimento (RAG)":
    show_rag_manager()
elif page == "Relatórios IA & Qualidade":
    show_reports()
