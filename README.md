# 🛒 Bot de Loja Telegram (24/7)

Bot completo de loja digital com:
- Venda de produtos com keys
- Aprovação manual de pagamento
- Entrega automática de key
- Painel de equipe
- Dashboard e logs

---

## ⚠️ IMPORTANTE – Segurança

O token que estava no código antigo **já foi exposto**.  
**Revogue ele imediatamente** no [@BotFather](https://t.me/BotFather) e crie um novo token.

Nunca coloque o token diretamente no código.  
Use sempre variáveis de ambiente.

---

## 📋 O que você precisa

1. Token do bot (BotFather)
2. Seu ID numérico do Telegram (use o bot @userinfobot)
3. Uma conta em um serviço de nuvem (recomendado: **Railway** ou **Render**)

---

## 🚀 Como colocar o bot online 24/7 (recomendado: Railway)

### 1. Crie uma conta no Railway
Acesse: https://railway.app  
Faça login com GitHub (é o mais fácil).

### 2. Crie um novo projeto
- Clique em **New Project**
- Escolha **Deploy from GitHub repo** (ou **Empty Project** e faça upload)

### 3. Faça upload dos arquivos
Você pode:
- Subir o zip no Railway, ou
- Criar um repositório no GitHub e conectar

### 4. Configure as variáveis de ambiente
No painel do Railway:
1. Vá em **Variables**
2. Adicione:

```
BOT_TOKEN = seu_novo_token_aqui
OWNER_ID = 6410600111
```

(Substitua pelo seu ID real)

### 5. Defina o comando de start
Em **Settings → Deploy**:
- Start Command: `python bot.py`

### 6. Deploy
Clique em Deploy.  
O bot vai ficar online 24 horas por dia.

---

## 🟦 Alternativa: Render.com

1. Crie conta em https://render.com
2. New → **Background Worker**
3. Conecte o repositório ou faça upload
4. Runtime: Python
5. Build Command: `pip install -r requirements.txt`
6. Start Command: `python bot.py`
7. Adicione as Environment Variables:
   - `BOT_TOKEN`
   - `OWNER_ID`

---

## 🟩 Alternativa: VPS barata (melhor estabilidade)

Se quiser algo mais robusto (recomendado a longo prazo):

- Contabo, DigitalOcean, Hetzner, Oracle Cloud (free tier)
- Instale Python + screen/tmux
- Rode com: `python bot.py`

---

## 🖥️ Como testar localmente (opcional)

```bash
# 1. Instale as dependências
pip install -r requirements.txt

# 2. Crie o arquivo .env
cp .env.example .env
# Edite o .env e coloque seu token e ID

# 3. Rode o bot
python bot.py
```

---

## 📁 Estrutura do projeto

```
telegram-loja-bot/
├── bot.py              ← Código principal
├── requirements.txt    ← Dependências
├── .env.example        ← Exemplo de variáveis
├── README.md           ← Este arquivo
└── loja.json           ← Criado automaticamente (banco de dados)
```

---

## 🔧 Dicas importantes

- O arquivo `loja.json` é o banco de dados. Ele é criado automaticamente.
- Em serviços como Railway/Render, o arquivo `loja.json` pode ser apagado se o serviço reiniciar (dependendo do plano).  
  Para produção séria, o ideal é migrar para um banco (SQLite + volume ou PostgreSQL).
- Sempre revogue o token se ele for exposto.

---

## 📞 Suporte

Qualquer dúvida sobre deploy, me chame.
