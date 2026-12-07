"""Simulador sencillo de doblado plano (origami 2D por capas) para generar
diagramas SVG verificados geométricamente.

Cada faceta guarda su polígono en coordenadas del billete (cm), una matriz
afín 3x3 (billete -> vista actual), un orden de capa z y etiquetas por arista:
  'b' borde del papel o corte, 'f' línea de doblez.
Las coordenadas de vista: x a la derecha, y hacia arriba, en cm.
"""
import copy, math
import numpy as np
from shapely.geometry import Polygon, LineString, Point, box
from shapely.ops import unary_union

BILL_W, BILL_H = 15.6, 6.9
F = 1.0  # escala de trazos (la fija steps.render_step)

COLORS = {
    # (cara anverso, cara reverso)
    '100F': ('#f0b98d', '#f8e3cc'),
    '500F': ('#9fcca7', '#ddeedb'),
    '500S': ('#93c6cf', '#d8ecef'),
    'papel': ('#e8e1cf', '#faf7ef'),
}


def refl_matrix(p1, p2):
    p1 = np.asarray(p1, float); p2 = np.asarray(p2, float)
    d = p2 - p1; d /= np.linalg.norm(d)
    R2 = np.array([[d[0] ** 2 - d[1] ** 2, 2 * d[0] * d[1]], [2 * d[0] * d[1], d[1] ** 2 - d[0] ** 2]])
    t = p1 - R2 @ p1
    M = np.eye(3); M[:2, :2] = R2; M[:2, 2] = t
    return M


def apply(M, pts):
    pts = np.asarray(pts, float)
    return pts @ M[:2, :2].T + M[:2, 2]


class Facet:
    def __init__(self, poly, labels, M, z, bill, tags=()):
        self.poly = [tuple(map(float, p)) for p in poly]
        self.lab = list(labels)
        self.M = np.array(M, float)
        self.z = float(z)
        self.bill = bill
        self.tags = set(tags)

    def cur(self):
        return apply(self.M, self.poly)

    def front(self):
        return np.linalg.det(self.M[:2, :2]) > 0


def _label_edges(geom_poly, parent, newlab, line):
    """Asigna etiquetas a las aristas del polígono resultado."""
    coords = list(geom_poly.exterior.coords)[:-1]
    if not Polygon(coords).exterior.is_ccw:
        coords = coords[::-1]
    labs = []
    pc = parent.poly
    n = len(pc)
    for i in range(len(coords)):
        a = np.array(coords[i]); b = np.array(coords[(i + 1) % len(coords)])
        m = (a + b) / 2
        lab = None
        for k in range(n):
            pa = np.array(pc[k]); pb = np.array(pc[(k + 1) % n])
            seg = LineString([pa, pb])
            if seg.distance(Point(m)) < 1e-6 and seg.distance(Point(a)) < 1e-6 and seg.distance(Point(b)) < 1e-6:
                lab = parent.lab[k]; break
        if lab is None:
            lab = newlab if (line is not None and line.distance(Point(m)) < 1e-6) else 'b'
        labs.append(lab)
    return coords, labs


def _halfplane(p1, p2, sign):
    """Polígono grande para el semiplano (en coords de vista) del lado `sign`."""
    p1 = np.asarray(p1, float); p2 = np.asarray(p2, float)
    d = p2 - p1; d /= np.linalg.norm(d)
    nrm = np.array([-d[1], d[0]]) * sign
    L = 1000
    a = p1 - d * L; b = p1 + d * L
    return Polygon([a, b, b + nrm * L, a + nrm * L])


class Paper:
    def __init__(self, bill='500S', w=BILL_W, h=BILL_H, tags=()):
        self.facets = [Facet([(0, 0), (w, 0), (w, h), (0, h)], ['b'] * 4, np.eye(3), 0, bill, tags)]

    def copy(self):
        return copy.deepcopy(self)

    # ---------- utilidades ----------
    def bounds(self, facets=None):
        fs = facets if facets is not None else self.facets
        P = np.concatenate([f.cur() for f in fs])
        return P.min(0), P.max(0)

    def size(self):
        lo, hi = self.bounds()
        return hi - lo

    def union(self, facets=None):
        fs = facets if facets is not None else self.facets
        return unary_union([Polygon(f.cur()).buffer(1e-9) for f in fs])

    def layers_at(self, pt):
        p = Point(pt)
        fs = [f for f in self.facets if Polygon(f.cur()).buffer(1e-9).contains(p)]
        return sorted(fs, key=lambda f: -f.z)

    def select(self, sel):
        if sel is None:
            return list(self.facets)
        if callable(sel):
            return [f for f in self.facets if sel(f)]
        if isinstance(sel, str):
            return [f for f in self.facets if sel in f.tags]
        return list(sel)

    # ---------- operaciones ----------
    def _split(self, f, p1, p2, newlab='f'):
        """Divide la faceta f por la recta (vista). Devuelve (lado+, lado-)."""
        Minv = np.linalg.inv(f.M)
        q1, q2 = apply(Minv, [p1, p2])
        # el lado + en vista corresponde al lado + o - en papel según el signo del determinante
        poly = Polygon(f.poly)
        line = LineString([q1 - (q2 - q1) * 1000, q2 + (q2 - q1) * 1000])
        out = {}
        for sgn in (1, -1):
            hp_view = _halfplane(p1, p2, sgn)
            hp_paper = Polygon(apply(Minv, list(hp_view.exterior.coords)[:-1]))
            g = poly.intersection(hp_paper)
            parts = []
            for gg in getattr(g, 'geoms', [g]):
                if gg.geom_type == 'Polygon' and gg.area > 1e-7:
                    coords, labs = _label_edges(gg, f, newlab, line)
                    parts.append(Facet(coords, labs, f.M, f.z, f.bill, f.tags))
            out[sgn] = parts
        return out[1], out[-1]

    def fold(self, p1, p2, mover, kind='valley', sel=None, tag=None):
        """Dobla la parte del lado de `mover` sobre la recta p1-p2.
        kind: 'valley' (hacia el que mira), 'mountain' (hacia atrás),
        'rev_in' (pliegue invertido hacia dentro), 'none' (solo marcar)."""
        p1 = np.asarray(p1, float); p2 = np.asarray(p2, float)
        d = p2 - p1
        s = np.sign(d[0] * (mover[1] - p1[1]) - d[1] * (mover[0] - p1[0]))
        assert s != 0, 'mover sobre la línea'
        chosen = self.select(sel)
        R = refl_matrix(p1, p2)
        keep, moved = [], []
        for f in self.facets:
            if f not in chosen:
                keep.append(f); continue
            plus, minus = self._split(f, p1, p2)
            mv, kp = (plus, minus) if s > 0 else (minus, plus)
            keep += kp; moved += mv
        if kind == 'none':
            self.facets = keep + moved; return self
        zs_all = [f.z for f in self.facets]
        zmax, zmin = max(zs_all), min(zs_all)
        if moved:
            mz = [f.z for f in moved]
            hi, lo = max(mz), min(mz)
            sel_z = [f.z for f in chosen]
            mid = (max(sel_z) + min(sel_z)) / 2
            for f in moved:
                f.M = R @ f.M
                if kind == 'valley':
                    f.z = zmax + 1 + (hi - f.z)
                elif kind == 'mountain':
                    f.z = zmin - 1 - (f.z - lo)
                elif kind == 'rev_in':
                    f.z = mid + (f.z - mid) * 0.5
                elif kind == 'inside':
                    f.z = min(sel_z) - 0.5 + (f.z - lo) * 0.01
                if tag:
                    f.tags.add(tag)
        self.facets = keep + moved
        self._renorm_z()
        return self

    def unfold_tag(self, tag, p1, p2):
        """Desdobla las facetas con la etiqueta dada (refleja de vuelta)."""
        R = refl_matrix(p1, p2)
        for f in self.facets:
            if tag in f.tags:
                f.M = R @ f.M
                f.tags.discard(tag)
        zs = [f.z for f in self.facets]
        for f in self.facets:
            f.z = 0.0
        return self

    def crease(self, p1, p2, sel=None):
        """Marca un pliegue (doblar y desdoblar): divide sin mover."""
        chosen = self.select(sel)
        out = []
        for f in self.facets:
            if f in chosen:
                a, b = self._split(f, p1, p2)
                out += a + b
            else:
                out.append(f)
        self.facets = out
        return self

    def cut(self, region, sel=None):
        """Recorta (elimina) la región dada (polígono en coords de vista)."""
        chosen = self.select(sel)
        reg = Polygon(region)
        out = []
        for f in self.facets:
            if f not in chosen:
                out.append(f); continue
            Minv = np.linalg.inv(f.M)
            rp = Polygon(apply(Minv, list(reg.exterior.coords)[:-1]))
            g = Polygon(f.poly).difference(rp)
            for gg in getattr(g, 'geoms', [g]):
                if gg.geom_type == 'Polygon' and gg.area > 1e-7:
                    coords, labs = _label_edges(gg, f, 'b', None)
                    out.append(Facet(coords, labs, f.M, f.z, f.bill, f.tags))
        self.facets = out
        return self

    def keep_only(self, region):
        """Conserva solo lo que queda dentro de la región (corte del sobrante)."""
        lo, hi = self.bounds()
        big = box(lo[0] - 50, lo[1] - 50, hi[0] + 50, hi[1] + 50)
        rest = big.difference(Polygon(region))
        out = []
        for f in self.facets:
            Minv = np.linalg.inv(f.M)
            rp = Polygon(region)
            rpp = Polygon(apply(Minv, list(rp.exterior.coords)[:-1]))
            g = Polygon(f.poly).intersection(rpp)
            for gg in getattr(g, 'geoms', [g]):
                if gg.geom_type == 'Polygon' and gg.area > 1e-7:
                    coords, labs = _label_edges(gg, f, 'b', None)
                    out.append(Facet(coords, labs, f.M, f.z, f.bill, f.tags))
        self.facets = out
        return self

    def transform(self, T):
        for f in self.facets:
            f.M = T @ f.M
        return self

    def turnover(self):
        """Voltear de izquierda a derecha (como una página)."""
        lo, hi = self.bounds()
        cx = (lo[0] + hi[0]) / 2
        T = np.array([[-1, 0, 2 * cx], [0, 1, 0], [0, 0, 1]], float)
        self.transform(T)
        for f in self.facets:
            f.z = -f.z
        self._renorm_z()
        return self

    def turnover_v(self):
        """Voltear de arriba hacia abajo."""
        lo, hi = self.bounds()
        cy = (lo[1] + hi[1]) / 2
        T = np.array([[1, 0, 0], [0, -1, 2 * cy], [0, 0, 1]], float)
        self.transform(T)
        for f in self.facets:
            f.z = -f.z
        self._renorm_z()
        return self

    def rotate(self, deg):
        lo, hi = self.bounds()
        c = (lo + hi) / 2
        a = math.radians(deg)
        Rm = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
        T = np.eye(3); T[:2, :2] = Rm; T[:2, 2] = c - Rm @ c
        self.transform(T)
        lo, hi = self.bounds()
        self.transform(np.array([[1, 0, -lo[0]], [0, 1, -lo[1]], [0, 0, 1]], float))
        return self

    def normalize(self):
        lo, hi = self.bounds()
        self.transform(np.array([[1, 0, -lo[0]], [0, 1, -lo[1]], [0, 0, 1]], float))
        return self

    def _renorm_z(self):
        order = sorted(self.facets, key=lambda f: f.z)
        for i, f in enumerate(order):
            f.z = float(i)

    # ---------- dibujo ----------
    def empty(self):
        self.facets = []
        return self

    def edges_to_draw(self):
        """Lista por faceta de (segmento vista, tipo) con tipo 'solid' o 'crease'."""
        info = []
        allf = self.facets
        for f in allf:
            cur = f.cur()
            n = len(f.poly)
            segs = []
            for k in range(n):
                a, b = cur[k], cur[(k + 1) % n]
                lab = f.lab[k]
                typ = 'solid'
                if lab == 'f':
                    pa = np.array(f.poly[k]); pb = np.array(f.poly[(k + 1) % n])
                    m = Point((pa + pb) / 2)
                    for g in allf:
                        if g is f:
                            continue
                        gp = g.poly
                        hit = False
                        for j in range(len(gp)):
                            if LineString([gp[j], gp[(j + 1) % len(gp)]]).distance(m) < 1e-6:
                                hit = True; break
                        if hit:
                            if np.allclose(g.M, f.M, atol=1e-6):
                                typ = 'crease'
                            break
                segs.append((a, b, typ))
            info.append(segs)
        return info


# ------------------------------------------------------------------
# SVG
# ------------------------------------------------------------------

def svg_state(paper, scale, lo, hi, ann=None, pad=0.9, width_mm=None):
    """Devuelve SVG (string). scale: px por cm. lo/hi: caja común en cm."""
    W = (hi[0] - lo[0] + 2 * pad) * scale
    H = (hi[1] - lo[1] + 2 * pad) * scale

    def X(p):
        return ((p[0] - lo[0] + pad) * scale, (hi[1] - p[1] + pad) * scale)

    out = []
    edges = paper.edges_to_draw()
    order = sorted(range(len(paper.facets)), key=lambda i: paper.facets[i].z)
    for i in order:
        f = paper.facets[i]
        cols = COLORS[f.bill]
        fill = cols[0] if f.front() else cols[1]
        pts = ' '.join('%.2f,%.2f' % X(p) for p in f.cur())
        out.append(f'<polygon points="{pts}" fill="{fill}" stroke="{fill}" stroke-width="0.6" stroke-linejoin="round"/>')
        for a, b, typ in edges[i]:
            xa, ya = X(a); xb, yb = X(b)
            if typ == 'solid':
                out.append(f'<line x1="{xa:.2f}" y1="{ya:.2f}" x2="{xb:.2f}" y2="{yb:.2f}" stroke="#1d2a26" stroke-width="{1.6 * F:.2f}" stroke-linecap="round"/>')
            else:
                out.append(f'<line x1="{xa:.2f}" y1="{ya:.2f}" x2="{xb:.2f}" y2="{yb:.2f}" stroke="#6d7a75" stroke-width="{0.9 * F:.2f}" opacity="0.85"/>')
    if ann:
        out.append(ann(X, scale))
    wattr = f'width="{width_mm:.1f}mm" height="{width_mm * H / W:.1f}mm"' if width_mm else f'width="{W:.0f}" height="{H:.0f}"'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.1f} {H:.1f}" {wattr} '
            f'font-family="Inter, Arial, sans-serif">' + ''.join(out) + '</svg>')
