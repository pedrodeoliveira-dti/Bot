#!/usr/bin/env python3
"""
Script definitivo para corrigir ChromeDriver no Linux
"""
import os
import shutil
import logging
import subprocess
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

def limpar_cache():
    path = Path.home() / ".wdm"
    if path.exists():
        logger.info(f"🗑️ Removendo cache: {path}")
        shutil.rmtree(path)
        logger.info("✅ Cache removido")
    else:
        logger.info("ℹ️ Cache não encontrado")

def instalar_e_testar():
    from webdriver_manager.chrome import ChromeDriverManager

    path = ChromeDriverManager().install()
    logger.info(f"📦 Retorno do webdriver-manager: {path}")

    if path.endswith("THIRD_PARTY_NOTICES.chromedriver") or path.endswith("LICENSE.chromedriver"):
        path = os.path.join(os.path.dirname(path), "chromedriver")

    if os.path.isdir(path):
        path = os.path.join(path, "chromedriver")

    if not os.path.exists(path):
        raise RuntimeError("ChromeDriver executável não encontrado")

    os.chmod(path, os.stat(path).st_mode | 0o111)
    logger.info(f"✅ Executável configurado: {path}")

    result = subprocess.run([path, "--version"], capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr)

    logger.info(f"🚀 ChromeDriver OK: {result.stdout.strip()}")

def main():
    logger.info("=" * 60)
    logger.info("🔧 FIX CHROMEDRIVER - DEFINITIVO")
    logger.info("=" * 60)

    limpar_cache()
    instalar_e_testar()

    logger.info("=" * 60)
    logger.info("✅ CHROMEDRIVER PRONTO PARA USO")
    logger.info("=" * 60)

if __name__ == "__main__":
    main()
