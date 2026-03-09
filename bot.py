import json
import logging
import os
import unicodedata
from pathlib import Path

from dotenv import load_dotenv
from telethon import TelegramClient, events

load_dotenv()

API_ID = int(os.getenv("TELEGRAM_API_ID", "0"))
API_HASH = os.getenv("TELEGRAM_API_HASH", "")
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
OWNER_ID = int(os.getenv("TELEGRAM_OWNER_ID", "0"))
DATA_FILE = Path(__file__).parent / "data.json"
SESSION_FILE = Path(__file__).parent / "caco_session"

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# Cliente userbot (sua conta) - monitora canais
userbot = TelegramClient(str(SESSION_FILE), API_ID, API_HASH)

# Cliente bot (para enviar notificações e receber comandos)
bot = TelegramClient("bot_session", API_ID, API_HASH)


# --- Persistência -----------------------------------------------------------

def load_data() -> dict:
    if not DATA_FILE.exists():
        default = {"allowed_users": [OWNER_ID], "pending_requests": [], "users": {}}
        save_data(default)
        return default
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        d = json.load(f)
    if "pending_requests" not in d:
        d["pending_requests"] = []
    return d


def save_data(data: dict) -> None:
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


data = load_data()


def get_user_keywords(user_id: int) -> list[dict]:
    return data["users"].get(str(user_id), [])


def set_user_keywords(user_id: int, kw_list: list[dict]) -> None:
    data["users"][str(user_id)] = kw_list
    save_data(data)


def is_allowed(user_id: int) -> bool:
    return user_id in data["allowed_users"]


def next_id(user_id: int) -> int:
    kws = get_user_keywords(user_id)
    if not kws:
        return 1
    return max(k["id"] for k in kws) + 1


# --- Helpers -----------------------------------------------------------------

def remove_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.category(c).startswith("M"))


def parse_filter(raw: str) -> list[str]:
    return [t.strip() for t in raw.split("+") if t.strip()]


def matches_filter(text: str, terms: list[str]) -> bool:
    normalized = remove_accents(text).lower()
    return all(remove_accents(t).lower() in normalized for t in terms)


def build_link(chat, message_id: int) -> str:
    if hasattr(chat, "username") and chat.username:
        return f"https://t.me/{chat.username}/{message_id}"
    clean_id = str(chat.id)
    if clean_id.startswith("-100"):
        clean_id = clean_id[4:]
    return f"https://t.me/c/{clean_id}/{message_id}"


# --- Userbot: Monitoramento de canais ---------------------------------------

@userbot.on(events.NewMessage)
async def monitor(event):
    if event.is_private:
        return
    if not event.text:
        return

    text = event.text
    chat = await event.get_chat()
    chat_title = getattr(chat, "title", "Canal desconhecido")
    link = build_link(chat, event.id)
    truncated = text[:500] + ("..." if len(text) > 500 else "")

    # Verifica filtros de todos os usuários autorizados
    for user_id_str, kw_list in data["users"].items():
        user_id = int(user_id_str)
        for kw in kw_list:
            if matches_filter(text, kw["terms"]):
                notification = (
                    f"🔔 Match: \"{kw['raw']}\"\n"
                    f"📢 Canal: {chat_title}\n"
                    f"💬 {truncated}\n"
                    f"🔗 {link}"
                )
                try:
                    await bot.send_message(user_id, notification)
                except Exception as e:
                    logger.error("Erro ao notificar %s: %s", user_id, e)
                break  # Uma notificação por mensagem por usuário


# --- Bot: Comandos de admin (só owner) --------------------------------------

@bot.on(events.NewMessage(pattern=r"^/allow\s+(\d+)", func=lambda e: e.is_private))
async def cmd_allow(event):
    if event.sender_id != OWNER_ID:
        return

    new_id = int(event.pattern_match.group(1))
    if new_id in data["allowed_users"]:
        await event.reply(f"Usuário `{new_id}` já está autorizado.")
        return

    data["allowed_users"].append(new_id)
    save_data(data)
    await event.reply(f"✅ Usuário `{new_id}` autorizado!")


@bot.on(events.NewMessage(pattern=r"^/deny\s+(\d+)", func=lambda e: e.is_private))
async def cmd_deny(event):
    if event.sender_id != OWNER_ID:
        return

    rm_id = int(event.pattern_match.group(1))
    if rm_id == OWNER_ID:
        await event.reply("Você não pode remover a si mesmo.")
        return
    if rm_id not in data["allowed_users"]:
        await event.reply(f"Usuário `{rm_id}` não está na lista.")
        return

    data["allowed_users"].remove(rm_id)
    # Remove filtros do usuário também
    data["users"].pop(str(rm_id), None)
    save_data(data)
    await event.reply(f"✅ Usuário `{rm_id}` removido e filtros apagados.")


@bot.on(events.NewMessage(pattern=r"^/users$", func=lambda e: e.is_private))
async def cmd_users(event):
    if event.sender_id != OWNER_ID:
        return

    if not data["allowed_users"]:
        await event.reply("Nenhum usuário autorizado.")
        return

    lines = []
    for uid in data["allowed_users"]:
        qty = len(get_user_keywords(uid))
        owner_tag = " (owner)" if uid == OWNER_ID else ""
        lines.append(f"• `{uid}`{owner_tag} — {qty} filtros")

    await event.reply("👥 Usuários autorizados:\n" + "\n".join(lines))


# --- Bot: Comandos de filtros (todos os autorizados) -------------------------

@bot.on(events.NewMessage(pattern=r"^/add\s+(.+)", func=lambda e: e.is_private))
async def cmd_add(event):
    if not is_allowed(event.sender_id):
        await event.reply("⛔ Você não tem permissão. Use /solicitar <seu nome> para pedir acesso.")
        return

    raw = event.pattern_match.group(1).strip()
    terms = parse_filter(raw)
    if not terms:
        await event.reply("Filtro inválido. Tente novamente.")
        return

    kws = get_user_keywords(event.sender_id)
    for k in kws:
        if k["terms"] == terms:
            await event.reply(f"Filtro \"{raw}\" já existe.")
            return

    entry = {"id": next_id(event.sender_id), "terms": terms, "raw": raw}
    kws.append(entry)
    set_user_keywords(event.sender_id, kws)
    await event.reply(f"✅ Filtro adicionado: \"{raw}\"")


@bot.on(events.NewMessage(pattern=r"^/remove\s+(.+)", func=lambda e: e.is_private))
async def cmd_remove(event):
    if not is_allowed(event.sender_id):
        await event.reply("⛔ Você não tem permissão. Use /solicitar <seu nome> para pedir acesso.")
        return

    raw = event.pattern_match.group(1).strip()
    terms = parse_filter(raw)
    kws = get_user_keywords(event.sender_id)

    for i, k in enumerate(kws):
        if k["terms"] == terms:
            kws.pop(i)
            set_user_keywords(event.sender_id, kws)
            await event.reply(f"✅ Filtro removido: \"{raw}\"")
            return

    await event.reply(f"Filtro \"{raw}\" não encontrado.")


@bot.on(events.NewMessage(pattern=r"^/list$", func=lambda e: e.is_private))
async def cmd_list(event):
    if not is_allowed(event.sender_id):
        await event.reply("⛔ Você não tem permissão. Use /solicitar <seu nome> para pedir acesso.")
        return

    kws = get_user_keywords(event.sender_id)
    if not kws:
        await event.reply("Nenhum filtro cadastrado. Use /add para adicionar.")
        return

    lines = [f"{i+1}. {k['raw']}" for i, k in enumerate(kws)]
    await event.reply("📋 Seus filtros ativos:\n" + "\n".join(lines))


@bot.on(events.NewMessage(pattern=r"^/solicitar\s+(.+)", func=lambda e: e.is_private))
async def cmd_solicitar(event):
    user_id = event.sender_id
    if is_allowed(user_id):
        await event.reply("Você já está autorizado! Use /help para ver os comandos.")
        return

    # Checa se já tem solicitação pendente
    for req in data["pending_requests"]:
        if req["id"] == user_id:
            await event.reply("⏳ Sua solicitação já foi enviada. Aguarde a aprovação do admin.")
            return

    nome = event.pattern_match.group(1).strip()
    if not nome:
        await event.reply("Uso: /solicitar <seu nome>\nExemplo: /solicitar João Silva")
        return

    data["pending_requests"].append({"id": user_id, "nome": nome})
    save_data(data)

    # Notifica o owner
    try:
        await bot.send_message(
            OWNER_ID,
            f"📩 Nova solicitação de acesso!\n\n"
            f"👤 Nome: {nome}\n"
            f"🆔 ID: `{user_id}`\n\n"
            f"Para aprovar: `/approve {user_id}`\n"
            f"Para recusar: `/reject {user_id}`"
        )
    except Exception as e:
        logger.error("Erro ao notificar owner sobre solicitação: %s", e)

    await event.reply("✅ Solicitação enviada! Você será notificado quando o admin aprovar.")


@bot.on(events.NewMessage(pattern=r"^/approve\s+(\d+)", func=lambda e: e.is_private))
async def cmd_approve(event):
    if event.sender_id != OWNER_ID:
        return

    user_id = int(event.pattern_match.group(1))

    # Busca na lista de pendentes
    req = None
    for i, r in enumerate(data["pending_requests"]):
        if r["id"] == user_id:
            req = data["pending_requests"].pop(i)
            break

    if user_id in data["allowed_users"]:
        await event.reply(f"Usuário `{user_id}` já está autorizado.")
        return

    data["allowed_users"].append(user_id)
    save_data(data)

    nome = req["nome"] if req else "Desconhecido"
    await event.reply(f"✅ {nome} (`{user_id}`) aprovado!")

    # Notifica o usuário
    try:
        await bot.send_message(
            user_id,
            "🎉 Sua solicitação foi aprovada! Use /help para ver os comandos."
        )
    except Exception as e:
        logger.error("Erro ao notificar usuário aprovado: %s", e)


@bot.on(events.NewMessage(pattern=r"^/reject\s+(\d+)", func=lambda e: e.is_private))
async def cmd_reject(event):
    if event.sender_id != OWNER_ID:
        return

    user_id = int(event.pattern_match.group(1))

    req = None
    for i, r in enumerate(data["pending_requests"]):
        if r["id"] == user_id:
            req = data["pending_requests"].pop(i)
            break

    save_data(data)

    nome = req["nome"] if req else "Desconhecido"
    await event.reply(f"❌ Solicitação de {nome} (`{user_id}`) recusada.")

    try:
        await bot.send_message(user_id, "❌ Sua solicitação de acesso foi recusada.")
    except Exception as e:
        logger.error("Erro ao notificar usuário rejeitado: %s", e)


@bot.on(events.NewMessage(pattern=r"^/(help|start)$", func=lambda e: e.is_private))
async def cmd_help(event):
    if not is_allowed(event.sender_id):
        await event.reply(
            "🤖 **Caco - Bot de Monitoramento**\n\n"
            "Para usar o bot, solicite acesso:\n"
            "/solicitar `<seu nome>` - Solicita acesso ao admin\n\n"
            "Exemplo: `/solicitar João Silva`"
        )
        return

    text = (
        "🤖 **Caco - Bot de Monitoramento**\n\n"
        "Monitoro canais e te notifico quando "
        "uma mensagem bater com seus filtros.\n\n"
        "**Comandos:**\n"
        "/add `<filtro>` - Adiciona um filtro\n"
        "/remove `<filtro>` - Remove um filtro\n"
        "/list - Lista seus filtros ativos\n"
        "/help - Mostra esta ajuda\n\n"
        "**Exemplos:**\n"
        "`/add rtx 4060` - busca \"rtx 4060\"\n"
        "`/add cupom + amazon` - busca \"cupom\" E \"amazon\"\n"
        "`/remove cupom + amazon` - remove o filtro\n"
    )

    if event.sender_id == OWNER_ID:
        text += (
            "\n**Comandos de admin:**\n"
            "/allow `<id>` - Autoriza direto\n"
            "/approve `<id>` - Aprova solicitação\n"
            "/reject `<id>` - Recusa solicitação\n"
            "/deny `<id>` - Remove um usuário\n"
            "/users - Lista usuários autorizados"
        )

    await event.reply(text)


# --- Main --------------------------------------------------------------------

async def main():
    logger.info("Iniciando Caco...")

    await userbot.start()
    me = await userbot.get_me()
    logger.info("Userbot conectado como: %s", me.first_name)

    await bot.start(bot_token=BOT_TOKEN)
    bot_me = await bot.get_me()
    logger.info("Bot conectado como: @%s", bot_me.username)

    logger.info("Caco está rodando! Monitorando canais...")

    await userbot.run_until_disconnected()


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
