# handlers/colecao.py
# Envio de uma coleção inteira de uma vez:
#   /colecao nome da coleção, categoria   -> começa o rascunho
#   (a pessoa manda uma imagem por mensagem, com a legenda: nome, raridade, tag, créditos)
#   /lista  /remover N  /cancelar         -> conferir e ajustar o rascunho
#   /finalizar                            -> manda tudo pro grupo, como UM pedido
import asyncio
import html
import traceback
from telegram import Update, InputMediaPhoto, InputMediaDocument
from telegram.error import BadRequest, RetryAfter
from telegram.ext import ContextTypes
from config import (GRUPO, TOPICO_NOTIF, TEMPO_SEM_RESPOSTA,
                    RARIDADES, CATEGORIAS, MAX_CARTAS_COLECAO)
from services.imagens import verificar_proporcao
from services.pedidos import pedidos, mapa_msgs
from services.armazenamento import salvar_imagem, apagar_imagem
from handlers.usuario import obter_topico
from jobs import notificar_sem_resposta

CARTAS_POR_ADDCARTA = 10   # limite do /addcarta do kittybot
ENVIAR_TODAS_JUNTAS = True  # no fim, também manda as linhas juntas (até 10 por comando), pra quando estiver tudo certo


def campo(txt):
    """Tira vírgula e ; de um campo, porque o /addcarta usa eles como separadores."""
    return (txt or "").replace(";", " ").replace(",", " /").strip()


def interpretar_carta(legenda: str):
    """Legenda de cada carta da coleção: nome, raridade, tag, créditos (tag e créditos opcionais)."""
    campos = [c.strip() for c in legenda.split(",")]
    if len(campos) < 2 or not campos[0] or not campos[1]:
        return None, "Use a legenda: nome, raridade, tag, créditos (tag e créditos são opcionais)."
    nome, raridade = campos[0], campos[1].lower()
    if raridade not in RARIDADES:
        return None, f"Raridade inválida. Use: {', '.join(sorted(RARIDADES))}."
    tag = campos[2] or None if len(campos) > 2 else None
    creditos = ", ".join(campos[3:]).strip() or None if len(campos) > 3 else None
    return {"nome": nome, "raridade": raridade, "tag": tag, "creditos": creditos}, None


def resumo_rascunho(r):
    linhas = [f"🗂️ Coleção: {r['col']} ({r['categ']})", f"Cartas na lista: {len(r['cartas'])}", ""]
    for i, c in enumerate(r["cartas"], 1):
        extra = ""
        if c["tag"]:
            extra += f" | tag: {c['tag']}"
        if c["creditos"]:
            extra += f" | cr.: {c['creditos']}"
        linhas.append(f"{i}. {c['nome']} ({c['raridade']}){extra}")
    return "\n".join(linhas)


# /colecao nome da coleção, categoria
async def colecao_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    m = update.message
    texto = " ".join(context.args)
    if "," not in texto:
        await m.reply_text(
            "🗂️ Pra enviar uma coleção inteira:\n\n"
            "1) /colecao nome da coleção, categoria\n"
            "   Ex: /colecao Grand Theft Auto, Gamewand\n"
            f"   Categorias: {', '.join(c.capitalize() for c in sorted(CATEGORIAS))}\n\n"
            "2) Envie as cartas, UMA imagem por mensagem, com a legenda:\n"
            "   nome, raridade, tag, créditos\n"
            "   (tag e créditos são opcionais)\n"
            "   Ex: Jason Duval, lendaria, GTA VI\n\n"
            "3) Quando terminar: /finalizar\n\n"
            "Outros comandos: /lista (ver a lista), /remover N (tirar uma carta), /cancelar (descartar tudo)."
        )
        return

    col, categ = [t.strip() for t in texto.rsplit(",", 1)]
    if not col:
        await m.reply_text("❌ Faltou o nome da coleção.")
        return
    if categ.lower() not in CATEGORIAS:
        await m.reply_text(f"❌ Categoria inválida. Use: {', '.join(c.capitalize() for c in sorted(CATEGORIAS))}.")
        return

    atual = context.user_data.get("rascunho")
    if atual and atual["cartas"]:
        await m.reply_text(
            f"⚠️ Você já tem uma coleção em andamento: {atual['col']} ({len(atual['cartas'])} cartas).\n"
            "Use /finalizar pra enviar ou /cancelar pra descartar antes de começar outra."
        )
        return

    context.user_data["rascunho"] = {"col": col, "categ": categ.capitalize(), "cartas": []}
    await m.reply_text(
        f"🗂️ Coleção iniciada: {col} ({categ.capitalize()})\n\n"
        "Agora envie as cartas, uma imagem por mensagem (de preferência como ARQUIVO), com a legenda:\n"
        "nome, raridade, tag, créditos\n\n"
        "Quando terminar, mande /finalizar."
    )


# imagem enviada enquanto há um rascunho aberto
async def receber_carta(update: Update, context: ContextTypes.DEFAULT_TYPE):
    m = update.message
    r = context.user_data.get("rascunho")
    if not r:
        await m.reply_text(
            "📌 Pra pedir UMA carta, envie a imagem com a legenda /adicao ...\n"
            "Pra enviar uma coleção inteira, comece com /colecao nome da coleção, categoria"
        )
        return

    if len(r["cartas"]) >= MAX_CARTAS_COLECAO:
        await m.reply_text(f"❌ Limite de {MAX_CARTAS_COLECAO} cartas por coleção. Use /finalizar e comece outra.")
        return

    carta, erro = interpretar_carta(m.caption or "")
    if erro:
        await m.reply_text(f"❌ {erro}")
        return

    eh_foto = bool(m.photo)
    file_id = m.photo[-1].file_id if eh_foto else m.document.file_id

    try:
        proporcao_ok, larg, alt = await verificar_proporcao(m, context.bot)
    except Exception as e:
        print("ERRO AO LER IMAGEM (coleção):", e)
        await m.reply_text("❌ Não consegui verificar as dimensões da imagem. Envie um arquivo JPG ou PNG válido.")
        return

    if not proporcao_ok:
        await m.reply_text(
            f"❌ Imagem fora da proporção 3:4 (enviada: {larg}x{alt}px).\n"
            "Use /recortar pra ajustar no centro, ou recorte manualmente, e envie de novo."
        )
        return

    try:
        url = await salvar_imagem(context.bot, file_id)
    except Exception as e:
        print("ERRO AO SALVAR IMAGEM (coleção):", e)
        await m.reply_text("❌ Não consegui salvar a imagem. Tente de novo em instantes.")
        return

    carta.update({"url": url, "file_id": file_id, "eh_foto": eh_foto})
    r["cartas"].append(carta)
    await m.reply_text(
        f"✅ #{len(r['cartas'])} {carta['nome']} ({carta['raridade']}) adicionada.\n"
        "Envie a próxima, ou /finalizar quando terminar."
    )


async def ver_lista(update: Update, context: ContextTypes.DEFAULT_TYPE):
    m = update.message
    r = context.user_data.get("rascunho")
    if not r:
        await m.reply_text("Você não tem nenhuma coleção em andamento. Comece com /colecao nome da coleção, categoria")
        return
    if not r["cartas"]:
        await m.reply_text(f"🗂️ Coleção: {r['col']} ({r['categ']})\nAinda não tem nenhuma carta. Envie as imagens com a legenda.")
        return
    await m.reply_text(resumo_rascunho(r))


async def remover_item(update: Update, context: ContextTypes.DEFAULT_TYPE):
    m = update.message
    r = context.user_data.get("rascunho")
    if not r or not r["cartas"]:
        await m.reply_text("Não há cartas na sua lista.")
        return
    if not context.args or not context.args[0].isdigit():
        await m.reply_text("Use: /remover N (o número da carta na /lista)")
        return
    i = int(context.args[0])
    if not 1 <= i <= len(r["cartas"]):
        await m.reply_text(f"❌ Escolha um número de 1 a {len(r['cartas'])}.")
        return
    carta = r["cartas"].pop(i - 1)
    apagar_imagem(carta["url"])
    await m.reply_text(f"🗑️ {carta['nome']} removida. Restam {len(r['cartas'])} cartas na lista.")


async def cancelar_colecao(update: Update, context: ContextTypes.DEFAULT_TYPE):
    m = update.message
    r = context.user_data.pop("rascunho", None)
    if not r:
        await m.reply_text("Você não tem nenhuma coleção em andamento.")
        return
    for c in r["cartas"]:
        apagar_imagem(c["url"])
    await m.reply_text(f"🗑️ Coleção {r['col']} descartada ({len(r['cartas'])} cartas).")


async def com_retry(func, *args, **kwargs):
    """Se o Telegram mandar esperar (limite de mensagens por minuto), espera e tenta de novo."""
    for _ in range(3):
        try:
            return await func(*args, **kwargs)
        except RetryAfter as e:
            await asyncio.sleep(e.retry_after + 1)
    return await func(*args, **kwargs)


def linha_addcarta(c, r):
    """Os 7 campos que o /addcarta do kittybot espera, de uma carta."""
    return ",".join([campo(c["nome"]), c["raridade"], campo(r["col"]), r["categ"],
                     campo(c["tag"]), c["url"], campo(c["creditos"])])


async def enviar_linha(context, thread_id, texto, reply_id):
    """Manda uma mensagem no tópico respondendo à imagem da carta (se não der, manda sem responder)."""
    kw = dict(message_thread_id=thread_id, parse_mode="HTML", text=texto)
    try:
        return await com_retry(context.bot.send_message, GRUPO, reply_to_message_id=reply_id, **kw)
    except BadRequest:
        return await com_retry(context.bot.send_message, GRUPO, **kw)


def blocos_midia(cartas):
    """Álbuns do Telegram: até 10 itens, e não dá pra misturar foto com documento."""
    for eh_foto in (True, False):
        grupo = [c for c in cartas if c["eh_foto"] == eh_foto]
        for i in range(0, len(grupo), 10):
            yield eh_foto, grupo[i:i + 10]


async def enviar_longo(context, thread_id, texto):
    """Manda um texto grande em pedaços (limite do Telegram: 4096 caracteres)."""
    enviados = []
    while texto:
        if len(texto) <= 3900:
            pedaco, texto = texto, ""
        else:
            pos = texto.rfind("\n", 0, 3900)
            pedaco, texto = texto[:pos], texto[pos + 1:]
        enviados.append(await context.bot.send_message(GRUPO, message_thread_id=thread_id, text=pedaco))
    return enviados


# /finalizar: manda a coleção pro grupo como UM pedido
async def enviar_colecao(update: Update, context: ContextTypes.DEFAULT_TYPE):
    m = update.message
    user = update.effective_user
    r = context.user_data.get("rascunho")
    if not r or not r["cartas"]:
        await m.reply_text("❌ Você não tem nenhuma coleção com cartas. Comece com /colecao nome da coleção, categoria")
        return

    cartas = r["cartas"]
    for i, c in enumerate(cartas, 1):
        c["idx"] = i

    n = context.bot_data["contador"] = context.bot_data.get("contador", 0) + 1
    chave = f"p{n}"
    titulo = f"Coleção #{n} - {r['col']} ({len(cartas)} cartas)"[:128]

    if len(cartas) > 10:
        await m.reply_text(f"⏳ Enviando {len(cartas)} cartas pra equipe, pode levar um pouco...")

    try:
        thread_id = await obter_topico(context, user)

        pedidos(context)[chave] = {
            "usuario_id": user.id, "nome_topico": titulo, "thread_id": thread_id,
            "numero": n, "status": "aberto", "tipo": "colecao",
            "nome": f"Coleção {r['col']}", "col": r["col"], "categ": r["categ"],
            "cartas": cartas,
        }

        # 1) cabeçalho + lista
        cabecalho = (
            f"🗂️ NOVA COLEÇÃO #{n}\n\n"
            f"👤 {user.first_name} (@{user.username or 'sem username'}) | 🆔 {user.id}\n\n"
            f"Coleção: {r['col']}\nCategoria: {r['categ']}\nCartas: {len(cartas)}\n\n"
            + resumo_rascunho(r).split("\n\n", 1)[1]
        )
        for msg in await enviar_longo(context, thread_id, cabecalho):
            mapa_msgs(context)[msg.message_id] = chave

        # 2) as imagens, em álbuns
        id_midia = {}   # número da carta -> mensagem da imagem no grupo
        for eh_foto, bloco in blocos_midia(cartas):
            legendas = [f"{c['idx']}. {c['nome']} ({c['raridade']})" for c in bloco]
            if len(bloco) == 1:
                enviar = context.bot.send_photo if eh_foto else context.bot.send_document
                msgs = [await enviar(GRUPO, bloco[0]["file_id"],
                                     message_thread_id=thread_id, caption=legendas[0])]
            else:
                cls = InputMediaPhoto if eh_foto else InputMediaDocument
                midia = [cls(c["file_id"], caption=leg) for c, leg in zip(bloco, legendas)]
                msgs = await context.bot.send_media_group(GRUPO, midia, message_thread_id=thread_id)
            for msg in msgs:
                mapa_msgs(context)[msg.message_id] = chave
            for c, msg in zip(bloco, msgs):
                id_midia[c["idx"]] = msg.message_id

        # 3) UMA mensagem /addcarta por carta, respondendo à imagem dela
        for c in cartas:
            texto = (f"{c['idx']}. {html.escape(c['nome'])} ({c['raridade']})\n"
                     f"<code>{html.escape('/addcarta ' + linha_addcarta(c, r))}</code>")
            msg = await enviar_linha(context, thread_id, texto, id_midia.get(c["idx"]))
            mapa_msgs(context)[msg.message_id] = chave
            await asyncio.sleep(0.3)

        # 4) (opcional) todas de uma vez, pra quando estiver tudo certo
        if ENVIAR_TODAS_JUNTAS and len(cartas) > 1:
            linhas = [linha_addcarta(c, r) for c in cartas]
            for i in range(0, len(linhas), CARTAS_POR_ADDCARTA):
                fim_bloco = min(i + CARTAS_POR_ADDCARTA, len(linhas))
                texto = (f"📦 Todas de uma vez, cartas {i + 1} a {fim_bloco} "
                         "(só use se estiver tudo certo; senão cadastre uma por uma):\n"
                         f"<code>{html.escape('/addcarta ' + '; '.join(linhas[i:fim_bloco]))}</code>")
                msg = await enviar_linha(context, thread_id, texto, None)
                mapa_msgs(context)[msg.message_id] = chave
                await asyncio.sleep(0.3)

    except Exception as e:
        print("ERRO AO ENVIAR COLEÇÃO:", e)
        traceback.print_exc()
        pedidos(context).pop(chave, None)   # o rascunho continua salvo pra você tentar de novo
        await m.reply_text("❌ Não consegui enviar sua coleção agora. Sua lista continua salva, tente /finalizar de novo em instantes.")
        return

    # a partir daqui as cartas já estão no grupo: o pedido vale mesmo se um aviso falhar
    context.user_data.pop("rascunho", None)   # as imagens ficam no servidor

    try:
        msg = await context.bot.send_message(
            GRUPO, message_thread_id=thread_id,
            text=("Depois de cadastrar, use /aprovar [ids das cartas] ou /rejeitar [motivo], "
                  "respondendo a qualquer mensagem desta coleção."),
        )
        mapa_msgs(context)[msg.message_id] = chave

        await context.bot.send_message(
            GRUPO, message_thread_id=TOPICO_NOTIF,
            text=f"🔔 NOVA COLEÇÃO\n\n📂 {titulo}\n👤 {user.first_name}",
        )

        context.job_queue.run_once(
            notificar_sem_resposta, when=TEMPO_SEM_RESPOSTA,
            data={"thread_id": thread_id, "nome_topico": titulo, "chave": chave},
            name=f"sem_resposta_{chave}",
        )
    except Exception as e:
        print("ERRO NOS AVISOS DA COLEÇÃO:", e)
        traceback.print_exc()

    await m.reply_text(
        f"✅ Coleção #{n} recebida! {len(cartas)} cartas enviadas pra equipe.\n"
        "Se precisarem de algo, você recebe aqui.\n"
        "Pra falar com a equipe: /responder sua mensagem"
    )