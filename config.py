import os
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("BOT_TOKEN")
GRUPO = int(os.getenv("GRUPO_ADICOES"))
TOPICO_NOTIF = int(os.getenv("TOPICO_NOTIFICACOES"))
if not TOKEN:
    raise ValueError("❌ BOT_TOKEN não configurado em .env")

RARIDADES = {"rara", "lendaria"}
CATEGORIAS = {"musiwand", "animawand", "cinewand", "gamewand", "multiwand"}
TEMPO_SEM_RESPOSTA = 3600                   # 1 hora
TEMPO_DELETAR = 86400                       # 24 horas depois de fechar
PROPORCAO_ALVO = 3 / 4                      # 0.75 (padrão 3:4 vertical)
TOLERANCIA = 0.02                           # 2% de margem para variações de pixels
TAMANHO_CARTA = (600, 800)                  # Resolução 3:4 gerada pelo /recortar
MAX_CARTAS_COLECAO = 50                     # maximo de cartas por pedido de col

USO = (
    "📌 Envie a imagem da carta juntamente com esta legenda:\n\n"
    "/adicao nome, raridade, coleção, categoria, tag, créditos\n\n"
    "Tag e créditos são opcionais (deixe vazio se não tiver).\n"
    "Exemplo: /adicao Batman, lendaria, DC Comics, animawand, Liga da Justiça\n\n"
    "✂️ Imagem fora da proporção 3:4? Envie a foto com a legenda /recortar "
    "(ou responda a uma foto com /recortar) para cortar automaticamente no centro!"
)

PASTA_IMAGENS = os.getenv("PASTA_IMAGENS")
URL_BASE_IMAGENS = os.getenv("URL_BASE_IMAGENS")

# IDs 
OWNER_ID = [ 
            5698420669,  # littlpotion
            6940902617   # cadukdy
]

ADMINS = [
    5188178995, # heonardol, Developer
    1489350052, # nightwingis, Developer
    1280965594, # redduinc, Playwand
    8487812753, # miecherie, Geekwand
    5746035920, # springirly, CineWand
    5618381430, # levinzz11, University
    9265628546, # cinerzria, Multiwand
    7565745656 # vmpirodemadureira, Musiwand
]

STAFF_IDS = ADMINS + OWNER_ID

def is_owner(tid: int) -> bool:
    return tid in OWNER_ID

def is_staff(tid: int) -> bool:
    return tid in STAFF_IDS