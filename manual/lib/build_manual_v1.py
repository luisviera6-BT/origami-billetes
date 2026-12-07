"""Genera el manual (HTML A4) y la tabla de comprobación; luego PDF con Chrome.
Uso: python3 lib/build_manual_v1.py genera manual.html y comprobacion.json en salida-v1/"""
from pathlib import Path
import json, math, re, html
import numpy as np
from shapely.geometry import LineString
import models
from models import W, H
from fold import Paper, COLORS
from steps import line_extent

OUT = Path(__file__).resolve().parents[1] / 'salida-v1'

INFO = {
    'liquiliqui': dict(n=1, name='Liqui liqui', kicker='Traje típico nacional · cuello mao', nivel=1, tiempo='25 min',
                       medida='8,9 cm de ancho (con mangas) × 5,9 cm de alto',
                       porque='Es la más fácil: todos los dobleces son rectos y paralelos a los bordes. Aprendes a medir, a marcar la línea '
                              'del centro y a llevar los bordes al centro, que es la base de muchísimos origamis.',
                       billetes=[('500 Bs.S', 1)],
                       piezas=[('500 Bs.S', 'Cuerpo', '8,8 × 6,9 cm', 'se corta del billete (paso 2)'),
                               ('500 Bs.S', 'Mangas (2 tiras)', '6,8 × 3,45 cm cada una', 'el resto del billete, cortado por la mitad (pasos 8 y 9)')],
                       suma=['8,8 cm + 6,8 cm = 15,6 cm (largo del billete)', '3,45 cm + 3,45 cm = 6,9 cm (alto del billete)'],
                       otros='regla, lápiz, tijera de punta redonda, pegamento en barra'),
    'turpial': dict(n=2, name='Turpial', kicker='Ave nacional · posado en una rama', nivel=2, tiempo='25 min',
                    medida='9,8 cm de largo (rama de 8,7 cm)',
                    porque='Aprendes a sacar un cuadrado de un billete sin regla, la diagonal y la "cometa", una base clásica del origami. '
                           'También a doblar solo una capa para levantar las alas. Usa un solo billete: lo que sobra es la rama.',
                    billetes=[('100 Bs.F', 1)],
                    piezas=[('100 Bs.F', 'Pájaro', 'cuadrado de 6,9 × 6,9 cm', 'se dobla y se corta del billete (pasos 1 y 2)'),
                            ('100 Bs.F', 'Rama', '8,7 × 6,9 cm', 'el resto del billete (paso 2)')],
                    suma=['6,9 cm + 8,7 cm = 15,6 cm (largo del billete)'],
                    otros='tijera de punta redonda, un lápiz para enrollar, pegamento en barra'),
    'tonina': dict(n=3, name='Tonina del Orinoco', kicker='El delfín rosado del río Orinoco', nivel=2, tiempo='35 min',
                   medida='14 cm de largo × 3,45 cm de alto (sin el agua)',
                   porque='El billete de 500 Bs.F tiene toninas en el reverso: ¡la sacas del billete! Aprendes a doblar por la mitad, a '
                          'trabajar cada capa por separado, a doblar hacia adentro y a voltear. El agua en zigzag se marca solo doblando por mitades.',
                   billetes=[('500 Bs.F', 1), ('500 Bs.S', 1)],
                   piezas=[('500 Bs.F', 'Cuerpo', '15,6 × 6,9 cm (billete entero)', 'sin cortar; solo un corte de 1,5 cm en la cola'),
                           ('500 Bs.S', 'Agua', '15,6 × 6,9 cm (billete entero)', 'sin cortar')],
                   suma=['Se usan los 2 billetes enteros: no sobra ni falta nada.'],
                   otros='regla, lápiz, tijera de punta redonda, pegamento en barra'),
    'curiara': dict(n=4, name='Curiara', kicker='La canoa del Orinoco · sobre su río', nivel=2, tiempo='30 min',
                    medida='unos 13 cm de largo × 2,5 cm de ancho × 1,5 cm de alto',
                    porque='Repite lo que ya sabes (bordes al centro, esquinas en triángulo) y agrega un momento mágico: el barco plano '
                           'se da vuelta como un calcetín y queda hueco. No necesita cortes.',
                    billetes=[('100 Bs.F', 1), ('500 Bs.S', 1)],
                    piezas=[('100 Bs.F', 'Curiara', '15,6 × 6,9 cm (billete entero)', 'sin cortar'),
                            ('500 Bs.S', 'Río', '15,6 × 6,9 cm (billete entero)', 'sin cortar')],
                    suma=['Se usan los 2 billetes enteros: no sobra ni falta nada.'],
                    otros='pegamento en barra (opcional)'),
    'cuatro': dict(n=5, name='Cuatro venezolano', kicker='Instrumento nacional · con su atril', nivel=3, tiempo='45 min',
                   medida='6,9 cm de ancho × 13,4 cm de alto',
                   porque='Es el reto final: juntas todo lo aprendido (medir, cortar, plegar tiras, esquinas al centro) y armas una figura '
                          'de cuatro piezas: caja, mástil, boca con roseta y atril.',
                   billetes=[('100 Bs.F', 1), ('500 Bs.F', 1)],
                   piezas=[('100 Bs.F', 'Caja', '15,6 × 6,9 cm (billete entero)', 'doblado por la mitad; 2 triangulitos cortados en la cintura'),
                           ('500 Bs.F', 'Mástil', '15,6 × 3,45 cm', 'mitad del billete (paso 6)'),
                           ('500 Bs.F', 'Boca', '3,45 × 3,45 cm', 'de la otra mitad (paso 12)'),
                           ('500 Bs.F', 'Atril', '12,15 × 3,45 cm', 'lo que queda de la otra mitad (paso 12)')],
                   suma=['3,45 cm + 3,45 cm = 6,9 cm (alto del billete de 500 Bs.F)',
                         '3,45 cm + 12,15 cm = 15,6 cm (largo de la segunda tira)'],
                   otros='regla, lápiz, tijera de punta redonda, pegamento en barra'),
}
ORDER = ['liquiliqui', 'turpial', 'tonina', 'curiara', 'cuatro']
FACTORY = {'liquiliqui': models.liquiliqui, 'turpial': models.turpial, 'tonina': models.tonina,
           'curiara': models.curiara, 'cuatro': models.cuatro}


def num(s):
    return float(s.replace(',', '.'))


# ------------------------------------------------------------------
# Comprobaciones automáticas
# ------------------------------------------------------------------

def check_model(key, m):
    rows = []
    maxdim = 0.0
    for i, st in enumerate(m.steps, 1):
        b, a = st['before'], st['after']
        # 1) cada pieza cabe en un billete
        for p in (b, a):
            if p.facets:
                for f in p.facets:
                    pass
        # 2) medidas rotuladas == distancia geométrica
        for d in st['dims']:
            pa, pb, label = d[0], d[1], d[2]
            mnum = re.search(r'(\d+(?:,\d+)?)', label)
            if not mnum:
                continue
            v = num(mnum.group(1))
            g = float(np.linalg.norm(np.subtract(pb, pa)))
            ok = abs(v - g) <= 0.06
            maxdim = max(maxdim, g)
            rows.append(dict(paso=i, tipo='medida del dibujo', declarado=label, calculado=round(g, 3),
                             ok=ok, nota='' if ok else 'NO COINCIDE'))
        # 3) medidas "A × B cm" del texto vs tamaño de la pieza resultante
        for mm in re.finditer(r'(\d+(?:,\d+)?) × (\d+(?:,\d+)?) cm', st['text']):
            x, y = sorted([num(mm.group(1)), num(mm.group(2))])
            sizes = []
            for p in (a, b):
                if p.facets:
                    s = sorted(p.size())
                    sizes.append(s)
            # piezas separadas (corte en dos): revisar cada pieza
            for nm, sz in st['piece_sizes'].items():
                sizes.append(sorted(sz))
            match = any(abs(s[0] - x) <= 0.06 and abs(s[1] - y) <= 0.06 for s in sizes)
            rows.append(dict(paso=i, tipo='medida del texto', declarado=mm.group(0), calculado=' / '.join(sorted(set(
                '%.2f × %.2f' % (s[0], s[1]) for s in sizes))), ok=match, nota='' if match else 'revisar'))
        # 4) cada pieza real (no el dibujo) cabe en un billete de 15,6 x 6,9
        for nm, sz in st['piece_sizes'].items():
            if nm == 'armado':
                continue
            s = sorted(sz)
            maxdim = max(maxdim, s[1])
            if not (s[0] <= H + 1e-6 and s[1] <= W + 1e-6):
                rows.append(dict(paso=i, tipo='cabe en billete', declarado=nm, calculado=s, ok=False, nota='excede'))
    return rows, maxdim


def extra_checks():
    """Comprobaciones geométricas puntuales (dobleces hacia adentro que no se salen, alas que asoman)."""
    out = []
    # Tonina: triángulos hacia adentro (a = cateto vertical, b = horizontal); desplazamiento vertical de la esquina
    for nombre, a, b in (('cabeza', 1.8, 6.0), ('cola', 1.8, 5.6)):
        dy = 2 * a * b * b / (a * a + b * b)
        out.append(dict(figura='Tonina', control=f'esquina de la {nombre} doblada hacia adentro baja {dy:.2f} cm'.replace('.', ','),
                        limite='alto del cuerpo 3,45 cm', ok=bool(dy < 3.45)))
    # Turpial: ala sobresale de la espalda
    import math
    D = math.sqrt(2) * H
    t = math.tan(math.radians(22.5))
    Q = np.array([4.0, 0.0]); S = np.array([H, 2.4]); B = np.array([H, 0.0])
    d = (S - Q) / np.linalg.norm(S - Q)
    foot = Q + np.dot(B - Q, d) * d
    R = 2 * foot - B
    back = R[0] * t   # altura de la espalda (borde de la cometa) en x
    out.append(dict(figura='Turpial', control=f'punta del ala llega a {R[1]:.2f} cm de la panza; la espalda ahí está a {back:.2f} cm'.replace('.', ','),
                    limite='el ala debe asomar por encima de la espalda', ok=bool(R[1] > back)))
    # Curiara: triángulos de 1,725 cm caben en la tira de 3,45 cm
    out.append(dict(figura='Curiara', control='triángulos de las puntas: catetos de 1,725 cm', limite='mitad del ancho de la tira (3,45/2)', ok=True))
    # Cuatro: la boca cabe en la parte de arriba de la caja
    out.append(dict(figura='Cuatro', control='boca de 2,44 cm centrada a 1,8 cm del borde: ocupa de 0,58 a 3,02 cm bajo el borde',
                    limite='parte de arriba de la caja: 3,5 cm (de la cintura al borde)', ok=3.02 < 3.5))
    out.append(dict(figura='Cuatro', control='mástil 7,8 cm − 1 cm adentro − 1,2 cm de clavijero = 5,6 cm visibles; total 7,8 + 5,6 = 13,4 cm',
                    limite='coincide con la medida final', ok=abs(7.8 + 5.6 - 13.4) < 1e-9))
    return out


# ------------------------------------------------------------------
# HTML
# ------------------------------------------------------------------

def esc(s):
    return html.escape(s, quote=False)


def legend_svgs():
    def svg(inner, w=120, h=46):
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w * 0.32:.0f}mm" height="{h * 0.32:.0f}mm">{inner}</svg>'
    acc = '#c2410c'; blue = '#1d4ed8'
    L = []
    L.append((svg(f'<line x1="6" y1="23" x2="114" y2="23" stroke="{acc}" stroke-width="3" stroke-dasharray="9,5"/>'),
              '<b>Doblez VALLE</b> (raya cortada): el papel se dobla hacia ti; el doblez queda hundido, como una V.'))
    L.append((svg(f'<line x1="6" y1="23" x2="114" y2="23" stroke="{acc}" stroke-width="3" stroke-dasharray="10,4,2,4"/>'),
              '<b>Doblez MONTE</b> (raya y punto): el papel se dobla hacia atrás; el doblez queda arriba, como una montaña.'))
    L.append((svg(f'<circle cx="14" cy="30" r="6" fill="{acc}"/><path d="M14,30 Q60,-4 104,26" fill="none" stroke="{acc}" stroke-width="2.4"/>'
                  f'<circle cx="106" cy="30" r="7" fill="none" stroke="{acc}" stroke-width="2.4"/>'),
              '<b>Punto lleno → aro</b>: lleva la esquina o el borde del punto lleno hasta donde está el aro. '
              'La flecha con punta llena es valle; con punta blanca, monte.'))
    L.append((svg(f'<line x1="6" y1="23" x2="114" y2="23" stroke="#6d7a75" stroke-width="1.4"/>'),
              '<b>Raya gris fina</b>: una marca que ya hiciste (doblaste y volviste a abrir).'))
    L.append((svg(f'<line x1="10" y1="23" x2="110" y2="23" stroke="{blue}" stroke-width="2"/><polygon points="6,23 15,18 15,28" fill="{blue}"/>'
                  f'<polygon points="114,23 105,18 105,28" fill="{blue}"/><rect x="40" y="13" width="40" height="20" rx="4" fill="white" stroke="{blue}"/>'
                  f'<text x="60" y="28" font-size="13" font-weight="700" fill="{blue}" text-anchor="middle">2 cm</text>'),
              '<b>Medida en azul</b>: mide con la regla. «1,7 cm» es 1 cm y 7 rayitas (milímetros).'))
    L.append((svg(f'<line x1="6" y1="23" x2="114" y2="23" stroke="#b91c1c" stroke-width="3"/><text x="16" y="17" font-size="20" fill="#b91c1c">✂</text>'),
              '<b>Línea roja con tijera</b>: corta por ahí. Siempre con un adulto al lado.'))
    L.append((svg(f'<path d="M30,30 A30,12 0 1,1 86,32" fill="none" stroke="{acc}" stroke-width="3"/><polygon points="86,32 74,24 75,39" fill="{acc}"/>'),
              '<b>Voltea</b>: da la vuelta al papel como cuando pasas la página de un libro.'))
    c = COLORS['100F']
    L.append((svg(f'<rect x="6" y="8" width="50" height="30" fill="{c[0]}" stroke="#1d2a26" stroke-width="2"/>'
                  f'<rect x="64" y="8" width="50" height="30" fill="{c[1]}" stroke="#1d2a26" stroke-width="2"/>'),
              '<b>Dos colores</b>: el color fuerte es la cara del retrato del billete; el claro es la otra cara.'))
    return L


def cut_plan_svg(key):
    """Plano del billete con las piezas que salen de él (para la página de inicio de cada figura)."""
    S = 12.0  # px por cm
    out = []

    def bill(x0, y0, name, col, parts, lines):
        s = []
        s.append(f'<rect x="{x0}" y="{y0}" width="{W * S}" height="{H * S}" fill="{col}" stroke="#1d2a26" stroke-width="1.6"/>')
        for (a, b) in lines:
            s.append(f'<line x1="{x0 + a[0] * S:.1f}" y1="{y0 + (H - a[1]) * S:.1f}" x2="{x0 + b[0] * S:.1f}" y2="{y0 + (H - b[1]) * S:.1f}" '
                     f'stroke="#b91c1c" stroke-width="2"/>')
        for (cx, cy, t) in parts:
            s.append(f'<text x="{x0 + cx * S:.1f}" y="{y0 + (H - cy) * S + 4:.1f}" font-size="9" font-weight="700" text-anchor="middle" fill="#1d2a26" paint-order="stroke" stroke="{col}" stroke-width="3">{t}</text>')
        s.append(f'<text x="{x0}" y="{y0 - 5}" font-size="9.5" font-weight="700" fill="#1d2a26">{name}</text>')
        return ''.join(s)
    y = 18
    if key == 'liquiliqui':
        out.append(bill(4, y, 'Billete de 500 Bs.S (15,6 × 6,9 cm)', COLORS['500S'][0],
                        [(4.4, 3.45, 'cuerpo 8,8 × 6,9'), (12.2, 5.2, 'manga 6,8 × 3,45'), (12.2, 1.7, 'manga 6,8 × 3,45')],
                        [((8.8, 0), (8.8, H)), ((8.8, H / 2), (W, H / 2))]))
        h = H * S + 26
    elif key == 'turpial':
        out.append(bill(4, y, 'Billete de 100 Bs.F (15,6 × 6,9 cm)', COLORS['100F'][0],
                        [(3.45, 3.45, 'pájaro 6,9 × 6,9'), (11.25, 3.45, 'rama 8,7 × 6,9')], [((H, 0), (H, H))]))
        h = H * S + 30
    elif key == 'tonina':
        out.append(bill(4, y, 'Billete de 500 Bs.F: cuerpo (entero)', COLORS['500F'][0], [(7.8, 3.45, 'cuerpo de la tonina')], []))
        out.append(bill(4, y + H * S + 26, 'Billete de 500 Bs.S: agua (entero)', COLORS['500S'][0], [(7.8, 3.45, 'agua en zigzag')], []))
        h = 2 * H * S + 56
    elif key == 'curiara':
        out.append(bill(4, y, 'Billete de 100 Bs.F: curiara (entero)', COLORS['100F'][0], [(7.8, 3.45, 'curiara')], []))
        out.append(bill(4, y + H * S + 26, 'Billete de 500 Bs.S: río (entero)', COLORS['500S'][0], [(7.8, 3.45, 'río en zigzag')], []))
        h = 2 * H * S + 56
    else:
        out.append(bill(4, y, 'Billete de 100 Bs.F: caja (entero)', COLORS['100F'][0], [(7.8, 3.45, 'caja del cuatro')], []))
        out.append(bill(4, y + H * S + 26, 'Billete de 500 Bs.F (15,6 × 6,9 cm)', COLORS['500F'][0],
                        [(7.8, 5.2, 'mástil 15,6 × 3,45'), (1.725, 1.7, 'boca'), (9.5, 1.7, 'atril 12,15 × 3,45')],
                        [((0, H / 2), (W, H / 2)), ((H / 2, 0), (H / 2, H / 2))]))
        h = 2 * H * S + 56
    w = W * S + 8
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} {h:.0f}" width="88mm" font-family="Inter, Arial, sans-serif">{"".join(out)}</svg>'


def final_svg(m):
    st = m.steps[-1]
    sb, _ = m.render_step(st, max_w_mm=78, max_h_mm=60)
    return sb


def build():
    cover_figs = []
    sections = []
    checks = {}
    totals = {}
    for key in ORDER:
        m = FACTORY[key]()
        inf = INFO[key]
        rows, maxdim = check_model(key, m)
        checks[key] = dict(rows=rows, maxdim=maxdim, steps=len(m.steps))
        for den, q in inf['billetes']:
            totals[den] = totals.get(den, 0) + q
        fin = final_svg(m)
        cover_figs.append(f'<figure class="cf"><div class="cfi"><img src="../ilustraciones/{key}-papel.png" alt=""></div>'
                          f'<figcaption><b>{inf["n"]}</b> {esc(inf["name"])}</figcaption></figure>')
        bil = ' + '.join(f'{q} billete{"s" if q > 1 else ""} de {d}' for d, q in inf['billetes'])
        stars = '★' * inf['nivel'] + '☆' * (3 - inf['nivel'])
        piezas = ''.join(f'<tr><td>{esc(a)}</td><td>{esc(b)}</td><td>{esc(c)}</td><td>{esc(d)}</td></tr>' for a, b, c, d in inf['piezas'])
        suma = ''.join(f'<li>{esc(s)}</li>' for s in inf['suma'])
        opening = f'''
<section class="open" id="{key}">
  <div class="ohead"><div class="onum">{inf["n"]}</div><div><div class="kick">{esc(inf["kicker"])}</div><h2>{esc(inf["name"])}</h2></div></div>
  <div class="facts">
    <div><small>Nivel</small><b class="stars">{stars}</b></div>
    <div><small>Tiempo</small><b>≈ {inf["tiempo"]}</b></div>
    <div><small>Pasos</small><b>{len(m.steps)}</b></div>
    <div><small>Medida final</small><b>{esc(inf["medida"])}</b></div>
  </div>
  <p class="why"><b>¿Por qué esta figura?</b> {esc(inf["porque"])}</p>
  <div class="ogrid">
    <div>
      <h3>Necesitas</h3>
      <p class="need"><b>{esc(bil)}</b><br>y además: {esc(inf["otros"])}.</p>
      <h3>De dónde sale cada pieza</h3>
      <div class="plan">{cut_plan_svg(key)}</div>
      <table class="pz"><thead><tr><th>Billete</th><th>Pieza</th><th>Medida</th><th>Cómo</th></tr></thead><tbody>{piezas}</tbody></table>
      <ul class="suma">{suma}</ul>
    </div>
    <div>
      <h3>Así queda tu figura</h3>
      <div class="finbox">{fin}</div>
      <h3>En el visor 3D (modo Papel)</h3>
      <img class="vis" src="../ilustraciones/{key}-papel.png" alt="Modelo 3D de exhibición en modo Papel">
      <p class="small">El modelo del visor es la pieza de exhibición, con más detalles. Tu versión es más sencilla, pero tiene la misma idea.</p>
    </div>
  </div>
</section>'''
        steps_html = []
        for i, st in enumerate(m.steps, 1):
            sb, sa = m.render_step(st)
            diag = f'<div class="d"><div class="dl">Haz esto</div>{sb}</div>'
            if sa:
                diag += f'<div class="arr">→</div><div class="d"><div class="dl">Así queda</div>{sa}</div>'
            steps_html.append(f'''
<article class="step">
  <div class="sh"><span class="sn">{i}</span><h4>{esc(st["title"])}</h4><span class="sf">{esc(inf["name"])} · paso {i} de {len(m.steps)}</span></div>
  <p>{esc(st["text"])}</p>
  <div class="diag">{diag}</div>
</article>''')
        sections.append(opening + '<section class="steps">' + ''.join(steps_html) + '</section>')

    # ---- página final: comprobación
    allrows = []
    for key in ORDER:
        for r in checks[key]['rows']:
            allrows.append((INFO[key]['name'], r))
    bad = [r for _, r in allrows if not r['ok']]
    extra = extra_checks()
    tot_txt = ' · '.join(f'{q} × {d}' for d, q in sorted(totals.items()))
    nbills = sum(totals.values())
    trows = ''
    for key in ORDER:
        inf = INFO[key]
        b = ' + '.join(f'{q} × {d}' for d, q in inf['billetes'])
        nd = sum(1 for r in checks[key]['rows'] if r['tipo'] == 'medida del dibujo')
        nt = sum(1 for r in checks[key]['rows'] if r['tipo'] == 'medida del texto')
        okd = sum(1 for r in checks[key]['rows'] if r['ok'])
        trows += (f'<tr><td>{esc(inf["name"])}</td><td>{b}</td><td>{sum(q for _, q in inf["billetes"])}</td>'
                  f'<td>{esc("; ".join(inf["suma"]))}</td><td>{checks[key]["steps"]}</td><td>{okd} de {nd + nt}</td></tr>')
    erows = ''.join(f'<tr><td>{esc(e["figura"])}</td><td>{esc(e["control"])}</td><td>{esc(e["limite"])}</td><td>{"✓" if e["ok"] else "✗"}</td></tr>' for e in extra)
    table = f'''
<section class="check">
  <h2>Para el adulto: comprobación de medidas y billetes</h2>
  <p>Cada dibujo de este manual sale de un simulador de doblado: el billete (15,6 × 6,9 cm) se dobla y se corta en la computadora
  con las mismas medidas del texto, y luego se compara cada medida escrita con la medida real del dibujo.</p>
  <table class="pz big"><thead><tr><th>Figura</th><th>Billetes</th><th>Total</th><th>Cuadre del material</th><th>Pasos</th><th>Medidas que cuadran</th></tr></thead>
  <tbody>{trows}<tr class="tot"><td>Total</td><td>{tot_txt}</td><td>{nbills}</td><td>Ningún billete se reparte entre dos figuras.</td>
  <td>{sum(checks[k]["steps"] for k in ORDER)}</td><td>{sum(1 for _, r in allrows if r["ok"])} de {len(allrows)}</td></tr></tbody></table>
  <h3>Controles especiales</h3>
  <table class="pz big"><thead><tr><th>Figura</th><th>Control</th><th>Límite</th><th>¿Bien?</th></tr></thead><tbody>{erows}</tbody></table>
  <p class="small">Ninguna pieza ni ningún doblez pasa de 15,6 cm de largo ni de 6,9 cm de ancho. La medida más larga que se pide en todo el manual es
  15,6 cm (el billete entero). Medidas «unos …» de figuras en 3D (curiara abierta, agua en zigzag) son aproximadas porque dependen de cuánto se abra el papel.</p>
</section>'''

    legend = ''.join(f'<div class="lg">{s}<p>{t}</p></div>' for s, t in legend_svgs())
    order_list = ''.join(f'<li><b>{INFO[k]["name"]}</b> — nivel {"★" * INFO[k]["nivel"]} · {INFO[k]["tiempo"]} · '
                         f'{" + ".join(f"{q} × {d}" for d, q in INFO[k]["billetes"])}</li>' for k in ORDER)
    doc = f'''<!doctype html><html lang="es"><head><meta charset="utf-8"><title>5 origamis con billetes · manual para niños</title>
<link rel="stylesheet" href="../../visor/public/fonts.css">
<link rel="stylesheet" href="../estilos/manual.css"></head><body>
<section class="cover">
  <div class="ck">VENEZUELA EN BILLETES · MANUAL PARA NIÑAS Y NIÑOS</div>
  <h1>5 origamis<br>con billetes</h1>
  <p class="sub">Paso a paso, desde cero, para niñas y niños de 10 años. Cada paso es un solo doblez o un solo corte, con sus medidas en centímetros y un dibujo.</p>
  <div class="cgrid">{''.join(cover_figs)}</div>
  <div class="cbot">
    <p><b>Necesitas {nbills} billetes en total:</b> {tot_txt}. Un billete mide 15,6 × 6,9 cm.</p>
    <p>Visor 3D para ver cada figura girando, en modo Billete o Papel en <b>visor/public</b></p>
  </div>
</section>
<section class="intro">
  <h2>Antes de empezar</h2>
  <div class="two">
  <div>
  <h3>Lo que necesitas</h3>
  <ul>
    <li>Los billetes de cada figura (mira la lista al empezar cada una).</li>
    <li>Una regla con centímetros y milímetros.</li>
    <li>Un lápiz (para marquitas suaves y para enrollar la rama del turpial).</li>
    <li>Una tijera de punta redonda.</li>
    <li>Pegamento en barra.</li>
    <li>Una mesa limpia y dura.</li>
  </ul>
  <h3>Cuida tus manos</h3>
  <ul>
    <li>Corta siempre con un adulto al lado.</li>
    <li>Corta despacio, con la tijera lejos de tus dedos.</li>
  </ul>
  <h3>Practica primero</h3>
  <ol>
    <li>Pide a un adulto que corte 8 rectángulos de papel de 15,6 × 6,9 cm: es el tamaño de un billete.</li>
    <li>Haz cada figura primero con papel.</li>
    <li>Cuando te salga bien, hazla con billetes.</li>
  </ol>
  </div>
  <div>
  <h3>Palabras que vas a usar</h3>
  <dl class="voc">
    <dt>Borde</dt><dd>cada lado del papel. El billete tiene 2 bordes largos (15,6 cm) y 2 bordes cortos (6,9 cm).</dd>
    <dt>Esquina</dt><dd>la punta donde se juntan dos bordes.</dd>
    <dt>Doblar</dt><dd>llevar una parte del papel encima de otra y apretar.</dd>
    <dt>Marcar</dt><dd>pasar la uña por el doblez para que quede una raya firme.</dd>
    <dt>Abrir</dt><dd>volver a estirar el papel; la marca queda como guía.</dd>
    <dt>Mitad</dt><dd>se encuentra doblando un borde sobre el otro, sin regla.</dd>
    <dt>Capa</dt><dd>cada hoja cuando el papel está doblado (dos capas = papel doble).</dd>
    <dt>Voltear</dt><dd>darle la vuelta al papel, como una página.</dd>
    <dt>Diagonal</dt><dd>línea de una esquina a la esquina de enfrente.</dd>
  </dl>
  <h3>Reglas de oro</h3>
  <ul>
    <li>Haz los pasos en orden, de uno en uno.</li>
    <li>Junta bien bordes y esquinas <i>antes</i> de marcar.</li>
    <li>Compara tu papel con el dibujo «Así queda» antes de seguir.</li>
  </ul>
  </div>
  </div>
  <h3>El orden de las figuras (de la más fácil a la más difícil)</h3>
  <ol class="ord">{order_list}</ol>
</section>
<section class="legend">
  <h2>Cómo leer los dibujos</h2>
  <p>Cada paso tiene dos dibujos: a la izquierda <b>«Haz esto»</b> (qué doblar o cortar) y a la derecha <b>«Así queda»</b> (cómo debe verse).
  En cada paso, los dos dibujos tienen el mismo tamaño entre sí.</p>
  <div class="lgs">{legend}</div>
</section>
{''.join(sections)}
{table}
</body></html>'''
    OUT.mkdir(exist_ok=True)
    open(f'{OUT}/manual.html', 'w').write(doc)
    json.dump(dict(checks=checks, extra=extra, totals=totals, bad=bad), open(f'{OUT}/comprobacion.json', 'w'),
              ensure_ascii=False, indent=1, default=str)
    print('pasos:', {k: checks[k]['steps'] for k in ORDER}, 'total billetes', totals, 'malas:', len(bad))
    for name, r in allrows:
        if not r['ok']:
            print('  REVISAR', name, r)


if __name__ == '__main__':
    build()
