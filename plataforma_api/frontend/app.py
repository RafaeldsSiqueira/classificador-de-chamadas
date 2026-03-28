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
    page_title="CCT Classificação - TotalIP",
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
        <h1 style='color: #FFFFFF; font-family: "Outfit", sans-serif; font-weight: 800; margin-bottom: 0;'>CCT AI</h1>
        <p style='color: #7000FF; font-family: "JetBrains Mono", monospace; font-size: 11px; margin-top: 5px; text-transform: uppercase; letter-spacing: 2px;'>Forensic Classification</p>
    </div>
    """, 
    unsafe_allow_html=True
)
st.sidebar.markdown("---")

page = st.sidebar.radio("", [
    "Dashboard Operacional", 
    "Processamento (Upload)", 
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
            <p style="margin:0; font-family:'JetBrains Mono'; font-size:11px; color:#7000FF; text-transform:uppercase;">Network Total</p>
            <h1 style="margin:0; font-size:42px;">{total}</h1>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown(f"""
        <div class="metric-card" style="border-bottom-color: #00FF41;">
            <p style="margin:0; font-family:'JetBrains Mono'; font-size:11px; color:#00FF41; text-transform:uppercase;">Human Efficacy</p>
            <h1 style="margin:0; font-size:42px;">{pct_humano:.1f}%</h1>
        </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown(f"""
        <div class="metric-card" style="border-bottom-color: #FF3131;">
            <p style="margin:0; font-family:'JetBrains Mono'; font-size:11px; color:#FF3131; text-transform:uppercase;">Improductive</p>
            <h1 style="margin:0; font-size:42px;">{pct_maquina:.1f}%</h1>
        </div>
        """, unsafe_allow_html=True)
    with col4:
        st.markdown(f"""
        <div class="metric-card" style="border-bottom-color: #FFFFFF;">
            <p style="margin:0; font-family:'JetBrains Mono'; font-size:11px; color:#B0B0B0; text-transform:uppercase;">Knowledge Base</p>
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
        filtro_cat = st.selectbox("Filtrar Categoria", ["Todas", "HUMANO", "MÁQUINA", "CLIENTE MUDO", "LIGAÇÃO MUDA", "PADRÃO CONHECIDO", "ANÚNCIO"])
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
            short_name = c.get('filename', c.get('id', 'N/A'))
            if '_' in short_name and len(short_name) > 36:
                short_name = short_name[37:]
            label = f"{icon} {short_name[:50]} | {cat} • {c.get('dur', 'N/A')}"
            call_map[label] = c
            options.append(label)

        # Preserva a seleção anterior no selectbox
        current_label = None
        if 'active_call' in st.session_state:
            active = st.session_state['active_call']
            active_fn = active.get('filename', active.get('id', ''))
            if '_' in active_fn and len(active_fn) > 36:
                active_fn = active_fn[37:]
            active_cat = active.get('cat', '')
            active_dur = active.get('dur', '')
            active_icon = "🤖" if "MÁQUINA" in active_cat else "👤" if "HUMANO" in active_cat else "😶" if "MUDO" in active_cat else "📚" if "PADRÃO" in active_cat else "❓"
            current_label = f"{active_icon} {active_fn[:50]} | {active_cat} • {active_dur}"

        # Usa session_state nativo do selectbox via 'key' para evitar double click
        def on_call_change():
            sel = st.session_state.get('call_selector')
            if sel and sel != "— Selecione uma chamada —" and sel in call_map:
                st.session_state['active_call'] = call_map[sel]

        default_idx = options.index(current_label) if current_label in options else 0

        st.selectbox(
            "", 
            options, 
            index=default_idx, 
            label_visibility="collapsed", 
            key='call_selector',
            on_change=on_call_change
        )
        
        # Fallback de inicialização se vazio
        if 'active_call' not in st.session_state and default_idx > 0:
            st.session_state['active_call'] = call_map[options[default_idx]]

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
                audio_res = requests.get(f"{API_URL}/v1/audio/play/{audio_basename}", headers=api_headers(), timeout=10)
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
        
        # JSON Toggler
        with st.expander("🔍 Metadados Técnicos (JSON)"):
            st.json(c)
            
    else:
        st.info("👈 Selecione uma chamada na lista para auditar.")

def show_rag_manager():
    st.title("🧠 Gestão de Conhecimento (RAG)")
    st.markdown("Gerencie a memória vetorial do sistema de classificação. Siga o fluxo de manutenção para garantir alta precisão.")
    
    tab1, tab2, tab3 = st.tabs(["1️⃣ Adicionar Rápido (Incremental)", "2️⃣ Limpeza de Contaminação", "3️⃣ Reconstrução Completa"])
    
    with tab1:
        st.markdown("#### Inserção Direta na Base")
        st.write("Adicione novos áudios/padrões diretamente ao índice RAG atual.")
        c1, c2 = st.columns(2)
        with c1:
            nome_padrao = st.text_input("Nome do Padrão (Ex: ura_santander_nova)")
            categoria = st.selectbox("Classificação Esperada", ["ATENDIMENTO DE MÁQUINA", "ANÚNCIO DE OPERADORA", "CLIENTE MUDO"])
        
        with c2:
            files_add = st.file_uploader("Áudios de Exemplo (.wav/mp3)", type=["wav", "mp3"], accept_multiple_files=True)
            
        if st.button("➕ Injetar RAG Atual", key="btn_add_rag"):
            if nome_padrao and files_add:
                with st.spinner("Enviando áudios e atualizando base física..."):
                    try:
                        # Prepara multiplos arquivos num flat array para o multipart/form-data
                        files_data = [('files', (f.name, f.getvalue(), 'audio/wav')) for f in files_add]
                        data_form = {'nome_padrao': nome_padrao, 'categoria': categoria}
                        res = requests.post(f"{API_URL}/v1/admin/rag/add", headers=api_headers(), data=data_form, files=files_data, timeout=60)
                        if res.status_code == 200:
                            st.success(f"✅ Sucesso: {res.json().get('message')}")
                            st.info("💡 Lembre-se de ir na Aba 3 (Reconstruir Base) no fim do dia para consolidar o novo índice vetorial!")
                        else:
                            st.error(f"Erro: {res.text}")
                    except Exception as e:
                        st.error(f"Falha de conexão com a API: {e}")
            else:
                st.error("Preencha o nome do padrão e selecione arquivos validos (.wav/.mp3).")
                
    with tab2:
        st.markdown("#### Auditoria e Limpeza Guiada de Falsos Positivos")
        st.info("Utilize esta aba de forma isolada sempre que precisar banir Falsos MÁQUINA da base.")
        st.warning("⚠️ O formato exigido: Arraste os arquivos físicos (.wav/.mp3) coletados nos Falsos da Qualidade.")
        
        files_to_clean = st.file_uploader("Arraste Áudios Contaminados (.wav):", type=["wav", "mp3"], accept_multiple_files=True, key="clean_wav_upload")
        
        if st.button("🧹 Iniciar Higienização Guiada", type="secondary"):
            if files_to_clean:
                with st.spinner("Procurando e exilando arquivos da Base Vetorial..."):
                    try:
                        files_data = [('files', (f.name, f.getvalue(), 'audio/wav')) for f in files_to_clean]
                        res = requests.post(f"{API_URL}/v1/admin/rag/clean", headers=api_headers(), files=files_data, timeout=300)
                        if res.status_code == 200 and res.json().get("status") == "success":
                            payload = res.json()
                            st.success(payload.get("message", "Contaminações purgadas!"))
                            st.warning("⚠️ Para aplicar a 'amnésia vetorial' desses áudios aos próximos processamentos, rode a **Reconstrução** na aba 3.")
                            
                            with st.expander("Ver Relatório Rápido da Cirurgia"):
                                st.code(payload.get("logs", "Nenhum log retornado."))
                                
                            # Monta o DataFrame dinamico do CSV Relatório para Analista!
                            exilados = payload.get("exilados", [])
                            nao_encontrados = payload.get("nao_encontrados", [])
                            data_report = []
                            for item in exilados:
                                arquivo = item.get("arquivo", item) if isinstance(item, dict) else item
                                origem = item.get("origem", "Desconhecida") if isinstance(item, dict) else "Desconhecida"
                                acao = f"Exilado da pasta: {origem}"
                                data_report.append({"Arquivo Auditado": arquivo, "Ação Tomada": acao})
                            for f in nao_encontrados:
                                data_report.append({"Arquivo Auditado": f, "Ação Tomada": "Mantido (Não Existia na Base)"})
                                
                            if data_report:
                                import pandas as pd
                                df_report = pd.DataFrame(data_report)
                                csv = df_report.to_csv(index=False).encode('utf-8')
                                st.download_button(
                                    label="📊 Baixar Relatório de Higienização (CSV) para o Analista",
                                    data=csv,
                                    file_name="relatorio_higienizacao_RAG.csv",
                                    mime="text/csv",
                                    type="primary"
                                )
                                
                        else:
                            st.error(f"Erro ao executar limpeza: {res.text}")
                    except Exception as e:
                        st.error(f"Falha de conexão: {e}")
            else:
                st.warning("⚠️ Envie pelo menos 1 arquivo .wav válido antes de prosseguir.")
                
    with tab3:
        st.markdown("#### Reconstruir ou Restaurar Base Principal")
        st.write("A função Principal de Criação. Ela é totalmente independente das abas anteriores e garante que a rede neural seja esculpida baseada no estado atual do HD.")
        st.error("⚠️ Atenção: Isso apaga o índice atual e recria lendo TODOS os arquivos físicos novamente das pastas de padrões.")
        
        col_rebuild, col_rollback = st.columns(2)
        
        with col_rebuild:
            st.markdown("##### 🔄 Nova Reconstrução")
            st.info("O sistema **faz um backup automático** da versão anterior.")
            confirmacao_str = st.text_input("Digite a palavra **reconstruir** abaixo:", key="rag_rebuild_confirmacao")
            btn_disabled = confirmacao_str.strip().lower() != "reconstruir"
            
            if st.button("Iniciar Reconstrução Completa", type="primary", disabled=btn_disabled):
                with st.spinner("Solicitando reconstrução ao servidor. Isso pode demorar (O backup de segurança será feito)..."):
                    try:
                        res = requests.post(f"{API_URL}/v1/admin/rag/rebuild", headers=api_headers(), timeout=300)
                        if res.status_code == 200:
                            st.success("Base Reconstruída! 🚀 Backup anterior salvo.")
                            with st.expander("Ver Logs"):
                                st.code(res.json().get("logs", "Sem logs."))
                        else:
                            st.error(f"Erro: {res.text}")
                    except Exception as e:
                        st.error(f"Falha de conexão: {e}")
                        
        with col_rollback:
            st.markdown("##### ⏪ Restaurar Backup Antigo")
            st.write("Se alguém fez uma reconstrução que quebrou a base ou apagou coisas importantes, você pode dar Ctrl+Z resgatando o backup anterior.")
            if st.button("Restaurar Backup (Rollback)", type="secondary"):
                with st.spinner("Desfazendo última Reconstrução..."):
                    try:
                        res = requests.post(f"{API_URL}/v1/admin/rag/rollback", headers=api_headers(), timeout=30)
                        if res.status_code == 200 and res.json().get("status") == "success":
                            st.success(f"✅ {res.json().get('message')}")
                        else:
                            st.error(f"❌ {res.json().get('message')}")
                    except Exception as e:
                        st.error(f"Falha de conexão com a API: {e}")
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
                            ["python3", "/app/src/generate_report.py", csv_path],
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

# Roteamento
if page == "Dashboard Operacional":
    show_dashboard()
elif page == "Processamento (Upload)":
    show_upload()
elif page == "Auditoria & Player":
    show_audit()
elif page == "Gestão de Conhecimento (RAG)":
    show_rag_manager()
elif page == "Relatórios IA & Qualidade":
    show_reports()

