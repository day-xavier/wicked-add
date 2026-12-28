from telegram.ext import (Application, CommandHandler, MessageHandler,
                         PicklePersistence, filters)

from config import TOKEN
from logs import registrar_uso
from handlers.usuario import start, adicao, recortar
from handlers.equipe import responder, aprovar, rejeitar, id_grupo
from handlers.colecao import (colecao_cmd, receber_carta, ver_lista,
                              remover_item, cancelar_colecao, enviar_colecao)

def main():

    privado = filters.ChatType.PRIVATE
    com_imagem = filters.PHOTO | filters.Document.IMAGE

    app = (Application.builder().token(TOKEN)
        .connect_timeout(30).read_timeout(30)
        .write_timeout(30).pool_timeout(30)
        .persistence(PicklePersistence(filepath="adicoes.pkl")).build())
    app.add_handler(MessageHandler(filters.UpdateType.MESSAGE, registrar_uso), group=-1)

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("adicao", start))     # sem imagem: mostra como usar
    app.add_handler(MessageHandler(
        filters.ChatType.PRIVATE & filters.CaptionRegex(r"^/adicao") &
        (filters.PHOTO | filters.Document.IMAGE), adicao))
    app.add_handler(CommandHandler("responder", responder))
    app.add_handler(CommandHandler("aprovar", aprovar))
    app.add_handler(CommandHandler("rejeitar", rejeitar))
    app.add_handler(CommandHandler("id_grupo", id_grupo))
    app.add_handler(CommandHandler("recortar", recortar))
    app.add_handler(MessageHandler(
        filters.ChatType.PRIVATE & filters.CaptionRegex(r"^/recortar") &
        (filters.PHOTO | filters.Document.IMAGE), recortar))
    app.add_handler(CommandHandler("colecao", colecao_cmd, filters=privado))
    app.add_handler(CommandHandler("lista", ver_lista, filters=privado))
    app.add_handler(CommandHandler("remover", remover_item, filters=privado))
    app.add_handler(CommandHandler("cancelar", cancelar_colecao, filters=privado))
    app.add_handler(CommandHandler("finalizar", enviar_colecao, filters=privado))
    app.add_handler(MessageHandler(privado & com_imagem, receber_carta))
    print("Bot de adições iniciado!")
    app.run_polling()

if __name__ == "__main__":
    main()