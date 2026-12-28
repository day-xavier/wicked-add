# logs.py
# Registra no log (journalctl) quem usou qual comando e onde, no mesmo formato do kittybot:
# [28/12/2026 03:06:21] | CMD: /aprovar 3790 | USER: Nome (@usuario) | ID: 123 | CHAT: Grupo (-100...) | TÓPICO: 71
from datetime import datetime, timedelta, timezone
from telegram import Update
from telegram.ext import ContextTypes

FUSO = timezone(timedelta(hours=-3))   # horário de Brasília
MAX_TEXTO = 200                        # corta textos muito longos no log


async def registrar_uso(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        m = update.effective_message
        user = update.effective_user
        chat = update.effective_chat
        if not m or not user or not chat:
            return

        texto = (m.text or m.caption or "").strip()
        if texto.startswith("/"):
            tipo = "CMD"
        elif m.photo or m.document:
            tipo = "IMG"          # imagem sem comando (ex: carta de uma coleção)
        else:
            return                # conversa comum, não registra

        texto = texto.replace("\n", " ")
        if len(texto) > MAX_TEXTO:
            texto = texto[:MAX_TEXTO] + "…"

        nome = user.full_name or "?"
        arroba = f" (@{user.username})" if user.username else ""

        if chat.type == "private":
            onde = f"PV ({chat.id})"
        else:
            onde = f"{chat.title} ({chat.id})"
            if getattr(m, "is_topic_message", False) and m.message_thread_id:
                onde += f" | TÓPICO: {m.message_thread_id}"

        agora = datetime.now(FUSO).strftime("%d/%m/%Y %H:%M:%S")
        print(f"[{agora}] | {tipo}: {texto or '(sem legenda)'} | USER: {nome}{arroba} | ID: {user.id} | CHAT: {onde}")
        print("-" * 60)
    except Exception as e:
        # o log nunca pode atrapalhar o bot
        print("Erro ao registrar uso:", e)
