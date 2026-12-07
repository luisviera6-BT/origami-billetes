"""Vista previa rápida: lista de (título, svg) -> PNG (solo para revisar mientras se desarrolla)."""
from pathlib import Path
from navegador import chrome_path
import sys, tempfile, os
def png(items, out, cols=2, width_mm=190):
    from playwright.sync_api import sync_playwright
    cells = ''.join(f'<div class="c"><div class="t">{t}</div>{s}</div>' for t, s in items)
    html = f'''<html><head><link rel="stylesheet" href="{(Path(__file__).resolve().parents[1] / "visor/public/fonts.css").as_uri()}"><style>
    body{{margin:4mm;font-family:Inter}} .g{{display:grid;grid-template-columns:repeat({cols},1fr);gap:3mm;width:{width_mm}mm}}
    .c{{border:1px solid #ccc;padding:1mm}} .t{{font:600 9pt Inter;color:#555}} svg{{display:block;margin:auto}}</style></head>
    <body><div class="g">{cells}</div></body></html>'''
    hp = tempfile.mktemp(suffix='.html'); open(hp, 'w').write(html)
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context('', executable_path=chrome_path(), headless=True,
                                                   viewport={'width': 800, 'height': 600}, device_scale_factor=1.6)
        pg = ctx.new_page(); pg.goto('file://' + hp); pg.evaluate('document.fonts.ready'); pg.wait_for_timeout(300)
        pg.screenshot(path=out, full_page=True); ctx.close()
    os.remove(hp)
