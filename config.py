# config.py
# ⚠️ IMPORTANTE: Este é o template padrão com valores de exemplo.
# Para usar o bot, edite config.example.py com seus dados reais.
# config.example.py é ignorado pelo Git para proteger dados sensíveis.

# ====================================
# 🔥 ROUND-ROBIN 3x3 (Source → Target)
# ====================================
# Formato: (Source Group, Target Group, Descrição)
import os


CHANNEL_PAIRS = [ 
    ("Tech Deals 🎯 [01]", "TikTok", "Teste de Funcionalidades"),
    ("Home Deals [12]", "TikTok", "Teste de Funcionalidades"),
    ("Rafa Shop", "TikTok", "Teste de Funcionalidades"),
    ("Parfum Deals 👔 [11]", "TikTok", "Teste de Funcionalidades"),
    ("Guerra Deals Fit [112]", "TikTok", "Teste de Funcionalidades"),
    ("Tech Promos", "TikTok", "Teste de Funcionalidades"),
    ("Guerra Deals Fit [73]", "TikTok", "Teste de Funcionalidades"),
    ("Super Promos", "TikTok", "Teste de Funcionalidades"),
]

# Tag de afiliado Mercado Livre
MELI_AFFILIATE_TAG = "np20241006154502"

# Pasta para downloads
DOWNLOAD_DIR = "./tmp"

# Segundos entre verificações de cada grupo
POLL_SECONDS = 10

# Chrome profile - Substitua pelo seu caminho
CHROME_USER_DATA_DIR = r"C:\\BotChromeProfile"
CHROME_PROFILE_DIR_NAME = "Default"

# Modo headless (True = invisível, False = visível)
HEADLESS = False

# ====================================
# 🔥 GATILHOS E EMOJI
# ====================================
# Emoji a ser removido das mensagens
SUPERHERO_EMOJI = "🦸"
GATILHO_CHANCE = 0.20

BUBBLE_REFRESH_DELAY = 2

POLL_SECONDS = 180

RESTART_EVERY_CYCLES = 40

CYCLE_TIMEOUT_SECONDS = 240

SLEEP_GRANULARITY_SECONDS = 5

NIGHT_MODE_ENABLED = True
NIGHT_START_HOUR = 1
NIGHT_END_HOUR = 8
# Gatilhos aleatórios (20% de chance)
GATILHOS = [
    "🔥 CORRA!",
    "⚡ OFERTA IMPERDÍVEL!",
    "💥 NESSE PREÇO NUNCA!",
    "🎯 APROVEITA!",
    "⚡ ÚLTIMA UNIDADE!",
    "💰 PREÇO DE LOUCO!",
    "🚨 PROMOÇÃO RELÂMPAGO!",
]

# Chance de adicionar gatilho (0.0 a 1.0)
GATILHO_CHANCE = 0.20

# Link do grupo WhatsApp para adicionar nas mensagens
MY_GROUP_LINK = "https://chat.whatsapp.com/GCLG0St2zFqDJvC51o5V5X"

TIKTOK_CONFIG_FILE = "tiktok_config.json"
TIKTOK_CONFIG_FILE = "tiktok_config.json"

TIKTOK_CHROME_USER_DATA = r"C:\\BotChromeProfile"

TIKTOK_HEADLESS = False

TIKTOK_CAPTION_TEMPLATE = """{MELI_AFFILIATE_TAG}
Link do grupo de promoções: {MY_GROUP_LINK}

🔥 Postamos apenas ofertas/cupons com descontos reais e de sites 100% confiáveis.

🛎️ Ative as notificações, porque as promoções acabam rápido!
Os valores são reajustados ou os produtos podem esgotar.
"""
