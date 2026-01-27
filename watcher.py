# watcher.py

import re
import hashlib
from pathlib import Path
from playwright.async_api import Page, Locator


async def open_chat(page: Page, chat_name: str):
    """Abre conversa pelo nome (LIMPA busca anterior)"""
    search_box = page.locator("div[contenteditable='true'][data-tab='3']")
    await search_box.click()
    await page.wait_for_timeout(300)
    await search_box.press("Control+A")
    await page.wait_for_timeout(100)
    await search_box.press("Backspace")
    await page.wait_for_timeout(200)
    await search_box.type(chat_name, delay=50)
    await page.wait_for_timeout(1000)
    
    chat_item = page.locator(f"span[title='{chat_name}']").first
    await chat_item.click()
    await page.wait_for_timeout(600)


async def get_last_message_bubble(page: Page) -> Locator | None:
    """Retorna a última mensagem (bolha) da conversa aberta"""
    bubbles = page.locator("div.message-in, div.message-out")
    count = await bubbles.count()
    if count == 0:
        return None
    return bubbles.nth(count - 1)


async def get_all_message_bubbles(page: Page, limit: int = 10) -> list[Locator]:
    """Retorna as últimas N mensagens da conversa (em ordem cronológica)"""
    bubbles = page.locator("div.message-in, div.message-out")
    count = await bubbles.count()
    
    if count == 0:
        return []
    
    # Pega as últimas 'limit' mensagens
    start_idx = max(0, count - limit)
    result = []
    
    for i in range(start_idx, count):
        result.append(bubbles.nth(i))
    
    return result


async def extract_message_text_and_urls(bubble: Locator) -> tuple[str, list[str]]:
    """Extrai texto e URLs de UMA mensagem específica"""
    if bubble is None:
        return "", []
    
    # Extrai links
    hrefs = []
    try:
        hrefs = await bubble.locator("a[href^='http']").evaluate_all(
            "els => els.map(a => a.getAttribute('href')).filter(Boolean)",
            timeout=5000,
        )
        hrefs = [h.strip() for h in hrefs if isinstance(h, str) and h.strip()]
    except Exception:
        pass
    
    # Extrai texto com formatação
    raw_text = ""
    try:
        copyable = bubble.locator("span.copyable-text").first
        raw_text = await copyable.evaluate(
            """
            el => {
                let text = '';
                function extract(node) {
                    if (node.nodeType === 3) {
                        text += node.textContent;
                    } else if (node.nodeType === 1) {
                        const tag = node.tagName;
                        if (tag === 'IMG' && node.classList.contains('emoji')) {
                            text += node.alt || '';
                        } else if (tag === 'STRONG') {
                            text += '*';
                            node.childNodes.forEach(extract);
                            text += '*';
                        } else if (tag === 'EM') {
                            text += '_';
                            node.childNodes.forEach(extract);
                            text += '_';
                        } else if (tag === 'BR') {
                            text += '\\n';
                        } else {
                            node.childNodes.forEach(extract);
                        }
                    }
                }
                extract(el);
                return text;
            }
            """,
            timeout=8000,
        )
    except Exception:
        try:
            copyable = bubble.locator("span.copyable-text").first
            raw_text = await copyable.inner_text(timeout=5000)
        except Exception:
            try:
                raw_text = await bubble.inner_text(timeout=5000)
            except Exception:
                return "", hrefs
    
    raw_text = (raw_text or "").strip()
    
    # Remove linhas desnecessárias
    lines = []
    for ln in raw_text.splitlines():
        ln_stripped = ln.strip()
        ln_lower = ln_stripped.lower()
        
        # Pula "encaminhada"
        if ln_lower in ("encaminhada", "forwarded"):
            continue
        
        # Pula timestamps (HH:MM ou HH:MM AM/PM)
        if (
            ln_stripped
            and len(ln_stripped) <= 8
            and re.match(r"^\d{1,2}:\d{2}(\s?(AM|PM|am|pm))?$", ln_stripped)
        ):
            continue
        
        lines.append(ln)
    
    # Remove linhas vazias duplicadas
    cleaned_lines = []
    prev_empty = False
    for ln in lines:
        is_empty = not ln.strip()
        if is_empty:
            if not prev_empty:
                cleaned_lines.append(ln)
            prev_empty = True
        else:
            cleaned_lines.append(ln)
            prev_empty = False
    
    raw_text = "\n".join(cleaned_lines).strip()
    
    # Corta após primeiro link ML
    text = cut_text_after_first_meli_link(raw_text)
    
    # Remove duplicatas de URLs
    seen = set()
    urls: list[str] = []
    for u in hrefs:
        if u not in seen:
            seen.add(u)
            urls.append(u)
    
    return text, urls


async def extract_last_message_text_and_urls(page) -> tuple[str, list[str]]:
    """Extrai texto e URLs da ÚLTIMA mensagem (compatibilidade com código antigo)"""
    last = await get_last_message_bubble(page)
    if last is None:
        return "", []
    return await extract_message_text_and_urls(last)


async def get_recent_messages(page: Page, limit: int = 10) -> list[tuple[str, list[str], str]]:
    """
    Retorna lista de mensagens recentes com (texto, urls, msg_id)
    Em ordem cronológica (mais antiga primeiro)
    """
    bubbles = await get_all_message_bubbles(page, limit=limit)
    messages = []
    
    for bubble in bubbles:
        text, urls = await extract_message_text_and_urls(bubble)
        if text or urls:
            msg_id = compute_msg_id(text, urls)
            messages.append((text, urls, msg_id))
    
    return messages


def cut_text_after_first_meli_link(text: str) -> str:
    """Corta texto após o primeiro link do Mercado Livre"""
    from extractor import ML_SEC_RE
    
    if not text:
        return ""
    
    m = ML_SEC_RE.search(text)
    if not m:
        return text
    
    link_end = m.end(1)
    result = text[:link_end]
    
    lines = result.splitlines()
    clean_lines = []
    for ln in lines:
        ln_stripped = ln.strip()
        ln_lower = ln_stripped.lower()
        if (
            ln_lower.startswith("link do grupo")
            or ln_lower.startswith("☑️")
            or "link do grupo" in ln_lower
        ):
            break
        clean_lines.append(ln)
    
    return "\n".join(clean_lines).strip()


def compute_msg_id(text: str, urls: list[str]) -> str:
    """Gera ID único para a mensagem"""
    combined = f"{text}||{'|'.join(urls)}"
    return hashlib.sha256(combined.encode("utf-8")).hexdigest()


async def has_image(bubble: Locator | None) -> bool:
    """Verifica se a mensagem tem imagem"""
    if bubble is None:
        return False
    
    img = bubble.locator(
        "img[src^='blob:'], img[src^='data:'], div._1JVSX"
    )
    
    count = await img.count()
    return count > 0


async def download_last_image(page: Page, download_dir: str) -> str | None:
    """Baixa a imagem original do WhatsApp (converte blob se necessário)"""
    last = await get_last_message_bubble(page)
    if last is None:
        return None

    try:
        # Procura pela imagem na mensagem (PRIORIZA BLOB do WhatsApp)
        img_selectors = [
            "img[src^='blob:']",              # ⚡ PRIORIDADE 1: Blob do WhatsApp
            "img[src^='https://']",           # ⚡ PRIORIDADE 2: URLs diretas
            "img[data-plain-src]",
            "img[src*='mmg.whatsapp.net']",
            "img[src^='data:']",
        ]
        
        img_element = None
        img_url = None
        
        for selector in img_selectors:
            try:
                elem = last.locator(selector).first
                if await elem.count() > 0:
                    img_url = await elem.get_attribute("src")
                    if not img_url:
                        img_url = await elem.get_attribute("data-plain-src")
                    
                    if img_url:
                        img_element = elem
                        print(f" ✓ Imagem encontrada: {selector} ({img_url[:50]}...)")
                        break
            except Exception:
                continue
        
        if not img_element or not img_url:
            print(" ⚠️ Não encontrei imagem")
            return None
        
        Path(download_dir).mkdir(parents=True, exist_ok=True)
        path = f"{download_dir}/whatsapp_image.jpg"
        
        # ========================================
        # 🔥 CONVERTE BLOB EM IMAGEM REAL
        # ========================================
        if img_url.startswith("blob:"):
            print(f" → Convertendo blob em imagem real...")
            
            try:
                # Converte blob pra base64
                base64_data = await page.evaluate(
                    """
                    async (blobUrl) => {
                        const response = await fetch(blobUrl);
                        const blob = await response.blob();
                        return new Promise((resolve) => {
                            const reader = new FileReader();
                            reader.onloadend = () => resolve(reader.result);
                            reader.readAsDataURL(blob);
                        });
                    }
                    """,
                    img_url
                )
                
                # Remove o prefixo "data:image/jpeg;base64,"
                if base64_data and "base64," in base64_data:
                    import base64
                    
                    base64_str = base64_data.split("base64,")[1]
                    image_bytes = base64.b64decode(base64_str)
                    
                    # Salva a imagem
                    with open(path, "wb") as f:
                        f.write(image_bytes)
                    
                    print(f" ✓ Imagem ORIGINAL do WhatsApp salva: {path}")
                    return path
                else:
                    print(" ⚠️ Falha ao converter blob, usando screenshot...")
                    return await screenshot_last_image(page, download_dir)
                    
            except Exception as e:
                print(f" ⚠️ Erro ao converter blob ({e}), usando screenshot...")
                return await screenshot_last_image(page, download_dir)
        
        # Se for URL https:// (não blob)
        elif img_url.startswith("https://"):
            print(f" → Baixando de URL: {img_url[:80]}...")
            
            response = await page.context.request.get(img_url)
            
            if response.status == 200:
                image_data = await response.body()
                
                with open(path, "wb") as f:
                    f.write(image_data)
                
                print(f" ✓ Imagem baixada: {path}")
                return path
            else:
                print(f" ⚠️ Falha ao baixar (status {response.status})")
                return await screenshot_last_image(page, download_dir)
        
        # Fallback: screenshot
        else:
            print(" → Usando screenshot como fallback...")
            return await screenshot_last_image(page, download_dir)
            
    except Exception as e:
        print(f" ⚠️ Erro geral ({e}), usando screenshot...")
        return await screenshot_last_image(page, download_dir)
    
async def screenshot_last_image(page: Page, download_dir: str) -> str | None:
    """Tira screenshot da última imagem da mensagem (FALLBACK)"""
    last = await get_last_message_bubble(page)
    if last is None:
        return None

    img = last.locator("img[src^='blob:'], img[src^='data:']").first

    try:
        Path(download_dir).mkdir(parents=True, exist_ok=True)
        path = f"{download_dir}/screenshot_image.jpg"
        await img.screenshot(path=path, type="jpeg", quality=90)
        return path
    except Exception as e:
        print(f" ⚠️ Erro ao tirar screenshot: {e}")
        return None


async def download_message_image(bubble: Locator, download_dir: str) -> str | None:
    """Baixa a imagem original de uma mensagem específica (com fallback para screenshot)"""
    if bubble is None:
        return None
    
    try:
        # Procura pela imagem na mensagem
        img_selectors = [
            "img[src^='https://']",
            "img[data-plain-src]",
            "img[src*='mmg.whatsapp.net']",
            "img[src^='blob:']",
            "img[src^='data:']",
        ]
        
        img_element = None
        img_url = None
        
        for selector in img_selectors:
            try:
                elem = bubble.locator(selector).first
                if await elem.count() > 0:
                    # Tenta pegar a URL da imagem
                    img_url = await elem.get_attribute("src")
                    if not img_url:
                        img_url = await elem.get_attribute("data-plain-src")
                    
                    if img_url:
                        img_element = elem
                        break
            except Exception:
                continue
        
        if not img_element or not img_url:
            print("   ⚠️ Imagem não encontrada")
            return None
        
        Path(download_dir).mkdir(parents=True, exist_ok=True)
        
        # Nome único por mensagem
        import time
        timestamp = int(time.time() * 1000)
        
        # Se for URL real (não blob), tenta baixar
        if img_url.startswith("https://"):
            path = f"{download_dir}/downloaded_{timestamp}.jpg"
            
            print(f"   → Baixando imagem original...")
            
            # Pega a página do contexto do bubble
            page = bubble.page
            response = await page.context.request.get(img_url)
            
            if response.status == 200:
                image_data = await response.body()
                
                with open(path, "wb") as f:
                    f.write(image_data)
                
                print(f"   ✓ Imagem original baixada: {path}")
                return path
            else:
                print(f"   ⚠️ Falha ao baixar (status {response.status}), usando screenshot...")
        
        # Fallback: screenshot (para blob: ou se download falhou)
        path = f"{download_dir}/screenshot_{timestamp}.jpg"
        await img_element.screenshot(path=path, type="jpeg", quality=90)
        print(f"   ✓ Screenshot salvo: {path}")
        return path
        
    except Exception as e:
        print(f"   ⚠️ Erro ao processar imagem: {e}")
        return None


# Mantém a função antiga por compatibilidade (mas chama a nova)
async def screenshot_message_image(bubble: Locator, download_dir: str) -> str | None:
    """Tira screenshot da imagem de uma mensagem específica (WRAPPER)"""
    return await download_message_image(bubble, download_dir)