"""Verifica el manual de salida/ después de ejecutar build.py."""
from navegador import chrome_path
import filecmp, html as H, json, os, re, shutil, subprocess, sys, tempfile
import numpy as np
from PIL import Image
from scipy import ndimage

import carga
import plans
from fold import COLORS, BILL_W, BILL_H
from contenido import FIG
import build_manual_v1 as V1

HERE = carga.HERE
V2HTML = os.path.join(HERE, 'salida', 'Manual-v2.html')
PDF = os.path.join(HERE, 'salida', 'Manual-5-origamis-ninos-v2.pdf')
V1HTML = os.environ.get('MANUAL_V1_HTML', os.path.join(HERE, 'referencia-v1', 'manual.html'))


def main():
    if not all(os.path.isfile(p) for p in (V2HTML, PDF, os.path.join(HERE, 'salida', 'build-info.json'))):
        raise SystemExit('Primero genera el HTML, PDF y build-info.json con python3 build.py.')
    INFO = json.load(open(os.path.join(HERE, 'salida', 'build-info.json')))
    ORDER = carga.ORDER
    rows, fails = [], []


    def row(sec, q, v1, v2, ok):
        rows.append((sec, q, str(v1), str(v2), 'sí' if ok else 'NO'))
        if not ok:
            fails.append((sec, q, v1, v2))


    strip = lambda s: re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', ' ', s)))
    nosvg = lambda s: re.sub(r'<svg.*?</svg>', ' ', s, flags=re.S)
    v1 = open(V1HTML).read() if os.path.isfile(V1HTML) else None
    if v1 is None:
        print('Se omiten las comparaciones con el HTML v1. Para activarlas, indica MANUAL_V1_HTML.')
    v2 = open(V2HTML).read()

    # ------------------------------------------------------------------ 0. copias idénticas del v1
    for f in ('fold.py', 'steps.py', 'models.py', 'build_manual.py'):
        a = os.path.join(os.environ.get('MANUAL_V1_TOOLS', os.path.join(HERE, 'referencia-v1', 'tools')), f)
        b = os.path.join(HERE, 'lib', 'build_manual_v1.py' if f == 'build_manual.py' else f)
        if not os.path.isfile(a) or f == 'build_manual.py':
            print(f'Se omite la comparación de {f}:', 'generador con rutas adaptadas.' if f == 'build_manual.py' else 'falta la referencia en MANUAL_V1_TOOLS.')
            continue
        row('Código', f'lib/{os.path.basename(b)} = tools/{f}', 'original', 'copia', filecmp.cmp(a, b, shallow=False))

    # ------------------------------------------------------------------ 1. por figura: pasos, títulos, medidas
    if v1 is not None:
        ids = {k: v1.index(f'id="{k}"') for k in ORDER}
        bounds = sorted(ids.values()) + [v1.index('class="check"')]
        v1fig = {}
        for k in ORDER:
            i0 = ids[k]
            i1 = min(b for b in bounds if b > i0)
            v1fig[k] = v1[i0:i1]
    v2sec = {}
    for mm in re.finditer(r'<section class="pg stp" data-fig="(\w+)" data-step="(\d+)">(.*?)</section>', v2, re.S):
        v2sec.setdefault((mm.group(1), int(mm.group(2))), []).append(mm.group(3))
    v2fig = {k: ''.join(re.findall(rf'<section[^>]*data-fig="{k}"[^>]*>.*?</section>', v2, re.S)) for k in ORDER}
    dimre = re.compile(r'fill="#1d4ed8"[^>]*>([^<]*\d[^<]*)</text>')
    allnew = []
    total_dims = 0
    for k in ORDER:
        m = carga.model(k)
        nm = V1.INFO[k]['name']
        publicados = {i for f, i in v2sec if f == k}
        row(nm, 'Pasos en HTML según el modelo', len(m.steps), len(publicados), publicados == set(range(1, len(m.steps) + 1)))
        if v1 is not None:
            arts = re.findall(r'<article class="step">.*?</article>', v1fig[k], re.S)
            row(nm, 'Nº de pasos (v1 / v2)', len(arts), len({i for (f, i) in v2sec if f == k}),
                len(arts) == len(m.steps) == len({i for (f, i) in v2sec if f == k}))
            bad_t, bad_d = [], []
            for i, a in enumerate(arts, 1):
                t1 = strip(re.search(r'<h4>(.*?)</h4>', a).group(1)).strip()
                secs = v2sec[(k, i)]
                t2 = strip(re.search(r'<h4>(.*?)</h4>', secs[0]).group(1)).replace('(sigue)', '').strip()
                if t1 != t2:
                    bad_t.append(i)
                d1 = set(dimre.findall(a))
                d2 = set(dimre.findall(''.join(secs)))
                total_dims += len(d1)
                extra = {d for d in d2 - d1 if d != 'unos 10 cm'}
                if not d1 <= d2 or extra:
                    bad_d.append((i, sorted(d1), sorted(d2)))
            row(nm, 'Títulos de los pasos iguales al v1', 'v1', f'{len(arts) - len(bad_t)} de {len(arts)}', not bad_t)
            row(nm, 'Medidas azules dibujadas = las del v1 (2D y 3D)', 'v1', 'iguales' if not bad_d else str(bad_d), not bad_d)
            # números del texto (no de los dibujos) de la figura en v2 -> deben estar en el texto del v1 de esa figura
            t1 = strip(nosvg(v1fig[k]))
            t2 = strip(nosvg(v2fig[k]))
            nums = sorted(set(re.findall(r'(\d+(?:,\d+)?)(?= ?cm| ×| x )', t2)))
            falt = [n for n in nums if not re.search(r'(?<![\d,])' + re.escape(n) + r'(?![\d,])', t1)]
            allnew += falt
            row(nm, 'Medidas del texto v2 que no están en el v1 de la figura', '—', (', '.join(falt) or 'ninguna') + f' (revisadas {len(nums)})', not falt)
        # cada medida del dibujo sigue cuadrando con la geometría (la misma comprobación del v1)
        rr, _ = V1.check_model(k, m)
        row(nm, 'Medidas del simulador que cuadran (comprobación del v1)', f'{len(rr)}', f'{sum(r["ok"] for r in rr)}', all(r['ok'] for r in rr))

    # portada / introducción / final: números nuevos
    if v1 is not None:
        front2 = strip(nosvg(v2[:v2.index('id="liquiliqui"')]) + nosvg(v2[v2.index('class="check pg"'):]))
        front1 = strip(nosvg(v1))
        nums = sorted(set(re.findall(r'(\d+(?:,\d+)?)(?= ?cm| ×| mm)', front2)))
        falt = [n for n in nums if not re.search(r'(?<![\d,])' + re.escape(n) + r'(?![\d,])', front1) and n not in ('156', '69')]
        row('Portada y páginas generales', 'Medidas nuevas (156 mm y 69 mm = 15,6 y 6,9 cm impresos)', '—', ', '.join(falt) or 'ninguna', not falt)
    tot = {}
    for k in ORDER:
        for d, q in V1.INFO[k]['billetes']:
            tot[d] = tot.get(d, 0) + q
    row('Portada y páginas generales', 'Billetes en total (v1)', '8: 3 × 100 Bs.F · 2 × 500 Bs.F · 3 × 500 Bs.S',
        'Necesitas 8 billetes' in strip(v2) and '3 × 100 Bs.F · 2 × 500 Bs.F · 3 × 500 Bs.S' in strip(v2), sum(tot.values()) == 8)

    # ------------------------------------------------------------------ 2. plano general: rayas en el billete (simulador)
    EXP = {  # (figura, billete, paso) -> (eje, valor en cm) que debe estar entre las rayas del paso (medidas del v1)
        ('turpial', '100F', 2): ('x', 6.9), ('tonina', '500F', 1): ('y', 3.45), ('tonina', '500F', 8): ('y', 3.45),
        ('tonina', '500S', 12): ('x', 7.8), ('tonina', '500S', 13): ('x', 3.9), ('tonina', '500S', 14): ('x', 1.95),
        ('curiara', '100F', 1): ('y', 3.45), ('curiara', '100F', 2): ('y', 5.175), ('curiara', '100F', 3): ('y', 1.725),
        ('curiara', '500S', 10): ('x', 7.8), ('curiara', '500S', 11): ('x', 11.7), ('curiara', '500S', 12): ('x', 13.65),
        ('cuatro', '100F', 1): ('x', 7.8), ('cuatro', '500F', 5): ('y', 3.45), ('cuatro', '500F', 6): ('y', 3.45),
        ('cuatro', '500F', 12): ('x', 3.45), ('cuatro', '500F', 16): ('x', 3.45 + 12.15 / 2),
        ('liquiliqui', '500S', 2): ('x', 8.8), ('liquiliqui', '500S', 3): ('y', 5.9), ('liquiliqui', '500S', 4): ('x', 4.4),
        ('liquiliqui', '500S', 5): ('x', 2.2), ('liquiliqui', '500S', 6): ('x', 6.6), ('liquiliqui', '500S', 9): ('y', 3.45),
        ('liquiliqui', '500S', 12): ('x', 12.2),
    }
    for (k, bill, i), (ax, val) in EXP.items():
        G = plans.geometry(carga.model(k))
        segs = G[i - 1]['segs'].get(bill, [])
        vals = sorted({round(s[0][0] if ax == 'x' else s[0][1], 4) for s in segs if abs((s[0][0] - s[1][0]) if ax == 'x' else (s[0][1] - s[1][1])) < 1e-6})
        row('Plano general', f'{V1.INFO[k]["name"]} · {bill} · paso {i}: raya en {ax} = {val:g} cm'.replace('.', ','),
            f'{val:g}'.replace('.', ','), ' y '.join(f'{v:g}'.replace('.', ',') for v in vals) or '—', any(abs(v - val) < 1e-3 for v in vals))
    # ninguna raya fuera del billete
    outb = 0
    for k in ORDER:
        for g in plans.geometry(carga.model(k)):
            for bill, ss in g['segs'].items():
                for a, b in ss:
                    if not all(-1e-3 <= p[0] <= BILL_W + 1e-3 and -1e-3 <= p[1] <= BILL_H + 1e-3 for p in (a, b)):
                        outb += 1
    row('Plano general', 'Rayas fuera del billete de 15,6 × 6,9 cm', '0', outb, outb == 0)
    # piezas declaradas = piezas del simulador
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union
    PCS = {('liquiliqui', 'cuerpo'): 'cuerpo', ('liquiliqui', 'manga 1'): 'manga1', ('liquiliqui', 'manga 2'): 'manga2',
           ('turpial', 'pájaro'): 'pajaro', ('turpial', 'rama'): 'rama', ('cuatro', 'mástil'): 'mastil', ('cuatro', 'boca'): 'boca',
           ('cuatro', 'atril'): 'atril'}
    for (k, name), pk in PCS.items():
        m = carga.model(k)
        rc = [r for n, b, r in FIG[k]['pieces'] if n == name][0]
        u = unary_union([Polygon(f.poly).buffer(1e-6) for f in m.pieces[pk].facets])
        ok = abs(u.area - box(*rc).area) < 0.02 and u.symmetric_difference(box(*rc)).area < 0.02
        row('Plano general', f'{V1.INFO[k]["name"]}: pieza «{name}» en el billete', str(rc), 'igual' if ok else 'distinta', ok)

    # ------------------------------------------------------------------ 3. PDF: páginas, refs, tamaño impreso
    npag = int(re.search(r'Pages:\s+(\d+)', subprocess.run(['pdfinfo', PDF], capture_output=True, text=True).stdout).group(1))
    size = re.search(r'Page size:\s+([\d.]+) x ([\d.]+)', subprocess.run(['pdfinfo', PDF], capture_output=True, text=True).stdout)
    row('PDF', 'Tamaño de página', 'A4 (595 × 842 pt)', f'{size.group(1)} × {size.group(2)} pt', abs(float(size.group(1)) - 595.28) < 1 and abs(float(size.group(2)) - 841.89) < 1)
    texts = [subprocess.run(['pdftotext', '-f', str(p), '-l', str(p), '-layout', PDF, '-'], capture_output=True, text=True).stdout for p in range(1, npag + 1)]
    badref = []
    for key_i, p in INFO['refs'].items():
        k, i = key_i.split(':')
        if f'{V1.INFO[k]["name"]} · paso {i} de' not in texts[p - 1]:
            badref.append(key_i)
    row('PDF', '«pág. N» de las tablas = página real del paso', f'{len(INFO["refs"])} pasos', f'{len(INFO["refs"]) - len(badref)} bien', not badref)
    svgw = [float(w) for w in re.findall(r'<svg[^>]*width="([\d.]+)mm"', v2)]
    row('PDF', 'Ningún dibujo más ancho que el área útil (182 mm)', '≤ 182 mm', f'máx. {max(svgw):.1f} mm'.replace('.', ','), max(svgw) <= 182)

    DPI = 300
    DPMM = DPI / 25.4
    tmp = tempfile.mkdtemp(prefix='verif-v2-')


    def page_img(p):
        out = os.path.join(tmp, f'p{p}')
        subprocess.run(['pdftoppm', '-r', str(DPI), '-f', str(p), '-l', str(p), '-png', PDF, out], check=True, stderr=subprocess.DEVNULL)
        f = [x for x in os.listdir(tmp) if x.startswith(f'p{p}-') and x.endswith('.png')][0]
        im = np.array(Image.open(os.path.join(tmp, f)).convert('RGB')).astype(int)
        os.remove(os.path.join(tmp, f))
        return im


    def mask_cols(im, cols, tol=8):
        mk = np.zeros(im.shape[:2], bool)
        for c in cols:
            rgb = np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)])
            mk |= np.abs(im - rgb).max(axis=2) <= tol
        return mk


    def components(mk, close_mm=1.2):
        mk2 = ndimage.binary_closing(mk, structure=np.ones((int(close_mm * DPMM),) * 2))
        lab, n = ndimage.label(mk2)
        out = []
        for sl in ndimage.find_objects(lab):
            h = (sl[0].stop - sl[0].start) / DPMM
            w = (sl[1].stop - sl[1].start) / DPMM
            out.append((w, h, sl))
        return sorted(out, key=lambda q: -q[0] * q[1])


    plan_pages = [p for p in range(1, npag + 1) if 'Plano general' in texts[p - 1] and 'mira esto antes de empezar' in texts[p - 1]]
    measured = []
    for p in plan_pages:
        im = page_img(p)
        k = [kk for kk in ORDER if V1.INFO[kk]['name'] + ' · mira esto' in texts[p - 1]][0]
        for bill, _ in FIG[k]['plan_intro']:
            c0 = COLORS[bill][0]
            tint = '#' + ''.join('%02x' % round(0.78 * int(c0[i:i + 2], 16) + 0.22 * int('1d4ed8'[i - 1:i + 1], 16)) for i in (1, 3, 5))
            cs = components(mask_cols(im, [c0, tint], tol=10))
            w, h, sl = cs[0]
            # el relleno queda dentro del trazo del borde (0,6 mm): se suma el trazo para medir de eje a eje
            measured.append((k, bill, w + 0.6, h + 0.6))
            row('Impresión 1:1', f'{V1.INFO[k]["name"]}: billete de {bill} en el plano (pág. {p})', '156 × 69 mm',
                f'{w + 0.6:.1f} × {h + 0.6:.1f} mm'.replace('.', ','), abs(w + 0.6 - 156) < 1.0 and abs(h + 0.6 - 69) < 1.0)
    # regla vertical del Liqui liqui (como C3): marcas de cm cada 10 mm
    # recuadros «tamaño real» de Revisa (algunos)
    REAL = [('liquiliqui', 7), ('turpial', 3), ('curiara', 3), ('cuatro', 4), ('cuatro', 19)]
    for k, i in REAL:
        m = carga.model(k)
        rv = FIG[k]['revisa'][i]
        paper = m.steps[18]['before'] if rv['real'] == 'paso18' else m.steps[i - 1]['after']
        lo, hi = paper.bounds()
        ew, eh = (hi[0] - lo[0]) * 10, (hi[1] - lo[1]) * 10
        pgs = [p for p in range(1, npag + 1) if f'{V1.INFO[k]["name"]} · paso {i} de' in texts[p - 1] and 'revisa antes de seguir' in texts[p - 1].lower()]
        im = page_img(pgs[-1])
        bills = {f.bill for f in paper.facets}
        cols = [c for b in bills for c in COLORS[b][:2]]
        mk = mask_cols(im, cols)
        best = None
        for w, h, sl in components(mk, 2.5):
            d = abs(w - ew) + abs(h - eh)
            if best is None or d < best[0]:
                best = (d, w, h)
        _, w, h = best
        row('Impresión 1:1', f'{V1.INFO[k]["name"]} paso {i}: «Revisa» en tamaño real (relleno, sin trazo)',
            f'{ew:.1f} × {eh:.1f} mm'.replace('.', ','), f'{w:.1f} × {h:.1f} mm'.replace('.', ','), abs(w - ew) < 1.2 and abs(h - eh) < 1.2)
    shutil.rmtree(tmp, ignore_errors=True)


    # ------------------------------------------------------------------ 4. contraste de los textos
    def lum(hx):
        c = np.array([int(hx[i:i + 2], 16) for i in (1, 3, 5)]) / 255
        c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


    def cr(a, b):
        la, lb = lum(a), lum(b)
        return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


    PAIRS = [('texto', '#10231e', '#ffffff'), ('texto en tarjetas', '#10231e', '#f4f6f4'), ('texto gris (--mut)', '#4c5f58', '#f4f6f4'),
             ('naranja de acciones (números 1-2-3)', '#c2410c', '#ffffff'), ('naranja sobre crema (avisos)', '#c2410c', '#fff1e6'),
             ('naranja del kicker (--acc)', '#b4532a', '#ffffff'), ('«pág. N» sobre crema', '#b4532a', '#fff1e6'),
             ('azul de medidas', '#1d4ed8', '#ffffff'), ('rótulos sobre billete 500 Bs.S', '#1d2a26', '#93c6cf'),
             ('rótulos sobre billete 100 Bs.F', '#1d2a26', '#f0b98d'), ('rótulos sobre billete 500 Bs.F', '#1d2a26', '#9fcca7'),
             ('nombres de piezas en el plano', '#10231e', '#93c6cf'), ('Revisa: título verde', '#1f5b4c', '#f1f7f3'),
             ('piezas apagadas del mini plano', '#3d4f48', '#ffffff'), ('rojo «corta»', '#b91c1c', '#ffffff')]
    for name, fg, bg in PAIRS:
        c = cr(fg, bg)
        row('Contraste', name, '≥ 4,5:1', f'{c:.1f}:1'.replace('.', ','), c >= 4.5)

    # ------------------------------------------------------------------ 5. rótulos cortados o encimados (medidos en Chrome)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context('', executable_path=chrome_path(), headless=True)
        pg = ctx.new_page()
        pg.set_viewport_size({'width': 690, 'height': 1000})
        pg.emulate_media(media='print')
        pg.goto('file://' + V2HTML, wait_until='networkidle')
        pg.evaluate('document.fonts.ready')
        pg.wait_for_timeout(500)
        res = pg.evaluate('''() => {
          const out = {clip: [], over: [], n: 0};
          for (const s of document.querySelectorAll('svg')) {
            const sr = s.getBoundingClientRect();
            if (sr.width < 20) continue;
            const ts = [...s.querySelectorAll('text')].filter(t => t.textContent.trim().length > 1 && !/[✂]/.test(t.textContent));
            const rs = ts.map(t => t.getBoundingClientRect());
            out.n += ts.length;
            const sec = s.closest('section');
            const where = sec ? (sec.dataset.fig || '') + ':' + (sec.dataset.step || sec.dataset.open || sec.className) : '?';
            rs.forEach((r, i) => {
              if (r.left < sr.left - 1 || r.right > sr.right + 1 || r.top < sr.top - 1 || r.bottom > sr.bottom + 1)
                out.clip.push(where + ' «' + ts[i].textContent + '»');
            });
            for (let i = 0; i < rs.length; i++) for (let j = i + 1; j < rs.length; j++) {
              const a = rs[i], b = rs[j];
              const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
              if (w > 0 && h > 0) {
                const ar = Math.min(a.width * a.height, b.width * b.height);
                if (w * h > 0.12 * ar) out.over.push(where + ' «' + ts[i].textContent + '» / «' + ts[j].textContent + '»');
              }
            }
          }
          return out; }''')
        ctx.close()
    row('Rótulos', 'Rótulos de los dibujos revisados', '—', res['n'], True)
    row('Rótulos', 'Rótulos cortados por el borde del dibujo', '0', len(res['clip']), not res['clip'])
    row('Rótulos', 'Rótulos encimados (más del 12 % de su caja)', '0', len(res['over']), not res['over'])

    # ------------------------------------------------------------------ 6. resumen de vistas 3D
    meta = INFO['meta']
    two = sorted([k for k, v in meta.items() if v['views'] >= 2], key=lambda s: (ORDER.index(s.split(':')[0]), int(s.split(':')[1])))
    hard_no3d = sorted([k for k, v in meta.items() if v['hard'] and v['views'] == 0], key=lambda s: (ORDER.index(s.split(':')[0]), int(s.split(':')[1])))
    one = [k for k, v in meta.items() if v['views'] == 1]
    none = [k for k, v in meta.items() if v['views'] == 0]

    print('| Sección | Qué se comprobó | v1 / esperado | v2 | ¿Coincide? |\n|---|---|---|---|---|')
    for r in rows:
        print('| ' + ' | '.join(r) + ' |')
    print(f'\nPáginas: {npag}. Pasos con 2 vistas 3D: {len(two)}; con 1: {len(one)}; sin 3D: {len(none)}.')
    if v1 is not None:
        print('Medidas azules del v1 revisadas:', total_dims)
    if res['clip']:
        print('Cortados:', res['clip'][:20])
    if res['over']:
        print('Encimados:', res['over'][:30])
    print('\nTODO OK' if not fails else f'\nHAY {len(fails)} DIFERENCIAS')
    json.dump(dict(rows=rows, pages=npag, two=two, hard_no3d=hard_no3d, one=sorted(one), none=sorted(none), clip=res['clip'], over=res['over'],
                   measured=measured), open(os.path.join(HERE, 'salida', 'verificacion.json'), 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
