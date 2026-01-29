import asyncio
import traceback
import random
import os
import logging
import re
import json
from datetime import datetime
from pathlib import Path

from playwright.async_api import async_playwright

from config import (
    BUBBLE_REFRESH_DELAY,
    CHANNEL_PAIRS,
    DOWNLOAD_DIR,
    MELI_AFFILIATE_TAG,
    CHROME_USER_DATA_DIR,
    CHROME_PROFILE_DIR_NAME,
    HEADLESS,
    SUPERHERO_EMOJI,
    GATILHOS,
    GATILHO_CHANCE,
    POLL_SECONDS,
    RESTART_EVERY_CYCLES,
    CYCLE_TIMEOUT_SECONDS,
    SLEEP_GRANULARITY_SECONDS,
    NIGHT_MODE_ENABLED,
    NIGHT_START_HOUR,
    NIGHT_END_HOUR,
)

from watcher import (
    open_chat,
    extract_last_message_text_and_urls,
    compute_msg_id,
    get_last_message_bubble,
    has_image,
    download_last_image,
)

from extractor import (
    extract_urls_from_text,
    replace_urls_in_text,
    format_old_price_with_strikethrough,
)

from affiliate import generate_affiliate_link
from sender_tiktok import TikTokSender

# ================== LOG ==================
def setup_logger():
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    log_file = log_dir / f"bot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

    logger = logging.getLogger("BotAfiliados")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s",
        "%Y-%m-%d %H:%M:%S",
    )

    fh = logging.FileHandler(log_file, encoding="utf-8")
    ch = logging.StreamHandler()

    fh.setFormatter(formatter)
    ch.setFormatter(formatter)

    logger.addHandler(fh)
    logger.addHandler(ch)

    logger.info(f"✅ Logs iniciados: {log_file}")
    return logger


logger = setup_logger()

# ================== LAST SEEN ==================
LAST_SEEN_DIR = Path("last_seen")
LAST_SEEN_DIR.mkdir(exist_ok=True)


def _last_seen_file(source_group: str) -> Path:
    safe = re.sub(r"[^\w\-_.]", "_", source_group)
    return LAST_SEEN_DIR / f"{safe}.json"


def load_last_seen(source_group: str) -> str | None:
    file = _last_seen_file(source_group)
    if not file.exists():
        return None
    try:
        with open(file, "r", encoding="utf-8") as f:
            return json.load(f).get("msg_id")
    except Exception as e:
        logger.warning(f"⚠️ Erro load_last_seen ({source_group}): {e}")
        return None


def save_last_seen(msg_id: str, source_group: str, preview: str = ""):
    file = _last_seen_file(source_group)
    payload = {
        "msg_id": msg_id,
        "preview": preview[:100],
        "saved_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    try:
        with open(file, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=4, ensure_ascii=False)
        logger.info(f"💾 Last_seen salvo: {source_group}")
    except Exception as e:
        logger.error(f"❌ Erro save_last_seen ({source_group}): {e}")


# ================== EXCEPTIONS ==================
class RestartRequested(Exception):
    pass


# ================== UTILS ==================
async def chunked_sleep(total: int, chunk: int, label: str = ""):
    remaining = total
    while remaining > 0:
        step = min(chunk, remaining)
        await asyncio.sleep(step)
        remaining -= step
        if remaining and label:
            logger.info(f"⏳ {label}: {remaining}s restantes")


def process_text_enhancements(text: str) -> str:
    if not text:
        return text

    text = re.sub(r"🦸[\u200d\ufe0f♂️♀️🏻-🏿]*", "", text)
    text = re.sub(r"[\u200d\ufe0f🏻-🏿]+", "", text)

    text = "\n".join(" ".join(l.split()) for l in text.split("\n"))

    if random.random() < GATILHO_CHANCE:
        gatilho = random.choice(GATILHOS)
        text = f"{gatilho}\n\n{text}"
        logger.info(f"✨ Gatilho aplicado: {gatilho}")

    return text


def filter_meli_sec_urls(urls: list[str]) -> list[str]:
    pat = re.compile(r"mercadolivre\..*?/sec/", re.I)
    return [u for u in urls if u and pat.search(u)]


def cleanup_temp_images(download_dir: str):
    try:
        for img in Path(download_dir).glob("*.jpg"):
            img.unlink(missing_ok=True)
        logger.info("🗑️ Cleanup imagens temporárias")
    except Exception as e:
        logger.warning(f"⚠️ Cleanup erro: {e}")


async def wait_for_day_time():
    if not NIGHT_MODE_ENABLED:
        return

    while True:
        h = datetime.now().hour
        night = (
            NIGHT_START_HOUR <= h < NIGHT_END_HOUR
            if NIGHT_START_HOUR < NIGHT_END_HOUR
            else h >= NIGHT_START_HOUR or h < NIGHT_END_HOUR
        )
        if not night:
            return
        logger.info("😴 Modo noturno ativo — aguardando...")
        await asyncio.sleep(300)


# ================== CORE ==================
async def process_new_message(
    page_w,
    page_m,
    text,
    hrefs,
    source_name,
    target_name,
    description,
    tiktok_sender: TikTokSender,
):
    bubble = await get_last_message_bubble(page_w)
    if not await has_image(bubble):
        logger.info("⚠️ Sem imagem — ignorando")
        return True

    urls = hrefs or extract_urls_from_text(text)
    meli_urls = filter_meli_sec_urls(urls)
    if not meli_urls:
        logger.info("⚠️ Sem link ML /sec/")
        return True

    mapping = {}
    for u in meli_urls[:3]:
        new_u, _ = await generate_affiliate_link(page_m, u, MELI_AFFILIATE_TAG)
        if new_u:
            mapping[u] = new_u
            break

    if not mapping:
        return False

    from config import TIKTOK_CAPTION_TEMPLATE, MY_GROUP_LINK

    ml_link = list(mapping.values())[0]

    final_text = TIKTOK_CAPTION_TEMPLATE.format(
        ml_link=ml_link,
        group_link=MY_GROUP_LINK,
    )


    img_path = await download_last_image(page_w, DOWNLOAD_DIR)
    if not img_path:
        return False

    loop = asyncio.get_running_loop()
    ok = await loop.run_in_executor(
        None, tiktok_sender.publicar_imagem, img_path, final_text
    )

    if os.path.exists(img_path):
        os.remove(img_path)

    return ok


async def monitoring_loop(page_w, page_m):
    tiktok_sender = TikTokSender()
    tiktok_sender.iniciar_navegador()
    if not tiktok_sender.is_logged_in:
        tiktok_sender.fazer_login_manual()

    last_seen = {g: load_last_seen(g) for g, _, _ in CHANNEL_PAIRS}
    cycle = 0

    async def check_sources():
        for g, t, desc in CHANNEL_PAIRS:
            await open_chat(page_w, g)
            await page_w.wait_for_timeout(BUBBLE_REFRESH_DELAY * 1000)

            text, hrefs = await extract_last_message_text_and_urls(page_w)
            if not text and not hrefs:
                continue

            msg_id = compute_msg_id(text, hrefs)
            if last_seen[g] == msg_id:
                continue

            ok = await process_new_message(
                page_w, page_m, text, hrefs, g, t, desc, tiktok_sender
            )
            if ok:
                last_seen[g] = msg_id
                save_last_seen(msg_id, g, text[:50])

    while True:
        cycle += 1
        await wait_for_day_time()
        await asyncio.wait_for(check_sources(), timeout=CYCLE_TIMEOUT_SECONDS)

        if RESTART_EVERY_CYCLES and cycle % RESTART_EVERY_CYCLES == 0:
            raise RestartRequested()

        await chunked_sleep(POLL_SECONDS, SLEEP_GRANULARITY_SECONDS, "Pausa")


# ================== RUN ==================
async def run():
    cleanup_temp_images(DOWNLOAD_DIR)

    async with async_playwright() as p:
        while True:
            try:
                ctx = await p.chromium.launch_persistent_context(
                    CHROME_USER_DATA_DIR,
                    channel="chrome",
                    headless=HEADLESS,
                    args=[
                        f"--profile-directory={CHROME_PROFILE_DIR_NAME}",
                        "--disable-blink-features=AutomationControlled",
                        "--no-sandbox",
                    ],
                    ignore_default_args=["--enable-automation"],
                )

                page_w = ctx.pages[0] if ctx.pages else await ctx.new_page()
                await page_w.goto("https://web.whatsapp.com")
                await page_w.wait_for_selector(
                    'div[contenteditable="true"][data-tab]', timeout=240000
                )

                page_m = await ctx.new_page()
                await page_m.goto("https://www.mercadolivre.com.br/afiliados")

                await monitoring_loop(page_w, page_m)

            except RestartRequested:
                logger.warning("♻️ Reiniciando contexto...")
            except KeyboardInterrupt:
                break
            except Exception:
                logger.critical(traceback.format_exc())
                await asyncio.sleep(15)
            finally:
                try:
                    await ctx.close()
                except Exception:
                    pass


if __name__ == "__main__":
    asyncio.run(run())
