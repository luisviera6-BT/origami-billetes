"""Planos del Manual v2 (estilo aprobado en C3).
- geometry(m): para cada paso, sus rayas (doblez, marca, corte), puntos y zona que se mueve, llevadas al billete
  ABIERTO (coordenadas del billete en cm: x desde el borde izquierdo, y desde el borde de abajo). Se calculan con
  el simulador del manual v1, capa por capa (un doblez de un papel doblado deja raya en todas sus capas).
- plan_general(...): un billete a TAMAÑO REAL (1 cm = 10 mm) con regla en X y en Y (como C3), rayas y números de
  paso. Para el Liqui liqui se usa el plano aprobado de C3 (kp2.plan_general), sin cambios.
- plan_mini(...): «¿Dónde doblas?»: el billete abierto pequeño, lo que se hace ahora en naranja, lo ya hecho en gris.
"""
import numpy as np
from shapely.geometry import Polygon, LineString, Point, box
from shapely.ops import unary_union
from fold import COLORS, BILL_W, BILL_H, apply
import iso3d
from iso3d import ACC, BLUE, INK, GRAY, RED, sub_ops, split_sel
from kp2 import Canvas

ORANGE_FILL = '#fbd3b5'


def _merge(segs):
    """Une segmentos colineales que se tocan o se solapan."""
    out = []
    for a, b in segs:
        a, b = sorted([tuple(np.round(a, 4)), tuple(np.round(b, 4))])
        for k, (c, d) in enumerate(out):
            v = np.subtract(d, c)
            n = np.hypot(*v)
            dl = lambda p: abs(v[0] * (p[1] - c[1]) - v[1] * (p[0] - c[0])) / n
            if dl(a) < 1e-3 and dl(b) < 1e-3 and LineString([c, d]).distance(LineString([a, b])) < 1e-3:
                pts = sorted([a, b, c, d])
                out[k] = (pts[0], pts[-1])
                break
        else:
            out.append((a, b))
    return out


def to_bill(paper, p1, p2, sel=None, extend=True):
    """Segmento de la vista -> {billete: [segmentos en el billete abierto]} (solo capas elegidas)."""
    p1 = np.asarray(p1, float)
    p2 = np.asarray(p2, float)
    d = (p2 - p1) / np.linalg.norm(p2 - p1)
    L = LineString([p1 - d * 60, p2 + d * 60]) if extend else LineString([p1, p2])
    res = {}
    for f in paper.select(sel):
        g = L.intersection(Polygon(f.cur()))
        for gg in getattr(g, 'geoms', [g]):
            if gg.geom_type != 'LineString' or gg.length < 1e-6:
                continue
            Minv = np.linalg.inv(f.M)
            a, b = apply(Minv, list(gg.coords)[:2])
            res.setdefault(f.bill, []).append((a, b))
    return {k: _merge(v) for k, v in res.items()}


def geometry(m):
    G = []
    for i, st in enumerate(m.steps, 1):
        g = dict(i=i, kind=None, segs={}, dots={}, moved={}, piece=st['piece'], bills=set())
        op = st.get('op')
        k = op[0] if op else None
        b = st['before']
        if b.facets:
            g['bills'] = {f.bill for f in b.facets}
        subs = sub_ops(st)
        if subs:
            paper = b.copy()
            for kk, p1, p2, mv, sel, tag in subs:
                for bill, ss in to_bill(paper, p1, p2, sel).items():
                    g['segs'].setdefault(bill, []).extend(ss)
                stay, moved = split_sel(paper, p1, p2, mv, sel)
                for f in moved:
                    g['moved'].setdefault(f.bill, []).append(Polygon(f.poly).buffer(1e-6))
                if kk == 'crease':
                    paper.crease(p1, p2, sel)
                else:
                    paper.fold(p1, p2, mv, kk, sel, tag)
            kinds = {s[0] for s in subs}
            g['kind'] = 'crease' if kinds == {'crease'} else ('mountain' if kinds == {'mountain'} else
                                                              ('inside' if kinds == {'inside'} else 'valley'))
        elif k == 'split':
            for o in st['ann']:
                if o[0] == 'cut':
                    for bill, ss in to_bill(b, o[1], o[2], extend=False).items():
                        g['segs'].setdefault(bill, []).extend(ss)
            g['kind'] = 'cut'
        elif k == 'cutaway':
            for o in st['ann']:
                if o[0] == 'cutsegs':
                    for a_, b_ in o[1]:
                        for bill, ss in to_bill(b, a_, b_, extend=False).items():
                            g['segs'].setdefault(bill, []).extend(ss)
            g['kind'] = 'cut'
        elif k in ('turn', 'turn_v'):
            g['kind'] = 'turn'
        elif k == 'rotate':
            g['kind'] = 'rotate'
        if st['marks'] and b.facets and len(b.facets) <= 12:
            for mk in st['marks']:
                p = Point(mk[0])
                fs = [f for f in b.facets if Polygon(f.cur()).buffer(1e-6).contains(p)]
                if fs:
                    f = max(fs, key=lambda f: f.z)
                    q = apply(np.linalg.inv(f.M), [mk[0]])[0]
                    g['dots'].setdefault(f.bill, []).append(tuple(np.round(q, 4)))
            if g['kind'] is None:
                g['kind'] = 'mark'
        g['moved'] = {k_: unary_union(v) for k_, v in g['moved'].items()}
        G.append(g)
    return G


def _style(kind, S, k=1.0):
    if kind in ('valley', 'crease'):
        return f'stroke="{ACC}" stroke-width="{0.075 * S * k:.2f}" stroke-dasharray="{0.25 * S * k:.2f},{0.14 * S * k:.2f}"'
    if kind in ('mountain', 'inside'):
        return (f'stroke="{ACC}" stroke-width="{0.075 * S * k:.2f}" '
                f'stroke-dasharray="{0.28 * S * k:.2f},{0.1 * S * k:.2f},{0.05 * S * k:.2f},{0.1 * S * k:.2f}"')
    if kind == 'cut':
        return f'stroke="{RED}" stroke-width="{0.08 * S * k:.2f}"'
    return f'stroke="{INK}" stroke-width="{0.05 * S * k:.2f}"'


# ------------------------------------------------------------------ plano general a tamaño real
def _relax(items, lo, hi, gap):
    """items: lista de [pos, ...]; separa posiciones en un riel (1D) al menos `gap`."""
    items.sort(key=lambda it: it[0])
    for _ in range(60):
        moved = False
        for a, b in zip(items, items[1:]):
            if b[0] - a[0] < gap - 1e-6:
                c = (a[0] + b[0]) / 2
                a[0], b[0] = c - gap / 2, c + gap / 2
                moved = True
        for it in items:
            it[0] = min(max(it[0], lo), hi)
        if not moved:
            break
    for a, b in zip(items, items[1:]):   # último empujón hacia la derecha
        if b[0] - a[0] < gap - 1e-6:
            b[0] = a[0] + gap
    return items


def plan_general(m, bill, G, cfg):
    """Billete `bill` a escala 1:1 (S = 10 mm/cm) con reglas en cm/mm (X arriba, Y a la izquierda)."""
    W, H = BILL_W, BILL_H
    c = Canvas(10.0)
    S = c.S
    col = COLORS[bill][0]
    c.rect(0, 0, W, H, fill=col, stroke=INK, stroke_width='0.6')
    steps_here = [g for g in G if g['segs'].get(bill) or g['dots'].get(bill)]
    for g in steps_here:
        for a, b in g['segs'].get(bill, []):
            c.seg(a, b, _style(g['kind'], S))
        for d in g['dots'].get(bill, []):
            x, y = c.X(d)
            c.add(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="1.6" fill="{BLUE}" stroke="white" stroke-width="0.4"/>')
    for g in steps_here:
        if g['kind'] == 'cut':
            for a, b in g['segs'].get(bill, [])[:1]:
                vertical = abs(a[0] - b[0]) < 1e-6
                p = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                x, y = c.X(p)
                ang = 90 if vertical else (0 if abs(a[1] - b[1]) < 1e-6 else np.degrees(np.arctan2(-(b[1] - a[1]), b[0] - a[0])))
                c.add(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{0.5 * S:.2f}" fill="{RED}" text-anchor="middle" dominant-baseline="central" '
                      f'transform="rotate({ang:.1f} {x:.2f} {y:.2f})" paint-order="stroke" stroke="{col}" stroke-width="{0.1 * S:.2f}">✂</text>')
    for (p, txt) in cfg.get('names', []):
        c.text(p, txt, 3.6, fill='#10231e', weight=700, halo=col)
    # ---- números de paso en rieles: abajo, derecha, arriba (sobre la regla) e izquierda (sobre la regla Y)
    R = 3.1
    rails = {'b': [], 'r': [], 't': [], 'l': []}
    over = cfg.get('badges', {})
    for g in steps_here:
        i = g['i']
        if i in cfg.get('multi', ()):
            for a, b in g['segs'].get(bill, []):
                lo_ = a if a[1] <= b[1] else b
                rails['b'].append([lo_[0], i, tuple(lo_)])
            continue
        if i in over:
            if over[i] is None:
                continue
            side, anchor = over[i]
            pos = anchor[0] if side in 'bt' else anchor[1]
            rails[side].append([pos, i, anchor])
            continue
        segs = g['segs'].get(bill) or [(d, d) for d in g['dots'].get(bill, [])]
        a, b = max(segs, key=lambda s: np.hypot(s[1][0] - s[0][0], s[1][1] - s[0][1]))
        cand = []
        for p in (a, b):
            for side, dist, pos in (('b', p[1], p[0]), ('r', W - p[0], p[1]), ('t', H - p[1], p[0]), ('l', p[0], p[1])):
                pref = {'b': 0, 'r': 0.05, 't': 0.3, 'l': 0.35}[side]
                cand.append((dist + pref, side, pos, tuple(p)))
        _, side, pos, anchor = min(cand)
        rails[side].append([pos, i, anchor])
    gap = 0.70
    _relax(rails['b'], 0.0, W, gap)
    _relax(rails['t'], 0.0, W, gap)
    _relax(rails['r'], 0.0, H, gap)
    _relax(rails['l'], 0.0, H, gap)
    top = H + 0.12 + 0.82
    BAD = []
    for pos, i, anchor in rails['b']:
        BAD.append((i, (anchor[0], max(anchor[1], 0.0) if anchor[1] < 0.05 else anchor[1]), (pos, -0.75)))
    for pos, i, anchor in rails['r']:
        BAD.append((i, anchor, (W + 0.55, pos)))
    for pos, i, anchor in rails['t']:
        BAD.append((i, anchor, (pos, top)))
    for pos, i, anchor in rails['l']:
        BAD.append((i, anchor, (-0.55, pos)))
    skip_x = [p[0] for _, _, p in BAD if abs(p[1] - top) < 1e-6]
    skip_y = [p[1] for _, _, p in BAD if abs(p[0] + 0.55) < 1e-6]
    # regla en cm sobre el borde de arriba (0 = borde izquierdo), igual que C3
    y0 = H + 0.12
    for k in range(0, 16):
        L = 0.35 if k % 5 else 0.5
        c.leader((k, y0), (k, y0 + L), color=INK, w=0.25)
        if all(abs(k - sx) > 0.55 for sx in skip_x):
            c.text((k, y0 + 0.82), str(k), 2.5, fill=INK, weight=600)
    for k in range(0, 156):
        if k % 10:
            c.leader((k / 10, y0), (k / 10, y0 + (0.22 if k % 5 == 0 else 0.13)), color=GRAY, w=0.15)
    c.leader((0, y0), (W, y0), color=INK, w=0.25)
    c.text((15.3, y0 + 0.82), 'cm', 2.3, anchor='start', fill=GRAY, weight=600)
    # regla vertical (0 = borde de abajo, hasta 6,9 cm), igual que C3
    x0 = -0.12
    for k in range(0, 7):
        L = 0.35 if k % 5 else 0.5
        c.leader((x0, k), (x0 - L, k), color=INK, w=0.25)
        if all(abs(k - sy) > 0.5 for sy in skip_y):
            c.text((x0 - 0.70, k), str(k), 2.5, fill=INK, weight=600)
    for k in range(0, int(round(H * 10)) + 1):
        if k % 10:
            c.leader((x0, k / 10), (x0 - (0.22 if k % 5 == 0 else 0.13), k / 10), color=GRAY, w=0.15)
    c.leader((x0, 0), (x0, H), color=INK, w=0.25)
    c.text((x0 - 0.70, H + 0.35), 'cm', 2.3, fill=GRAY, weight=600)
    for n, at, pos in BAD:
        c.leader(pos, at, w=0.3)
    for n, at, pos in BAD:
        c.badge(pos, n, R)
    # llaves de las piezas, debajo
    yb = -1.45
    for name, x0_, x1_ in cfg.get('braces', []):
        x0_ += 0.08
        x1_ -= 0.08
        p = [c.X((x0_, yb + 0.18)), c.X((x0_, yb)), c.X((x1_, yb)), c.X((x1_, yb + 0.18))]
        c.add(f'<polyline points="{" ".join("%.2f,%.2f" % q for q in p)}" fill="none" stroke="{GRAY}" stroke-width="0.35"/>', p)
        c.text(((x0_ + x1_) / 2, yb - 0.42), name, 3.0, fill=INK, weight=700)
    return c.svg(pad=0.4, scale_real=True), c, BAD


# ------------------------------------------------------------------ «¿Dónde doblas?»
def plan_mini(m, G, i, pieces, width_mm=54):
    """pieces: [(nombre, billete, rect)] de la figura. Se dibuja el billete del paso i (abierto, acostado)."""
    g = G[i - 1]
    st = m.steps[i - 1]
    b = st['before']
    bill = None
    if g['segs']:
        bill = max(g['segs'], key=lambda k: sum(np.hypot(s[1][0] - s[0][0], s[1][1] - s[0][1]) for s in g['segs'][k]))
    elif g['moved']:
        bill = list(g['moved'])[0]
    elif b.facets:
        bill = b.facets[0].bill
    if bill is None:
        return None
    W, H = BILL_W, BILL_H
    S = width_mm / (W + 0.6)
    c = Canvas(S)
    col = COLORS[bill][0]
    cur = None
    if b.facets:
        cur = unary_union([Polygon(f.poly).buffer(1e-6) for f in b.facets if f.bill == bill])
    c.rect(0, 0, W, H, fill=col, stroke=INK, stroke_width=f'{0.07 * S:.2f}')
    names = []
    whole = cur is None or cur.area > BILL_W * BILL_H - 0.5
    for name, pb, rc in pieces:
        if pb != bill or whole:
            continue
        rb = box(*rc)
        if cur is not None and rb.intersection(cur).area > 0.5 * rb.area:
            names.append((name, rc, True))
        else:
            names.append((name, rc, False))
            c.rect(*rc, fill='white', opacity='0.62')
    # lo ya hecho en esta pieza: rayas grises (cortes en rojo fino)
    reg = cur if cur is not None else box(0, 0, W, H)
    for h in G[:i - 1]:
        for a, bb in h['segs'].get(bill, []):
            L = LineString([a, bb]).intersection(reg.buffer(0.02))
            for gg in getattr(L, 'geoms', [L]):
                if gg.geom_type == 'LineString' and gg.length > 1e-3:
                    q = list(gg.coords)
                    st_ = (f'stroke="{RED}" stroke-width="{0.06 * S:.2f}" opacity="0.8"' if h['kind'] == 'cut' else
                           f'stroke="{GRAY}" stroke-width="{0.06 * S:.2f}"')
                    c.seg(q[0], q[-1], st_)
    # ahora
    mv = g['moved'].get(bill)
    if mv is not None and not mv.is_empty:
        c.poly(mv, fill=ORANGE_FILL)
        c.poly(mv, fill='none', stroke=ACC, stroke_width=f'{0.08 * S:.2f}')
    for a, bb in g['segs'].get(bill, []):
        c.seg(a, bb, _style(g['kind'], S, 1.7))
    for d in g['dots'].get(bill, []):
        x, y = c.X(d)
        c.add(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{0.2 * S:.2f}" fill="{BLUE}" stroke="white" stroke-width="0.3"/>')
    if g['kind'] in (None, 'turn', 'rotate') and cur is not None and mv is None:
        c.poly(cur, fill='none', stroke=ACC, stroke_width=f'{0.1 * S:.2f}')
    # nombres de las piezas (encima del billete) — la pieza de ahora en negrita
    for name, rc, active in names:
        cx = (rc[0] + rc[2]) / 2
        if rc[1] > 0.1 and rc[3] >= H - 0.1:      # pieza de arriba
            yy = H + 0.75
        elif rc[3] < H - 0.1:                      # pieza de abajo
            yy = -0.8
        else:
            yy = H + 0.75
        c.text((cx, yy), name if active else f'{name}', 3.0 if active else 2.7, fill=INK if active else '#3d4f48',
               weight=700 if active else 600)
    return c.svg(pad=0.6, width_mm=width_mm), bill
