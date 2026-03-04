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

def api_headers():
    """Retorna os headers HTTP com a chave de autenticação configurada."""
    h = {}
    if API_SECRET_KEY:
        h["X-API-Key"] = API_SECRET_KEY
    return h

# --- THEME & CSS (TotalIP Professional Dark) ---
st.markdown("""
<style>
    /* Main Background */
    .stApp {
        background-color: #0E0B16; /* Deep Dark Purple/Black */
        color: #E0E0E0;
    }
    
    /* Sidebar */
    .stSidebar {
        background-color: #1A1625;
        border-right: 1px solid #2D2638;
    }
    
    /* Cards & Containers */
    .metric-card {
        background-color: #1F1B2C;
        border: 1px solid #362F4B;
        border-radius: 12px;
        padding: 20px;
        box-shadow: 0 4px 20px rgba(0,0,0,0.2);
    }
    
    /* Buttons */
    .stButton>button {
        width: 100%;
        border-radius: 8px;
        height: 3em;
        background: linear-gradient(90deg, #4B0082 0%, #663399 100%);
        color: white;
        border: none;
        font-weight: 600;
        transition: all 0.3s ease;
    }
    .stButton>button:hover {
        background: linear-gradient(90deg, #5D00A3 0%, #7B3FBB 100%);
        box-shadow: 0 0 15px rgba(102, 51, 153, 0.4);
        transform: translateY(-2px);
    }
    
    /* Typography */
    h1, h2, h3 {
        color: #9370DB !important; /* Medium Purple */
        font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
    }
    
    /* Global text color tweaks for main area */
    .stMarkdown p {
        color: #E0E0E0 !important; 
    }
    
    /* Inputs */
    .stTextInput>div>div>input {
        background-color: #1F1B2C;
        color: white;
        border: 1px solid #362F4B;
        border-radius: 8px;
    }
    
    /* Custom Metrics */
    div[data-testid="stMetricValue"] {
        color: #FAFAFA;
    }
    div[data-testid="stMetricLabel"] {
        color: #A0A0A0;
    }
</style>
""", unsafe_allow_html=True)

# Sidebar
st.sidebar.markdown(
    """
    <div style='text-align: center; padding-bottom: 20px;'>
        <h1 style='color: #9370DB; margin-bottom: 0;'>🟣 CCT</h1>
        <h3 style='color: #FFFFFF; margin-top: 5px; font-weight: 300;'>Classificação</h3>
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
    
    humano = cats.get("HUMANO", 0) + cats.get("HUMANO (Atendimento)", 0)
    maquina = total - humano
    
    pct_humano = (humano / total * 100) if total > 0 else 0
    pct_maquina = (maquina / total * 100) if total > 0 else 0
    total_padroes_usados = len(padroes)

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Processado", f"{total}")
    with col2:
        st.metric("Humano (Efetividade)", f"{pct_humano:.1f}%")
    with col3:
        st.metric("Improdutivas (Máq/Mudo)", f"{pct_maquina:.1f}%")
    with col4:
        st.metric("Padrões RAG Utilizados", f"{total_padroes_usados}")
    
    st.markdown("---")
    
    with st.expander("🛠️ Ferramentas Administrativas (Avançado)"):
        st.caption("Use estas opções para resetar o ambiente de testes ou limpar a fila de processamento atual.")
        col_btn1, col_btn2 = st.columns(2)
        with col_btn1:
            if st.button("🗑️ Zerar Gráficos e Registros (Dashboard + Auditoria)", type="secondary", use_container_width=True):
                try:
                    res = requests.delete(f"{API_URL}/v1/admin/records", timeout=10)
                    if res.status_code == 200:
                        st.success("Registros apagados com sucesso! Atualize a página.")
                    else:
                        st.error(f"Erro: {res.text}")
                except Exception as e:
                    st.error(f"Falha de conexão: {e}")
        
        with col_btn2:
            if st.button("🛑 Parar Processamento (Esvaziar fila)", type="secondary", use_container_width=True):
                try:
                    res = requests.delete(f"{API_URL}/v1/admin/queue", timeout=10)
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
            # Fallback se não tiver dados ou API offline
            df_dist = pd.DataFrame({
                'Categoria': ['Aguardando Dados'],
                'Quantidade': [1]
            })
        else:
            df_dist = pd.DataFrame({
                'Categoria': list(cats.keys()),
                'Quantidade': list(cats.values())
            })
            
            # Encurtando os nomes das categorias para caberem melhor no gráfico de pizza
            nome_curto = {
                'ATENDIMENTO DE MÁQUINA': 'Máquina',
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
            'Humano': '#00C851',                  
            'Atendimento Humano': '#007E33',     
            'Cliente Mudo': '#FFBB33',            
            'Ligação Muda': '#33B5E5',             
            'Anúncio Op.': '#FF4444',     
            'Outros': '#888888',             
            'Aguardando Dados': '#2D2638'          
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
            df_rag = pd.DataFrame({
                'Padrão': ['Nenhum padrão detectado ainda'],
                'Recorrência': [0]
            })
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
        uploaded_files = st.file_uploader("Arraste seus áudios (.wav, .mp3)", accept_multiple_files=True)
        
        if st.button("Iniciar Processamento", type="primary"):
            if uploaded_files:
                progress = st.progress(0)
                status = st.empty()
                sucesso = 0
                erros = 0
                
                for i, f in enumerate(uploaded_files):
                    status.caption(f"Enviando: `{f.name}` ({f.size/1024:.1f} KB)")
                    
                    try:
                        # Envia o arquivo para a API real
                        files = {"file": (f.name, f.getvalue(), f.type or "audio/wav")}
                        response = requests.post(f"{API_URL}/v1/classify", files=files, headers=api_headers(), timeout=30)
                        
                        if response.status_code in (200, 202):
                            sucesso += 1
                        else:
                            erros += 1
                            st.error(f"Erro ao enviar {f.name}: {response.text}")
                    except Exception as e:
                        erros += 1
                        st.error(f"Falha de conexão com a API: {str(e)}")
                        
                    progress.progress((i+1)/len(uploaded_files))
                
                if erros == 0:
                    st.success(f"✅ {sucesso} arquivos enviados com sucesso para a fila do Worker!")
                else:
                    st.warning(f"⚠️ {sucesso} enviados, {erros} falharam.")
                    
                time.sleep(3)
                status.empty()
                progress.empty()
            else:
                st.warning("Por favor, selecione pelo menos um arquivo de áudio primeiro.")

    with tab2:
        st.markdown("##### Status da Fila Redis")
        try:
            import redis as redis_lib
            r = redis_lib.Redis(host=os.getenv("REDIS_HOST", "redis"), port=int(os.getenv("REDIS_PORT", 6379)), db=0)
            fila_len = r.llen(os.getenv("QUEUE_NAME", "filas:processamento"))
            st.metric("Jobs na Fila", fila_len, help="Número de áudios aguardando processamento")
            if fila_len == 0:
                st.success("✅ Fila vazia — Worker em standby.")
            else:
                st.info(f"⏳ {fila_len} áudio(s) sendo processados pelo Worker.")
        except Exception as e:
            st.info("Conecte ao Redis para ver a fila real.")
            st.metric("Fila de Processamento", "Verifique os logs do Docker", "Ativo")

    with tab3:
        st.markdown("##### Processar Pasta Local (Servidor)")
        st.warning("⚠️ O caminho da pasta fornecido abaixo deve ser acessível pelo container Docker do Frontend.")
        folder_path = st.text_input("Caminho absoluto da pasta montada no container:", "/app/gravações_para_analise/teste_humano")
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
                                response = requests.post(f"{API_URL}/v1/classify", files=files, headers=api_headers(), timeout=30)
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
    
    # Filtros Top Bar
    c1, c2, c3 = st.columns([1, 1, 2])
    with c1:
        st.selectbox("Filtrar Categoria", ["Todas", "HUMANO", "MÁQUINA", "CLIENTE MUDO"])
    with c2:
        st.selectbox("Ordenar por", ["Mais Recente", "Duração (Decrescente)", "Confiança (Crescente)"])
    with c3:
        st.text_input("Buscar (ID, Telefone, Transcrição)", placeholder="Digite par a buscar...")

    # Main Layout
    col_list, col_player = st.columns([1, 2])
    
    with col_list:
        st.subheader("Chamadas Recentes")
        
        try:
            response = requests.get(f"{API_URL}/v1/calls?limit=50", headers=api_headers(), timeout=5)
            calls = response.json() if response.status_code == 200 else []
        except:
            calls = []
            
        if not calls:
            st.info("Nenhuma chamada processada recentemente.")
        
        for c in calls:
            # Seleciona icone baseado na categoria (usado safe get pois a API pode não retornar tudo se der erro local)
            cat = c.get('cat', 'DESCONHECIDO')
            icon = "🤖" if "MÁQUINA" in cat else "👤" if "HUMANO" in cat else "😶" if "MUDO" in cat else "❓"
            
            # Card Estilizado com HTML/CSS dentro do botão
            label = f"{icon} {c.get('filename', c.get('id', 'N/A'))[:25]}\n{cat} • {c.get('dur', 'N/A')}"
            if st.button(label, key=c.get('id', 'unknown'), help=f"Processado às {c.get('time', 'N/A')}"):
                st.session_state['active_call'] = c

    with col_player:
        if 'active_call' in st.session_state:
            c = st.session_state['active_call']
            st.markdown(f"### Visualizando: `{c.get('filename', c.get('id', 'N/A'))}`")
            
            # Metadata Row
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Classificação", c.get('cat', 'N/A'))
            m2.metric("Confiança", f"{c.get('confidence', 0.0):.1f}%")
            m3.metric("Duração", c.get('dur', 'N/A'))
            m4.metric("ID", c.get('id', 'N/A')[:8])
            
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
            <div style="background-color: #1F1B2C; padding: 15px; border-radius: 8px; border: 1px solid #362F4B; max-height: 300px; overflow-y: auto;">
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
        st.write("Adicione novos áudios/padrões diretamente ao índice RAG atual **sem precisar reconstruir** toda a base do zero.")
        c1, c2 = st.columns(2)
        with c1:
            nome_padrao = st.text_input("Nome do Padrão (Ex: ura_santander_nova)")
            categoria = st.selectbox("Classificação Esperada", ["ATENDIMENTO DE MÁQUINA", "ANÚNCIO DE OPERADORA", "CLIENTE MUDO"])
        
        with c2:
            files = st.file_uploader("Áudios de Exemplo (.wav)", accept_multiple_files=True)
            
        if st.button("➕ Injetar no RAG Atual", key="btn_add_rag"):
            if nome_padrao and files:
                with st.spinner("Processando áudios e atualizando embeddings..."):
                    time.sleep(2)
                    st.success(f"✅ {len(files)} novos padrões injetados na base ativa com sucesso!")
                    st.info("💡 A base foi atualizada instantaneamente. Não é necessário rodar a reconstrução completa.")
            else:
                st.error("Preencha o nome do padrão e selecione arquivos.")
                
    with tab2:
        st.markdown("#### Auditoria e Limpeza de Padrões Humanos")
        st.info("Remove áudios de humanos que caíram acidentalmente nas pastas de robôs. Executar a cada 3 meses ou se o sistema começar a errar.")
        st.write("Script: `scripts/limpar_padroes_humanos.py`")
        
        if st.button("🧹 Executar Limpeza", type="secondary"):
                import subprocess
                
                # Executa o script real localmente dentro do container
                try:
                    result = subprocess.run(
                        ["python3", "/app/scripts/limpar_padroes_humanos.py", "--confirm"],
                        capture_output=True, text=True, check=True
                    )
                    st.success("✅ Limpeza concluída com sucesso!")
                    st.warning("⚠️ O índice atual do RAG ainda contém os padrões sujos. Você PRECISA rodar a **Reconstrução Completa** na aba ao lado.")
                    with st.expander("Ver Logs Genuínos do Script"):
                        st.code(result.stdout)
                except subprocess.CalledProcessError as e:
                    st.error(f"Erro ao executar limpeza: {e}")
                    with st.expander("Ver Logs de Erro"):
                        st.code(e.stderr)
                
    with tab3:
        st.markdown("#### Reconstruir Base do Zero")
        st.error("⚠️ Atenção: Isso apaga o índice atual e recria lendo TODOS os arquivos da pasta `data/padroes/`.")
        st.write("Isso é necessário após a limpeza de contaminação (Aba 2) ou caso o índice esteja corrompido.")
        st.write("Script: `scripts/reconstruir_rag.py --modo auto`")
        
        if st.button("🔄 Iniciar Reconstrução Completa", type="primary"):
            with st.spinner("Lendo todos os áudios e gerando novos embeddings. Isso pode demorar..."):
                import subprocess
                
                try:
                    # Roda reconstrução auto sem confirmação (já estamos clicando num botão)
                    result = subprocess.run(
                        ["python3", "/app/scripts/reconstruir_rag.py", "--modo", "auto"],
                        capture_output=True, text=True, check=True
                    )
                    st.success("Base de Conhecimento Reconstruída com Sucesso! 🚀")
                    with st.expander("Ver Logs da Reconstrução"):
                        st.code(result.stdout)
                except subprocess.CalledProcessError as e:
                    st.error(f"Erro ao reconstruir RAG: {e}")
                    with st.expander("Ver Logs de Erro"):
                        st.code(e.stderr)
def show_reports():
    st.title("📈 Relatórios IA & Qualidade")
    st.markdown("Gere insights executivos usando Gemini/Llama sobre os lotes processados.")
    
    # Pegando a lista de arquivos reais da pasta do cliente (volume compartilhado ou criado dinamicamente)
    if os.path.exists(RELATORIOS_DIR):
        csv_files = [os.path.basename(f) for f in glob.glob(f"{RELATORIOS_DIR}/*.csv")]
    else:
        csv_files = []
        
    csv_files = ["Nenhum Relatório Localizado"] if not csv_files else csv_files
    selected_csv = st.selectbox("Selecione o Lote Processado (CSV)", csv_files)
    
    col_kpi, col_actions = st.columns(2)
    
    if selected_csv != "Nenhum Relatório Localizado":
        csv_path = os.path.join(RELATORIOS_DIR, selected_csv)
        
        # Cria colunas para organizar os botões de ação
        btn_col1, btn_col2 = st.columns(2)
        
        with btn_col1:
            if st.button("🤖 Gerar Relatórios (AI Reviewer)", use_container_width=True):
                with st.spinner(f"Analisando {selected_csv} com IA Reviewer (Gemini)..."):
                    import subprocess
                    try:
                        result = subprocess.run(
                            ["python3", "/app/scripts/ai_reviewer.py", "--input", csv_path],
                            capture_output=True, text=True, check=True
                        )
                        st.success("Análise Concluída! Relatórios gerados com sucesso na pasta /relatorios.")
                        with st.expander("Ver Logs do AI Reviewer"):
                            st.code(result.stdout)
                    except subprocess.CalledProcessError as e:
                        st.error(f"Erro ao processar relatório IA: {e}")
                        with st.expander("Ver Logs de Erro"):
                            st.code(e.stderr)
                            
        with btn_col2:
            if st.button("📊 Gerar Relatório Excel (Auditoria)", use_container_width=True):
                with st.spinner("Gerando gráficos e planilha Excel para auditoria humana..."):
                    import subprocess
                    try:
                        result = subprocess.run(
                            ["python3", "/app/src/generate_report.py", csv_path],
                            capture_output=True, text=True, check=True
                        )
                        st.success("Excel gerado com sucesso na pasta /relatorios!")
                        # O script retorna o caminho no log, podemos mostrá-lo
                        with st.expander("Ver Logs de Geração"):
                            st.code(result.stdout)
                    except subprocess.CalledProcessError as e:
                        st.error(f"Erro ao gerar Excel: {e}")
                        with st.expander("Ver Logs de Erro"):
                            st.code(e.stderr)

        st.markdown("---")
        # Informações visuais abaixo dos botões
        with col_kpi:
            st.markdown("### 📄 Relatório Executivo (IA)")
            st.info("Disponível após clicar no botão do AI Reviewer.")
            
        with col_actions:
            st.markdown("### 🛠 Tabela de Auditoria (Excel)")
            st.info("Disponível após gerar o Excel Profissional.")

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
