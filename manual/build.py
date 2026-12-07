"""Genera el manual v2 en salida/ con python3 build.py."""
from navegador import chrome_path
import html, json, math, os, re, subprocess, sys, tempfile
import numpy as np
from shapely.geometry import Polygon, LineString, Point, box
from shapely.ops import unary_union

import carga
import fold, steps
from fold import COLORS, svg_state, BILL_W, BILL_H
import iso3d as I
from iso3d import ACC, BLUE, INK, GRAY, RED
import plans, kp2, isokp
from contenido import FIG
import build_manual_v1 as V1

HERE = carga.HERE
OUT = os.path.join(HERE, 'salida')
PDF = os.path.join(OUT, 'Manual-5-origamis-ninos-v2.pdf')
ORDER = carga.ORDER
NAME = {k: V1.INFO[k]['name'] for k in ORDER}
DEN = {'100F': '100 Bs.F', '500F': '500 Bs.F', '500S': '500 Bs.S'}
PAGE_H_MM = 297 - 13 - 14
PX_MM = 96 / 25.4


def esc(s):
    return html.escape(s, quote=False)


# =============================================================== 2D «Haz esto» / «Así queda» con rótulos
LAB = 13


def _bounds_k(st, max_w, max_h, ext_extra=()):
    """Misma cuenta que steps.render_step para la escala k (mm por cm)."""
    b, a = st['before'], st['after']
    if not b.facets:
        E = np.array(st['ext'], float)
        lo1, hi1 = E.min(0), E.max(0)
        lo2, hi2 = lo1, hi1
    else:
        lo1, hi1 = b.bounds()
        lo2, hi2 = a.bounds()
    if st['show_after']:
        lo, hi = np.minimum(lo1, lo2), np.maximum(hi1, hi2)
    else:
        lo, hi = lo1, hi1
    ext = list(st.get('ext') or []) + list(ext_extra)
    if ext:
        E = np.array(ext, float)
        lo, hi = np.minimum(lo, E.min(0)), np.maximum(hi, E.max(0))
    if any(o[0] in ('turn', 'turn_v', 'rotate') for o in st['ann']):
        hi = hi + np.array([0, 1.7])
        lo = lo - np.array([0, 0.3])
    for d in st['dims']:
        a_, b_, txt = np.asarray(d[0], float), np.asarray(d[1], float), d[2]
        off = d[3] if len(d) > 3 else 0.6
        dd = (b_ - a_) / np.linalg.norm(b_ - a_)
        nn = np.array([-dd[1], dd[0]]) * off
        mid = (a_ + b_) / 2 + nn
        half = (7.2 * len(txt) + 8) * 1.35 / 22 / 2
        for p in (mid + [half, 0.5], mid - [half, 0.5], a_ + nn, b_ + nn):
            lo = np.minimum(lo, p - 0.75)
            hi = np.maximum(hi, p + 0.75)
    wcm, hcm = hi[0] - lo[0] + 2, hi[1] - lo[1] + 2
    return min(max_w / wcm, max_h / hcm, 9.0)


def _obstacles(st, paper, k):
    obs = []   # (geom, peso)
    if paper is not None and paper.facets:
        u = paper.union()
        obs.append((u, 2.0))
        obs.append((u.boundary.buffer(1.6 / k), 80.0))          # bordes del papel: nunca bajo un rótulo
        for segs in paper.edges_to_draw():                      # rayas y marcas del dibujo
            for a_, b_, t_ in segs:
                obs.append((LineString([a_, b_]).buffer(1.2 / k), 40.0))
    for o in st['ann']:
        if o[0] in ('arrow', 'arrow2'):
            obs.append((LineString([o[1], o[2]]).buffer(2.5 / k), 40))
        if o[0] == 'line':
            obs.append((LineString([o[1], o[2]]).buffer(1.3 / k), 80))
    for d in st['dims']:
        a_, b_, txt = np.asarray(d[0], float), np.asarray(d[1], float), d[2]
        off = d[3] if len(d) > 3 else 0.6
        dd = (b_ - a_) / np.linalg.norm(b_ - a_)
        nn = np.array([-dd[1], dd[0]]) * off
        mid = (a_ + b_) / 2 + nn
        tw = (7.2 * len(txt) + 8) / (3.6 * k)
        th = 18 / (3.6 * k)
        obs.append((box(mid[0] - tw / 2, mid[1] - th / 2, mid[0] + tw / 2, mid[1] + th / 2), 30))
        obs[-1] = obs[-1] + ('dim',)
        obs.append((LineString([a_ + nn, b_ + nn]).buffer(0.6 / k), 5))
    for lb in st['labels']:
        size = 13 / 3.6 / k
        w = 0.58 * size * len(lb[1])
        obs.append((box(lb[0][0] - w / 2, lb[0][1] - size * 0.3, lb[0][0] + w / 2, lb[0][1] + size * 0.9), 40))
    for mk in st['marks']:
        obs.append((Point(mk[0]).buffer(1.5 / k), 8))
    return obs


def _frame(st, k, max_w, max_h):
    """Zona (cm) que cabe en max_w × max_h a la escala k, centrada en el dibujo."""
    b, a = st['before'], st['after']
    pts = []
    for p in (b, a if st['show_after'] else None):
        if p is not None and p.facets:
            lo, hi = p.bounds()
            pts += [lo, hi]
    for e in (st.get('ext') or []):
        pts.append(np.asarray(e, float))
    P = np.array(pts)
    c = (P.min(0) + P.max(0)) / 2
    hw, hh = max_w / k / 2 - 1.0, max_h / k / 2 - 1.0
    return box(c[0] - hw, c[1] - hh, c[0] + hw, c[1] + hh)


def place_labels(st, paper, labels, k, extra_obs=(), frame=None):
    size = LAB / 3.6 / k          # cm (unos 3,6 mm impresos)
    obs = _obstacles(st, paper, k) + list(extra_obs)
    placed = []
    ppoly = paper.union().buffer(0.06) if paper is not None and paper.facets else None
    cen = paper.union().centroid if paper is not None and paper.facets else Point(0, 0)
    for p, txt in labels:
        outv = np.array([p[0] - cen.x, p[1] - cen.y])
        outv = outv / (np.linalg.norm(outv) or 1)
        w = 0.6 * size * len(txt)
        h = size * 1.15
        best = None
        for dmm in (3.0, 5.5, 8.5, 12.0, 16.0, 21.0, 27.0):
            d = dmm / k
            for ang in range(0, 360, 30):
                ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
                cx = p[0] + ca * (d + w / 2 * abs(ca))
                cy = p[1] + sa * (d + h / 2 * abs(sa))
                bx = box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
                out_ = (bx.area - bx.intersection(frame).area) / (w * h) * 400 if frame is not None else 0
                q = bx.exterior.interpolate(bx.exterior.project(Point(p)))
                ldr = LineString([p, (q.x, q.y)])
                out_ += sum(ldr.intersection(o[0].buffer(0.2 / k)).length for o in obs if len(o) > 2) * k * 30
                out_ += sum(ldr.intersection(pl).length for pl in placed) * k * 30
                out_ += 3.0 * (1 - (ca * outv[0] + sa * outv[1]))
                if ppoly is not None:
                    out_ += max(0.0, ldr.intersection(ppoly).length * k - 1.5) * 4
                sc = out_ + sum(o[0].intersection(bx).area * o[1] for o in obs) / (w * h) * 10 + sum(
                    bx.intersection(q).area for q in placed) * 200 + dmm * 0.05 + (0.15 if sa < -0.5 else 0)
                if best is None or sc < best[0]:
                    best = (sc, cx, cy, bx)
        _, cx, cy, bx = best
        placed.append(bx.buffer(0.3 / k))
        obs.append((bx, 50, 'lbl'))
        yield (p, txt, cx, cy, bx, size)


def _lbl_svg(X, p, txt, cx, cy, bx, size_cm):
    F = steps.F
    (px, py) = X(p)
    q = bx.exterior.interpolate(bx.exterior.project(Point(p)))
    (qx, qy) = X((q.x, q.y))
    (tx, ty) = X((cx, cy))
    fs = LAB * F
    return (f'<line x1="{qx:.1f}" y1="{qy:.1f}" x2="{px:.1f}" y2="{py:.1f}" stroke="{INK}" stroke-width="{1.1 * F:.2f}"/>'
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{2.4 * F:.1f}" fill="{INK}"/>'
            f'<text x="{tx:.1f}" y="{ty + fs * 0.36:.1f}" font-size="{fs:.1f}" font-weight="700" fill="{INK}" text-anchor="middle" '
            f'paint-order="stroke" stroke="white" stroke-width="{4 * F:.1f}" stroke-linejoin="round">{txt}</text>')


def moving_region(st):
    """Parte que se mueve en el paso (coords del dibujo «Haz esto»)."""
    op = st.get('op')
    if not op:
        return None
    k = op[0]
    if k in ('turn', 'turn_v'):
        return st['before'].union()
    subs = I.sub_ops(st)
    if not subs:
        return None
    paper = st['before'].copy()
    regs = []
    for kk, p1, p2, mv, sel, tag in subs:
        stay, moved = I.split_sel(paper, p1, p2, mv, sel)
        if moved:
            regs.append(unary_union([Polygon(f.cur()).buffer(1e-6) for f in moved]))
        if kk == 'crease':
            paper.crease(p1, p2, sel)
        else:
            paper.fold(p1, p2, mv, kk, sel, tag)
    return unary_union(regs) if regs else None


def render2d(st, lb=(), la=(), max_w=78, max_h=56, outline=True):
    st2 = dict(st)
    ext0 = list(st.get('ext') or [])
    reg = moving_region(st) if outline else None
    # escala fija primero (el papel usa ~80 % del recuadro); los rótulos van dentro del marco que cabe
    k0 = _bounds_k(st2, max_w * 0.72, max_h * 0.72)
    fr = _frame(st2, k0, max_w, max_h)
    PB = list(place_labels(st2, st['before'], lb, k0, frame=fr))
    PA = list(place_labels(st2, st['after'], la, k0, frame=fr)) if st['show_after'] else []
    corners = []
    for (_, _, cx, cy, bx, s_) in PB + PA:
        x0, y0, x1, y1 = bx.bounds
        corners += [(x0 - 0.1, y0 - 0.1), (x1 + 0.1, y1 + 0.1)]
    for lbv in st['labels']:   # rótulos propios del v1 (centrados en su punto): que no se corten
        w = 0.6 * LAB / 3.6 / k0 * len(lbv[1])
        corners += [(lbv[0][0] - w / 2 - 0.2, lbv[0][1]), (lbv[0][0] + w / 2 + 0.2, lbv[0][1])]
    st2['ext'] = ext0 + corners
    orig_extra, orig_after = st.get('extra'), st.get('extra_after')

    def extra_before(X):
        F = steps.F
        o = orig_extra(X) if orig_extra else ''
        tx = re.findall(r'<text.*?</text>', o, re.S)          # rótulos del v1 encima de sus dibujos (el halo tapa las rayas)
        o = re.sub(r'<text.*?</text>', '', o, flags=re.S) + ''.join(tx)
        if reg is not None and not reg.is_empty:
            r2 = reg.buffer(-0.05)
            if r2.is_empty:
                r2 = reg
            for gg in getattr(r2, 'geoms', [r2]):
                if gg.geom_type == 'Polygon':
                    pts = ' '.join('%.1f,%.1f' % X(p) for p in list(gg.exterior.coords)[:-1])
                    o += f'<polygon points="{pts}" fill="none" stroke="{ACC}" stroke-width="{2.2 * F:.2f}" stroke-linejoin="round"/>'
        for (p, txt, cx, cy, bx, s) in PB:
            o += _lbl_svg(X, p, txt, cx, cy, bx, s)
        return o

    def extra_after(X):
        o = orig_after(X) if orig_after else ''
        for (p, txt, cx, cy, bx, s) in PA:
            o += _lbl_svg(X, p, txt, cx, cy, bx, s)
        return o
    st2['extra'] = extra_before
    st2['extra_after'] = extra_after
    m = steps.Model('x', 'x')
    return m.render_step(st2, max_w_mm=max_w, max_h_mm=max_h)


def real_svg(paper):
    lo, hi = paper.bounds()
    fold.F = (22 / 10) / 3.6
    s = svg_state(paper, 22.0, lo, hi, None, pad=0.0, width_mm=(hi[0] - lo[0]) * 10)
    fold.F = 1.0
    return s, (hi[0] - lo[0], hi[1] - lo[1])


# =============================================================== vistas 3D
VALLEY2 = [(15, 50), (-15, 50), (40, 55), (-40, 55), (0, 60)]


def _second_valley(dd, first):
    u = np.array([dd[0], dd[1], 0.0])
    u /= np.linalg.norm(u)
    for v in VALLEY2:
        c = abs(float(np.dot(I.Cam(v).C, u)))
        if 0.3 <= c <= 0.9 and v != first:
            return v
    return (15, 50)


def asm_liqui(st, view, labels=(), separation=1.0):
    """Liqui liqui, paso 13: vista separada. Cada manga está en su sitio final (models.py), corrida 1,6 cm hacia
    afuera y un poco más abajo (detrás del cuerpo); en azul, los 0,8 cm de pegamento; flechas hacia su sitio."""
    a = st['after']
    t = I.T_DEF
    body = [f for f in a.facets if f.z > -50]
    sl = [f for f in a.facets if f.z <= -50]
    reg_b = unary_union([Polygon(f.cur()).buffer(1e-6) for f in body])
    left = [f for f in sl if Polygon(f.cur()).centroid.x < 2.2]
    right = [f for f in sl if Polygon(f.cur()).centroid.x >= 2.2]
    sc = I.Scene(t, table=False)
    cam = I.Cam(view)
    groups, parts = [], []
    for grp, dx in ((left, -1.6), (right, 1.6)):
        cells = I.cells_with_layers(grp)
        et = I.facet_edge_types(grp)
        top = max((lay + 1) * t for f, pc, lay in cells)
        parts.append((cells, et, I.M_tr([dx * separation, 0, -top - 0.35 * separation]), top, dx))
    cells_b = I.cells_with_layers(body)
    et_b = I.facet_edge_types(body)

    def draw_part(cells, et, M, top, dx):
        sc.group(cells, et, M, outline=True)
        groups.append((cells, M, t))
        reg_s = unary_union([pc.buffer(1e-6) for f, pc, lay in cells])
        gz = reg_s.intersection(reg_b)
        zf = top + 0.004 if cam.above else -0.004
        for gg in getattr(gz, 'geoms', [gz]):
            if gg.geom_type == 'Polygon' and gg.area > 1e-3:
                sc.add('poly3', pts=I.tf(M, [(x, y, zf) for x, y in list(gg.exterior.coords)[:-1]]),
                       a=f'fill="{BLUE}" opacity="0.45" stroke="{BLUE}" stroke-width="0.25"')
                c = gg.centroid
                p0 = I.tf(M, [(c.x, c.y, top)])[0]
                sc.add('arrow3', pts=[p0 + np.array([-0.2 * np.sign(dx), 0, 0.15]), np.array([c.x + 0.25 * np.sign(dx), c.y, -0.05])],
                       color=ACC, w=0.55, dot=False, ring=False)
    if cam.above:
        for P in parts:
            draw_part(*P)
        sc.group(cells_b, et_b)
    else:
        sc.group(cells_b, et_b)
        for P in parts:
            draw_part(*P)
    groups.append((cells_b, np.eye(4), t))
    for p2_, txt in labels:
        sc.labels.append((I.map_label(p2_, groups), txt))
    sc.view = view
    return sc


def asm_cuatro(st, view, which, labels=()):
    """Cuatro, pasos 17 y 18: vista despiezada. 17: el mástil, arriba, baja 1 cm entre las capas de la caja.
    18: la boca, levantada, baja hasta pegarse en la caja."""
    p = st['before']
    t = I.T_DEF
    ms = [f for f in p.facets if f.z <= -50]
    cj = [f for f in p.facets if -50 < f.z < 50]
    bo = [f for f in p.facets if f.z >= 50]
    sc = I.Scene(t)
    cam = I.Cam(view)
    groups = []
    c_cells = I.cells_with_layers(cj)
    c_et = I.facet_edge_types(cj)
    m_cells = I.cells_with_layers(ms)
    m_et = I.facet_edge_types(ms)
    top_c = max((lay + 1) * t for f, pc, lay in c_cells)
    if which == 'mastil':
        Mm = I.M_tr([0, 2.4, t])
        sc.group(c_cells, c_et)
        # dónde entra: el último 1 cm del mástil, entre las capas (oculto)
        reg = unary_union([pc.buffer(1e-6) for f, pc, lay in m_cells]).intersection(box(-1, 6.8, 8, 7.8))
        for gg in getattr(reg, 'geoms', [reg]):
            if gg.geom_type == 'Polygon':
                sc.add('poly3', pts=[(x, y, top_c + 0.004) for x, y in list(gg.exterior.coords)[:-1]],
                       a=f'fill="none" stroke="{ACC}" stroke-width="0.6" stroke-dasharray="1.4,1"')
        sc.group(m_cells, m_et, Mm, outline=True)
        sc.add('arrow3', pts=[np.array([BILL_H / 2 + 0.9, 9.0, t + 0.1]), np.array([BILL_H / 2 + 0.9, 7.9, t + 0.1])],
               color=ACC, w=0.6, dot=False, ring=False)
        groups = [(c_cells, np.eye(4), t), (m_cells, Mm, t)]
    else:
        b_cells = I.cells_with_layers(bo)
        b_et = I.facet_edge_types(bo)
        Mb = I.M_tr([0, 0, 1.8])
        sc.group(m_cells, m_et, I.M_tr([0, 0, -t]))
        sc.group(c_cells, c_et)
        reg = unary_union([pc.buffer(1e-6) for f, pc, lay in b_cells])
        for gg in getattr(reg, 'geoms', [reg]):
            sc.add('poly3', pts=[(x, y, top_c + 0.004) for x, y in list(gg.exterior.coords)[:-1]],
                   a=f'fill="{BLUE}" opacity="0.25" stroke="{BLUE}" stroke-width="0.3" stroke-dasharray="1.2,0.8"')
        sc.group(b_cells, b_et, Mb, outline=True)
        c = reg.centroid
        sc.add('arrow3', pts=[np.array([c.x, c.y, 1.75]), np.array([c.x, c.y, top_c + 0.1])], color=ACC, w=0.6, dot=False, ring=False)
        groups = [(c_cells, np.eye(4), t), (b_cells, Mb, t)]
        I.add_dims(sc, st)
    for p2_, txt in labels:
        sc.labels.append((I.map_label(p2_, groups), txt))
    sc.view = view
    return sc


def iso_views(key, i, m, spec, big2=False, has_rev=False):
    """Devuelve [(svg, título, nota, texto)] (1 o 2 vistas) o [] si no hay vista 3D fiel."""
    st = m.steps[i - 1]
    op = st.get('op')
    k = op[0] if op else None
    hard = spec.get('hard')
    labels = spec.get('lb', [])
    win = spec.get('window')
    view = spec.get('view', 'left')
    kind = spec.get('iso')
    W1, H1 = (98, 62) if has_rev and not hard else (100, 78)
    W2, H2 = (158, 112) if big2 else (84, 78)
    out = []
    note_w = ' · de cerca' if win else ''
    thick = '· el papel se ve más grueso'
    if kind is None:
        if k in ('valley', 'mountain', 'crease', 'creases', 'multi'):
            kind = 'fold'
        elif k == 'inside':
            kind = 'inside'
        elif k in ('turn', 'turn_v'):
            kind = 'turn'
        elif k in ('split', 'cutaway'):
            kind = 'cut'
    if kind is None:
        return out
    if kind == 'fold':
        subs = I.sub_ops(st)
        kk, p1, p2, mv, sel, tag = subs[0]
        dd = np.asarray(p2, float) - np.asarray(p1, float)
        v1 = I.auto_view(dd) if view == 'auto' else view
        sc = I.scene_fold(st, labels=labels, window=win, view=v1)
        many = len(subs) > 1
        verb = {'valley': 'mientras doblas', 'crease': 'mientras marcas', 'mountain': 'mientras doblas hacia atrás'}.get(kk, 'mientras doblas')
        hid = '' if I.flap_in_front(I.Cam(v1), *_flap_args(sc)) else ' · naranja punteado = va por detrás'
        txt = ('Primero una; luego la otra igual.' if many and k == 'multi' else
               ('Uno por uno: aquí va el primero.' if many else ''))
        if kk == 'crease':
            txt = (txt + ' ' if txt else '') + 'Dobla, marca y vuelve a abrir (flecha de vuelta).'
        out.append((I.render_scene(sc, v1, W1, H1), f'Míralo en 3D, {verb}', f'{thick}{note_w}{hid}', txt))
        if hard:
            if kk == 'mountain':
                v2 = I.mover_side_view(st)
                cap = 'El mismo doblez, visto desde el lado de la parte que se mueve: ahí se ve cómo baja por detrás.'
            else:
                v2 = _second_valley(dd, v1)
                cap = 'El mismo doblez, visto desde más arriba y un poco de lado.'
            sc2 = I.scene_fold(st, labels=labels, window=win, view=v2)
            out.append((I.render_scene(sc2, v2, W2, H2), 'Otra vista en 3D', f'{thick}{note_w}', cap))
    elif kind == 'unfold':
        sc = I.scene_unfold(st, 'tri', (0, BILL_H), (BILL_H, 0), labels=labels)
        out.append((I.render_scene(sc, None, W1, H1), 'Míralo en 3D, mientras lo abres', thick, ''))
    elif kind == 'inside':
        sc = I.scene_inside(st, alpha=20, labels=labels, window=win, view='left')
        out.append((I.render_scene(sc, 'left', W1, H1), 'Míralo en 3D, mientras doblas hacia adentro',
                    f'{thick}{note_w} · capa de adelante transparente',
                    'Abre un poquito las capas: la esquina se mete entre ellas.'))
        if hard:
            p1 = I.sub_ops(st)[0][1]
            v2 = (-120, 40) if p1[0] < BILL_W / 2 else (120, 40)
            sc2 = I.scene_inside(st, alpha=50, labels=[], window=win, view=v2, transparent=False)
            out.append((I.render_scene(sc2, v2, W2, H2), 'Otra vista en 3D', f'{thick}{note_w}',
                        'Visto desde atrás, con la capa de adelante abierta: la esquina queda adentro, entre las dos capas.'))
    elif kind == 'turn':
        sc = I.scene_turn(st, labels=labels)
        out.append((I.render_scene(sc, 'left', W1, H1), 'Míralo en 3D, mientras volteas', thick, 'Gira como la página de un libro.'))
        if hard:
            Mg = [kw for kd, kw in sc.items if kd == 'group'][0]['M']
            nrm = I.tn(Mg, [0, 0, 1.0])
            v2t = max([(60, 30), (-60, 30), (120, 30), (-120, 30)], key=lambda v: abs(float(np.dot(I.Cam(v).C, nrm))) - (0.3 if abs(v[0]) > 90 else 0))
            sc2 = I.scene_turn(st, labels=[], view=v2t)
            out.append((I.render_scene(sc2, v2t, W2, H2), 'Otra vista en 3D', thick,
                        'El mismo giro, visto desde un lado: el papel se levanta de un lado y cae del otro.'))
    elif kind == 'cut':
        sc = I.scene_cut(st, window=win)
        out.append((I.render_scene(sc, 'left', 96, 52), 'Míralo en 3D, después de cortar', f'{thick}{note_w}', ''))
    elif kind == 'zigzag':
        bill = st['before'].facets[0].bill if st['before'].facets else '500S'
        sc = I.scene_zigzag(bill)
        out.append((I.render_scene(sc, 'left', W1, H1), 'Míralo en 3D: así queda abierto', '· «unos 10 cm»: depende de cuánto lo abras',
                    'Valle (hacia ti) y monte (hacia atrás), uno y uno.'))
        if hard:
            sc2 = I.scene_zigzag(bill, view=(-12, 14), labels=False)
            out.append((I.render_scene(sc2, (-12, 14), W2, H2), 'Otra vista en 3D', '', 'Casi de lado: ¡parecen olas!'))
    elif kind == 'asm_liqui':
        sc = asm_liqui(st, 'left', labels=[((2.2, 5.6), 'cuerpo'), ((-1.0, 3.0), 'manga')])
        out.append((I.render_scene(sc, 'left', W1, H1), 'Míralo en 3D: las piezas, antes de pegarlas', '· vista separada',
                    'Cada manga va por detrás del cuerpo. Azul: el pegamento (0,8 cm de cada punta).'))
        sc2 = asm_liqui(st, (-15, -45))
        out.append((I.render_scene(sc2, (-15, -45), W2, H2), 'Otra vista en 3D', '· vista separada, desde abajo',
                    'Visto por detrás: las puntas azules se pegan en la espalda del cuerpo, justo debajo del cuello.'))
    elif kind in ('asm_mastil', 'asm_boca'):
        wh = 'mastil' if kind == 'asm_mastil' else 'boca'
        sc = asm_cuatro(st, (0, 58), wh, labels=labels)
        cap = ('El mástil baja y entra 1 cm entre las dos capas de la caja (naranja punteado).' if wh == 'mastil' else
               'La boca baja y se pega en la caja. Azul: dónde va el pegamento.')
        out.append((I.render_scene(sc, (0, 58), W1, H1), 'Míralo en 3D: las piezas, antes de pegarlas', '· vista separada', cap))
        v2 = (40, 35) if wh == 'mastil' else (40, 22)
        sc2 = asm_cuatro(st, v2, wh)
        out.append((I.render_scene(sc2, v2, W2, H2), 'Otra vista en 3D', '· vista separada',
                    'Desde un lado: el mástil baja derecho y centrado hasta la caja.' if wh == 'mastil' else
                    'Casi de lado: la boca baja derecho hasta la caja.'))
    return out


def _flap_args(sc):
    """Argumentos para flap_in_front a partir de la escena (grupo quieto y grupo que se mueve)."""
    gs = [kw for kind, kw in sc.items if kind == 'group']
    stay = [g for g in gs if np.allclose(g['M'], np.eye(4))]
    mv = [g for g in gs if not np.allclose(g['M'], np.eye(4))]
    if not stay or not mv:
        return (Polygon(), 0.0, [], np.eye(4), sc.t)
    cells = stay[0]['cells']
    reg = unary_union([pc.buffer(1e-6) for f, pc, lay in cells])
    zt = max((lay + 1) * sc.t for f, pc, lay in cells)
    return (reg, zt, mv[0]['cells'], mv[0]['M'], sc.t)


# =============================================================== símbolos
def _sym(svg, t):
    return f'<div class="sy"><svg viewBox="0 0 40 14" width="12mm" height="4.2mm">{svg}</svg><span>{t}</span></div>'


SYM = {
    'valle': _sym('<line x1="2" y1="7" x2="38" y2="7" stroke="#c2410c" stroke-width="2.2" stroke-dasharray="5,3"/>',
                  '<b>Raya cortada:</b> dobla aquí, hacia ti (valle).'),
    'monte': _sym('<line x1="2" y1="7" x2="38" y2="7" stroke="#c2410c" stroke-width="2.2" stroke-dasharray="6,2,1.2,2"/>',
                  '<b>Raya y punto:</b> dobla aquí, hacia atrás (monte).'),
    'flecha': _sym('<path d="M34,9 Q20,-3 7,9" fill="none" stroke="#c2410c" stroke-width="1.6"/><circle cx="34" cy="9" r="2.6" fill="#c2410c"/>'
                   '<circle cx="7" cy="9" r="3" fill="none" stroke="#c2410c" stroke-width="1.3"/>',
                   '<b>Punto → aro:</b> lleva el borde o la esquina del punto hasta el aro.'),
    'hueca': _sym('<path d="M34,9 Q20,-3 9,8" fill="none" stroke="#c2410c" stroke-width="1.6"/><polygon points="6,10 12,4 13,11" fill="white" stroke="#c2410c" stroke-width="1.2"/>',
                  '<b>Flecha de punta blanca:</b> esa parte va hacia atrás o hacia adentro.'),
    'idavuelta': _sym('<path d="M34,9 Q20,-3 7,9" fill="none" stroke="#c2410c" stroke-width="1.6"/><path d="M9,11 Q20,16 32,11" fill="none" stroke="#9a3412" stroke-width="1.2"/>'
                      '<polygon points="34,10 29,8 30,13" fill="white" stroke="#9a3412" stroke-width="1"/>',
                      '<b>Flecha de ida y vuelta:</b> dobla, marca y vuelve a abrir.'),
    'naranja': _sym('<rect x="10" y="1.5" width="20" height="11" fill="#93c6cf" stroke="#c2410c" stroke-width="1.8"/>',
                    '<b>Borde naranja:</b> la parte que se mueve.'),
    'azul': _sym('<line x1="5" y1="7" x2="35" y2="7" stroke="#1d4ed8" stroke-width="1.4"/><path d="M5,7 l5,-3 v6z M35,7 l-5,-3 v6z" fill="#1d4ed8"/>',
                 '<b>Azul:</b> mide con la regla.'),
    'tijera': _sym('<line x1="2" y1="9" x2="38" y2="9" stroke="#b91c1c" stroke-width="2.2"/><text x="10" y="7" font-size="9" fill="#b91c1c">✂</text>',
                   '<b>Línea roja:</b> corta por ahí, con un adulto al lado.'),
    'voltear': _sym('<path d="M10,10 A11,5 0 1,1 30,11" fill="none" stroke="#c2410c" stroke-width="1.8"/><polygon points="30,11 25,7 25,13" fill="#c2410c"/>',
                    '<b>Voltea:</b> dale la vuelta como a la página de un libro.'),
    'girar': _sym('<path d="M14,3 A7,6 0 1,1 13,12" fill="none" stroke="#c2410c" stroke-width="1.8"/><polygon points="13,12 10,7 17,9" fill="#c2410c"/>',
                  '<b>Gira:</b> dale la vuelta sobre la mesa, sin voltear.'),
    'punto': _sym('<circle cx="20" cy="7" r="3.4" fill="#1d4ed8"/>', '<b>Punto azul:</b> aquí marcas o pegas (lo dice el paso).'),
    'gris': _sym('<line x1="2" y1="7" x2="38" y2="7" stroke="#6d7a75" stroke-width="1.2"/>', '<b>Raya gris fina:</b> una marca que ya hiciste.'),
}


def step_symbols(st, spec):
    s = []
    for o in st['ann']:
        if o[0] == 'line':
            s.append('valle' if o[3] == 'valley' else 'monte')
        if o[0] == 'arrow':
            s.append('flecha' if o[3] == 'valley' else 'hueca')
        if o[0] == 'arrow2':
            s.append('idavuelta')
        if o[0] in ('cut', 'cutsegs'):
            s.append('tijera')
        if o[0] in ('turn', 'turn_v'):
            s.append('voltear')
        if o[0] == 'rotate':
            s.append('girar')
    if moving_region(st) is not None:
        s.append('naranja')
    if st['dims']:
        s.append('azul')
    if st['marks']:
        s.append('punto')
    b = st['before']
    if b.facets and any(t == 'crease' for segs in b.edges_to_draw() for _, _, t in segs):
        s.append('gris')
    if spec.get('iso') == 'zigzag':
        s += ['valle', 'monte']
    out = []
    for x in s:
        if x not in out:
            out.append(x)
    return out


# =============================================================== bloques de página
def dots(i, N):
    small = ' sm' if N > 14 else ''
    d = []
    for j in range(1, N + 1):
        cls = 'dn' if j < i else ('cu' if j == i else 'nx')
        d.append(f'<i class="{cls}">{j if j == i else ""}</i>')
    return f'<div class="dots{small}">{"".join(d)}</div>'


def part_of(F, i):
    for L, nm, ps in F['parts']:
        if i in ps:
            return L, nm, ps
    raise KeyError(i)


def revisa_html(key, m, F, i):
    rv = F['revisa'][i]
    L, nm, ps = part_of(F, i)
    st = m.steps[i - 1]
    paper = None
    if rv.get('real') == 'after':
        paper = st['after']
    elif rv.get('real') == 'cuerpo':
        paper = st['after'].copy()
        paper.facets = [f for f in paper.facets if Polygon(f.cur()).centroid.x < 8.8]
    elif rv.get('real') == 'paso18':
        paper = m.steps[18]['before']
    checks = ''.join(f'<li>{c}</li>' for c in rv['checks'])
    fix = f'<p class="fix"><b>¿No te quedó así?</b> {rv["fix"]}</p>'
    nxt = f' Luego sigue con el paso {i + 1}.' if i < len(m.steps) else ''
    if nxt:
        fix = fix.replace('</p>', nxt + '</p>')
    if paper is not None:
        svg, (w, h) = real_svg(paper)
        note = '· el dibujo está en tamaño real'
        wide = w * 10 > 78
        realbox = f'<div class="real{" wide" if wide else ""}">{svg}</div>'
        body = (f'<div class="cll"><ul class="cl">{checks}</ul>{fix}</div>{realbox}' if not wide else
                f'<div class="cll"><ul class="cl">{checks}</ul>{fix}</div></div><div class="chrow">{realbox}')
        rw = (w, h)
    else:
        note = '· ya no es plano: compáralo con el dibujo de arriba'
        body = f'<div class="cll"><ul class="cl">{checks}</ul>{fix}</div>'
        rw = None
    html_ = (f'<div class="check2"><div class="dl">✓ Revisa antes de seguir · Parte {L} <span class="isonote">{note}</span></div>'
             f'<div class="chrow">{body}</div></div>')
    return html_, rw


def mini_html(m, G, i, F):
    r = plans.plan_mini(m, G, i, F['pieces'])
    if r is None:
        return ''
    svg, bill = r
    g = G[i - 1]
    k = g['kind']
    head = {'cut': '<b class="r">Rojo</b>: donde cortas ahora.', 'mark': '<b class="b">Puntos azules</b>: tus marcas.',
            'crease': '<b class="o">Naranja</b>: lo que doblas y vuelves a abrir.',
            'turn': '<b class="o">Borde naranja</b>: todo el papel se voltea.',
            'rotate': '<b class="o">Borde naranja</b>: todo el papel gira.'}.get(k)
    if head is None:
        head = '<b class="o">Naranja</b>: lo que doblas ahora.' if g['moved'] else '<b class="o">Borde naranja</b>: la pieza que usas.'
    prev_ = any(h['segs'].get(bill) for h in G[:i - 1])
    tail = ' Rayas grises: lo que ya hiciste.' if prev_ and k not in ('turn',) else ''
    other = any(pb == bill for _, pb, _ in F['pieces']) and len([1 for _, pb, _ in F['pieces'] if pb == bill]) > 1
    tail += ' Lo blanco: las otras piezas.' if other else ''
    return (f'<div class="kp"><div class="dl">¿Dónde {"cortas" if k == "cut" else "doblas"}?</div>{svg}'
            f'<p class="kpt">Tu billete de {DEN[bill]} abierto. {head}{tail}</p></div>')


def iso_card(views, no3d=None, phases=None, mini=''):
    if not views:
        if no3d:
            return (f'<div class="iso-card no3d"><div class="iso-row"><div class="iso-fig"><div class="dl">Sin vista 3D</div>'
                    f'<p class="n3">{no3d}</p></div>{mini}</div></div>')
        return f'<div class="iso-card"><div class="iso-row"><div class="iso-fig"></div>{mini}</div></div>' if mini else ''
    figs = []
    for svg, tit, note, txt in views:
        cap = f'<p class="icap">{txt}</p>' if txt else ''
        figs.append(f'<div class="iso-fig"><div class="dl">{tit} <span class="isonote">{note}</span></div>{svg}{cap}</div>')
    ph = ''
    if phases:
        ph = ('<div class="moms">' + '<div class="marr">→</div>'.join(
            f'<div class="mom"><div class="ml"><b>{l}</b>{t}</div>{s}</div>' for l, t, s in phases) + '</div>')
    cls = ' two' if len(views) > 1 else ''
    return f'<div class="iso-card{cls}"><div class="iso-row">{"".join(figs)}{mini}</div>{ph}</div>'


def c3_step6(m):
    """Liqui liqui paso 6: los mismos dibujos de la Muestra C3 aprobada (rótulos, isometría, segunda vista y fases)."""
    st = m.steps[5]
    F_ = lambda: steps.F

    def _lbl(X, p_txt, p_to, txt, anchor='middle'):
        F = steps.F
        (tx, ty), (ax, ay) = X(p_txt), X(p_to)
        return (f'<line x1="{tx:.1f}" y1="{ty + 3 * F:.1f}" x2="{ax:.1f}" y2="{ay:.1f}" stroke="{INK}" stroke-width="{1.1 * F:.2f}"/>'
                f'<circle cx="{ax:.1f}" cy="{ay:.1f}" r="{2.4 * F:.1f}" fill="{INK}"/>'
                f'<text x="{tx:.1f}" y="{ty:.1f}" font-size="{LAB * F:.1f}" font-weight="700" fill="{INK}" text-anchor="{anchor}" '
                f'paint-order="stroke" stroke="white" stroke-width="{4 * F:.1f}" stroke-linejoin="round">{txt}</text>')

    def _txt(X, p, txt):
        F = steps.F
        tx, ty = X(p)
        return (f'<text x="{tx:.1f}" y="{ty:.1f}" font-size="{LAB * F:.1f}" font-weight="700" fill="{INK}" text-anchor="middle" '
                f'paint-order="stroke" stroke="white" stroke-width="{4 * F:.1f}" stroke-linejoin="round">{txt}</text>')

    def extra_before(X):
        F = steps.F
        (x0, y0), (x1, y1) = X((6.6 + 0.07, 5.9 - 0.07)), X((8.8 - 0.07, 0.07))
        o = (f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" fill="none" '
             f'stroke="{ACC}" stroke-width="{2.2 * F:.2f}" stroke-linejoin="round"/>')
        o += _txt(X, (9.0, 8.3), 'borde')
        o += _lbl(X, (9.0, 7.25), (8.8, 5.9), 'derecho')
        o += _lbl(X, (4.1, 7.25), (4.4, 5.9), 'centro')
        o += _lbl(X, (1.5, 5.1), (2.6, 5.4), 'cuello', anchor='end')
        return o

    def extra_after(X):
        return _lbl(X, (4.4, 7.25), (4.4, 5.9), 'se tocan') + _lbl(X, (1.5, 5.1), (2.6, 5.4), 'cuello', anchor='end')
    st2 = dict(st)
    st2['extra'] = extra_before
    st2['extra_after'] = extra_after
    st2['ext'] = [(-1.1, 8.9), (10.6, -0.5)]
    SB, SA = m.render_step(st2, max_w_mm=56, max_h_mm=47)
    THETA, T = 100, 0.07
    th = math.radians(THETA)
    flap_edge = (6.6 + 2.2 * math.cos(th) - 2 * T * math.sin(th), 3.2, 2.2 * math.sin(th) + 2 * T * math.cos(th) + 0.28)
    iso_labels = [(flap_edge, 'borde derecho', 'start', (8.0, -5.5)), ((4.4, 0.4, 3 * T), 'línea del centro', 'end', (-7.0, 12.5)),
                  ((2.9, 5.45, 4 * T), 'cuello', 'end', (-6.0, -5.0))]
    ISO = isokp.iso_svg(m, 6, theta_deg=THETA, t=T, S=8.6, labels=iso_labels, side='left', width_mm=100, label_size=4.2)
    MOM = [isokp.iso_svg(m, 6, theta_deg=a, t=T, S=8.6, side='left', width_mm=40, show_arrow=False, show_dims=False, ghost=False, pad=2)
           for a in (0, 90, 180)]
    iso2_labels = [(isokp.moved_point(m, 6, (8.8, 4.2), THETA, T, bottom_face=True), 'borde derecho', 'start', (16.0, -9.0)),
                   ((4.4, 0.4, 3 * T), 'línea del centro', 'end', (-9.0, 11.0)), ((2.9, 5.45, 4 * T), 'cuello', 'end', (-7.0, -6.0))]
    ISO2 = isokp.iso_svg(m, 6, theta_deg=THETA, t=T, S=14.5, labels=iso2_labels, side=(15, 50), label_size=4.4)
    return SB, SA, ISO, MOM, ISO2


def step_html(key, m, F, G, i, shown, refs, variant='one'):
    st = m.steps[i - 1]
    spec = F['steps'][i]
    N = len(m.steps)
    L, nm, ps = part_of(F, i)
    sy = [s for s in step_symbols(st, spec) if s not in shown]
    head = (f'<div class="sh"><span class="sn">{i}</span><h4>{esc(st["title"])}{{sigue}}</h4>'
            f'<div class="prog"><span class="sf">{esc(NAME[key])} · paso {i} de {N}</span>{dots(i, N)}</div></div>'
            f'<div class="ptag">Parte {L} · {esc(nm)}</div>')
    acts = '<ol class="acts">' + ''.join(f'<li>{a}</li>' for a in spec['acts']) + '</ol>'
    syb = (f'<div class="symband"><div class="dl">Símbolos nuevos en este paso</div><div class="syl">{"".join(SYM[s] for s in sy)}</div></div>'
           if sy else '')
    mini = mini_html(m, G, i, F)
    phases = None
    if spec.get('c3'):
        SB, SA, ISO, MOM, ISO2 = c3_step6(m)
        views = [(ISO, 'Míralo en 3D, mientras doblas', '· el papel se ve más grueso', ''),
                 (ISO2, 'Otra vista en 3D', '· el papel se ve más grueso',
                  'El mismo doblez, visto desde más arriba y un poco a la derecha. El borde derecho sube como una puerta, '
                  'pasa por encima y baja hasta tocar la línea del centro: del punto ● al aro ○.')]
        phases = [('a', 'Empieza plano', MOM[0]), ('b', 'Levántalo como una puerta', MOM[1]), ('c', 'Acuéstalo encima y aplana', MOM[2])]
    else:
        wide = False
        b = st['before'] if st['before'].facets else None
        if b is not None:
            lo, hi = b.bounds()
            wide = (hi[0] - lo[0]) / max(hi[1] - lo[1], 0.1) > 2.6
        mw, mh = (150, 40) if wide else (70, 60)
        if not st['show_after']:
            mw, mh = (150, 66)
        SB, SA = render2d(st, spec.get('lb', []), spec.get('la', []), max_w=mw, max_h=mh)
        views = iso_views(key, i, m, spec, big2=True, has_rev=(i in F['revisa']))
    if SA:
        if spec.get('c3') or not wide:
            diag = (f'<div class="diag2"><div class="d"><div class="dl">Haz esto</div>{SB}</div><div class="arr">→</div>'
                    f'<div class="d"><div class="dl">Así queda</div>{SA}</div></div>')
        else:
            diag = (f'<div class="diag2"><div class="col"><div class="d"><div class="dl">Haz esto</div>{SB}</div>'
                    f'<div class="arr v">↓</div><div class="d"><div class="dl">Así queda</div>{SA}</div></div></div>')
    else:
        diag = f'<div class="diag2"><div class="d"><div class="dl">Haz esto</div>{SB}</div></div>'
    rev, rw = ('', None)
    if i in F['revisa']:
        rev, rw = revisa_html(key, m, F, i)
    sec = lambda body, sig='': f'<section class="pg stp" data-fig="{key}" data-step="{i}"><article class="step s2">{head.replace("{sigue}", sig)}{body}</article></section>'
    # página 1: acciones, símbolos, Haz esto → Así queda, vista 3D + «¿Dónde doblas?» (como C3, pág. 2)
    first = acts + syb + diag + iso_card(views[:1], spec.get('no3d'), phases, mini)
    if variant == 'one' and len(views) < 2:
        return sec(first + (f'<div class="bottom">{rev}</div>' if rev else '')), (sy, len(views))
    # página 2 («sigue»): la otra vista en 3D, grande, y «Revisa» (como C3, pág. 3)
    nxt = ''
    if len(views) > 1:
        svg, tit, note, txt = views[1]
        nxt += (f'<div class="iso-card iso2-card"><div class="dl">{tit} <span class="isonote">{note}</span></div>'
                f'<p class="v2cap">{txt}</p><div class="iso2-fig">{svg}</div></div>')
    if rev:
        nxt += f'<div class="bottom">{rev}</div>'
    tail = ('<p class="next3">Pasa la hoja <b>→</b>: ' + ('otra vista en 3D' if len(views) > 1 else '') +
            (', y ' if len(views) > 1 and rev else '') + ('«Revisa antes de seguir»' if rev else '') + '.</p>') if nxt else ''
    return sec(first + tail) + (sec(nxt, ' <span class="sigue">(sigue)</span>') if nxt else ''), (sy, len(views))


def step_html_big2(key, m, F, G, i, shown, refs):
    """Variante para pasos difíciles: 2.ª vista grande en la página siguiente."""
    return step_html(key, m, F, G, i, shown, refs, variant='two')


# =============================================================== apertura de cada figura
def legend_plan():
    def lg(svg, t, w=12):
        return f'<div class="plg"><svg viewBox="0 0 40 10" width="{w}mm" height="3mm">{svg}</svg><span>{t}</span></div>'
    return ''.join([
        lg('<line x1="1" y1="5" x2="39" y2="5" stroke="#c2410c" stroke-width="1.6" stroke-dasharray="5,3"/>', '<b>valle</b>: dobla hacia ti'),
        lg('<line x1="1" y1="5" x2="39" y2="5" stroke="#c2410c" stroke-width="1.6" stroke-dasharray="6,2,1.2,2"/>', '<b>monte</b>: hacia atrás o adentro'),
        lg('<line x1="1" y1="5" x2="39" y2="5" stroke="#b91c1c" stroke-width="1.8"/>', '<b>corta</b> con tijera'),
        lg('<circle cx="8" cy="5" r="2.6" fill="#1d4ed8"/><rect x="20" y="1" width="16" height="8" fill="#1d4ed8" opacity="0.25"/>', '<b>marca o pega</b> aquí'),
    ])


def opening_html(key, m, F, G, refs):
    inf = V1.INFO[key]
    N = len(m.steps)
    stars = '★' * inf['nivel'] + '☆' * (3 - inf['nivel'])
    bil = ' + '.join(f'{q} billete{"s" if q > 1 else ""} de {d}' for d, q in inf['billetes'])
    piezas = ''.join(f'<tr><td>{esc(a)}</td><td>{esc(b)}</td><td>{esc(c)}</td><td>{esc(d)}</td></tr>' for a, b, c, d in inf['piezas'])
    suma = ''.join(f'<li>{esc(s)}</li>' for s in inf['suma'])
    _, FINAL = m.render_step(m.steps[-1], max_w_mm=78, max_h_mm=62)
    if not m.steps[-1]['show_after']:
        FINAL = m.render_step(m.steps[-1], max_w_mm=78, max_h_mm=62)[0]
    partes = ''.join(f'<li><b>Parte {L}</b> · {esc(nm)} <span>(paso{"s" if len(ps) > 1 else ""} {ps[0]}{" a " + str(ps[-1]) if len(ps) > 1 else ""})</span></li>'
                     for L, nm, ps in F['parts'])
    ficha = f'''
<section class="open pg" id="{key}" data-fig="{key}" data-open="ficha">
  <div class="ohead"><div class="onum">{inf["n"]}</div><div><div class="kick">{esc(inf["kicker"])}</div><h2>{esc(inf["name"])}</h2></div></div>
  <div class="facts">
    <div><small>Nivel</small><b class="stars">{stars}</b></div>
    <div><small>Tiempo</small><b>≈ {inf["tiempo"]}</b></div>
    <div><small>Pasos</small><b>{N}</b></div>
    <div><small>Medida final</small><b>{esc(inf["medida"])}</b></div>
  </div>
  <p class="why"><b>¿Por qué esta figura?</b> {esc(inf["porque"])}</p>
  <div class="ogrid">
    <div>
      <h3>Necesitas</h3>
      <p class="need"><b>{esc(bil)}</b><br>y además: {esc(inf["otros"])}.</p>
      <h3>De dónde sale cada pieza</h3>
      <table class="pz"><thead><tr><th>Billete</th><th>Pieza</th><th>Medida</th><th>Cómo</th></tr></thead><tbody>{piezas}</tbody></table>
      <ul class="suma">{suma}</ul>
      <h3>Las partes</h3>
      <ul class="partes">{partes}</ul>
    </div>
    <div>
      <h3>Así quedará</h3>
      <div class="finbox">{FINAL}</div>
      <h3>En el visor 3D (modo Papel)</h3>
      <img class="vis" src="../ilustraciones/{key}-papel.png" alt="Modelo 3D de exhibición en modo Papel">
      <p class="small">El modelo del visor es la pieza de exhibición, con más detalles. Tu versión es más sencilla, pero tiene la misma idea.</p>
    </div>
  </div>
  <p class="nextp">Pasa la hoja: el <b>plano general</b> te muestra tu billete en tamaño real y dónde va cada paso.</p>
</section>'''
    # ---- plano(s) general(es)
    plans_html = []
    for n_b, (bill, intro) in enumerate(F['plan_intro']):
        if key == 'liquiliqui':
            svg, _ = kp2.plan_general(m, highlight=None)
        else:
            cfg = dict(F.get('plan_cfg', {}).get(bill, {}))
            svg, c, BAD = plans.plan_general(m, bill, G, cfg)
        prueba = ' <b>Pruébalo:</b> pon tu billete encima del dibujo. ¡Miden igual!' if n_b == 0 else ''
        plans_html.append(f'<div class="planbox"><p class="pint">{intro}{prueba}</p>{svg}</div>')
    _, FIN_S = m.render_step(m.steps[-1], max_w_mm=34, max_h_mm=26)
    if not m.steps[-1]['show_after']:
        FIN_S = m.render_step(m.steps[-1], max_w_mm=34, max_h_mm=26)[0]
    FIN_S = re.sub(r'<text[^>]*>[^<]*</text>', '', FIN_S)   # el dibujito no lleva rótulos (no caben a ese tamaño)
    intro2 = f'''<div class="intro2">
    <div class="why why2"><p>Cada <span class="bn">5</span> es un paso: te dice <b>dónde</b> marcas, doblas o cortas en tu billete.
      La regla de arriba empieza en el <b>borde izquierdo</b> (el 0) y la de la izquierda, en el <b>borde de abajo</b> (el 0).</p>
      <p>Pasos sin número en el plano: voltear, girar, dar forma y armar (no dejan raya en el billete).</p></div>
    <div class="goal"><div class="dl">Así quedará</div>{FIN_S}</div></div>'''
    if len(F['plan_intro']) > 1:   # dos billetes a tamaño real: sin el dibujito ni la nota, para que quepan en la página
        intro2 = ('<div class="why why2 short"><p>Cada <span class="bn">5</span> es un paso: te dice <b>dónde</b> marcas, doblas o cortas. '
                  'Las reglas empiezan en el <b>borde izquierdo</b> y en el <b>borde de abajo</b> (el 0). Voltear, girar, dar forma y armar no llevan número.</p></div>')
    plan = f'''
<section class="pg planpg" data-fig="{key}" data-open="plano">
  <div class="ohead"><div class="onum">{inf["n"]}</div><div><div class="kick">{esc(inf["name"])} · mira esto antes de empezar</div><h2>Plano general</h2></div></div>
  {intro2}
  {"".join(plans_html)}
  <div class="plegs">{legend_plan()}</div>
</section>'''
    # ---- tabla de pasos con partes y casillas
    def rows(parts):
        out = []
        for L, nm, ps in parts:
            out.append(f'<tr class="ph"><td colspan="3"><b>Parte {L}</b> · {esc(nm)} '
                       f'<span>(paso{"s" if len(ps) > 1 else ""} {ps[0]}{" a " + str(ps[-1]) if len(ps) > 1 else ""})</span></td></tr>')
            for i in ps:
                pg = refs.get((key, i))
                pgs = f' <span class="pgr">pág. {pg}</span>' if pg else ''
                out.append(f'<tr><td class="ck"><i class="cb"></i></td><td><span class="bn">{i}</span></td>'
                           f'<td><b>{esc(m.steps[i - 1]["title"])}</b>{pgs}<br>{esc(F["steps"][i]["donde"])}</td></tr>')
        return ''.join(out)
    half = (len(m.steps) + 1) // 2
    pa, pb, cnt = [], [], 0
    for P in F['parts']:
        (pa if cnt < half else pb).append(P)
        cnt += len(P[2])
    tab = lambda parts: ('<table class="pz pl"><thead><tr><th>✓</th><th></th><th>Paso · <span>dónde, en tu billete</span></th></tr></thead>'
                         f'<tbody>{rows(parts)}</tbody></table>')
    tabin = (f'<div class="tabhead"><h3>{esc(inf["name"])} · tus {N} pasos</h3><span class="small">Marca ✓ cada paso al terminarlo. '
             f'Al final de cada parte hay un recuadro «Revisa antes de seguir».</span></div><div class="ptabs">{tab(pa)}{tab(pb)}</div>')
    table = f'<section class="pg tabpg" data-fig="{key}" data-open="tabla">{tabin}</section>'
    return ficha + plan + table


# =============================================================== portada, introducción, leyenda, comprobación
def cover_html(totals, nbills):
    figs = ''.join(f'<figure class="cf"><div class="cfi"><img src="../ilustraciones/{k}-papel.png" alt=""></div>'
                   f'<figcaption><b>{V1.INFO[k]["n"]}</b> {esc(V1.INFO[k]["name"])}<span>{"★" * V1.INFO[k]["nivel"]}</span></figcaption></figure>' for k in ORDER)
    tot_txt = ' · '.join(f'{q} × {d}' for d, q in sorted(totals.items()))
    return f'''
<section class="cover">
  <div class="ck">VENEZUELA EN BILLETES · MANUAL PARA NIÑAS Y NIÑOS</div>
  <h1>5 origamis<br>con billetes</h1>
  <p class="sub">Paso a paso, desde cero, para niñas y niños de 10 años. Cada paso es un solo doblez o un solo corte, con sus medidas en centímetros,
  un dibujo de qué hacer, cómo queda, dónde es en tu billete y, en los dobleces, cómo se ve en 3D.</p>
  <div class="cgrid">{figs}<div class="cnew"><b>En cada figura</b><ul>
    <li>un <b>plano general</b> con tu billete en <b>tamaño real</b> y reglas en cm y mm;</li>
    <li>pasos con acciones <b>1, 2, 3</b> y dibujos con nombres;</li>
    <li><b>¿Dónde doblas?</b> y una <b>vista en 3D</b> de cada doblez (dos en los pasos difíciles);</li>
    <li>un recuadro <b>Revisa antes de seguir</b> al final de cada parte.</li></ul></div></div>
  <div class="cbot">
    <p><b>Necesitas {nbills} billetes en total:</b> {tot_txt}. Un billete mide 15,6 × 6,9 cm.</p>
    <p>Visor 3D para ver cada figura girando, en modo Billete o Papel en <b>visor/public</b></p>
    <p class="small">Imprime este manual en A4 <b>al 100 %</b> (sin «ajustar a la página»): así los planos miden igual que tu billete.</p>
  </div>
</section>'''


def intro_html():
    order_list = ''.join(f'<li><b>{V1.INFO[k]["name"]}</b> — nivel {"★" * V1.INFO[k]["nivel"]} · {V1.INFO[k]["tiempo"]} · '
                         f'{" + ".join(f"{q} × {d}" for d, q in V1.INFO[k]["billetes"])}</li>' for k in ORDER)
    return f'''
<section class="intro pg">
  <h2>Antes de empezar</h2>
  <div class="two">
  <div>
  <h3>Lo que necesitas</h3>
  <ul class="tick">
    <li>Los billetes de cada figura (mira la lista al empezar cada una).</li>
    <li>Una regla con centímetros y milímetros.</li>
    <li>Un lápiz (para marquitas suaves y para enrollar la rama del turpial).</li>
    <li>Una tijera de punta redonda.</li>
    <li>Pegamento en barra.</li>
    <li>Una mesa limpia y dura.</li>
  </ul>
  <h3>Cuida tus manos</h3>
  <ul><li>Corta siempre con un adulto al lado.</li><li>Corta despacio, con la tijera lejos de tus dedos.</li></ul>
  <h3>Practica primero</h3>
  <ol>
    <li>Pide a un adulto que corte 8 rectángulos de papel de 15,6 × 6,9 cm: es el tamaño de un billete.</li>
    <li>Ponlos encima del <b>plano general</b> de cada figura: deben medir igual.</li>
    <li>Haz cada figura primero con papel. Cuando te salga bien, hazla con billetes.</li>
  </ol>
  <h3>Cómo usar este manual</h3>
  <ol>
    <li>Lee la ficha de la figura y mira el <b>plano general</b>.</li>
    <li>Haz un paso por página: lee las acciones <b>1, 2, 3</b> y mira los dibujos.</li>
    <li>Al final de cada parte, <b>revisa</b> tu papel antes de seguir.</li>
    <li>Marca ✓ en la tabla de pasos cuando termines cada uno.</li>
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
    <dt>Hacia adentro</dt><dd>la esquina se mete entre dos capas y deja de verse.</dd>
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
</section>'''


def howto_html():
    legend = ''.join(f'<div class="lg">{s}<p>{t}</p></div>' for s, t in V1.legend_svgs())
    extra = ''.join(f'<div class="lg2">{SYM[k]}</div>' for k in ('naranja', 'idavuelta', 'hueca', 'punto', 'girar'))
    return f'''
<section class="legend pg">
  <h2>Cómo leer los dibujos</h2>
  <p>Cada paso ocupa una página y siempre tiene las mismas partes, en el mismo orden:</p>
  <div class="anat">
    <div><span class="an">1</span><b>Arriba:</b> el número y el nombre del paso, y los <b>puntos de progreso</b> (●●●○○: «paso 3 de 13»).</div>
    <div><span class="an">2</span><b>Acciones 1, 2, 3:</b> qué hacer, en orden. La palabra en <b>negrita</b> es lo que haces.</div>
    <div><span class="an">3</span><b>Símbolos nuevos en este paso:</b> aparece solo la primera vez que sale un símbolo en cada figura.</div>
    <div><span class="an">4</span><b>Haz esto → Así queda:</b> dos dibujos del mismo tamaño, con nombres («borde de arriba», «línea del centro»…).
      El <b>borde naranja</b> marca la parte que se mueve; los colores del billete no cambian.</div>
    <div><span class="an">5</span><b>¿Dónde doblas?:</b> tu billete abierto, pequeño. En naranja, lo que haces ahora; en gris, lo que ya hiciste.</div>
    <div><span class="an">6</span><b>Míralo en 3D:</b> el mismo doblez a medio hacer. El papel se dibuja <b>más grueso</b> de lo que es, para que veas las capas.
      En los pasos difíciles hay <b>otra vista en 3D</b>, desde otro lado. Si una parte va por detrás, su borde naranja es <b>punteado</b>.</div>
    <div><span class="an">7</span><b>Revisa antes de seguir:</b> al final de cada parte. Si el dibujo dice <b>tamaño real</b>, pon tu papel encima: debe taparlo justo.</div>
  </div>
  <h3>Los símbolos</h3>
  <div class="lgs">{legend}</div>
  <div class="lgs2">{extra}</div>
</section>'''


def check_html(refs_total):
    checks, totals, allrows = {}, {}, []
    for key in ORDER:
        m = carga.model(key)
        rows, maxdim = V1.check_model(key, m)
        checks[key] = dict(rows=rows, steps=len(m.steps))
        for den, q in V1.INFO[key]['billetes']:
            totals[den] = totals.get(den, 0) + q
        allrows += [(key, r) for r in rows]
    extra = V1.extra_checks()
    tot_txt = ' · '.join(f'{q} × {d}' for d, q in sorted(totals.items()))
    nb = sum(totals.values())
    trows = ''
    for key in ORDER:
        inf = V1.INFO[key]
        b = ' + '.join(f'{q} × {d}' for d, q in inf['billetes'])
        rs = checks[key]['rows']
        trows += (f'<tr><td>{esc(inf["name"])}</td><td>{b}</td><td>{sum(q for _, q in inf["billetes"])}</td>'
                  f'<td>{esc("; ".join(inf["suma"]))}</td><td>{checks[key]["steps"]}</td><td>{sum(1 for r in rs if r["ok"])} de {len(rs)}</td></tr>')
    erows = ''.join(f'<tr><td>{esc(e["figura"])}</td><td>{esc(e["control"])}</td><td>{esc(e["limite"])}</td><td>{"✓" if e["ok"] else "✗"}</td></tr>' for e in extra)
    return f'''
<section class="check pg">
  <h2>Para el adulto: comprobación de medidas y billetes</h2>
  <p>Cada dibujo de este manual sale de un simulador de doblado: el billete (15,6 × 6,9 cm) se dobla y se corta en la computadora
  con las mismas medidas del texto, y luego se compara cada medida escrita con la medida real del dibujo. Esta versión 2 usa
  <b>los mismos modelos, pasos y medidas</b> que la versión 1; solo cambia la forma de mostrarlos.</p>
  <table class="pz big"><thead><tr><th>Figura</th><th>Billetes</th><th>Total</th><th>Cuadre del material</th><th>Pasos</th><th>Medidas que cuadran</th></tr></thead>
  <tbody>{trows}<tr class="tot"><td>Total</td><td>{tot_txt}</td><td>{nb}</td><td>Ningún billete se reparte entre dos figuras.</td>
  <td>{sum(checks[k]["steps"] for k in ORDER)}</td><td>{sum(1 for _, r in allrows if r["ok"])} de {len(allrows)}</td></tr></tbody></table>
  <h3>Controles especiales</h3>
  <table class="pz big"><thead><tr><th>Figura</th><th>Control</th><th>Límite</th><th>¿Bien?</th></tr></thead><tbody>{erows}</tbody></table>
  <h3>Tamaño real al imprimir</h3>
  <p class="small">Los planos generales y los dibujos de «Revisa antes de seguir» que dicen «tamaño real» están a escala 1:1. Impreso en A4 al 100 %,
  cada billete del plano mide 156 mm × 69 mm (compruébalo con una regla). Si se imprime con «ajustar a la página», saldrán más pequeños.</p>
  <h3>Vistas en 3D</h3>
  <p class="small">Las vistas en 3D salen del mismo simulador (doblez a medio camino, sin inventar geometría); el grosor del papel está exagerado.
  No hay vista 3D en los pasos que el simulador no puede representar (enrollar la rama, dar forma a la tonina, darle la vuelta a la curiara,
  y los armados finales en 3D): ahí se usa el dibujo plano del manual. Medidas «unos …» (curiara abierta, agua o río en zigzag) son aproximadas
  porque dependen de cuánto se abra el papel.</p>
  <p class="small">Ninguna pieza ni ningún doblez pasa de 15,6 cm de largo ni de 6,9 cm de ancho. La medida más larga que se pide en todo el manual es 15,6 cm (el billete entero).</p>
</section>''', checks, extra, totals


# =============================================================== documento
def document(refs, split_steps):
    totals = {}
    for key in ORDER:
        for den, q in V1.INFO[key]['billetes']:
            totals[den] = totals.get(den, 0) + q
    parts = [cover_html(totals, sum(totals.values())), intro_html(), howto_html()]
    meta = {}
    for key in ORDER:
        m = carga.model(key)
        F = FIG[key]
        G = plans.geometry(m)
        parts.append(opening_html(key, m, F, G, refs))
        shown = set()
        for i in range(1, len(m.steps) + 1):
            v = 'two' if (key, i) in split_steps or F['steps'][i].get('c3') else 'one'
            h, (sy, nv) = step_html(key, m, F, G, i, shown, refs, variant=v)
            shown |= set(sy)
            meta[(key, i)] = dict(symbols=sy, variant=v, views=nv, hard=bool(F['steps'][i].get('hard')),
                                  no3d=bool(F['steps'][i].get('no3d')))
            parts.append(h)
    ch, checks, extra, totals = check_html(refs)
    parts.append(ch)
    body = ''.join(parts)
    doc = f'''<!doctype html><html lang="es"><head><meta charset="utf-8"><title>5 origamis con billetes · manual para niños · v2</title>
<link rel="stylesheet" href="../../visor/public/fonts.css"><link rel="stylesheet" href="../estilos/manual.css"><link rel="stylesheet" href="../estilos/muestras2.css">
<link rel="stylesheet" href="../estilos/muestras3.css"><link rel="stylesheet" href="../estilos/manual2.css"></head><body>{body}</body></html>'''
    return doc, meta


FOOTER = ('<div style="font:8px Arial;color:#555;width:100%;text-align:center">5 origamis con billetes · versión 2 · '
          'página <span class="pageNumber"></span> de <span class="totalPages"></span> · imprime al 100 %</div>')


def _browser(p):
    return p.chromium.launch_persistent_context('', executable_path=chrome_path(), headless=True)


def measure(hp):
    """Alto (mm) de cada página de paso, tal como la imprime Chrome (media print, ancho útil 182 mm)."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        ctx = _browser(p)
        pg = ctx.new_page()
        pg.set_viewport_size({'width': int(182 * PX_MM), 'height': 1200})
        pg.emulate_media(media='print')
        pg.goto('file://' + hp, wait_until='networkidle')
        pg.evaluate('document.fonts.ready')
        pg.wait_for_timeout(400)
        res = pg.evaluate('''() => [...document.querySelectorAll('section.stp')].map(s => [s.dataset.fig, +s.dataset.step,
                              s.getBoundingClientRect().height])''')
        wide = pg.evaluate('''() => { const W = document.documentElement.clientWidth; const o = [];
            for (const e of document.querySelectorAll('section *')) { const r = e.getBoundingClientRect();
              if (r.width > 0 && r.right > W + 0.5 && !e.closest('.cfi')) { const s = e.closest('section');
                o.push((s.dataset.fig || s.className) + ':' + (s.dataset.step || s.dataset.open || '') + ' ' + e.tagName + '.' + (e.getAttribute('class') || '')); } }
            return [document.documentElement.scrollWidth, W, o.slice(0, 12)]; }''')
        print('ancho:', wide)
        ctx.close()
    return [(f, i, h / PX_MM) for f, i, h in res]


def to_pdf(hp, pdf):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        ctx = _browser(p)
        pg = ctx.new_page()
        logs = []
        pg.on('console', lambda m_: logs.append(m_.type + ': ' + m_.text))
        pg.on('requestfailed', lambda r: logs.append('FAIL ' + r.url))
        pg.goto('file://' + hp, wait_until='networkidle')
        pg.evaluate('document.fonts.ready')
        pg.wait_for_timeout(800)
        pg.pdf(path=pdf, format='A4', print_background=True, prefer_css_page_size=True, display_header_footer=True,
               header_template='<span></span>', footer_template=FOOTER,
               margin={'top': '13mm', 'bottom': '14mm', 'left': '14mm', 'right': '14mm'})
        ctx.close()
    if logs:
        print('consola:', logs)


def page_texts(pdf):
    n = int(re.search(r'Pages:\s+(\d+)', subprocess.run(['pdfinfo', pdf], capture_output=True, text=True).stdout).group(1))
    out = []
    for k in range(1, n + 1):
        out.append(subprocess.run(['pdftotext', '-f', str(k), '-l', str(k), '-layout', pdf, '-'], capture_output=True, text=True).stdout)
    return out


def find_refs(texts):
    refs = {}
    for pno, t in enumerate(texts, 1):
        for key in ORDER:
            for mm in re.finditer(re.escape(NAME[key]) + r' · paso (\d+) de (\d+)', t):
                refs.setdefault((key, int(mm.group(1))), pno)
    return refs


def build(png=True):
    os.makedirs(OUT, exist_ok=True)
    hp = os.path.join(OUT, 'Manual-v2.html')
    split = set()
    # 1) medir y decidir qué pasos van en dos páginas
    for it in range(3):
        doc, meta = document({}, split)
        open(hp, 'w').write(doc)
        hs = measure(hp)
        over = {(f, i) for f, i, h in hs if h > PAGE_H_MM - 2}
        new = over - split
        print(f'medición {it + 1}: {len(hs)} páginas de paso; demasiado altas: {sorted(over)}')
        if not new:
            break
        split |= {(f, i) for f, i in over}
    # 2) PDF provisional -> número de página de cada paso -> PDF final con «pág. N» en las tablas
    to_pdf(hp, PDF)
    refs = find_refs(page_texts(PDF))
    for it in range(3):
        doc, meta = document(refs, split)
        open(hp, 'w').write(doc)
        to_pdf(hp, PDF)
        refs2 = find_refs(page_texts(PDF))
        if refs2 == refs:
            break
        refs = refs2
    json.dump(dict(refs={f'{k}:{i}': p for (k, i), p in sorted(refs.items())}, split=sorted(f'{k}:{i}' for k, i in split),
                   meta={f'{k}:{i}': v for (k, i), v in meta.items()}),
              open(os.path.join(OUT, 'build-info.json'), 'w'), ensure_ascii=False, indent=1)
    print('PDF:', PDF, 'páginas:', len(page_texts(PDF)), 'refs ok:', refs2 == refs)
    return refs


if __name__ == '__main__':
    build()
