"""Selección del ejecutable Chromium para Playwright."""
import os
import shutil


def chrome_path():
    ruta = os.environ.get("CHROME_PATH")
    if ruta:
        ejecutable = shutil.which(ruta)
        if not ejecutable:
            raise FileNotFoundError(f"CHROME_PATH no apunta a un ejecutable: {ruta}")
        return ejecutable
    for nombre in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        if ejecutable := shutil.which(nombre):
            return ejecutable
    return None  # Chromium instalado mediante Playwright.
