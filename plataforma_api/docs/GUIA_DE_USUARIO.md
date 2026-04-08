# Guia de Usuário - Classificador de Chamadas v4.2

---

## Novidades v4.2 — Base de Conhecimento RAG (Manager Completo)

A aba **Base RAG** no painel foi expandida de 3 para **7 abas**, dando controle total sobre a memória vetorial do sistema. Abaixo, explicação completa de cada funcionalidade.

---

### 📋 Aba 1 — Padrões Ativos

**O que é:**
Lista todos os padrões de voz que estão atualmente armazenados no ChromaDB (o banco vetorial utilizado pelo classificador para reconhecer chamadas por similaridade semântica).

**Para que serve:**
- Verificar quantos padrões e chunks vetoriais estão ativos na base
- Conferir de qual fonte cada padrão veio (pasta de gravações, script automático, etc.)
- Checar a categoria classificatória associada a cada padrão (ex: `ATENDIMENTO DE MÁQUINA`)
- Identificar padrões duplicados ou mal categorizados antes da reconstrução

**Como usar:**
1. Acesse a aba **Base RAG** no menu lateral
2. Clique em **📋 Padrões Ativos**
3. Clique em **🔄 Atualizar Lista** para buscar os dados mais recentes
4. A tabela exibe: **Nome do Padrão**, **Categoria**, **Origem** e **Número de Vetores** (chunks)

> 💡 Um padrão com muitos vetores (ex: 10+) significa que seu texto de transcrição foi dividido em vários chunks semânticos — isso é esperado e melhora a precisão da busca.

#### ⚠️ Excluir Padrão Específico

Logo abaixo da tabela existe uma zona de perigo para remover um padrão inteiro sem precisar reconstruir a base.

**Para que serve:**
- Remover um padrão que está causando falsos positivos **imediatamente**, sem aguardar rebuild
- Desativar um padrão que ficou obsoleto (ex: URA de cliente que saiu da base)
- Limpar padrões duplicados ou com nome errado cadastrados por engano

**Como usar:**
1. Selecione o padrão no dropdown **"Selecione o Padrão"**
2. Digite o nome exato no campo de confirmação ao lado (proteção contra exclusão acidental)
3. Clique em **🗑️ Excluir**
4. O padrão some imediatamente do ChromaDB e da lista — **não é necessário reconstrução**

> ⚠️ A exclusão remove apenas os vetores do ChromaDB. Se você quiser também impedir que os arquivos físicos sejam reinseridos num próximo rebuild, use a **Higienização** (Aba 4) em seguida.

---

### 🔬 Aba 2 — Busca Sandbox

**O que é:**
Um ambiente de testes onde você pode colar qualquer transcrição e ver, em tempo real, quais padrões da base vetorial seriam ativados — e com qual score de similaridade.

**Para que serve:**
- Testar se o RAG reconhece corretamente uma nova frase/transcrição
- Validar o threshold ideal antes de ajustar nas configurações do worker
- Depurar falsos positivos: entender por qual padrão uma chamada está sendo incorretamente categorizada
- Comparar como o sistema "enxerga" transcrições similares

**Como usar:**
1. Cole a transcrição no campo **"Transcrição para Testar"**
2. Ajuste o **Threshold de Similaridade** (padrão `0.82`) — transcrições com score acima disso ativam o padrão
3. Defina o **Top N resultados** para ver mais candidatos (padrão: 3)
4. Clique em **🔍 Testar**

**Interpretando o resultado:**
| Cor do Score | Significado |
|---|---|
| 🟢 Verde | Score ≥ Threshold — padrão ativado com confiança |
| 🟡 Amarelo | Score entre 0.65 e threshold — zona cinza, não ativado |
| 🔴 Vermelho | Score < 0.65 — sem correspondência relevante |

A tabela de resultados mostra os top-N padrões mais próximos, com o trecho do chunk que gerou o match.

---

### ➕ Aba 3 — Adicionar Padrão

**O que é:**
Interface para cadastrar novos padrões de voz diretamente pelo painel, sem precisar acessar o terminal ou a pasta de arquivos.

**Para que serve:**
- Adicionar novos tipos de atendimento que o sistema ainda não reconhece (ex: URA de um novo banco)
- Expandir a base com amostras reais de chamadas capturadas em produção
- Alimentar padrões específicos de clientes/campanhas

**Como usar:**
1. Preencha o **Nome do Padrão** — use underscores em vez de espaços (ex: `ura_banco_bradesco`)
2. Selecione a **Classificação Esperada** (o que esse padrão representa)
3. Faça upload de 1 ou mais arquivos `.wav` de exemplo
4. Clique em **Injetar na Base RAG**

> ⚠️ Após adicionar, execute a **Reconstrução Completa** (Aba 5) para que os novos padrões sejam vetorizados e entrem em produção.

---

### 🧹 Aba 4 — Higienização (Limpeza de Contaminação)

**O que é:**
Ferramenta para "banir" arquivos WAV específicos que estão causando falsos positivos na base vetorial — enviando-os para uma pasta de quarentena e removendo-os da base ativa.

**Para que serve:**
- Corrigir situações onde chamadas humanas estão sendo classificadas como robóticas (ou vice-versa) por causa de um áudio enviado incorretamente como exemplo
- Remover amostras de má qualidade que prejudicam a precisão do RAG
- Isolar arquivos problemáticos sem precisar reconstruir a base inteiramente do zero

**Como usar:**
1. Faça upload dos arquivos `.wav` identificados como contaminantes
2. Clique em **Iniciar Higienização**
3. O sistema varre todas as pastas de padrões e move os arquivos encontrados para `/app/quarentena_humanos/limpeza_manual/`
4. O relatório exibe quais foram banidos e de qual padrão vieram
5. Baixe o relatório CSV se precisar de registro da higienização
6. Após higienizar, execute a **Reconstrução Completa** para aplicar as remoções

> ⚠️ A higienização remove o arquivo físico. A reconstrução é necessária para remover os vetores gerados por ele do ChromaDB.

---

### 🔨 Aba 5 — Reconstrução Completa

**O que é:**
Apaga e recria do zero todos os vetores do ChromaDB, relendo todos os arquivos WAV das pastas de padrões conhecidos.

**Para que serve:**
- Aplicar mudanças após adicionar ou higienizar padrões
- Resolver inconsistências no banco vetorial
- Migrar para um modelo de embedding diferente
- Garantir que todos os padrões estão com embeddings frescos e normalizados

**Sub-função — Restaurar Backup:**
Todo rebuild gera automaticamente um backup da coleção anterior. Se a reconstrução produzir resultados piores (mais erros), clique em **Rollback para Backup Anterior** para voltar ao estado pré-rebuild instantaneamente.

**Como usar:**
1. Digite `reconstruir` no campo de confirmação (obrigatório para evitar reconstruções acidentais)
2. Clique em **Iniciar Reconstrução** — o processo pode levar de 2 a 15 minutos dependendo da quantidade de áudios
3. Acompanhe os logs de execução no expander **"Ver Logs"**

---

### 🗑️ Aba 6 — Zerar Base

**O que é:**
Remove **todos** os vetores do ChromaDB com um único comando, deixando a coleção completamente vazia.

**Para que serve:**
- Situações onde a base ficou irrecuperável (muita contaminação acumulada)
- Recomeçar do zero com uma curadoria nova de padrões
- Limpar completamente antes de uma migração de modelo de embedding

> [!CAUTION]
> Esta ação **não pode ser desfeita**. Diferente da Reconstrução (que cria backup automático), o Zerar Base remove diretamente os vetores do disco. Use somente quando tiver certeza de que deseja começar do absoluto zero.

**Como usar:**
1. Digite `zerar` no campo de confirmação
2. Clique em **🗑️ Zerar Base Vetorial**
3. Após zerar, execute a **Reconstrução Completa** para recriar a base a partir dos arquivos físicos existentes

---

### ⚡ Aba 7 — Cache / Stats

**O que é:**
Monitor em tempo real dos dois caches LRU (Least Recently Used) que operam em memória dentro do motor RAG:
- **Cache de Embeddings**: armazena os vetores gerados para evitar recalcular o mesmo texto
- **Cache de Buscas**: armazena resultados de queries completas (texto + threshold → match)

**Para que serve:**
- Monitorar a eficiência do cache sem precisar acessar logs do worker
- Identificar se o cache está sendo subutilizado (baixa taxa de acerto indica transcrições muito heterogêneas)
- Liberar memória manualmente quando necessário, sem reiniciar os pods
- Apoiar diagnósticos de performance: se a taxa de acerto cair, pode indicar mudança no perfil das chamadas recebidas

**Interpretando os indicadores:**
| Taxa de Acerto | Interpretação |
|---|---|
| ≥ 70% 🟢 | Cache funcionando bem — maioria das buscas reutiliza resultado em memória |
| 40–69% 🟡 | Aceitável, mas transcrições variam bastante |
| < 40% 🔴 | Cache pouco efetivo — perfil de chamadas muito diverso ou TTL muito curto |

**Como usar:**
- A página carrega os stats automaticamente ao entrar na aba
- Clique em **🔄 Atualizar Stats** para ver os valores mais recentes
- Clique em **🧹 Limpar Cache** para forçar que a próxima busca vá direto ao ChromaDB (útil após reconstrução para garantir resultados frescos)

> 💡 Os caches têm TTL de **1 hora** para embeddings e **10 minutos** para buscas. Em produção com volume normal, uma taxa de acerto acima de 60% é esperada após as primeiras horas.

---

## 0. Pré-Requisitos: Instalação de Dependências (Novo Servidor)

Antes de rodar o deploy ou acessar o sistema, certifique-se de que as bibliotecas de IA estão instaladas na VM:

### Instalar pip e dependências de IA
```bash
# 1. Instalar pip (caso não exista)
sudo apt update && sudo apt install -y python3-pip

# 2. Instalar ChromaDB e Sentence Transformers
pip3 install "chromadb>=1.0.0" "sentence-transformers>=2.2.0" --break-system-packages

# 3. Ou instalar tudo de uma vez via requirements
pip3 install -r requirements.txt --break-system-packages
```

### Migrar banco vetorial (executar 1 vez)
O sistema v4.2 usa **ChromaDB** como banco vetorial persistente. Após instalar as dependências:
```bash
cd ~/Documentos/classificador-de-chamadas
python3 scripts/migrar_rag_para_chroma.py --force
```

**Verificar se migrou corretamente:**
```bash
python3 -c "
import chromadb
client = chromadb.PersistentClient(path='data/chroma_db')
print(f'✅ {client.get_collection(\"padroes_rag\").count()} padrões no ChromaDB')
"
# Esperado: ✅ 38 padrões no ChromaDB
```

> 📖 Para o guia completo de instalação e deploy, veja: [GUIA_MIGRACAO_PRODUCAO.md](./GUIA_MIGRACAO_PRODUCAO.md)

---

## Controle de Acesso e Segurança (VPN)

Ao rodar a aplicação através do Kubernetes (Minikube) na sua máquina virtual, a comunicação com a API é feita de forma interna. Para acessar a interface visual (Dashboard Streamlit), utilizamos um proxy via Docker (`socat`) que redireciona o tráfego da rede externa (VPN) para dentro do Kubernetes.

> [!TIP]
> **Acesso Rápido via Terminal (Port Forward):**
> Se você precisar de um acesso temporário e rápido de fora da VM sem configurar proxies complexos, rode este comando no terminal da VM:
> ```bash
> kubectl port-forward --address 0.0.0.0 -n classificador svc/frontend-service 8501:8501
> ```
> Depois, acesse no navegador do seu PC: `http://<IP_DA_VM>:8501`

Abaixo, detalhamos três opções para limitar e proteger quem pode acessar a aplicação.


### Opção 1: Travar a Porta e Usar Nginx Direto no Servidor (Profissional)

Esta é a opção mais robusta e recomendada para ambientes onde a máquina virtual atua conectada a uma VPN corporativa (ex: IP `172.29.20.70`). A ideia é instalar um **Proxy Reverso Nativo (Nginx)** diretamente no Linux do Host (fora do Docker/Minikube) e vinculá-lo exclusivamente à placa de rede da VPN.

Dessa forma, a aplicação não fica exposta para a internet pública, mas atende aos usuários que chegam pela VPN de forma rápida e com suporte total a **WebSockets** (exigência do Streamlit).

**Como fazer:**

1. Certifique-se de que o Nginx do Linux está instalado:
```bash
sudo apt update && sudo apt install -y nginx
```

2. Crie ou edite o arquivo de proxy reverso:
```bash
sudo nano /etc/nginx/conf.d/classificador.conf
```

3. Cole a configuração abaixo, substituindo `172.29.20.70` pelo IP real da sua máquina na VPN, e `192.168.49.2` pelo IP interno do seu servidor Minikube (digite `minikube ip` no terminal para descobrir):

```nginx
server {
    listen 172.29.20.70:8501;
    
    location / {
        proxy_pass http://192.168.49.2:80;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        
        # OBRIGATÓRIO PARA O STREAMLIT (Conexão em Tempo Real)
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}

server {
    listen 172.29.20.70:8000;
    
    location / {
        proxy_pass http://192.168.49.2:30080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

4. Aplique as configurações e veja a mágica:
```bash
sudo rm -f /etc/nginx/sites-enabled/default
sudo systemctl restart nginx
```

**Efeito:** Você agora tem dois acessos perfeitamente funcionais pela sua rede corporativa:
*   `http://172.29.20.70:8501` → Acessa o Painel Web
*   `http://172.29.20.70:8000/docs` → Acessa a Documentação da API (Swagger)

---

### Opção 2: Adicionar Usuário e Senha (Trava do Navegador)

Caso prefira adicionar uma camada extra de proteção onde, mesmo dentro da VPN, a pessoa precise de uma senha para entrar no sistema, podemos configurar o **Nginx Ingress** do Kubernetes para exibir um prompt de login logo no carregamento.

**Como fazer:**

**Passo 1:** Criar um arquivo cifrado com as senhas utilizando o utilitário `htpasswd`:

```bash
sudo apt-get update
sudo apt-get install apache2-utils -y
# Será solicitado que você digite e confirme a senha
htpasswd -c auth_app rafael
```

**Passo 2:** Injetar essa senha blindada para o cofre do Kubernetes (Secret):

```bash
kubectl create secret generic basic-auth --from-file=auth=auth_app -n classificador
```

**Passo 3:** Adicionar as 3 linhas abaixo no seu arquivo `plataforma_api/k8s/05-frontend.yaml` (exatamente dentro do bloco `annotations:` do `Ingress`):

```yaml
  annotations:
    # (suas anotações anteriores continuam aqui)
    nginx.ingress.kubernetes.io/auth-type: basic
    nginx.ingress.kubernetes.io/auth-secret: basic-auth
    nginx.ingress.kubernetes.io/auth-realm: "Acesso Restrito ao Classificador"
```

Depois de editar o arquivo, basta aplicar a atualização:
```bash
kubectl apply -f plataforma_api/k8s/05-frontend.yaml
```

**Efeito:** Toda vez que qualquer pessoa acessar o link da VPN no navegador, antes de carregar o Streamlit, haverá um pop-up exigindo inserção de Usuário (ex: `rafael`) e a Senha definida.

---

### Opção 3: Usar o Firewall do Servidor via iptables (IP Whitelist)

Se você desejar um controle de infraestrutura mais rígido e sabe exatamente quais IPs internos de computadores da equipe podem acessar o sistema (exemplo: IP do computador do diretor sendo `172.28.20.90`), é possível configurar o seu `iptables` nativo para bloquear terceiros e permitir acessos seletivamente.

**Importante:** Como o Docker ignora regras convencionais bloqueadoras na cadeia `INPUT` do firewall nativo, você precisa adicionar essas regras obrigatoriamente na cadeia avançada **`DOCKER-USER`**.

```bash
# 1. Bloqueia e nega TODO tráfego externo tentando bater na porta 8501 mapeada pelo Docker
sudo iptables -I DOCKER-USER -p tcp --m multiport --dports 80,8501 -j DROP

# 2. Exceções: Insere regras permitindo IPs permitidos (isso os coloca ANTES da regra de Bloqueio)
sudo iptables -I DOCKER-USER -p tcp -s 172.28.20.90 -j RETURN
sudo iptables -I DOCKER-USER -p tcp -s 172.28.20.100 -j RETURN
```

**Efeito:** Diretamente na camada de transporte da máquina virtual, somente os endereços IP explicitamente listados conseguirão atingir a porta do Dashboard, rejeitando proativamente qualquer requisição externa.

---

### Uso Prático: Configurando um DNS (Domínio) Interno

Se a sua empresa gerencia um DNS interno e você quiser que os usuários acessem o sistema por um nome bonito (por exemplo, `http://classificador.vpndaempresa.com:8501`) em vez de decorar o IP, **você não precisa alterar quase nada**.

1. **No Servidor DNS da sua Empresa:** Aponte o domínio desejado (ex: `classificador.vpndaempresa.com`) para o IP da sua máquina virtual na VPN (`172.28.20.70`).
2. **Uso Automático:** Graças à forma como o Ingress do ambiente está configurado (sem um `host` travado, operando de forma global), o painel já assumirá o novo nome automaticamente. Basta digitar a URL: `http://classificador.vpndaempresa.com:8501`.

#### Quer tirar a porta ":8501" da URL?
Para deixar o acesso limpo apenas como `http://classificador.vpndaempresa.com`, você pode parar o proxy atual e criar um novo proxy que escuta diretamente na porta web padrão (`80`) em vez da `8501`:

```bash
# Deleta o proxy que escutava na porta 8501
sudo docker rm -f vpn-proxy

# Recria amarrando a porta padrão de internet (80) nativamente (--network host)
minikube_ip=$(minikube ip)
sudo docker run -d --name vpn-proxy --restart unless-stopped --network host alpine/socat tcp-listen:80,bind=172.29.20.70,fork,reuseaddr tcp:$minikube_ip:80
```

Feito isso, o seu sistema estará acessível pelo domínio amigável limpo, protegido pelas regras de VPN que você escolheu acima!

