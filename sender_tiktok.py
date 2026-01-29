# sender_tiktok.py - Módulo para envio de imagens para o TikTok (FIX DEFINITIVO CHROMEDRIVER)

import time
import logging
import json
import os
import stat
from datetime import datetime
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager

# ================== LOGGING ==================
logger = logging.getLogger("TikTokSender")

# ================== UTIL ==================
def get_chromedriver_path() -> str:
    """
    Resolve corretamente o executável do ChromeDriver.
    Corrige bug do webdriver-manager que retorna arquivos de licença.
    """
    path = ChromeDriverManager().install()

    # Caso retorne arquivo de licença
    if path.endswith("THIRD_PARTY_NOTICES.chromedriver") or path.endswith("LICENSE.chromedriver"):
        base_dir = os.path.dirname(path)
        candidate = os.path.join(base_dir, "chromedriver")
        if os.path.exists(candidate):
            return candidate
        raise RuntimeError("ChromeDriver executável não encontrado")

    # Caso retorne diretório
    if os.path.isdir(path):
        candidates = [
            os.path.join(path, "chromedriver"),
            os.path.join(path, "chromedriver-linux64", "chromedriver"),
        ]
        for c in candidates:
            if os.path.exists(c):
                return c
        raise RuntimeError("ChromeDriver executável não encontrado")

    return path


# ================== BOT ==================
class TikTokSender:
    def __init__(self, config_file="tiktok_config.json"):
        self.driver = None
        self.config_file = config_file
        self.historico_file = "historico_tiktok.json"
        self.is_logged_in = False
        self._carregar_configuracao()

    # ---------- CONFIG ----------
    def _carregar_configuracao(self):
        if os.path.exists(self.config_file):
            with open(self.config_file, "r", encoding="utf-8") as f:
                self.config = json.load(f)
            logger.info("✅ Configuração TikTok carregada")
        else:
            default_profile = (
                "C:\\TikTokBotProfile"
                if os.name == "nt"
                else os.path.expanduser("~/TikTokBotProfile")
            )
            self.config = {
                "chrome_user_data": default_profile,
                "headless": False,
            }
            self._salvar_configuracao()
            logger.info("📝 Configuração TikTok criada")

    def _salvar_configuracao(self):
        with open(self.config_file, "w", encoding="utf-8") as f:
            json.dump(self.config, f, indent=4, ensure_ascii=False)

    def _registrar_publicacao(self, descricao: str, image_path: str):
        historico = []
        if os.path.exists(self.historico_file):
            with open(self.historico_file, "r", encoding="utf-8") as f:
                historico = json.load(f)

        historico.append(
            {
                "arquivo": os.path.basename(image_path),
                "descricao": descricao[:100],
                "data": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
            }
        )

        with open(self.historico_file, "w", encoding="utf-8") as f:
            json.dump(historico, f, indent=4, ensure_ascii=False)

    # ---------- NAVEGADOR ----------
    def iniciar_navegador(self, headless=None):
        if self.driver:
            logger.info("ℹ️ Navegador já inicializado")
            return

        options = Options()
        use_headless = headless if headless is not None else self.config.get("headless", False)

        if use_headless:
            options.add_argument("--headless=new")

        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)

        user_data = os.path.expanduser(self.config.get("chrome_user_data"))
        options.add_argument(f"--user-data-dir={user_data}")

        try:
            driver_path = get_chromedriver_path()
            logger.info(f"📍 ChromeDriver executável: {driver_path}")

            if os.name != "nt":
                os.chmod(driver_path, os.stat(driver_path).st_mode | stat.S_IEXEC)

            self.driver = webdriver.Chrome(
                service=Service(driver_path),
                options=options,
            )
            self.driver.maximize_window()
            logger.info("✅ Navegador Selenium iniciado com sucesso")

        except Exception as e:
            logger.error(f"❌ Falha ao iniciar navegador: {e}")
            import traceback
            logger.error(traceback.format_exc())
            raise

    def fazer_login_manual(self):
        if not self.driver:
            self.iniciar_navegador()

        self.driver.get("https://www.tiktok.com/login")
        logger.info("👉 Faça login manualmente no TikTok")
        input("Pressione ENTER após completar o login...")
        self.is_logged_in = True
        logger.info("✅ Login confirmado")

    # ---------- PUBLICAÇÃO ----------
    def publicar_imagem(self, image_path: str, descricao: str) -> bool:
        try:
            if not self.driver:
                logger.error("❌ Navegador não inicializado")
                return False

            if not os.path.exists(image_path):
                logger.error(f"❌ Imagem não encontrada: {image_path}")
                return False

            logger.info(f"📤 Publicando imagem: {os.path.basename(image_path)}")

            self.driver.get("https://www.tiktok.com/upload")
            time.sleep(5)

            file_input = WebDriverWait(self.driver, 30).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 'input[type="file"]'))
            )
            file_input.send_keys(os.path.abspath(image_path))
            logger.info("✅ Imagem enviada")

            time.sleep(15)

            descricao_field = WebDriverWait(self.driver, 30).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 'div[contenteditable="true"]'))
            )
            descricao_field.click()
            time.sleep(1)

            self.driver.execute_script(
                "arguments[0].innerText = arguments[1];",
                descricao_field,
                descricao,
            )

            time.sleep(3)

            publicar_btn = WebDriverWait(self.driver, 30).until(
                EC.element_to_be_clickable(
                    (By.XPATH, "//button[contains(text(),'Publicar') or contains(text(),'Post')]")
                )
            )
            publicar_btn.click()

            logger.info("✅ Publicação concluída")
            self._registrar_publicacao(descricao, image_path)
            time.sleep(3)
            return True

        except Exception as e:
            logger.error(f"❌ Erro ao publicar no TikTok: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return False

    def fechar_navegador(self):
        if self.driver:
            try:
                self.driver.quit()
                self.driver = None
                logger.info("🧹 Navegador fechado")
            except Exception as e:
                logger.error(f"⚠️ Erro ao fechar navegador: {e}")
