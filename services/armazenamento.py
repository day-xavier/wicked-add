import io
import uuid
from pathlib import Path
from PIL import Image
from config import PASTA_IMAGENS, URL_BASE_IMAGENS


async def salvar_imagem(bot, file_id: str) -> str:
    arquivo_tg = await bot.get_file(file_id)
    buffer = io.BytesIO()
    await arquivo_tg.download_to_memory(out=buffer)
    buffer.seek(0)
    nome = f"{uuid.uuid4().hex}.jpg"
    with Image.open(buffer) as img:
        img.convert("RGB").save(Path(PASTA_IMAGENS) / nome, format="JPEG", quality=92)
    return f"{URL_BASE_IMAGENS.rstrip('/')}/{nome}"

def apagar_imagem(url: str):
    try:
        (Path(PASTA_IMAGENS) / url.rsplit("/", 1)[-1]).unlink(missing_ok=True)
    except Exception as e:
        print("Erro ao apagar imagem:", e)