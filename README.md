# 🦜 Caco - Bot de Monitoramento de Canais do Telegram

Bot que monitora canais do Telegram e envia notificações no privado quando uma mensagem bater com filtros de palavras-chave configuráveis.

Usa a sua conta do Telegram (via Telethon) para ler os canais que você já participa, e o bot (@caco_filter_bot) para enviar notificações e receber comandos. Suporta múltiplos usuários — cada um com seus próprios filtros.

## Como funciona

1. O **userbot** (sua conta) lê mensagens de todos os canais que você participa
2. Compara cada mensagem com os filtros cadastrados por todos os usuários autorizados
3. Se houver match, o **bot** envia uma DM para o usuário com o conteúdo da mensagem e o link

## Exemplo de notificação

```
🔔 Match: "cupom + amazon"
📢 Canal: Urubu das Promoções
💬 Cupom de 30% na Amazon pra eletrônicos! Use o código TECH30 no checkout...
🔗 https://t.me/urubudaspromo/4567
```

## Requisitos

- Python 3.10+
- Uma conta no Telegram
- Um bot criado no [@BotFather](https://t.me/BotFather)
- API ID e API Hash do [my.telegram.org](https://my.telegram.org)

## Instalação

```bash
git clone https://github.com/SEU_USUARIO/Caco.git
cd Caco
pip install -r requirements.txt
```

## Configuração

### 1. Criar o bot no Telegram

- Fale com o [@BotFather](https://t.me/BotFather)
- Envie `/newbot` e siga as instruções
- Copie o **token** do bot

### 2. Obter API ID e API Hash

- Acesse [my.telegram.org](https://my.telegram.org)
- Faça login com seu número
- Vá em **API Development Tools**
- Crie um app (nome e descrição qualquer, plataforma Desktop)
- Copie o **API ID** e **API Hash**

### 3. Descobrir seu Chat ID

- Envie qualquer mensagem para o [@userinfobot](https://t.me/userinfobot) no Telegram

### 4. Criar o arquivo .env

```bash
cp .env.example .env
```

Preencha com seus dados:

```
TELEGRAM_API_ID=seu_api_id
TELEGRAM_API_HASH=seu_api_hash
TELEGRAM_BOT_TOKEN=token_do_botfather
TELEGRAM_OWNER_ID=seu_chat_id
```

## Como rodar

```bash
python bot.py
```

Na primeira execução, o Telethon vai pedir:
1. Seu **número de telefone** (formato: +5511999999999)
2. O **código de verificação** que o Telegram envia
3. Se tiver verificação em duas etapas, a **senha**

Depois disso, a sessão é salva e não pede mais.

## Comandos

### Para todos os usuários autorizados

| Comando | Descrição | Exemplo |
|---------|-----------|---------|
| `/add <filtro>` | Adiciona um filtro | `/add rtx 4060` |
| `/add <t1> + <t2>` | Filtro composto (AND) | `/add cupom + amazon` |
| `/remove <filtro>` | Remove um filtro | `/remove cupom + amazon` |
| `/list` | Lista seus filtros ativos | `/list` |
| `/solicitar <nome>` | Solicita acesso ao bot | `/solicitar João` |
| `/help` | Mostra ajuda | `/help` |

### Filtros compostos

Use `+` para criar filtros que exigem múltiplos termos na mesma mensagem:

- `/add cupom + amazon` → notifica quando tiver "cupom" **E** "amazon"
- `/add cupom + mercado livre` → notifica quando tiver "cupom" **E** "mercado livre"
- `/add rtx 4060` → notifica quando tiver "rtx 4060"

A busca ignora maiúsculas/minúsculas e acentos.

### Para o admin (owner)

| Comando | Descrição |
|---------|-----------|
| `/approve <id>` | Aprova uma solicitação de acesso |
| `/reject <id>` | Recusa uma solicitação |
| `/allow <id>` | Autoriza um usuário direto |
| `/deny <id>` | Remove um usuário e seus filtros |
| `/users` | Lista usuários autorizados |

### Fluxo de novos usuários

1. A pessoa manda `/start` para o bot
2. Manda `/solicitar João Silva`
3. O admin recebe a notificação com nome e ID
4. O admin responde `/approve <id>` ou `/reject <id>`
5. A pessoa é notificada automaticamente

## Deploy numa VM (Oracle Cloud)

### 1. Criar a VM

- Acesse o [Oracle Cloud](https://cloud.oracle.com/) e crie uma conta (free tier)
- Vá em Compute → Instances → Create Instance
- Escolha Ubuntu 22.04, shape ARM Ampere A1 (free tier)
- Baixe a chave SSH ao criar

### 2. Conectar via SSH

```bash
ssh -i sua_chave.key ubuntu@IP_DA_VM
```

### 3. Instalar dependências

```bash
sudo apt update && sudo apt install -y python3 python3-pip python3-venv
```

### 4. Enviar os arquivos

```bash
scp -i sua_chave.key bot.py requirements.txt .env caco_session.session ubuntu@IP_DA_VM:~/caco/
```

> **Importante:** envie o arquivo `caco_session.session` junto — ele contém a sessão da sua conta. Sem ele, o Telethon vai pedir login de novo.

### 5. Configurar e rodar

```bash
cd ~/caco
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python bot.py
```

### 6. Rodar como serviço (systemd)

```bash
sudo nano /etc/systemd/system/caco.service
```

```ini
[Unit]
Description=Caco Telegram Bot
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/caco
ExecStart=/home/ubuntu/caco/venv/bin/python bot.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable caco
sudo systemctl start caco
```

Verificar status:

```bash
sudo systemctl status caco
```

Ver logs:

```bash
journalctl -u caco -f
```

## Estrutura do projeto

```
Caco/
├── bot.py              # Código do bot
├── requirements.txt    # Dependências
├── .env.example        # Template de configuração
├── .env                # Suas credenciais (não versionado)
├── data.json           # Dados de usuários e filtros (não versionado)
├── caco_session.session # Sessão do Telethon (não versionado)
└── README.md
```
