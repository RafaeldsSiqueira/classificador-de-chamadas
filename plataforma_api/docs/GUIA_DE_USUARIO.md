# Guia de Usuário - Classificador de Chamadas v4.2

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

Abaixo, detalhamos três opções para limitar e proteger quem pode acessar a aplicação.


### Opção 1: Travar a porta EXCLUSIVAMENTE para a VPN (Recomendado e Fácil)

Se a sua máquina virtual tem acesso à internet aberta (IP público) e também à VPN (ex: IP `172.28.20.70`), você não quer que a porta `8501` fique aberta para a internet, mas apenas para quem está conectado na VPN.

Para resolver isso, exclua o container de proxy atual e recrie-o, "amarrando-o" especificamente ao IP da VPN:

```bash
# 1. Para e deleta o proxy atual
sudo docker rm -f vpn-proxy

# 2. Recria escutando nativamente na placa da VPN (--network host)
minikube_ip=$(minikube ip)
sudo docker run -d --name vpn-proxy --restart unless-stopped --network host alpine/socat tcp-listen:8501,bind=172.29.20.70,fork,reuseaddr tcp:$minikube_ip:80
```

**Efeito:** Se alguém tentar acessar através do IP público da máquina, a conexão será recusada pelo sistema operacional. A aplicação só estará disponível para quem digitar `http://172.28.20.70:8501` estando devidamente conectado à VPN corporativa. Dessa forma, a VM e os containers (API, Worker) mantêm o acesso absoluto à internet, mas a entrada (Dashboard) se blinda contra o tráfego público.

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

