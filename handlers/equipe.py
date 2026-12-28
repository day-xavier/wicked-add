# handlers/equipe.py
from telegram import Update
from telegram.ext import ContextTypes
from config import GRUPO, is_staff
from services.pedidos import pedidos, topicos, achar_pedido
from jobs import reagendar_aviso


# /responder (mod no tópico da pessoa OU usuário no privado)
async def responder(update: Update, context: ContextTypes.DEFAULT_TYPE):
    m = update.message
    texto = " ".join(context.args)
    if not texto:
        await m.reply_text("Use: /responder sua mensagem")
        return

    # moderador, dentro do tópico de uma pessoa (só staff)
    if update.effective_chat.id == GRUPO and m.message_thread_id is not None:
        if not is_staff(update.effective_user.id):
            await m.reply_text("❌ Você não tem permissão para usar este comando.")
            return

        thread_id = m.message_thread_id
        usuario_id = next((u for u, t in topicos(context).items() if t == thread_id), None)
        if not usuario_id:
            await m.reply_text("❌ Não encontrei o usuário deste tópico.")
            return

        await context.bot.send_message(
            usuario_id,
            f"💬 RESPOSTA DA EQUIPE\n\n{texto}\n\nPra responder: /responder sua mensagem",
        )

        # reinicia o contador de 'sem resposta' dos pedidos abertos deste tópico
        for p in pedidos(context).values():
            if p.get("thread_id") == thread_id and p["status"] == "aberto":
                reagendar_aviso(context, f"p{p['numero']}", p["nome_topico"], thread_id)

        await m.reply_text("✅ Enviado ao usuário. Contador reiniciado.")
        return

    # usuário, no privado: a mensagem vai pro tópico dele (liberado pra todos)
    if update.effective_chat.id > 0:
        thread_id = topicos(context).get(update.effective_user.id)
        if not thread_id:
            await m.reply_text("❌ Você ainda não tem nenhum pedido.")
            return
        await context.bot.send_message(
            GRUPO, message_thread_id=thread_id, text=f"👤 RESPOSTA DO USUÁRIO\n\n{texto}")
        await m.reply_text("✅ Enviado à equipe.")
        return

    await m.reply_text("❌ Use /responder dentro do tópico de um usuário ou no privado do bot.")


# /aprovar [id da carta]  e  /rejeitar [motivo]  (dentro do tópico da pessoa)
async def finalizar(update: Update, context: ContextTypes.DEFAULT_TYPE, status: str):
    m = update.message
    if update.effective_chat.id != GRUPO or m.message_thread_id is None:
        await m.reply_text("Use este comando dentro do tópico de um pedido.")
        return

    p, erro = achar_pedido(context, m)
    if erro:
        await m.reply_text(f"⚠️ {erro}")
        return
    if p["status"] != "aberto":
        await m.reply_text("⚠️ Este pedido já foi finalizado.")
        return

    chave = f"p{p['numero']}"
    extra = " ".join(context.args)
    if status == "aprovado":
        msg = f"✅ Seu pedido #{p['numero']} ({p['nome']}) foi aprovado!"
        if extra:
            msg += f"\nID da carta: {extra}"
    else:
        msg = f"❌ Seu pedido #{p['numero']} ({p['nome']}) foi rejeitado."
        if extra:
            msg += f"\nMotivo: {extra}"

    p["status"] = status
    for job in context.job_queue.get_jobs_by_name(f"sem_resposta_{chave}"):
        job.schedule_removal()

    try:
        await context.bot.send_message(p["usuario_id"], msg)
    except Exception as e:
        await m.reply_text("⚠️ Não consegui avisar o usuário (ele pode ter bloqueado o bot).")
        print("Erro ao avisar usuário:", e)

    # o tópico é da pessoa: não fecha, não renomeia e não exclui
    emoji = "✅" if status == "aprovado" else "❌"
    await m.reply_text(f"{emoji} Pedido #{p['numero']} ({p['nome']}) {status}.")


async def aprovar(update, context):
    if not is_staff(update.effective_user.id):
        await update.message.reply_text("❌ Você não tem permissão para usar este comando.")
        return
    await finalizar(update, context, "aprovado")


async def rejeitar(update, context):
    if not is_staff(update.effective_user.id):
        await update.message.reply_text("❌ Você não tem permissão para usar este comando.")
        return
    await finalizar(update, context, "rejeitado")


async def id_grupo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_staff(update.effective_user.id):
        await update.message.reply_text("❌ Você não tem permissão para usar este comando.")
        return
    await update.message.reply_text(
        f"ID do grupo: {update.effective_chat.id}\nID do tópico: {update.message.message_thread_id}")