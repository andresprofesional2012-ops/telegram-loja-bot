import json
import os
from datetime import datetime

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ConversationHandler,
    ContextTypes,
    filters,
)

# ============================================================
# CONFIGURAÇÃO (variáveis de ambiente)
# ============================================================

BOT_TOKEN = os.getenv("BOT_TOKEN")
OWNER_ID = int(os.getenv("OWNER_ID", "0"))

DB_FILE = "loja.json"

# ============================================================
# ESTADOS DOS CONVERSATION HANDLERS
# ============================================================

(
    ADD_PRODUCT_NAME,
    ADD_PRODUCT_DESCRIPTION,
    ADD_PRODUCT_PRICE,
    ADD_PRODUCT_PHOTO,
    ADD_PRODUCT_KEYS,
    ADD_KEYS,
    PAYMENT_METHOD,
    PAYMENT_DATA,
    PAYMENT_INSTRUCTIONS,
    SET_STORE_NAME,
    SET_STORE_DESCRIPTION,
    SET_WELCOME,
    SET_SUPPORT,
    SET_TERMS,
    SET_DOWNLOAD,
    ADD_TEAM_ID,
    ADD_TEAM_NAME,
) = range(17)

# ============================================================
# BANCO DE DADOS
# ============================================================

def banco_padrao():
    return {
        "config": {
            "nome": "Minha Loja",
            "descricao": "Produtos digitais com entrega rápida.",
            "boas_vindas": "Bem-vindo à nossa loja!",
            "suporte": "Entre em contato com o suporte.",
            "termos": "Ao realizar uma compra, você concorda com os termos da loja.",
            "download": "📥 Como Baixar\n\nConfigure as instruções no painel da loja."
        },
        "pagamento": {
            "metodo": "PIX",
            "dados": "Configure os dados de pagamento.",
            "instrucoes": "Faça o pagamento e envie o comprovante."
        },
        "produtos": [],
        "pedidos": [],
        "clientes": [],
        "equipe": [],
        "logs": [],
        "proximo_produto": 1,
        "proximo_pedido": 1
    }


def salvar(dados):
    with open(DB_FILE, "w", encoding="utf-8") as arquivo:
        json.dump(dados, arquivo, indent=4, ensure_ascii=False)


def carregar():
    if not os.path.exists(DB_FILE):
        dados = banco_padrao()
        salvar(dados)
        return dados

    try:
        with open(DB_FILE, "r", encoding="utf-8") as arquivo:
            dados = json.load(arquivo)

        # Garante que bancos antigos recebam novas configurações
        padrao = banco_padrao()

        for chave, valor in padrao.items():
            if chave not in dados:
                dados[chave] = valor

        for chave, valor in padrao["config"].items():
            if chave not in dados["config"]:
                dados["config"][chave] = valor

        for chave, valor in padrao["pagamento"].items():
            if chave not in dados["pagamento"]:
                dados["pagamento"][chave] = valor

        salvar(dados)
        return dados

    except Exception:
        dados = banco_padrao()
        salvar(dados)
        return dados


# ============================================================
# UTILIDADES
# ============================================================

def agora():
    return datetime.now().strftime("%d/%m/%Y %H:%M:%S")


def is_owner(user_id):
    return user_id == OWNER_ID


def get_member(user_id):
    dados = carregar()
    for membro in dados["equipe"]:
        if membro["id"] == user_id:
            return membro
    return None


def is_staff(user_id):
    return is_owner(user_id) or get_member(user_id) is not None


def tem_permissao(user_id, permissao):
    if is_owner(user_id):
        return True
    membro = get_member(user_id)
    if not membro:
        return False
    return permissao in membro.get("permissoes", [])


def registrar_cliente(user):
    dados = carregar()
    for cliente in dados["clientes"]:
        if cliente["id"] == user.id:
            return
    dados["clientes"].append({
        "id": user.id,
        "nome": user.first_name or "",
        "username": user.username or ""
    })
    salvar(dados)


def registrar_log(user_id, acao):
    dados = carregar()
    if is_owner(user_id):
        nome = "Dono"
    else:
        membro = get_member(user_id)
        nome = membro["nome"] if membro else "Desconhecido"
    dados["logs"].append({
        "user_id": user_id,
        "nome": nome,
        "acao": acao,
        "data": agora()
    })
    dados["logs"] = dados["logs"][-1000:]
    salvar(dados)


def encontrar_produto(dados, produto_id):
    for produto in dados["produtos"]:
        if produto["id"] == produto_id:
            return produto
    return None


def encontrar_pedido(dados, pedido_id):
    for pedido in dados["pedidos"]:
        if pedido["id"] == pedido_id:
            return pedido
    return None


# ============================================================
# MENU PRINCIPAL
# ============================================================

def menu_principal(user_id):
    botoes = [
        [InlineKeyboardButton("🛍️ Produtos", callback_data="produtos")],
        [InlineKeyboardButton("📦 Meus pedidos", callback_data="meus_pedidos")],
        [InlineKeyboardButton("📥 Como Baixar", callback_data="como_baixar")],
        [InlineKeyboardButton("💬 Suporte", callback_data="suporte")],
        [InlineKeyboardButton("📜 Termos", callback_data="termos")]
    ]
    if is_staff(user_id):
        botoes.append([
            InlineKeyboardButton("🛡️ Painel da Equipe", callback_data="painel")
        ])
    return InlineKeyboardMarkup(botoes)


# ============================================================
# START
# ============================================================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    registrar_cliente(update.effective_user)
    dados = carregar()
    config = dados["config"]
    texto = (
        f"🛒 *{config['nome']}*\n\n"
        f"{config['boas_vindas']}\n\n"
        f"{config['descricao']}"
    )
    await update.message.reply_text(
        texto,
        reply_markup=menu_principal(update.effective_user.id),
        parse_mode="Markdown"
    )


# ============================================================
# PRODUTOS
# ============================================================

async def produtos(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    dados = carregar()

    if not dados["produtos"]:
        await query.edit_message_text(
            "📦 Nenhum produto disponível.",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("⬅️ Voltar", callback_data="inicio")]
            ])
        )
        return

    botoes = []
    for produto in dados["produtos"]:
        estoque = len(produto.get("keys", []))
        status = f"📦 {estoque}" if estoque > 0 else "❌ Esgotado"
        botoes.append([
            InlineKeyboardButton(
                f"🛍️ {produto['nome']} | R$ {produto['preco']:.2f} | {status}",
                callback_data=f"verproduto:{produto['id']}"
            )
        ])
    botoes.append([InlineKeyboardButton("⬅️ Voltar", callback_data="inicio")])

    await query.edit_message_text(
        "🛍️ *Produtos disponíveis:*",
        reply_markup=InlineKeyboardMarkup(botoes),
        parse_mode="Markdown"
    )


# ============================================================
# VER PRODUTO
# ============================================================

async def ver_produto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    produto_id = int(query.data.split(":")[1])
    dados = carregar()
    produto = encontrar_produto(dados, produto_id)

    if not produto:
        await query.answer("Produto não encontrado.", show_alert=True)
        return

    estoque = len(produto.get("keys", []))
    botoes = []
    if estoque > 0:
        botoes.append([
            InlineKeyboardButton("🛒 Comprar", callback_data=f"comprar:{produto_id}")
        ])
    botoes.append([InlineKeyboardButton("⬅️ Voltar", callback_data="produtos")])

    texto = (
        f"🛍️ *{produto['nome']}*\n\n"
        f"{produto['descricao']}\n\n"
        f"💰 Preço: R$ {produto['preco']:.2f}\n"
        f"📦 Estoque: {estoque}"
    )

    if produto.get("foto"):
        try:
            await query.message.reply_photo(
                photo=produto["foto"],
                caption=texto,
                reply_markup=InlineKeyboardMarkup(botoes),
                parse_mode="Markdown"
            )
            await query.delete_message()
            return
        except Exception:
            pass

    await query.edit_message_text(
        texto,
        reply_markup=InlineKeyboardMarkup(botoes),
        parse_mode="Markdown"
    )


# ============================================================
# COMPRAR
# ============================================================

async def comprar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    produto_id = int(query.data.split(":")[1])
    dados = carregar()
    produto = encontrar_produto(dados, produto_id)

    if not produto:
        await query.answer("Produto não encontrado.", show_alert=True)
        return

    if not produto.get("keys"):
        await query.answer("Produto sem estoque.", show_alert=True)
        return

    # Evita vários pedidos pendentes do mesmo produto
    for pedido in dados["pedidos"]:
        if (
            pedido["user_id"] == query.from_user.id
            and pedido["produto_id"] == produto_id
            and pedido["status"] in ["aguardando_pagamento", "em_analise"]
        ):
            await mostrar_pagamento(query, pedido, dados)
            return

    pedido_id = dados["proximo_pedido"]
    dados["proximo_pedido"] += 1

    pedido = {
        "id": pedido_id,
        "user_id": query.from_user.id,
        "produto_id": produto_id,
        "produto": produto["nome"],
        "preco": produto["preco"],
        "status": "aguardando_pagamento",
        "key": None,
        "admin_id": None,
        "comprovante": None,
        "data": agora()
    }

    dados["pedidos"].append(pedido)
    salvar(dados)

    registrar_log(query.from_user.id, f"Criou pedido #{pedido_id}")
    await mostrar_pagamento(query, pedido, dados)


async def mostrar_pagamento(query, pedido, dados):
    pagamento = dados["pagamento"]
    texto = (
        f"🛒 *PEDIDO #{pedido['id']}*\n\n"
        f"📦 Produto: {pedido['produto']}\n"
        f"💰 Valor: R$ {pedido['preco']:.2f}\n\n"
        f"💳 *PAGAMENTO*\n\n"
        f"🔹 Método: {pagamento['metodo']}\n\n"
        f"🔑 Dados:\n"
        f"`{pagamento['dados']}`\n\n"
        f"📝 {pagamento['instrucoes']}\n\n"
        "Depois de realizar o pagamento, "
        "envie o comprovante nesta conversa."
    )

    botoes = [
        [InlineKeyboardButton("📸 Enviar comprovante", callback_data=f"enviar_comprovante:{pedido['id']}")],
        [InlineKeyboardButton("❌ Cancelar pedido", callback_data=f"cancelar_pedido:{pedido['id']}")],
        [InlineKeyboardButton("⬅️ Voltar", callback_data="produtos")]
    ]

    try:
        await query.edit_message_text(
            texto,
            reply_markup=InlineKeyboardMarkup(botoes),
            parse_mode="Markdown"
        )
    except Exception:
        await query.message.reply_text(
            texto,
            reply_markup=InlineKeyboardMarkup(botoes),
            parse_mode="Markdown"
        )


# ============================================================
# PREPARAR ENVIO DE COMPROVANTE
# ============================================================

async def enviar_comprovante(update, context):
    query = update.callback_query
    await query.answer()
    pedido_id = int(query.data.split(":")[1])
    dados = carregar()
    pedido = encontrar_pedido(dados, pedido_id)

    if not pedido:
        return

    if pedido["user_id"] != query.from_user.id:
        await query.answer("Este pedido não pertence a você.", show_alert=True)
        return

    if pedido["status"] != "aguardando_pagamento":
        await query.answer("Este pedido não está aguardando pagamento.", show_alert=True)
        return

    context.user_data["pedido_comprovante"] = pedido_id
    await query.message.reply_text(
        "📸 Envie agora o comprovante do pagamento.\n\n"
        "Você pode enviar uma foto ou um arquivo."
    )


# ============================================================
# RECEBER COMPROVANTE
# ============================================================

async def receber_comprovante(update, context):
    pedido_id = context.user_data.get("pedido_comprovante")
    if not pedido_id:
        return

    dados = carregar()
    pedido = encontrar_pedido(dados, pedido_id)

    if not pedido:
        context.user_data.pop("pedido_comprovante", None)
        return

    if pedido["user_id"] != update.effective_user.id:
        return

    if pedido["status"] != "aguardando_pagamento":
        return

    comprovante_tipo = None
    comprovante_id = None

    if update.message.photo:
        comprovante_tipo = "photo"
        comprovante_id = update.message.photo[-1].file_id
    elif update.message.document:
        comprovante_tipo = "document"
        comprovante_id = update.message.document.file_id
    else:
        await update.message.reply_text("❌ Envie uma foto ou um arquivo como comprovante.")
        return

    pedido["status"] = "em_analise"
    pedido["comprovante"] = {
        "tipo": comprovante_tipo,
        "file_id": comprovante_id
    }
    salvar(dados)
    context.user_data.pop("pedido_comprovante", None)

    await update.message.reply_text(
        f"✅ Comprovante enviado!\n\n"
        f"🆔 Pedido #{pedido_id}\n\n"
        "⏳ Aguarde a confirmação do administrador."
    )

    await enviar_pedido_para_admins(context, pedido)


# ============================================================
# ENVIAR PEDIDO PARA ADMIN
# ============================================================

async def enviar_pedido_para_admins(context, pedido):
    dados = carregar()
    destinatarios = [OWNER_ID]

    for membro in dados["equipe"]:
        if (
            membro["id"] not in destinatarios
            and "aprovar_pedidos" in membro.get("permissoes", [])
        ):
            destinatarios.append(membro["id"])

    for admin_id in destinatarios:
        botoes = InlineKeyboardMarkup([
            [InlineKeyboardButton("👁️ Ver pedido", callback_data=f"ver_pedido_admin:{pedido['id']}")],
            [
                InlineKeyboardButton("✅ Aprovar", callback_data=f"aprovar:{pedido['id']}"),
                InlineKeyboardButton("❌ Recusar", callback_data=f"recusar:{pedido['id']}")
            ]
        ])

        try:
            comprovante = pedido.get("comprovante")
            if comprovante and comprovante["tipo"] == "photo":
                await context.bot.send_photo(
                    chat_id=admin_id,
                    photo=comprovante["file_id"],
                    caption=(
                        "💳 *PAGAMENTO PARA ANALISAR*\n\n"
                        f"🆔 Pedido #{pedido['id']}\n"
                        f"📦 {pedido['produto']}\n"
                        f"💰 R$ {pedido['preco']:.2f}"
                    ),
                    reply_markup=botoes,
                    parse_mode="Markdown"
                )
            elif comprovante and comprovante["tipo"] == "document":
                await context.bot.send_document(
                    chat_id=admin_id,
                    document=comprovante["file_id"],
                    caption=(
                        "💳 *PAGAMENTO PARA ANALISAR*\n\n"
                        f"🆔 Pedido #{pedido['id']}\n"
                        f"📦 {pedido['produto']}\n"
                        f"💰 R$ {pedido['preco']:.2f}"
                    ),
                    reply_markup=botoes,
                    parse_mode="Markdown"
                )
        except Exception as erro:
            print(f"Erro enviando pedido para admin: {erro}")


# ============================================================
# VER PEDIDO ADMIN
# ============================================================

async def ver_pedido_admin(update, context):
    query = update.callback_query
    await query.answer()

    if not tem_permissao(query.from_user.id, "aprovar_pedidos"):
        await query.answer("Sem permissão.", show_alert=True)
        return

    pedido_id = int(query.data.split(":")[1])
    dados = carregar()
    pedido = encontrar_pedido(dados, pedido_id)

    if not pedido:
        await query.answer("Pedido não encontrado.", show_alert=True)
        return

    cliente = None
    for c in dados["clientes"]:
        if c["id"] == pedido["user_id"]:
            cliente = c
            break

    if cliente:
        cliente_texto = (
            f"{cliente['nome']} (@{cliente['username']})"
            if cliente["username"] else cliente["nome"]
        )
    else:
        cliente_texto = str(pedido["user_id"])

    texto = (
        f"🛒 *PEDIDO #{pedido['id']}*\n\n"
        f"👤 Cliente: {cliente_texto}\n"
        f"🆔 ID: {pedido['user_id']}\n"
        f"📦 Produto: {pedido['produto']}\n"
        f"💰 Valor: R$ {pedido['preco']:.2f}\n"
        f"📌 Status: {pedido['status']}\n"
        f"🕐 Data: {pedido['data']}"
    )

    botoes = []
    if pedido["status"] == "em_analise":
        botoes.append([
            InlineKeyboardButton("📸 Ver comprovante", callback_data=f"ver_comprovante:{pedido_id}")
        ])
        botoes.append([
            InlineKeyboardButton("✅ Aprovar pagamento", callback_data=f"aprovar:{pedido_id}")
        ])
        botoes.append([
            InlineKeyboardButton("❌ Recusar pagamento", callback_data=f"recusar:{pedido_id}")
        ])
    botoes.append([InlineKeyboardButton("⬅️ Voltar", callback_data="admin_pedidos")])

    await query.edit_message_text(
        texto,
        reply_markup=InlineKeyboardMarkup(botoes),
        parse_mode="Markdown"
    )


# ============================================================
# VER COMPROVANTE
# ============================================================

async def ver_comprovante(update, context):
    query = update.callback_query
    await query.answer()

    if not tem_permissao(query.from_user.id, "aprovar_pedidos"):
        return

    pedido_id = int(query.data.split(":")[1])
    dados = carregar()
    pedido = encontrar_pedido(dados, pedido_id)

    if not pedido:
        return

    comprovante = pedido.get("comprovante")
    if not comprovante:
        await query.answer("Comprovante não encontrado.", show_alert=True)
        return

    try:
        if comprovante["tipo"] == "photo":
            await query.message.reply_photo(photo=comprovante["file_id"])
        else:
            await query.message.reply_document(document=comprovante["file_id"])
    except Exception as erro:
        print(f"Erro mostrando comprovante: {erro}")


# ============================================================
# APROVAR
# ============================================================

async def aprovar_pedido(update, context):
    query = update.callback_query
    await query.answer()

    if not tem_permissao(query.from_user.id, "aprovar_pedidos"):
        await query.answer("Você não possui permissão.", show_alert=True)
        return

    pedido_id = int(query.data.split(":")[1])
    dados = carregar()
    pedido = encontrar_pedido(dados, pedido_id)

    if not pedido:
        return

    if pedido["status"] != "em_analise":
        await query.answer("Este pedido já foi processado.", show_alert=True)
        return

    produto = encontrar_produto(dados, pedido["produto_id"])
    if not produto:
        await query.answer("Produto não encontrado.", show_alert=True)
        return

    if not produto.get("keys"):
        await query.answer("❌ Produto sem estoque.", show_alert=True)
        return

    # A key só é retirada agora, depois da aprovação do pagamento
    key = produto["keys"].pop(0)
    pedido["key"] = key
    pedido["status"] = "entregue"
    pedido["admin_id"] = query.from_user.id
    pedido["entregue_em"] = agora()
    salvar(dados)

    registrar_log(query.from_user.id, f"Aprovou e entregou pedido #{pedido_id}")

    try:
        await context.bot.send_message(
            chat_id=pedido["user_id"],
            text=(
                "✅ *PAGAMENTO APROVADO!*\n\n"
                f"📦 Produto: {pedido['produto']}\n"
                f"🆔 Pedido #{pedido_id}\n\n"
                "🔑 *SUA KEY:*\n\n"
                f"`{key}`\n\n"
                "Obrigado pela compra! ❤️"
            ),
            parse_mode="Markdown"
        )
    except Exception as erro:
        print(f"Erro enviando key: {erro}")

    try:
        await query.edit_message_reply_markup(reply_markup=None)
        await query.message.reply_text(
            f"✅ Pedido #{pedido_id} aprovado.\n"
            "🔑 Produto entregue automaticamente."
        )
    except Exception:
        pass


# ============================================================
# RECUSAR
# ============================================================

async def recusar_pedido(update, context):
    query = update.callback_query
    await query.answer()

    if not tem_permissao(query.from_user.id, "aprovar_pedidos"):
        return

    pedido_id = int(query.data.split(":")[1])
    dados = carregar()
    pedido = encontrar_pedido(dados, pedido_id)

    if not pedido:
        return

    if pedido["status"] != "em_analise":
        await query.answer("Este pedido já foi processado.", show_alert=True)
        return

    pedido["status"] = "recusado"
    pedido["admin_id"] = query.from_user.id
    pedido["recusado_em"] = agora()
    salvar(dados)

    registrar_log(query.from_user.id, f"Recusou pedido #{pedido_id}")

    try:
        await context.bot.send_message(
            chat_id=pedido["user_id"],
            text=(
                f"❌ O pagamento do pedido "
                f"#{pedido_id} foi recusado.\n\n"
                "Entre em contato com o suporte."
            )
        )
    except Exception:
        pass

    try:
        await query.edit_message_reply_markup(reply_markup=None)
        await query.message.reply_text(f"❌ Pedido #{pedido_id} recusado.")
    except Exception:
        pass


# ============================================================
# CANCELAR PEDIDO
# ============================================================

async def cancelar_pedido(update, context):
    query = update.callback_query
    await query.answer()
    pedido_id = int(query.data.split(":")[1])
    dados = carregar()
    pedido = encontrar_pedido(dados, pedido_id)

    if not pedido:
        return

    if pedido["user_id"] != query.from_user.id:
        return

    if pedido["status"] not in ["aguardando_pagamento"]:
        await query.answer("Não é possível cancelar este pedido.", show_alert=True)
        return

    pedido["status"] = "cancelado"
    salvar(dados)

    await query.edit_message_text(
        f"❌ Pedido #{pedido_id} cancelado.",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("⬅️ Voltar", callback_data="inicio")]
        ])
    )


# ============================================================
# PAINEL
# ============================================================

async def painel(update, context):
    query = update.callback_query
    await query.answer()

    if not is_staff(query.from_user.id):
        return

    botoes = [
        [InlineKeyboardButton("📊 Dashboard", callback_data="dashboard")],
        [InlineKeyboardButton("🛍️ Produtos", callback_data="gerenciar_produtos")],
        [InlineKeyboardButton("🛒 Pedidos", callback_data="admin_pedidos")],
        [InlineKeyboardButton("💳 Pagamento", callback_data="pagamento")],
        [InlineKeyboardButton("📥 Como Baixar", callback_data="config_download")],
        [InlineKeyboardButton("⚙️ Personalização", callback_data="personalizacao")]
    ]

    if is_owner(query.from_user.id):
        botoes.extend([
            [InlineKeyboardButton("👥 Equipe", callback_data="equipe")],
            [InlineKeyboardButton("📜 Logs", callback_data="logs")]
        ])

    botoes.append([InlineKeyboardButton("⬅️ Voltar", callback_data="inicio")])

    await query.edit_message_text(
        "🛡️ *PAINEL DA EQUIPE*\n\nSelecione uma opção:",
        reply_markup=InlineKeyboardMarkup(botoes),
        parse_mode="Markdown"
    )


# ============================================================
# PEDIDOS ADMIN
# ============================================================

async def admin_pedidos(update, context):
    query = update.callback_query
    await query.answer()

    if not is_staff(query.from_user.id):
        return

    dados = carregar()
    pedidos = [p for p in dados["pedidos"] if p["status"] == "em_analise"]

    botoes = []
    if not pedidos:
        texto = "🛒 *PEDIDOS*\n\nNenhum pagamento aguardando análise."
    else:
        texto = "🛒 *PEDIDOS AGUARDANDO APROVAÇÃO*\n\nSelecione um pedido:"
        for pedido in reversed(pedidos):
            botoes.append([
                InlineKeyboardButton(
                    f"🟡 #{pedido['id']} | {pedido['produto']} | R$ {pedido['preco']:.2f}",
                    callback_data=f"ver_pedido_admin:{pedido['id']}"
                )
            ])

    botoes.append([InlineKeyboardButton("⬅️ Voltar", callback_data="painel")])

    await query.edit_message_text(
        texto,
        reply_markup=InlineKeyboardMarkup(botoes),
        parse_mode="Markdown"
    )


# ============================================================
# MEUS PEDIDOS
# ============================================================

async def meus_pedidos(update, context):
    query = update.callback_query
    await query.answer()
    dados = carregar()
    pedidos = [p for p in dados["pedidos"] if p["user_id"] == query.from_user.id]

    if not pedidos:
        texto = "📦 Você ainda não fez pedidos."
    else:
        texto = "📦 *MEUS PEDIDOS*\n\n"
        for pedido in reversed(pedidos):
            texto += (
                f"🆔 #{pedido['id']}\n"
                f"📦 {pedido['produto']}\n"
                f"💰 R$ {pedido['preco']:.2f}\n"
                f"📌 {pedido['status']}\n\n"
            )

    await query.edit_message_text(
        texto,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("⬅️ Voltar", callback_data="inicio")]
        ]),
        parse_mode="Markdown"
    )


# ============================================================
# COMO BAIXAR
# ============================================================

async def como_baixar(update, context):
    query = update.callback_query
    await query.answer()
    dados = carregar()
    await query.edit_message_text(
        dados["config"]["download"],
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("⬅️ Voltar", callback_data="inicio")]
        ])
    )


# ============================================================
# SUPORTE
# ============================================================

async def suporte(update, context):
    query = update.callback_query
    await query.answer()
    dados = carregar()
    await query.edit_message_text(
        "💬 *SUPORTE*\n\n" + dados["config"]["suporte"],
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("⬅️ Voltar", callback_data="inicio")]
        ]),
        parse_mode="Markdown"
    )


# ============================================================
# TERMOS
# ============================================================

async def termos(update, context):
    query = update.callback_query
    await query.answer()
    dados = carregar()
    await query.edit_message_text(
        "📜 *TERMOS*\n\n" + dados["config"]["termos"],
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("⬅️ Voltar", callback_data="inicio")]
        ]),
        parse_mode="Markdown"
    )


# ============================================================
# INICIO
# ============================================================

async def inicio(update, context):
    query = update.callback_query
    await query.answer()
    dados = carregar()
    await query.edit_message_text(
        f"🏠 *{dados['config']['nome']}*\n\n"
        f"{dados['config']['boas_vindas']}\n\n"
        f"{dados['config']['descricao']}",
        reply_markup=menu_principal(query.from_user.id),
        parse_mode="Markdown"
    )


# ============================================================
# DASHBOARD
# ============================================================

async def dashboard(update, context):
    query = update.callback_query
    await query.answer()

    if not is_staff(query.from_user.id):
        return

    dados = carregar()
    pagos = [p for p in dados["pedidos"] if p["status"] == "entregue"]
    faturamento = sum(p["preco"] for p in pagos)

    texto = (
        "📊 *DASHBOARD*\n\n"
        f"👥 Clientes: {len(dados['clientes'])}\n"
        f"🛍️ Produtos: {len(dados['produtos'])}\n"
        f"🛒 Pedidos: {len(dados['pedidos'])}\n"
        f"⏳ Em análise: {sum(1 for p in dados['pedidos'] if p['status'] == 'em_analise')}\n"
        f"✅ Vendas: {len(pagos)}\n"
        f"💰 Faturamento: R$ {faturamento:.2f}"
    )

    await query.edit_message_text(
        texto,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("⬅️ Voltar", callback_data="painel")]
        ]),
        parse_mode="Markdown"
    )


# ============================================================
# GERENCIAR PRODUTOS
# ============================================================

async def gerenciar_produtos(update, context):
    query = update.callback_query
    await query.answer()

    if not tem_permissao(query.from_user.id, "gerenciar_produtos"):
        return

    await query.edit_message_text(
        "🛍️ *GERENCIAR PRODUTOS*",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("➕ Adicionar Produto", callback_data="adicionar_produto")],
            [InlineKeyboardButton("📦 Ver Produtos", callback_data="listar_produtos")],
            [InlineKeyboardButton("⬅️ Voltar", callback_data="painel")]
        ]),
        parse_mode="Markdown"
    )


# ============================================================
# ADICIONAR PRODUTO
# ============================================================

async def adicionar_produto(update, context):
    query = update.callback_query
    await query.answer()

    if not tem_permissao(query.from_user.id, "gerenciar_produtos"):
        return ConversationHandler.END

    await query.message.reply_text("📌 Digite o nome do produto:")
    return ADD_PRODUCT_NAME


async def receber_nome_produto(update, context):
    context.user_data["produto_nome"] = update.message.text.strip()
    await update.message.reply_text("📝 Digite a descrição:")
    return ADD_PRODUCT_DESCRIPTION


async def receber_desc_produto(update, context):
    context.user_data["produto_descricao"] = update.message.text.strip()
    await update.message.reply_text("💰 Digite o preço.\n\nExemplo: 10.50")
    return ADD_PRODUCT_PRICE


async def receber_preco_produto(update, context):
    try:
        preco = float(update.message.text.replace(",", "."))
        if preco < 0:
            raise ValueError
    except ValueError:
        await update.message.reply_text("❌ Preço inválido. Digite novamente.")
        return ADD_PRODUCT_PRICE

    context.user_data["produto_preco"] = preco
    await update.message.reply_text(
        "🖼️ Envie a foto do produto.\n\nOu digite /semfoto"
    )
    return ADD_PRODUCT_PHOTO


async def receber_foto_produto(update, context):
    if update.message.photo:
        context.user_data["produto_foto"] = update.message.photo[-1].file_id
        await update.message.reply_text("🔑 Agora envie as keys, uma por linha.")
        return ADD_PRODUCT_KEYS
    return ADD_PRODUCT_PHOTO


async def semfoto(update, context):
    context.user_data["produto_foto"] = None
    await update.message.reply_text("🔑 Envie as keys, uma por linha.")
    return ADD_PRODUCT_KEYS


async def receber_keys_produto(update, context):
    keys = [
        linha.strip()
        for linha in update.message.text.splitlines()
        if linha.strip()
    ]

    if not keys:
        await update.message.reply_text("❌ Você precisa enviar pelo menos uma key.")
        return ADD_PRODUCT_KEYS

    dados = carregar()
    produto = {
        "id": dados["proximo_produto"],
        "nome": context.user_data["produto_nome"],
        "descricao": context.user_data["produto_descricao"],
        "preco": context.user_data["produto_preco"],
        "foto": context.user_data.get("produto_foto"),
        "keys": keys,
        "criado_em": agora()
    }

    dados["produtos"].append(produto)
    dados["proximo_produto"] += 1
    salvar(dados)

    registrar_log(update.effective_user.id, f"Criou produto {produto['nome']}")
    context.user_data.clear()

    await update.message.reply_text(
        f"✅ *PRODUTO CRIADO!*\n\n"
        f"🛍️ {produto['nome']}\n"
        f"💰 R$ {produto['preco']:.2f}\n"
        f"🔑 Keys: {len(keys)}",
        parse_mode="Markdown"
    )
    return ConversationHandler.END


# ============================================================
# LISTAR PRODUTOS ADMIN
# ============================================================

async def listar_produtos(update, context):
    query = update.callback_query
    await query.answer()

    if not tem_permissao(query.from_user.id, "gerenciar_produtos"):
        return

    dados = carregar()
    botoes = []
    for produto in dados["produtos"]:
        botoes.append([
            InlineKeyboardButton(
                f"📦 {produto['nome']} ({len(produto.get('keys', []))} keys)",
                callback_data=f"admin_produto:{produto['id']}"
            )
        ])
    botoes.append([InlineKeyboardButton("⬅️ Voltar", callback_data="gerenciar_produtos")])

    await query.edit_message_text(
        "📦 *PRODUTOS CADASTRADOS*",
        reply_markup=InlineKeyboardMarkup(botoes),
        parse_mode="Markdown"
    )


# ============================================================
# ADMIN PRODUTO
# ============================================================

async def admin_produto(update, context):
    query = update.callback_query
    await query.answer()

    if not tem_permissao(query.from_user.id, "gerenciar_produtos"):
        return

    produto_id = int(query.data.split(":")[1])
    dados = carregar()
    produto = encontrar_produto(dados, produto_id)

    if not produto:
        return

    await query.edit_message_text(
        f"📦 *{produto['nome']}*\n\n"
        f"📝 {produto['descricao']}\n\n"
        f"💰 R$ {produto['preco']:.2f}\n"
        f"🔑 Estoque: {len(produto.get('keys', []))}",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("🔑 Adicionar Keys", callback_data=f"addkeys:{produto_id}")],
            [InlineKeyboardButton("🗑️ Excluir", callback_data=f"excluir_produto:{produto_id}")],
            [InlineKeyboardButton("⬅️ Voltar", callback_data="listar_produtos")]
        ]),
        parse_mode="Markdown"
    )


# ============================================================
# ADICIONAR KEYS
# ============================================================

async def adicionar_keys(update, context):
    query = update.callback_query
    await query.answer()

    if not tem_permissao(query.from_user.id, "adicionar_keys"):
        return ConversationHandler.END

    produto_id = int(query.data.split(":")[1])
    context.user_data["addkeys_produto"] = produto_id
    await query.message.reply_text("🔑 Envie as novas keys, uma por linha.")
    return ADD_KEYS


async def receber_add_keys(update, context):
    keys = [
        x.strip()
        for x in update.message.text.splitlines()
        if x.strip()
    ]

    if not keys:
        await update.message.reply_text("❌ Nenhuma key válida.")
        return ADD_KEYS

    produto_id = context.user_data.get("addkeys_produto")
    dados = carregar()
    produto = encontrar_produto(dados, produto_id)

    if not produto:
        return ConversationHandler.END

    produto["keys"].extend(keys)
    salvar(dados)

    registrar_log(
        update.effective_user.id,
        f"Adicionou {len(keys)} keys ao produto {produto['nome']}"
    )
    context.user_data.clear()

    await update.message.reply_text(
        f"✅ {len(keys)} keys adicionadas!\n\n"
        f"📦 Estoque: {len(produto['keys'])}"
    )
    return ConversationHandler.END


# ============================================================
# EXCLUIR PRODUTO
# ============================================================

async def excluir_produto(update, context):
    query = update.callback_query
    await query.answer()

    if not tem_permissao(query.from_user.id, "gerenciar_produtos"):
        return

    produto_id = int(query.data.split(":")[1])
    dados = carregar()
    produto = encontrar_produto(dados, produto_id)

    if not produto:
        return

    dados["produtos"].remove(produto)
    salvar(dados)

    registrar_log(query.from_user.id, f"Excluiu produto {produto['nome']}")

    await query.edit_message_text(
        "✅ Produto excluído.",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("⬅️ Voltar", callback_data="listar_produtos")]
        ])
    )


# ============================================================
# PAGAMENTO
# ============================================================

async def pagamento(update, context):
    query = update.callback_query
    await query.answer()

    if not is_owner(query.from_user.id):
        return

    await query.edit_message_text(
        "💳 *CONFIGURAÇÃO DE PAGAMENTO*",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("💳 Método", callback_data="pag_metodo")],
            [InlineKeyboardButton("🔑 Dados", callback_data="pag_dados")],
            [InlineKeyboardButton("📝 Instruções", callback_data="pag_instrucoes")],
            [InlineKeyboardButton("⬅️ Voltar", callback_data="painel")]
        ]),
        parse_mode="Markdown"
    )


async def pag_metodo(update, context):
    query = update.callback_query
    await query.answer()
    await query.message.reply_text(
        "💳 Digite o método de pagamento.\n\nExemplo: PIX"
    )
    return PAYMENT_METHOD


async def receber_pag_metodo(update, context):
    dados = carregar()
    dados["pagamento"]["metodo"] = update.message.text
    salvar(dados)
    await update.message.reply_text("✅ Método atualizado.")
    return ConversationHandler.END


async def pag_dados(update, context):
    query = update.callback_query
    await query.answer()
    await query.message.reply_text("🔑 Digite os dados de pagamento.")
    return PAYMENT_DATA


async def receber_pag_dados(update, context):
    dados = carregar()
    dados["pagamento"]["dados"] = update.message.text
    salvar(dados)
    await update.message.reply_text("✅ Dados atualizados.")
    return ConversationHandler.END


async def pag_instrucoes(update, context):
    query = update.callback_query
    await query.answer()
    await query.message.reply_text("📝 Digite as instruções de pagamento.")
    return PAYMENT_INSTRUCTIONS


async def receber_pag_instrucoes(update, context):
    dados = carregar()
    dados["pagamento"]["instrucoes"] = update.message.text
    salvar(dados)
    await update.message.reply_text("✅ Instruções atualizadas.")
    return ConversationHandler.END


# ============================================================
# PERSONALIZAÇÃO
# ============================================================

async def personalizacao(update, context):
    query = update.callback_query
    await query.answer()

    if not is_owner(query.from_user.id):
        return

    await query.edit_message_text(
        "⚙️ *PERSONALIZAÇÃO*",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("🏪 Nome", callback_data="set_nome")],
            [InlineKeyboardButton("📝 Descrição", callback_data="set_descricao")],
            [InlineKeyboardButton("👋 Boas-vindas", callback_data="set_welcome")],
            [InlineKeyboardButton("💬 Suporte", callback_data="set_support")],
            [InlineKeyboardButton("📜 Termos", callback_data="set_terms")],
            [InlineKeyboardButton("📥 Como Baixar", callback_data="set_download")],
            [InlineKeyboardButton("⬅️ Voltar", callback_data="painel")]
        ]),
        parse_mode="Markdown"
    )


async def set_config(update, context, chave, mensagem, estado):
    query = update.callback_query
    await query.answer()

    if not is_owner(query.from_user.id):
        return ConversationHandler.END

    context.user_data["config_chave"] = chave
    await query.message.reply_text(mensagem)
    return estado


async def set_nome(update, context):
    return await set_config(update, context, "nome", "🏪 Digite o novo nome:", SET_STORE_NAME)


async def set_descricao(update, context):
    return await set_config(update, context, "descricao", "📝 Digite a nova descrição:", SET_STORE_DESCRIPTION)


async def set_welcome(update, context):
    return await set_config(update, context, "boas_vindas", "👋 Digite a nova mensagem:", SET_WELCOME)


async def set_support(update, context):
    return await set_config(update, context, "suporte", "💬 Digite o suporte:", SET_SUPPORT)


async def set_terms(update, context):
    return await set_config(update, context, "termos", "📜 Digite os termos:", SET_TERMS)


async def set_download(update, context):
    return await set_config(update, context, "download", "📥 Digite o conteúdo de Como Baixar:", SET_DOWNLOAD)


async def receber_config(update, context):
    chave = context.user_data.get("config_chave")
    if not chave:
        return ConversationHandler.END

    dados = carregar()
    dados["config"][chave] = update.message.text
    salvar(dados)
    context.user_data.pop("config_chave", None)
    await update.message.reply_text("✅ Configuração atualizada.")
    return ConversationHandler.END


# ============================================================
# EQUIPE
# ============================================================

async def equipe(update, context):
    query = update.callback_query
    await query.answer()

    if not is_owner(query.from_user.id):
        return

    dados = carregar()
    botoes = [
        [InlineKeyboardButton("➕ Adicionar membro", callback_data="add_team")]
    ]

    for membro in dados["equipe"]:
        botoes.append([
            InlineKeyboardButton(
                f"👤 {membro['nome']}",
                callback_data=f"membro:{membro['id']}"
            )
        ])

    botoes.append([InlineKeyboardButton("⬅️ Voltar", callback_data="painel")])

    await query.edit_message_text(
        "👥 *GERENCIAR EQUIPE*",
        reply_markup=InlineKeyboardMarkup(botoes),
        parse_mode="Markdown"
    )


async def add_team(update, context):
    query = update.callback_query
    await query.answer()

    if not is_owner(query.from_user.id):
        return ConversationHandler.END

    await query.message.reply_text("👤 Digite o ID numérico do Telegram:")
    return ADD_TEAM_ID


async def receber_team_id(update, context):
    try:
        user_id = int(update.message.text.strip())
    except ValueError:
        await update.message.reply_text("❌ ID inválido.")
        return ADD_TEAM_ID

    if user_id == OWNER_ID:
        await update.message.reply_text("❌ Esse usuário já é o dono.")
        return ConversationHandler.END

    context.user_data["team_id"] = user_id
    await update.message.reply_text("👤 Digite o nome do membro:")
    return ADD_TEAM_NAME


async def receber_team_name(update, context):
    dados = carregar()
    user_id = context.user_data["team_id"]

    for membro in dados["equipe"]:
        if membro["id"] == user_id:
            await update.message.reply_text("❌ Esse membro já existe.")
            return ConversationHandler.END

    membro = {
        "id": user_id,
        "nome": update.message.text,
        "cargo": "Admin",
        "permissoes": [
            "gerenciar_produtos",
            "adicionar_keys",
            "aprovar_pedidos"
        ]
    }

    dados["equipe"].append(membro)
    salvar(dados)

    registrar_log(OWNER_ID, f"Adicionou {membro['nome']} à equipe.")
    context.user_data.clear()

    await update.message.reply_text(
        "✅ *MEMBRO ADICIONADO!*\n\n"
        f"👤 {membro['nome']}\n"
        f"🆔 {membro['id']}",
        parse_mode="Markdown"
    )
    return ConversationHandler.END


# ============================================================
# LOGS
# ============================================================

async def logs(update, context):
    query = update.callback_query
    await query.answer()

    if not is_owner(query.from_user.id):
        return

    dados = carregar()
    lista = dados["logs"][-30:]

    if not lista:
        texto = "📜 Nenhum log."
    else:
        texto = "📜 *ÚLTIMAS AÇÕES*\n\n"
        for log in reversed(lista):
            texto += (
                f"🕐 {log['data']}\n"
                f"👤 {log['nome']}\n"
                f"📌 {log['acao']}\n\n"
            )

    await query.edit_message_text(
        texto,
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("⬅️ Voltar", callback_data="painel")]
        ]),
        parse_mode="Markdown"
    )


# ============================================================
# ROUTER DE CALLBACKS
# ============================================================

async def callback_router(update, context):
    data = update.callback_query.data

    if data == "produtos":
        await produtos(update, context)
    elif data.startswith("verproduto:"):
        await ver_produto(update, context)
    elif data.startswith("comprar:"):
        await comprar(update, context)
    elif data.startswith("enviar_comprovante:"):
        await enviar_comprovante(update, context)
    elif data.startswith("cancelar_pedido:"):
        await cancelar_pedido(update, context)
    elif data.startswith("ver_pedido_admin:"):
        await ver_pedido_admin(update, context)
    elif data.startswith("ver_comprovante:"):
        await ver_comprovante(update, context)
    elif data.startswith("aprovar:"):
        await aprovar_pedido(update, context)
    elif data.startswith("recusar:"):
        await recusar_pedido(update, context)
    elif data == "meus_pedidos":
        await meus_pedidos(update, context)
    elif data == "como_baixar":
        await como_baixar(update, context)
    elif data == "suporte":
        await suporte(update, context)
    elif data == "termos":
        await termos(update, context)
    elif data == "inicio":
        await inicio(update, context)
    elif data == "painel":
        await painel(update, context)
    elif data == "dashboard":
        await dashboard(update, context)
    elif data == "admin_pedidos":
        await admin_pedidos(update, context)
    elif data == "gerenciar_produtos":
        await gerenciar_produtos(update, context)
    elif data == "listar_produtos":
        await listar_produtos(update, context)
    elif data.startswith("admin_produto:"):
        await admin_produto(update, context)
    elif data.startswith("addkeys:"):
        await adicionar_keys(update, context)
    elif data.startswith("excluir_produto:"):
        await excluir_produto(update, context)
    elif data == "pagamento":
        await pagamento(update, context)
    elif data == "personalizacao":
        await personalizacao(update, context)
    elif data == "config_download":
        await personalizacao(update, context)
    elif data == "equipe":
        await equipe(update, context)
    elif data == "logs":
        await logs(update, context)


# ============================================================
# ERROS
# ============================================================

async def error_handler(update, context):
    print("ERRO:", context.error)


# ============================================================
# MAIN
# ============================================================

def main():
    if not BOT_TOKEN:
        print("❌ ERRO: Defina a variável de ambiente BOT_TOKEN.")
        print("   Exemplo: export BOT_TOKEN='seu_token_aqui'")
        return

    if OWNER_ID == 0:
        print("❌ ERRO: Defina a variável de ambiente OWNER_ID (seu ID numérico do Telegram).")
        return

    app = (
        Application
        .builder()
        .token(BOT_TOKEN)
        .build()
    )

    # ========================================================
    # CONVERSA PRODUTO
    # ========================================================
    conversa_produto = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(adicionar_produto, pattern=r"^adicionar_produto$")
        ],
        states={
            ADD_PRODUCT_NAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receber_nome_produto)
            ],
            ADD_PRODUCT_DESCRIPTION: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receber_desc_produto)
            ],
            ADD_PRODUCT_PRICE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receber_preco_produto)
            ],
            ADD_PRODUCT_PHOTO: [
                MessageHandler(filters.PHOTO, receber_foto_produto),
                CommandHandler("semfoto", semfoto)
            ],
            ADD_PRODUCT_KEYS: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receber_keys_produto)
            ]
        },
        fallbacks=[]
    )

    # ========================================================
    # CONVERSA KEYS
    # ========================================================
    conversa_keys = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(adicionar_keys, pattern=r"^addkeys:")
        ],
        states={
            ADD_KEYS: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receber_add_keys)
            ]
        },
        fallbacks=[]
    )

    # ========================================================
    # CONVERSA PAGAMENTO
    # ========================================================
    conversa_pagamento = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(pag_metodo, pattern=r"^pag_metodo$"),
            CallbackQueryHandler(pag_dados, pattern=r"^pag_dados$"),
            CallbackQueryHandler(pag_instrucoes, pattern=r"^pag_instrucoes$")
        ],
        states={
            PAYMENT_METHOD: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receber_pag_metodo)
            ],
            PAYMENT_DATA: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receber_pag_dados)
            ],
            PAYMENT_INSTRUCTIONS: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receber_pag_instrucoes)
            ]
        },
        fallbacks=[]
    )

    # ========================================================
    # CONVERSA PERSONALIZAÇÃO
    # ========================================================
    conversa_personalizacao = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(set_nome, pattern=r"^set_nome$"),
            CallbackQueryHandler(set_descricao, pattern=r"^set_descricao$"),
            CallbackQueryHandler(set_welcome, pattern=r"^set_welcome$"),
            CallbackQueryHandler(set_support, pattern=r"^set_support$"),
            CallbackQueryHandler(set_terms, pattern=r"^set_terms$"),
            CallbackQueryHandler(set_download, pattern=r"^set_download$")
        ],
        states={
            SET_STORE_NAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receber_config)
            ],
            SET_STORE_DESCRIPTION: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receber_config)
            ],
            SET_WELCOME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receber_config)
            ],
            SET_SUPPORT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receber_config)
            ],
            SET_TERMS: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receber_config)
            ],
            SET_DOWNLOAD: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receber_config)
            ]
        },
        fallbacks=[]
    )

    # ========================================================
    # CONVERSA EQUIPE
    # ========================================================
    conversa_equipe = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(add_team, pattern=r"^add_team$")
        ],
        states={
            ADD_TEAM_ID: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receber_team_id)
            ],
            ADD_TEAM_NAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, receber_team_name)
            ]
        },
        fallbacks=[]
    )

    # ========================================================
    # HANDLERS
    # ========================================================
    app.add_handler(CommandHandler("start", start))
    app.add_handler(conversa_produto)
    app.add_handler(conversa_keys)
    app.add_handler(conversa_pagamento)
    app.add_handler(conversa_personalizacao)
    app.add_handler(conversa_equipe)

    # Comprovantes
    app.add_handler(
        MessageHandler(filters.PHOTO | filters.Document.ALL, receber_comprovante)
    )

    # Callback geral
    app.add_handler(CallbackQueryHandler(callback_router))
    app.add_error_handler(error_handler)

    print("🤖 BOT INICIADO COM SUCESSO!")
    print("🛒 Sistema de vendas ativo.")
    print("💳 Sistema de aprovação de pagamentos ativo.")
    print("🔑 Entrega automática de keys ativa.")

    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
