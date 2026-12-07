"""Muestras de isometría + key plan (plano de ubicación) para el manual.
Reutiliza copias de fold.py / steps.py / models.py (en muestras/lib). No toca los originales.

- iso_svg(m, i): isometría (proyección isométrica real, 30°) del paso i a medio doblar.
- plan_svg(m, mode, cur): plano del billete entero con la ubicación de los pasos.
  mode='general' -> todos los pasos numerados; mode='mini' -> solo el paso `cur` resaltado.
Unidades: cm en el modelo, mm en el SVG.
"""
import math, sys, os
import numpy as np
from shapely.geometry import Polygon, LineString, Point, box
from shapely.ops import unary_union

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'lib'))
from fold import Paper, COLORS, apply, BILL_W, BILL_H  # noqa: E402

ACC = '#c2410c'     # naranja del manual (acciones)
BLUE = '#1d4ed8'    # azul del manual (medidas)
INK = '#1d2a26'
GRAY = '#6d7a75'
RED = '#b91c1c'
C30, S30 = math.cos(math.radians(30)), math.sin(math.radians(30))


def fmt(v):
    return ('%.2f' % v).rstrip('0').rstrip('.').replace('.', ',')


def mix(c1, c2, a):
    """Mezcla dos colores hex: a=0 -> c1, a=1 -> c2."""
    p = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    q = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return '#' + ''.join('%02x' % round(p[k] + (q[k] - p[k]) * a) for k in range(3))


# =====================================================================
# Separar la parte que se mueve en un doblez (igual que Paper.fold)
# =====================================================================

def split_fold(paper, p1, p2, mover):
    p1 = np.asarray(p1, float); p2 = np.asarray(p2, float)
    d = p2 - p1
    s = np.sign(d[0] * (mover[1] - p1[1]) - d[1] * (mover[0] - p1[0]))
    stay, moved = [], []
    for f in paper.facets:
        plus, minus = paper._split(f, p1, p2)
        mv, kp = (plus, minus) if s > 0 else (minus, plus)
        stay += kp; moved += mv
    return stay, moved


# =====================================================================
# ISOMETRÍA
# =====================================================================

class Iso:
    """Proyección isométrica real (ortográfica, cámara a 35,26° de elevación y 45° de acimut):
    los ejes X e Y del billete salen a 30° de la horizontal y Z vertical, con la misma escala
    en los tres ejes (convención de dibujo isométrico). side='left': vista desde adelante-izquierda;
    side='right': desde adelante-derecha."""

    def __init__(self, S, side='left'):
        self.S = S   # mm por cm
        if isinstance(side, (tuple, list)):
            # (acimut, elevación) en grados: acimut 0 = de frente (desde el borde de abajo del billete),
            # positivo = la cámara se corre hacia la derecha. Proyección ortográfica, misma escala en todo.
            az, el = (math.radians(v) for v in side)
            self.CAM = np.array([math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)])
            self.k = 1.0
        else:
            sx = -1.0 if side == 'left' else 1.0
            self.CAM = np.array([sx, -1.0, 1.0]) / math.sqrt(3)     # hacia la cámara
            self.k = 1 / math.sqrt(2 / 3)    # factor isométrico: ejes a escala real
        r = np.cross([0, 0, 1.0], self.CAM); self.r = r / np.linalg.norm(r)
        self.u = np.cross(self.CAM, self.r)

    def P(self, p):
        p = np.asarray(p, float)
        return (float(p @ self.r) * self.k * self.S, -float(p @ self.u) * self.k * self.S)


def rot_axis(P, A, u, th):
    """Rota puntos P (n,3) alrededor del eje por A con dirección unitaria u (Rodrigues)."""
    P = np.asarray(P, float) - A
    c, s = math.cos(th), math.sin(th)
    out = P * c + np.cross(u, P) * s + np.outer(P @ u, u) * (1 - c)
    return out + A


def cells_with_layers(facets):
    """Capa de cada faceta = 1 + la capa más alta de las facetas que tiene debajo y que la tocan
    (0 si está directo sobre la mesa). Una altura por faceta: sin escalones dentro de una misma hoja."""
    polys = [Polygon(f.cur()) for f in facets]
    order = sorted(range(len(facets)), key=lambda i: facets[i].z)
    lay = {}
    for i in order:
        below = [lay[j] for j in lay if facets[j].z < facets[i].z and polys[j].intersection(polys[i]).area > 1e-6]
        lay[i] = (max(below) + 1) if below else 0
    return [(facets[i], polys[i], lay[i]) for i in range(len(facets))]


def facet_edge_types(facets, hinge=None):
    """Aristas reales de cada faceta en vista: lista de (a, b, 'solid'|'crease')."""
    pp = Paper(); pp.facets = facets
    info = pp.edges_to_draw()
    res = {}
    for f, segs in zip(facets, info):
        out = []
        for a, b, typ in segs:
            if hinge is not None and typ == 'crease' and hinge.distance(Point((a + b) / 2)) < 1e-6 \
                    and hinge.distance(Point(a)) < 1e-6:
                typ = 'solid'   # la bisagra del doblez se dibuja como borde
            out.append((np.asarray(a), np.asarray(b), typ))
        res[id(f)] = out
    return res


def moved_point(m, idx, xy, theta_deg, t=0.07, hinge_top=True, bottom_face=False):
    """Posición 3D (cm) del punto xy de la cara de arriba de la parte que se mueve, con la solapa a
    theta_deg (misma rotación que iso_svg). Sirve para poner rótulos justo sobre el borde naranja."""
    st = m.steps[idx - 1]
    _, q1, q2, _ = [o for o in st['ann'] if o[0] == 'line'][0]
    _, mover, _, _ = [o for o in st['ann'] if o[0] == 'arrow'][0]
    stay, moved = split_fold(st['before'].copy(), q1, q2, mover)
    cells = cells_with_layers(stay + moved)
    ids = {id(f) for f in moved}
    top_all = max((lay + 1) * t for f, pc, lay in cells)
    lay_top = max(lay for f, pc, lay in cells if id(f) in ids)
    A = np.array([q1[0], q1[1], top_all if hinge_top else 0.0])
    u = np.array([q2[0] - q1[0], q2[1] - q1[1], 0.0]); u /= np.linalg.norm(u)
    th = math.radians(theta_deg)
    if rot_axis([[mover[0], mover[1], A[2]]], A, u, 0.3)[0][2] < A[2]:
        th = -th
    # bottom_face=True cuando la cámara ve el dorso de la solapa (iso_svg dibuja entonces el contorno a z=0)
    return tuple(rot_axis([[xy[0], xy[1], 0.0 if bottom_face else (lay_top + 1) * t]], A, u, th)[0])


def iso_svg(m, idx, theta_deg=112, t=0.07, S=8.2, labels=None, width_mm=None, side='left', arc_at=None,
            show_arrow=True, show_dims=True, outline=True, label_size=3.3, hinge_top=True, pad=3, ghost=True):
    """Isometría del paso idx (1-based) a medio doblar. Solo para dobleces valle (como el paso 6)."""
    st = m.steps[idx - 1]
    line = [o for o in st['ann'] if o[0] == 'line'][0]
    arrow = [o for o in st['ann'] if o[0] == 'arrow'][0]
    _, q1, q2, kind = line
    _, mover, target, _ = arrow
    assert kind == 'valley', 'la muestra solo implementa doblez valle'
    before = st['before'].copy()
    stay, moved = split_fold(before, q1, q2, mover)
    allf = stay + moved
    hinge = LineString([q1, q2])
    etypes = facet_edge_types(allf, hinge)
    cells = cells_with_layers(allf)
    moved_ids = {id(f) for f in moved}

    # eje de giro (sobre la mesa) y sentido para que la solapa suba (+Z)
    top_all = max((lay + 1) * t for f, pc, lay in cells)
    A = np.array([q1[0], q1[1], (top_all if hinge_top else 0.0)])
    u = np.array([q2[0] - q1[0], q2[1] - q1[1], 0.0]); u /= np.linalg.norm(u)
    th = math.radians(theta_deg)
    test = rot_axis([[mover[0], mover[1], A[2]]], A, u, 0.3)[0]
    if test[2] < A[2]:
        th = -th
    R = lambda P: rot_axis(P, A, u, th)
    iso = Iso(S, side)
    CAM = iso.CAM
    prims = []   # (svg, [pts 2D para el encuadre])

    def poly2(pts, **kw):
        P2 = [iso.P(p) for p in pts]
        attrs = ' '.join(f'{k.replace("_", "-")}="{v}"' for k, v in kw.items())
        prims.append((f'<polygon points="{" ".join("%.2f,%.2f" % q for q in P2)}" {attrs}/>', P2))

    def line2(a, b, **kw):
        A2, B2 = iso.P(a), iso.P(b)
        attrs = ' '.join(f'{k.replace("_", "-")}="{v}"' for k, v in kw.items())
        prims.append((f'<line x1="{A2[0]:.2f}" y1="{A2[1]:.2f}" x2="{B2[0]:.2f}" y2="{B2[1]:.2f}" {attrs}/>', [A2, B2]))

    top_stay = max((lay + 1) * t for f, pc, lay in cells if id(f) not in moved_ids)

    # --- sombra suave sobre la mesa (papel quieto + solapa levantada proyectada con luz desde arriba-izquierda)
    Ldir = np.array([0.45, 0.55, -1.0])
    sh = []
    for f, pc, lay in cells:
        P3 = np.array([[x, y, lay * t] for x, y in list(pc.exterior.coords)[:-1]])
        if id(f) in moved_ids:
            P3 = R(P3)
        S3 = np.array([p + Ldir * (p[2] / -Ldir[2]) for p in P3])
        sh.append(Polygon(S3[:, :2]).buffer(0.05))
    shadow = unary_union(sh).buffer(0.12)
    sh_pts = [(x, y, 0.0) for x, y in list(shadow.exterior.coords)[:-1]]
    poly2(sh_pts, fill='#10231e', opacity='0.13', filter='url(#blur)')

    # --- contorno fantasma: dónde estaba la solapa (sobre la mesa)
    ghost = unary_union([Polygon(f.cur()) for f in moved])
    gp = [(x, y, 0.0) for x, y in list(ghost.exterior.coords)[:-1]]
    if ghost and theta_deg > 1:
        poly2(gp, fill='none', stroke=GRAY, stroke_width='0.3', stroke_dasharray='1.2,1', opacity='0.9')

    def slab(f, pc, lay, rot):
        coords = list(pc.exterior.coords)[:-1]
        if not Polygon(coords).exterior.is_ccw:
            coords = coords[::-1]
        n = len(coords)
        bot = np.array([[x, y, lay * t] for x, y in coords])
        top = bot + np.array([0, 0, t])
        nz = np.array([0, 0, 1.0])
        if rot:
            bot, top = R(bot), R(top)
            nz = rot_axis([nz], np.zeros(3), u, th)[0]
        cols = COLORS[f.bill]
        ftop = cols[0] if f.front() else cols[1]
        fbot = cols[1] if f.front() else cols[0]
        side = mix(ftop, INK, 0.45)
        # caras laterales visibles
        for k in range(n):
            a, b = bot[k], bot[(k + 1) % n]
            nrm = np.cross(b - a, top[k] - a)
            nrm = -nrm   # exterior (polígono antihorario)
            if np.dot(nrm, CAM) > 1e-9:
                poly2([a, b, top[(k + 1) % n], top[k]], fill=side, stroke=mix(side, INK, 0.4), stroke_width='0.12', stroke_linejoin='round')
        # cara grande visible
        if np.dot(nz, CAM) > 0:
            face, fill, z_off = top, ftop, t
        else:
            face, fill, z_off = bot, fbot, 0
        poly2(face, fill=fill, stroke=fill, stroke_width='0.1', stroke_linejoin='round')
        # aristas reales de la faceta que caen en el borde de este trozo
        bd = pc.exterior
        for a2, b2, typ in etypes[id(f)]:
            g = bd.intersection(LineString([a2, b2]).buffer(1e-6))
            for gg in getattr(g, 'geoms', [g]):
                if gg.is_empty or gg.length < 1e-4:
                    continue
                cs = list(gg.coords) if gg.geom_type == 'LineString' else []
                if len(cs) < 2:
                    continue
                pa, pb = np.array([*cs[0], lay * t + z_off]), np.array([*cs[-1], lay * t + z_off])
                if rot:
                    pa, pb = R([pa])[0], R([pb])[0]
                if typ == 'solid':
                    line2(pa, pb, stroke=INK, stroke_width='0.38', stroke_linecap='round')
                else:
                    line2(pa, pb, stroke=GRAY, stroke_width='0.22', opacity='0.9')

    def depth(pc, lay):
        c = pc.centroid
        return float(np.dot([c.x, c.y, lay * t], CAM))   # lejos primero

    st_cells = sorted([c for c in cells if id(c[0]) not in moved_ids], key=lambda c: (c[2], depth(c[1], c[2])))
    for f, pc, lay in st_cells:
        slab(f, pc, lay, False)

    # --- línea de doblez (valle, raya cortada naranja) sobre la bisagra
    za = top_stay + 0.005
    p1 = np.array([q1[0], q1[1], za]); p2 = np.array([q2[0], q2[1], za])
    line2(p1, p2, stroke=ACC, stroke_width='0.55', stroke_dasharray='2.1,1.2')

    # --- sombra de la solapa sobre el papel quieto (luz desde arriba-izquierda)
    mv_sh = []
    for f, pc, lay in cells:
        if id(f) not in moved_ids:
            continue
        P3 = R(np.array([[x, y, lay * t] for x, y in list(pc.exterior.coords)[:-1]]))
        S3 = np.array([p + Ldir * ((p[2] - top_stay) / -Ldir[2]) for p in P3])
        mv_sh.append(Polygon(S3[:, :2]).buffer(0.02))
    stay_u = unary_union([Polygon(f.cur()) for f in stay])
    msh = unary_union(mv_sh).intersection(stay_u)
    for gg in getattr(msh, 'geoms', [msh]):
        if gg.geom_type == 'Polygon' and gg.area > 1e-3:
            poly2([(x, y, top_stay + 0.002) for x, y in list(gg.exterior.coords)[:-1]], fill='#10231e', opacity='0.12')

    # --- solapa levantada: capas en orden hacia la cámara
    nzr = rot_axis([[0, 0, 1.0]], np.zeros(3), u, th)[0]
    up_seen = np.dot(nzr, CAM) > 0
    mv_cells = sorted([c for c in cells if id(c[0]) in moved_ids], key=lambda c: c[2] if up_seen else -c[2])
    for f, pc, lay in mv_cells:
        slab(f, pc, lay, True)

    # --- contorno naranja: la parte que se mueve (mismo código de color que el mini plano y el 2D)
    if outline:
        mvo = unary_union([Polygon(f.cur()) for f in moved])
        lay_top = max(lay for f, pc, lay in cells if id(f) in moved_ids)
        zz = (lay_top + 1) * t if up_seen else 0.0
        oc = np.array([[x, y, zz] for x, y in list(mvo.exterior.coords)[:-1]])
        oc = R(oc)
        P2o = [iso.P(p) for p in oc]
        prims.append((f'<polygon points="{" ".join("%.2f,%.2f" % q for q in P2o)}" fill="none" stroke="{ACC}" stroke-width="0.75" stroke-linejoin="round"/>', P2o))

    # --- flecha 3D: recorrido de la esquina delantera de la solapa (arco alrededor de la bisagra)
    n_before_arrow = len(prims)
    mv_u = unary_union([Polygon(f.cur()) for f in moved])
    nrm2 = np.array([-u[1], u[0]])
    if np.dot(np.asarray(mover) - np.asarray(q1), nrm2) < 0:
        nrm2 = -nrm2
    r = max(np.dot(np.array(c) - np.asarray(q1), nrm2) for c in mv_u.exterior.coords)
    # el arco pasa por el punto del dibujo del manual (mover), proyectado sobre la bisagra;
    # arc_at=(x, y) permite moverlo a lo largo de la bisagra
    q1a = np.asarray(q1, float)
    ref = np.asarray(arc_at if arc_at is not None else mover, float)
    base = q1a + u[:2] * np.dot(ref - q1a, u[:2])
    r = r + 0.02
    n3 = np.array([nrm2[0], nrm2[1], 0.0]); z3 = np.array([0, 0, 1.0])
    arc = [np.array([base[0], base[1], top_stay + 0.02]) + r * (math.cos(ph) * n3 + math.sin(ph) * z3)
           for ph in np.linspace(0.0, math.pi, 48)]
    # final apoyado sobre la capa de arriba
    P2 = [iso.P(p) for p in arc]
    d = 'M' + ' L'.join('%.2f,%.2f' % q for q in P2[:-2])
    prims.append((f'<path d="{d}" fill="none" stroke="white" stroke-width="1.6" stroke-linecap="round" opacity="0.9"/>', P2))
    prims.append((f'<path d="{d}" fill="none" stroke="{ACC}" stroke-width="0.6" stroke-linecap="round"/>', P2))
    (xe, ye), (xp, yp) = P2[-1], P2[-4]
    tx, ty = xe - xp, ye - yp; tl = math.hypot(tx, ty); tx, ty = tx / tl, ty / tl
    hs = 2.6
    h1 = (xe - tx * hs - ty * hs * 0.55, ye - ty * hs + tx * hs * 0.55)
    h2 = (xe - tx * hs + ty * hs * 0.55, ye - ty * hs - tx * hs * 0.55)
    prims.append((f'<polygon points="{xe:.2f},{ye:.2f} {h1[0]:.2f},{h1[1]:.2f} {h2[0]:.2f},{h2[1]:.2f}" fill="{ACC}" stroke="{ACC}" stroke-width="0.3" stroke-linejoin="round"/>', [h1, h2]))
    x0, y0 = P2[0]
    prims.append((f'<circle cx="{x0:.2f}" cy="{y0:.2f}" r="1.25" fill="{ACC}"/>', [P2[0]]))
    xt, yt = iso.P(arc[-1])
    prims.append((f'<circle cx="{xt:.2f}" cy="{yt:.2f}" r="1.5" fill="none" stroke="{ACC}" stroke-width="0.5"/>', [(xt, yt)]))

    if not show_arrow:
        del prims[n_before_arrow:]
    # --- medidas (las mismas del paso en el manual), sobre la mesa
    for dm in (st['dims'] if show_dims else []):
        a_, b_, txt = np.asarray(dm[0], float), np.asarray(dm[1], float), dm[2]
        dd = (b_ - a_) / np.linalg.norm(b_ - a_)
        nn = np.array([-dd[1], dd[0]])
        # que la cota quede hacia adelante (lado de la cámara)
        if np.dot(nn, CAM[:2]) < 0:
            nn = -nn
        off = 1.35
        A3, B3 = np.r_[a_ + nn * off, 0], np.r_[b_ + nn * off, 0]
        for e in (a_, b_):
            line2(np.r_[e + nn * 0.15, 0], np.r_[e + nn * (off + 0.3), 0], stroke=BLUE, stroke_width='0.22')
        A2, B2 = iso.P(A3), iso.P(B3)
        prims.append((f'<line x1="{A2[0]:.2f}" y1="{A2[1]:.2f}" x2="{B2[0]:.2f}" y2="{B2[1]:.2f}" stroke="{BLUE}" stroke-width="0.35" '
                      f'marker-start="url(#mb)" marker-end="url(#mb)"/>', [A2, B2]))
        mx, my = (A2[0] + B2[0]) / 2, (A2[1] + B2[1]) / 2
        tw = 2.05 * len(txt) + 2.6
        prims.append((f'<rect x="{mx - tw / 2:.2f}" y="{my - 2.6:.2f}" width="{tw:.2f}" height="5.2" rx="1.2" fill="white" stroke="{BLUE}" stroke-width="0.25"/>'
                      f'<text x="{mx:.2f}" y="{my + 1.25:.2f}" font-size="3.6" font-weight="700" fill="{BLUE}" text-anchor="middle">{txt}</text>',
                      [(mx - tw / 2, my - 2.6), (mx + tw / 2, my + 2.6)]))

    # --- rótulos (texto oscuro con halo blanco, como el manual)
    for (p3, txt, anchor, (dx, dy)) in (labels or []):
        x, y = iso.P(p3)
        lx, ly = x + dx, y + dy
        w = 0.56 * label_size * len(txt)
        bx0 = lx - (w if anchor == 'end' else w / 2 if anchor == 'middle' else 0)
        prims.append((f'<line x1="{x:.2f}" y1="{y:.2f}" x2="{lx:.2f}" y2="{ly - 1.0:.2f}" stroke="{INK}" stroke-width="0.22"/>'
                      f'<circle cx="{x:.2f}" cy="{y:.2f}" r="0.55" fill="{INK}"/>'
                      f'<text x="{lx:.2f}" y="{ly + (label_size * 0.8 if dy > 0 else 0):.2f}" font-size="{label_size}" font-weight="600" fill="{INK}" text-anchor="{anchor}" '
                      f'paint-order="stroke" stroke="white" stroke-width="0.9" stroke-linejoin="round">{txt}</text>',
                      [(bx0, ly - label_size), (bx0 + w, ly + label_size)]))

    pts = np.array([p for _, ps in prims for p in ps])
    lo, hi = pts.min(0) - pad, pts.max(0) + pad
    W_, H_ = hi - lo
    body = ''.join(s for s, _ in prims)
    defs = ('<defs><filter id="blur" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="0.9"/></filter>'
            f'<marker id="mb" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">'
            f'<path d="M0,1 L9,5 L0,9 z" fill="{BLUE}"/></marker></defs>')
    wmm = width_mm or W_
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{lo[0]:.2f} {lo[1]:.2f} {W_:.2f} {H_:.2f}" '
            f'width="{wmm:.1f}mm" height="{wmm * H_ / W_:.1f}mm" font-family="Inter, Arial, sans-serif">{defs}{body}</svg>')


# =====================================================================
# KEY PLAN (plano de ubicación sobre el billete entero)
# =====================================================================

def to_bill_segments(paper, q1, q2):
    """Segmento de vista -> segmentos en coordenadas del billete original (todas las capas)."""
    L = LineString([q1, q2])
    out = []
    for f in paper.facets:
        g = L.intersection(Polygon(f.cur()))
        for gg in getattr(g, 'geoms', [g]):
            if gg.geom_type != 'LineString' or gg.length < 1e-6:
                continue
            Minv = np.linalg.inv(f.M)
            a, b = apply(Minv, list(gg.coords)[:2]) if len(gg.coords) >= 2 else (None, None)
            out.append((tuple(np.round(a, 4)), tuple(np.round(b, 4))))
    # fusionar colineales contiguos
    merged = []
    for a, b in out:
        a, b = sorted([a, b])
        for k, (c, d) in enumerate(merged):
            if LineString([c, d]).buffer(1e-3).contains(LineString([a, b]).interpolate(0.5, normalized=True)) and \
               abs((d[0] - c[0]) * (b[1] - a[1]) - (d[1] - c[1]) * (b[0] - a[0])) < 1e-6:
                break
            if abs((d[0] - c[0]) * (b[1] - a[1]) - (d[1] - c[1]) * (b[0] - a[0])) < 1e-6 and \
               (np.allclose(a, d, atol=1e-3) or np.allclose(b, c, atol=1e-3) or LineString([c, d]).distance(Point(a)) < 1e-3):
                pts = sorted([a, b, c, d])
                merged[k] = (pts[0], pts[-1]); break
        else:
            merged.append((a, b))
    return merged


def step_geometry(m):
    """Para cada paso: tipo, segmentos y zonas en coordenadas del billete (cm).
    Las líneas de doblez/corte se calculan con la geometría del simulador; marcas y pegado
    (pasos 1, 7 y 13) se ubican con las coordenadas del propio models.py."""
    H = BILL_H
    G = []
    for i, st in enumerate(m.steps, 1):
        g = dict(i=i, title=st['title'], kind=None, segs=[], dots=[], zones=[], moved=None, piece=st['piece'])
        for o in st['ann']:
            if o[0] == 'line':
                g['kind'] = 'crease' if any(a[0] == 'arrow2' for a in st['ann']) else o[3]
                g['segs'] += to_bill_segments(st['before'], o[1], o[2])
            elif o[0] == 'cut':
                g['kind'] = 'cut'
                g['segs'] += to_bill_segments(st['before'], o[1], o[2])
            elif o[0] == 'arrow' and o[3] in ('valley', 'mountain'):
                ln = [a for a in st['ann'] if a[0] == 'line'][0]
                _, mv = split_fold(st['before'].copy(), ln[1], ln[2], o[1])
                g['moved'] = unary_union([Polygon(f.poly).buffer(1e-6) for f in mv])
        G.append(g)
    # paso 1: marcas a 8,8 cm (puntos azules del dibujo del manual)
    G[0]['kind'] = 'mark'; G[0]['dots'] = [tuple(p[0]) for p in m.steps[0]['marks']]
    # paso 7: pegamento debajo de las solapas; puntos azules del manual sobre el cuerpo (cuerpo sin mover: vista = billete)
    G[6]['kind'] = 'glue'; G[6]['dots'] = [tuple(p[0]) for p in m.steps[6]['marks']]
    # paso 13: 0,8 cm de pegamento en la punta sin doblez de cada manga (extremos x 8,8–9,6 y 14,8–15,6 de cada tira)
    G[12]['kind'] = 'glue'
    for y0, y1 in ((0, H / 2), (H / 2, H)):
        G[12]['zones'] += [box(8.8, y0, 9.6, y1), box(BILL_W - 0.8, y0, BILL_W, y1)]
    return G


def _style(kind, S):
    if kind in ('valley', 'crease'):
        return f'stroke="{ACC}" stroke-width="{0.075 * S:.2f}" stroke-dasharray="{0.25 * S:.2f},{0.14 * S:.2f}"'
    if kind == 'mountain':
        return f'stroke="{ACC}" stroke-width="{0.075 * S:.2f}" stroke-dasharray="{0.28 * S:.2f},{0.1 * S:.2f},{0.05 * S:.2f},{0.1 * S:.2f}"'
    if kind == 'cut':
        return f'stroke="{RED}" stroke-width="{0.08 * S:.2f}"'
    return f'stroke="{INK}" stroke-width="{0.05 * S:.2f}"'


def plan_svg(m, mode='general', cur=None, S=9.4, badges=None, width_mm=None):
    W, H = BILL_W, BILL_H
    G = step_geometry(m)
    out = []
    X = lambda p: (p[0] * S, (H - p[1]) * S)
    col = COLORS['500S'][0]
    bb = []   # encuadre

    def rect(x0, y0, x1, y1, **kw):
        a, b = X((x0, y1)), X((x1, y0))
        attrs = ' '.join(f'{k.replace("_", "-")}="{v}"' for k, v in kw.items())
        out.append(f'<rect x="{a[0]:.2f}" y="{a[1]:.2f}" width="{b[0] - a[0]:.2f}" height="{b[1] - a[1]:.2f}" {attrs}/>')
        bb.extend([a, b])

    def poly(pl, **kw):
        attrs = ' '.join(f'{k.replace("_", "-")}="{v}"' for k, v in kw.items())
        for gg in getattr(pl, 'geoms', [pl]):
            pts = ' '.join('%.2f,%.2f' % X(p) for p in list(gg.exterior.coords)[:-1])
            out.append(f'<polygon points="{pts}" {attrs}/>')

    def seg(a, b, style, extra=''):
        (x1, y1), (x2, y2) = X(a), X(b)
        out.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" {style} stroke-linecap="butt" {extra}/>')

    def text(p, t, size, anchor='middle', fill=INK, weight=700, halo=None):
        x, y = X(p)
        h = f' paint-order="stroke" stroke="{halo}" stroke-width="{size * 0.3:.2f}" stroke-linejoin="round"' if halo else ''
        out.append(f'<text x="{x:.2f}" y="{y + size * 0.35:.2f}" font-size="{size:.2f}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}"{h}>{t}</text>')
        w = size * 0.56 * len(t)
        x0 = x - (w / 2 if anchor == 'middle' else w if anchor == 'end' else 0)
        bb.extend([(x0, y - size * 0.7), (x0 + w, y + size * 0.7)])

    def badge(p, n, r, fill=INK, ring=None):
        x, y = X(p)
        rg = f' stroke="{ring}" stroke-width="{r * 0.22:.2f}"' if ring else ' stroke="white" stroke-width="%.2f"' % (r * 0.18)
        out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="{fill}"{rg}/>'
                   f'<text x="{x:.2f}" y="{y + r * 0.42:.2f}" font-size="{r * 1.2:.2f}" font-weight="800" fill="white" text-anchor="middle" '
                   f'font-family="Archivo, Arial, sans-serif">{n}</text>')
        bb.extend([(x - r, y - r), (x + r, y + r)])

    def leader(pfrom, pto, color=INK):
        (x1, y1), (x2, y2) = X(pfrom), X(pto)
        out.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{color}" stroke-width="{0.03 * S:.2f}"/>')

    # billete: cuerpo y mangas
    rect(0, 0, W, H, fill=col, stroke=INK, stroke_width=f'{(0.06 if mode == "general" else 0.13) * S:.2f}')
    if mode == 'mini':
        # zona de otras piezas apagada
        rect(8.8, 0, W, H, fill='white', opacity='0.55')
    if mode == 'general':
        text((3.3, 0.9), 'cuerpo', 0.36 * S, fill='#10231e', weight=600, halo=col)
        text((12.2, 4.75), 'mangas', 0.32 * S, fill='#10231e', weight=600, halo=col)
        text((12.2, 1.0 + 0.0), '', 0.3 * S)
    else:
        text((4.4, -1.15), 'cuerpo', 1.05 * S, fill=INK, weight=700)
        text((12.2, -1.15), 'mangas', 1.05 * S, fill=GRAY, weight=600)

    if mode == 'general':
        # zonas de pegamento del paso 13
        for z in G[12]['zones']:
            poly(z, fill=BLUE, opacity='0.22')
        for k, g in enumerate(G):
            for a, b in g['segs']:
                seg(a, b, _style(g['kind'], S))
                # la otra tira (pasos 10–12 se repiten): misma línea subida 3,45 cm, más suave
                if g['i'] in (10, 11, 12):
                    seg((a[0], a[1] + H / 2), (b[0], b[1] + H / 2), _style(g['kind'], S), 'opacity="0.45"')
            for d in g['dots']:
                x, y = X(d)
                out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{0.16 * S:.2f}" fill="{BLUE}"/>')
        # tijeras en los cortes
        for g in G:
            if g['kind'] == 'cut':
                a, b = g['segs'][0]
                p = (a[0], b[1] - 0.6) if abs(a[0] - b[0]) < 1e-6 else (max(a[0], b[0]) - 0.9, a[1])
                rot = 90 if abs(a[0] - b[0]) < 1e-6 else 0
                x, y = X(p)
                out.append(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{0.55 * S:.2f}" fill="{RED}" text-anchor="middle" dominant-baseline="central" '
                           f'transform="rotate({rot} {x:.2f} {y:.2f})" paint-order="stroke" stroke="{col}" stroke-width="{0.1 * S:.2f}">✂</text>')
        for (n, at, pos) in badges or []:
            leader(pos, at)
        done = set()
        for (n, at, pos) in badges or []:
            if (n, pos) not in done:
                badge(pos, n, 0.34 * S); done.add((n, pos))
    else:
        # mini: pasos ya hechos en gris fino; el paso actual resaltado
        g = G[cur - 1]
        for h in G[:cur - 1]:
            if h['piece'] not in ('billete', 'cuerpo'):
                continue
            for a, b in h['segs']:
                st_ = f'stroke="{RED}" stroke-width="{0.1 * S:.2f}" opacity="0.7"' if h['kind'] == 'cut' else \
                      f'stroke="{GRAY}" stroke-width="{0.08 * S:.2f}"'
                seg(a, b, st_)
        if g['moved'] is not None:
            poly(g['moved'], fill='#f9b98a')
            poly(g['moved'], fill='none', stroke=ACC, stroke_width=f'{0.05 * S:.2f}')
        for a, b in g['segs']:
            seg(a, b, _style(g['kind'], S * 2.0))
        # número del paso junto a la zona
        c = g['moved'].centroid if g['moved'] is not None else Point(g['segs'][0][0])
        mb = g['moved'].bounds
        badge((c.x, mb[3] + 1.25), cur, 0.95 * S, fill=ACC, ring='white')

    xs = np.array(bb)
    lo, hi = xs.min(0) - 0.15 * S, xs.max(0) + 0.15 * S
    Wv, Hv = hi - lo
    wmm = width_mm or Wv
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{lo[0]:.2f} {lo[1]:.2f} {Wv:.2f} {Hv:.2f}" width="{wmm:.1f}mm" '
            f'height="{wmm * Hv / Wv:.1f}mm" font-family="Inter, Arial, sans-serif">{"".join(out)}</svg>')
