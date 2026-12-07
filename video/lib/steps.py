"""Motor de pasos: aplica operaciones al papel, guarda estado antes/después
y dibuja anotaciones (línea de doblez, flecha, puntos, medidas, tijera)."""
import math
import numpy as np
from shapely.geometry import LineString, Polygon
from fold import Paper, svg_state, refl_matrix, apply

F = 1.0   # factor de escala de trazos/rótulos (constante en mm)
ACC = '#c2410c'      # naranja: acciones
BLUE = '#1d4ed8'     # azul: medidas


def fmt(v):
    s = ('%.2f' % v).rstrip('0').rstrip('.')
    return s.replace('.', ',')


def arrow_path(X, a, b, bend=0.35, color=ACC, hollow=False, w=2.0, scale=10):
    w = w * F
    (x1, y1), (x2, y2) = X(a), X(b)
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy) or 1
    cx, cy = (x1 + x2) / 2 - dy * bend, (y1 + y2) / 2 + dx * bend
    # punta de flecha según tangente final
    tx, ty = x2 - cx, y2 - cy
    tl = math.hypot(tx, ty) or 1
    tx, ty = tx / tl, ty / tl
    hs = 9 * F
    p1 = (x2 - tx * hs - ty * hs * 0.55, y2 - ty * hs + tx * hs * 0.55)
    p2 = (x2 - tx * hs + ty * hs * 0.55, y2 - ty * hs - tx * hs * 0.55)
    head_fill = 'white' if hollow else color
    return (f'<path d="M{x1:.1f},{y1:.1f} Q{cx:.1f},{cy:.1f} {x2 - tx * 4:.1f},{y2 - ty * 4:.1f}" fill="none" stroke="{color}" stroke-width="{w}"/>'
            f'<polygon points="{x2:.1f},{y2:.1f} {p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}" fill="{head_fill}" stroke="{color}" stroke-width="{1.4 * F:.2f}"/>')


def line_extent(paper, p1, p2, sel=None, over=0.45):
    fs = paper.select(sel)
    u = paper.union(fs)
    p1 = np.asarray(p1, float); p2 = np.asarray(p2, float)
    d = (p2 - p1) / np.linalg.norm(p2 - p1)
    L = LineString([p1 - d * 100, p1 + d * 100])
    g = u.intersection(L)
    if g.is_empty:
        return p1, p2
    coords = []
    for gg in getattr(g, 'geoms', [g]):
        coords += list(gg.coords)
    ts = [np.dot(np.array(c) - p1, d) for c in coords]
    return p1 + d * (min(ts) - over), p1 + d * (max(ts) + over)


def dim_svg(X, a, b, text, off=0.6, color=BLUE):
    a = np.asarray(a, float); b = np.asarray(b, float)
    d = b - a; L = np.linalg.norm(d); d = d / L
    n = np.array([-d[1], d[0]]) * off
    A, B = a + n, b + n
    (xa, ya), (xb, yb) = X(A), X(B)
    (xa0, ya0), (xb0, yb0) = X(a), X(b)
    mx, my = (xa + xb) / 2, (ya + yb) / 2
    s = (f'<line x1="{xa0:.1f}" y1="{ya0:.1f}" x2="{xa:.1f}" y2="{ya:.1f}" stroke="{color}" stroke-width="{0.8 * F:.2f}"/>'
         f'<line x1="{xb0:.1f}" y1="{yb0:.1f}" x2="{xb:.1f}" y2="{yb:.1f}" stroke="{color}" stroke-width="{0.8 * F:.2f}"/>'
         f'<line x1="{xa:.1f}" y1="{ya:.1f}" x2="{xb:.1f}" y2="{yb:.1f}" stroke="{color}" stroke-width="{1.3 * F:.2f}" marker-start="url(#ma)" marker-end="url(#ma)"/>')
    # etiqueta con fondo blanco
    tw = (7.2 * len(text) + 8) * F
    nn = np.array(X(a + n * 1.0)) - np.array(X(a))
    nl = np.linalg.norm(nn) or 1
    ox, oy = nn / nl * 0
    s += (f'<rect x="{mx - tw / 2 + ox:.1f}" y="{my - 9 * F + oy:.1f}" width="{tw:.1f}" height="{18 * F:.1f}" rx="{4 * F:.1f}" fill="white" stroke="{color}" stroke-width="{0.8 * F:.2f}"/>'
          f'<text x="{mx + ox:.1f}" y="{my + 4.5 * F + oy:.1f}" font-size="{12.5 * F:.1f}" font-weight="700" fill="{color}" text-anchor="middle">{text}</text>')
    return s


DEFS = ('<defs><marker id="ma" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        f'<path d="M0,1 L9,5 L0,9 z" fill="{BLUE}"/></marker></defs>')


class Book:
    def __init__(self):
        self.models = []


class Model:
    def __init__(self, key, title):
        self.key = key
        self.title = title
        self.steps = []
        self.pieces = {}   # nombre -> Paper
        self.cur = None    # nombre de la pieza actual

    def piece(self, name, paper):
        self.pieces[name] = paper
        self.cur = name

    def use(self, name):
        self.cur = name

    @property
    def p(self):
        return self.pieces[self.cur]

    # --------------------------------------------------------------
    def step(self, title, text, op=None, dims=(), marks=(), labels=(), note=None, check=None,
             after_text=None, show_after=True, extra=None, extra_after=None, img=None, tip=None,
             disp=None, ext=None, check_size=None):
        before = disp.copy() if disp is not None else self.p.copy()
        ann_ops = []
        split_disp = None
        if op:
            kind = op[0]
            if kind == 'multi':
                for sub in op[1]:
                    k2, p1, p2, mover, *rest = sub
                    sel = rest[0] if rest else None
                    tag = rest[1] if len(rest) > 1 else None
                    q1, q2 = line_extent(self.p, p1, p2, sel)
                    R = refl_matrix(p1, p2)
                    tgt = apply(R, [mover])[0]
                    ann_ops.append(('line', q1, q2, k2))
                    ann_ops.append(('arrow', mover, tgt, k2))
                    self.p.fold(p1, p2, mover, k2, sel, tag)
            elif kind in ('valley', 'mountain', 'rev_in', 'inside'):
                _, p1, p2, mover, *rest = op
                sel = rest[0] if rest else None
                tag = rest[1] if len(rest) > 1 else None
                q1, q2 = line_extent(before, p1, p2, sel)
                R = refl_matrix(p1, p2)
                tgt = apply(R, [mover])[0]
                ann_ops.append(('line', q1, q2, kind))
                ann_ops.append(('arrow', mover, tgt, kind))
                self.p.fold(p1, p2, mover, kind, sel, tag)
            elif kind == 'crease':
                _, p1, p2, mover, *rest = op
                sel = rest[0] if rest else None
                q1, q2 = line_extent(before, p1, p2, sel)
                R = refl_matrix(p1, p2)
                tgt = apply(R, [mover])[0]
                ann_ops.append(('line', q1, q2, 'valley'))
                ann_ops.append(('arrow2', mover, tgt))
                self.p.crease(p1, p2, sel)
            elif kind == 'turn':
                ann_ops.append(('turn',))
                self.p.turnover()
            elif kind == 'turn_v':
                ann_ops.append(('turn_v',))
                self.p.turnover_v()
            elif kind == 'rotate':
                ann_ops.append(('rotate', op[1]))
                self.p.rotate(op[1])
            elif kind == 'cut':
                _, a, b, region = op
                ann_ops.append(('cut', a, b, region))
                self.p.keep_only(region)
            elif kind == 'cutaway':
                _, segs, region = op
                ann_ops.append(('cutsegs', segs, region))
                regs = region if isinstance(region[0][0], (list, tuple)) else [region]
                for rg in regs:
                    self.p.cut(rg)
            elif kind == 'split':
                # corta en dos piezas: op = ('split', a, b, regionA, nameA, regionB, nameB)
                _, a, b, rA, nA, rB, nB = op
                ann_ops.append(('cut', a, b, None))
                pa = self.p.copy().keep_only(rA)
                pb = self.p.copy().keep_only(rB)
                self.pieces[nA] = pa
                self.pieces[nB] = pb
                self.cur = nA
                disp = pa.copy()
                q = pb.copy()
                d = np.asarray(b, float) - np.asarray(a, float); d /= np.linalg.norm(d)
                nrm = np.array([d[1], -d[0]])
                ca = np.mean(np.concatenate([f.cur() for f in pa.facets]), 0)
                cb = np.mean(np.concatenate([f.cur() for f in pb.facets]), 0)
                if np.dot(cb - ca, nrm) < 0: nrm = -nrm
                q.transform(np.array([[1, 0, nrm[0] * 1.0], [0, 1, nrm[1] * 1.0], [0, 0, 1]]))
                disp.facets += q.facets
                split_disp = disp
            elif kind == 'creases':
                for (p1, p2, mover) in op[1]:
                    q1, q2 = line_extent(before, p1, p2)
                    R = refl_matrix(p1, p2)
                    tgt = apply(R, [mover])[0]
                    ann_ops.append(('line', q1, q2, 'valley'))
                    ann_ops.append(('arrow2', mover, tgt))
                    self.p.crease(p1, p2)
            elif kind == 'func':
                op[1](self)
        after = split_disp if split_disp is not None else self.p.copy()
        piece_sizes = {}
        for nm, pz in self.pieces.items():
            if pz.facets:
                r = pz.union().minimum_rotated_rectangle
                xs = list(r.exterior.coords)
                e1 = np.hypot(xs[1][0] - xs[0][0], xs[1][1] - xs[0][1]); e2 = np.hypot(xs[2][0] - xs[1][0], xs[2][1] - xs[1][1])
                piece_sizes[nm] = [float(e1), float(e2)]
        self.steps.append(dict(title=title, text=text, before=before, after=after, ann=ann_ops,
                               dims=list(dims), marks=list(marks), labels=list(labels), note=note,
                               tip=tip, check=check, show_after=show_after, extra=extra,
                               extra_after=extra_after, img=img, piece=self.cur, ext=ext,
                               check_size=check_size, piece_sizes=piece_sizes))
        return after

    # --------------------------------------------------------------
    def render_step(self, st, max_w_mm=None, max_h_mm=None):
        global F
        b, a = st['before'], st['after']
        if max_w_mm is None:
            max_w_mm = 80 if st['show_after'] else 150
        if max_h_mm is None:
            max_h_mm = 66 if st['show_after'] else 78
        if not b.facets:
            E = np.array(st['ext'], float)
            lo1 = hi1 = lo2 = hi2 = None
            lo1, hi1 = E.min(0), E.max(0)
            lo2, hi2 = lo1, hi1
        else:
            lo1, hi1 = b.bounds(); lo2, hi2 = a.bounds()
        if st['show_after']:
            lo = np.minimum(lo1, lo2); hi = np.maximum(hi1, hi2)
        else:
            lo, hi = lo1, hi1
        if st.get('ext'):
            E = np.array(st['ext'], float)
            lo = np.minimum(lo, E.min(0)); hi = np.maximum(hi, E.max(0))
        if any(o[0] in ('turn', 'turn_v', 'rotate') for o in st['ann']):
            hi = hi + np.array([0, 1.7]); lo = lo - np.array([0, 0.3])
        # incluir los rótulos de medida en el encuadre
        for d in st['dims']:
            a_, b_, txt = np.asarray(d[0], float), np.asarray(d[1], float), d[2]
            off = d[3] if len(d) > 3 else 0.6
            dd = b_ - a_; dd = dd / np.linalg.norm(dd)
            nn = np.array([-dd[1], dd[0]]) * off
            mid = (a_ + b_) / 2 + nn
            half = (7.2 * len(txt) + 8) * 1.35 / 22 / 2
            for p in (mid + [half, 0.5], mid - [half, 0.5], a_ + nn, b_ + nn):
                lo = np.minimum(lo, p - 0.75); hi = np.maximum(hi, p + 0.75)
        pad = 1.0
        wcm = hi[0] - lo[0] + 2 * pad
        hcm = hi[1] - lo[1] + 2 * pad
        # mm por cm (escala común antes/después)
        k = min(max_w_mm / wcm, max_h_mm / hcm, 9.0)
        scale = 22.0  # px por cm en el viewBox
        F = (scale / k) / 3.6   # px por mm / 3,6 -> rótulos de ~3,5 mm en papel
        import fold as _fold
        _fold.F = F

        def ann_before(X, s):
            out = [DEFS]
            for o in st['ann']:
                if o[0] == 'line':
                    _, q1, q2, kind = o
                    (x1, y1), (x2, y2) = X(q1), X(q2)
                    dash = '9,5' if kind == 'valley' else '10,4,2,4'
                    col = ACC
                    out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{col}" stroke-width="{2.4 * F:.2f}" stroke-dasharray="{' '.join('%.1f' % (float(v) * F) for v in dash.split(','))}"/>')
                elif o[0] == 'arrow':
                    _, m, t, kind = o
                    out.append(arrow_path(X, m, t, hollow=(kind in ('mountain', 'inside'))))
                    (mx, my) = X(m); (tx, ty) = X(t)
                    out.append(f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="{5 * F:.1f}" fill="{ACC}"/>')
                    out.append(f'<circle cx="{tx:.1f}" cy="{ty:.1f}" r="{6 * F:.1f}" fill="none" stroke="{ACC}" stroke-width="{2 * F:.2f}"/>')
                elif o[0] == 'arrow2':
                    _, m, t = o
                    out.append(arrow_path(X, m, t))
                    out.append(arrow_path(X, t, m, bend=-0.35, color='#9a3412', hollow=True, w=1.4))
                    (mx, my) = X(m); (tx, ty) = X(t)
                    out.append(f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="{5 * F:.1f}" fill="{ACC}"/>')
                    out.append(f'<circle cx="{tx:.1f}" cy="{ty:.1f}" r="{6 * F:.1f}" fill="none" stroke="{ACC}" stroke-width="{2 * F:.2f}"/>')
                elif o[0] in ('turn', 'turn_v'):
                    lo_, hi_ = b.bounds()
                    hi_ = hi_ + np.array([0, 0.25])
                    cx, cy = X(((lo_[0] + hi_[0]) / 2, hi_[1] + 0.75))
                    out.append(f'<g transform="translate({cx:.1f},{cy:.1f}) scale({F:.2f})">'
                               f'<path d="M-26,4 A26,10 0 1,1 22,8" fill="none" stroke="{ACC}" stroke-width="2.4"/>'
                               f'<polygon points="22,8 12,0 13,13" fill="{ACC}"/></g>')
                elif o[0] == 'rotate':
                    lo_, hi_ = b.bounds()
                    cx, cy = X(((lo_[0] + hi_[0]) / 2, (lo_[1] + hi_[1]) / 2))
                    out.append(f'<g transform="translate({cx:.1f},{cy:.1f}) scale({F:.2f})">'
                               f'<path d="M-18,-14 A22,22 0 1,1 -22,6" fill="none" stroke="{ACC}" stroke-width="2.6" opacity="0.9"/>'
                               f'<polygon points="-22,6 -29,-5 -14,-3" fill="{ACC}"/></g>')
                elif o[0] == 'cut':
                    _, a_, b_, region = o
                    (x1, y1), (x2, y2) = X(a_), X(b_)
                    out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#b91c1c" stroke-width="{2.6 * F:.2f}"/>')
                    out.append(f'<text x="{x1:.1f}" y="{y1 - 6 * F:.1f}" font-size="{22 * F:.1f}" fill="#b91c1c" text-anchor="middle">✂</text>')
                elif o[0] == 'cutsegs':
                    _, segs, region = o
                    regs = region if isinstance(region[0][0], (list, tuple)) else [region]
                    for rg in regs:
                        pts = ' '.join('%.1f,%.1f' % X(p) for p in rg)
                        out.append(f'<polygon points="{pts}" fill="#b91c1c" opacity="0.18"/>')
                    for a_, b_ in segs:
                        (x1, y1), (x2, y2) = X(a_), X(b_)
                        out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#b91c1c" stroke-width="{2.6 * F:.2f}"/>')
                    (x1, y1) = X(segs[0][0])
                    out.append(f'<text x="{x1 + 2:.1f}" y="{y1 - 6 * F:.1f}" font-size="{20 * F:.1f}" fill="#b91c1c" text-anchor="middle">✂</text>')
            for d in st['dims']:
                a_, b_, txt, *r = d
                out.append(dim_svg(X, a_, b_, txt, off=(r[0] if r else 0.6)))
            for m in st['marks']:
                (mx, my) = X(m[0])
                out.append(f'<circle cx="{mx:.1f}" cy="{my:.1f}" r="{5 * F:.1f}" fill="{BLUE}"/>')
                if len(m) > 1:
                    out.append(f'<text x="{mx + 8 * F:.1f}" y="{my - 8 * F:.1f}" font-size="{13 * F:.1f}" font-weight="700" fill="{BLUE}">{m[1]}</text>')
            for lb in st['labels']:
                (lx, ly) = X(lb[0])
                anchor = lb[2] if len(lb) > 2 else 'middle'
                out.append(f'<text x="{lx:.1f}" y="{ly:.1f}" font-size="{13 * F:.1f}" font-weight="600" fill="#1d2a26" text-anchor="{anchor}" '
                           f'paint-order="stroke" stroke="white" stroke-width="{4 * F:.1f}">{lb[1]}</text>')
            if st['extra']:
                out.append(st['extra'](X))
            return ''.join(out)

        def ann_after(X, s):
            return st['extra_after'](X) if st['extra_after'] else ''

        sb = svg_state(b, scale, lo, hi, ann_before, pad=pad, width_mm=wcm * k)
        sa = svg_state(a, scale, lo, hi, ann_after, pad=pad, width_mm=wcm * k) if st['show_after'] else None
        F = 1.0
        _fold.F = 1.0
        return sb, sa
