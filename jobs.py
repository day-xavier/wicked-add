from telegram.ext import ContextTypes
from config import GRUPO, TOPICO_NOTIF, TEMPO_SEM_RESPOSTA


async def notificar_sem_resposta(context: ContextTypes.DEFAULT_TYPE):
    d = context.job.data
    try:
        await context.bot.send_message(
            GRUPO, message_thread_id=TOPICO_NOTIF,
            text=(f"⏰ PEDIDO AGUARDANDO\n\n📂 {d['nome_topico']}\n🆔 Tópico: {d['thread_id']}\n\n"
                  "Ainda não foi respondido nem finalizado."),
        )
    except Exception as e:
        print("Erro ao notificar:", e)


def reagendar_aviso(context, chave, nome_topico, thread_id):
    """Reinicia o contador de 'sem resposta' de um pedido (identificado pela chave, ex: p3)."""
    for job in context.job_queue.get_jobs_by_name(f"sem_resposta_{chave}"):
        job.schedule_removal()
    context.job_queue.run_once(
        notificar_sem_resposta, when=TEMPO_SEM_RESPOSTA,
        data={"thread_id": thread_id, "nome_topico": nome_topico, "chave": chave},
        name=f"sem_resposta_{chave}",
    )
