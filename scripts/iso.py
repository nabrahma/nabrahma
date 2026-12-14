"""
A small isometric renderer that writes flat-shaded SVG. Standard library only,
so the scheduled stats workflow can draw with it as well as gen_profile.py.

The camera is orthographic, turned 45 degrees and looking down at 30, which
lays the ground out 2:1 like isometric game art. World x runs to the lower
right of the screen, y to the lower left, z straight up.

A scene is a list of nodes. A node is an axis-aligned box in the world that
holds faces (3D polygons, lit at render time) and 2D SVG mapped onto a plane
(signs, screens, text). Nodes are drawn back to front by a topological sort on
their boxes, so geometry overlaps the way real geometry would, with sharp
edges and no blur. Faces marked `reflect` are mirrored into the puddles and
faces marked `glow` get a soft bloom on top.

Lighting is computed in linear RGB: a dim ambient, a cold moon, and point
lights (neon, lamps, screens) with smooth falloff. A face whose light changes
a lot across it gets a gradient between its brightest and darkest corner.
"""

import heapq
import math
import random

PAGE = "#0d1117"                    # GitHub's dark background, so the scenes sit straight on the page
ZK = math.sqrt(1.5)                 # screen height of one unit of z, next to one unit of x
TOWARD = (0.6124, 0.6124, 0.5)      # unit vector from the scene toward the camera


def n1(v):
    s = f"{v:.1f}"
    return "0" if s in ("0.0", "-0.0") else (s[:-2] if s.endswith(".0") else s)


# ------------------------------------------------------------------ colour

def lin(h):
    """'#rrggbb' to linear RGB."""
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4)
    return tuple(out)


def srgb(c):
    """Linear RGB (any range) to '#rrggbb', clamped."""
    out = []
    for v in c:
        v = min(max(v, 0.0), 1.0)
        v = v * 12.92 if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055
        out.append(round(v * 255))
    return "#%02x%02x%02x" % tuple(out)


def scale(c, k):
    return (c[0] * k, c[1] * k, c[2] * k)


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def mul(a, b):
    return (a[0] * b[0], a[1] * b[1], a[2] * b[2])


def tone(c, exposure=1.0):
    """Soft shoulder so bright neon light saturates instead of clipping flat."""
    return tuple(1 - math.exp(-v * exposure * 1.25) for v in c)


def col(c):
    """Accept a hex string or a linear tuple."""
    return lin(c) if isinstance(c, str) else c


# ------------------------------------------------------------------ lights

class Light:
    """A point light. `radius` is where it fades to nothing."""

    def __init__(self, pos, color, power=1.0, radius=6.0):
        self.pos, self.col, self.r = pos, scale(col(color), power), radius

    def at(self, p, nrm):
        dx, dy, dz = self.pos[0] - p[0], self.pos[1] - p[1], self.pos[2] - p[2]
        d = math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-6
        if d >= self.r:
            return 0.0
        ndl = (nrm[0] * dx + nrm[1] * dy + nrm[2] * dz) / d
        if ndl <= 0:
            return 0.0
        f = 1 - (d / self.r) ** 2
        return ndl * f * f


# ------------------------------------------------------------------ nodes

class Node:
    """
    Something in the world with a box. Faces and mapped SVG are drawn in the
    order they were added; child nodes are sorted among themselves.
    """

    def __init__(self, box=None, layer=0, wrap=None):
        self.box = box
        self.parts = []
        self.kids = []
        self.layer = layer
        self.wrap = wrap  # extra attributes for a <g> around the node, e.g. 'class="fall"'

    def face(self, pts, nrm, albedo, emit=None, op=1.0, reflect=False, glow=0.0, cls=None, flat=False):
        self.parts.append(("face", dict(pts=pts, n=nrm, albedo=col(albedo), emit=col(emit) if emit else None,
                                        op=op, reflect=reflect, glow=glow, cls=cls, flat=flat)))
        return self

    def plane(self, o, u, v, content, reflect=False, glow=0.0, cls=None, draw=True):
        """
        2D SVG drawn on a plane: local (1,0) is world vector u, (0,1) is v, (0,0)
        is o. With draw=False only its glow and reflection are drawn (for
        lettering that is drawn crisp on top of the pixelated scene).
        """
        self.parts.append(("plane", dict(o=o, u=u, v=v, svg=content, reflect=reflect, glow=glow, cls=cls, draw=draw)))
        return self

    def raw(self, text):
        """Screen-space SVG drawn with this node (already projected)."""
        self.parts.append(("raw", text))
        return self

    def line(self, a, b, color, width=1.0, op=1.0):
        self.parts.append(("line", dict(a=a, b=b, color=color, w=width, op=op)))
        return self

    def add(self, *kids):
        self.kids.extend(kids)
        return self

    def bbox(self):
        if self.box is not None:
            return self.box
        bs = [k.bbox() for k in self.kids]
        return (min(b[0] for b in bs), min(b[1] for b in bs), min(b[2] for b in bs),
                max(b[3] for b in bs), max(b[4] for b in bs), max(b[5] for b in bs))


def box(x0, y0, z0, x1, y1, z1, albedo, top=None, left=None, right=None, emit=None,
        edge=0.0, reflect=False, glow=0.0, layer=0, wrap=None, dust=None):
    """
    A solid box: its three faces that can be seen (top, the +x face on the
    right, the +y face on the left). `edge` draws a thin catch-light along the
    near edges, the way a bevel would.
    """
    nd = Node((x0, y0, z0, x1, y1, z1), layer, wrap)
    E = emit if isinstance(emit, dict) else {"top": emit, "left": emit, "right": emit}
    nd.face([(x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0)], (0, 1, 0), left or albedo,
            E.get("left"), reflect=reflect, glow=glow)
    nd.face([(x1, y0, z1), (x1, y1, z1), (x1, y1, z0), (x1, y0, z0)], (1, 0, 0), right or albedo,
            E.get("right"), reflect=reflect, glow=glow)
    nd.face([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1), top or albedo,
            E.get("top"), reflect=reflect, glow=glow)
    if dust:   # (class, colour): a film on the top face for the caller to fade in
        nd.face([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1), dust[1], cls=dust[0], flat=True)
    if edge:
        for a, b in (((x1, y0, z1), (x1, y1, z1)), ((x0, y1, z1), (x1, y1, z1)), ((x1, y1, z1), (x1, y1, z0))):
            nd.line(a, b, "#ffffff", .7, edge)
    return nd


def prism(cx, cy, z0, z1, r, sides, albedo, top=None, emit=None, rot=0.0, reflect=False, glow=0.0, ry=None, layer=0):
    """An upright n-sided prism: posts, mugs, barrels, lamp heads."""
    ry = r if ry is None else ry
    ring = [(cx + r * math.cos(rot + 2 * math.pi * k / sides), cy + ry * math.sin(rot + 2 * math.pi * k / sides))
            for k in range(sides)]
    nd = Node((cx - r, cy - ry, z0, cx + r, cy + ry, z1), layer)
    for k in range(sides):
        (ax, ay), (bx, by) = ring[k], ring[(k + 1) % sides]
        nx, ny = by - ay, -(bx - ax)
        ln = math.hypot(nx, ny) or 1
        nx, ny = nx / ln, ny / ln
        if nx * TOWARD[0] + ny * TOWARD[1] <= 0:
            continue
        nd.face([(ax, ay, z1), (bx, by, z1), (bx, by, z0), (ax, ay, z0)], (nx, ny, 0), albedo, emit,
                reflect=reflect, glow=glow)
    nd.face([(x, y, z1) for x, y in ring], (0, 0, 1), top or albedo, emit, reflect=reflect, glow=glow)
    return nd


def cone(cx, cy, z0, z1, r, sides, albedo, rot=0.0, emit=None, layer=0, op=1.0, glow=0.0):
    """A cone or pyramid (umbrellas, roofs, lamp shades). Only faces that look at the camera."""
    ring = [(cx + r * math.cos(rot + 2 * math.pi * k / sides), cy + r * math.sin(rot + 2 * math.pi * k / sides))
            for k in range(sides)]
    nd = Node((cx - r, cy - r, min(z0, z1), cx + r, cy + r, max(z0, z1)), layer)
    apex = (cx, cy, z1)
    for k in range(sides):
        a, b = (*ring[k], z0), (*ring[(k + 1) % sides], z0)
        u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        v = (apex[0] - a[0], apex[1] - a[1], apex[2] - a[2])
        nx, ny, nz = u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]
        ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1
        nrm = (nx / ln, ny / ln, nz / ln)
        if nrm[2] < 0:
            nrm = (-nrm[0], -nrm[1], -nrm[2])
        if nrm[0] * TOWARD[0] + nrm[1] * TOWARD[1] + nrm[2] * TOWARD[2] <= 0:
            continue
        nd.face([a, b, apex], nrm, albedo, emit, op=op, glow=glow)
    return nd


def sphere(cx, cy, cz, r, albedo, rings=5, segs=10, pick=None, emit=None, layer=0, rz=None, op=1.0):
    """
    A low-poly ball, flat shaded so every facet has a hard edge. `pick(i, j)`
    can return a different albedo per facet (checker, bricks).
    """
    rz = r if rz is None else rz
    nd = Node((cx - r, cy - r, cz - rz, cx + r, cy + r, cz + rz), layer)
    faces = []
    for i in range(rings):
        t0, t1 = math.pi * i / rings, math.pi * (i + 1) / rings
        for j in range(segs):
            p0, p1 = 2 * math.pi * j / segs, 2 * math.pi * (j + 1) / segs
            pts = []
            for t, p in ((t0, p0), (t0, p1), (t1, p1), (t1, p0)):
                pts.append((cx + r * math.sin(t) * math.cos(p), cy + r * math.sin(t) * math.sin(p), cz + rz * math.cos(t)))
            if i == 0:
                pts = pts[1:]
            elif i == rings - 1:
                pts = pts[:3]
            mx = sum(q[0] for q in pts) / len(pts) - cx
            my = sum(q[1] for q in pts) / len(pts) - cy
            mz = (sum(q[2] for q in pts) / len(pts) - cz) * (r / rz) ** 2
            ln = math.sqrt(mx * mx + my * my + mz * mz) or 1
            nrm = (mx / ln, my / ln, mz / ln)
            dot = nrm[0] * TOWARD[0] + nrm[1] * TOWARD[1] + nrm[2] * TOWARD[2]
            if dot <= 0:
                continue
            faces.append((dot, pts, nrm, pick(i, j) if pick else albedo))
    for dot, pts, nrm, al in sorted(faces, key=lambda f: f[0]):
        nd.face(pts, nrm, al, emit, flat=True, op=op)
    return nd


def quad(pts, nrm, albedo, emit=None, layer=0, reflect=False, glow=0.0, op=1.0):
    xs, ys, zs = zip(*pts)
    nd = Node((min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)), layer)
    nd.face(pts, nrm, albedo, emit, reflect=reflect, glow=glow, op=op)
    return nd


# ------------------------------------------------------------------ the scene

class Scene:
    def __init__(self, s, ox, oy, ambient="#2c2b58", amb=.7, moon=((.3, .65, 1), "#8a96ff", .5), exposure=1.0):
        self.s, self.ox, self.oy = s, ox, oy
        self.nodes = []
        self.lights = []
        self.puddles = []
        self.amb = scale(lin(ambient), amb)
        d, c, k = moon
        ln = math.sqrt(sum(v * v for v in d))
        self.moon = (tuple(v / ln for v in d), scale(lin(c), k))
        self.exposure = exposure
        self.defs = [surface_grain()]
        self._gid = 0
        self.prefix = "i"
        self.overlay = []      # crisp screen-space SVG drawn over the pixelated scene (sign lettering)
        self.wet = []          # ground polygons that mirror the scene faintly
        self.line_min = 0.0    # in pixel mode, thin lines are widened so sampling can't break them

    # projection
    def p(self, x, y, z=0.0):
        return (self.ox + (x - y) * self.s, self.oy + (x + y) * self.s / 2 - z * self.s * ZK)

    def vec(self, dx, dy, dz):
        return ((dx - dy) * self.s, (dx + dy) * self.s / 2 - dz * self.s * ZK)

    def matrix(self, o, u, v):
        a, b = self.vec(*u)
        c, d = self.vec(*v)
        e, f = self.p(*o)
        return f"matrix({a:.4f} {b:.4f} {c:.4f} {d:.4f} {e:.2f} {f:.2f})"

    def path(self, pts):
        """Raster steps on the 2:1 edges, without blurring moving screens.

        Use the same step positions in both directions so adjacent faces meet.
        Vertical and short detail edges keep their exact projected coordinates.
        """
        points = [self.p(*pt) for pt in pts]
        path = [f"M{n1(points[0][0])} {n1(points[0][1])}"]
        for index, (x, y) in enumerate(points):
            closing = index + 1 == len(points)
            u, v = points[0] if closing else points[index+1]
            dx, dy = u - x, v - y
            if abs(dx) >= 16 and abs(abs(dx) - 2*abs(dy)) < .01:
                count = round(abs(dy) / 2.5)
                # Half steps at the ends center the stairs on the edge.
                px, py = round(x, 1), round(y, 1)
                for k in range(count):
                    sx = round(x + dx * (k + .5) / count)
                    sy = round(y + dy * (k + 1) / count, 1)
                    path.append(f"h{n1(sx-px)}v{n1(sy-py)}")
                    px, py = sx, sy
                if not closing:
                    path.append(f"H{n1(u)}")
            elif not closing:
                path.append(f"V{n1(v)}" if dx == 0 else f"L{n1(u)} {n1(v)}")
        return "".join(path) + "Z"

    def gid(self, stem="g"):
        self._gid += 1
        return f"{self.prefix}{stem}{self._gid}"

    # world
    def add(self, *nodes):
        self.nodes.extend(nodes)
        return nodes[0] if len(nodes) == 1 else nodes

    def light(self, pos, color, power=1.0, radius=6.0):
        self.lights.append(Light(pos, color, power, radius))

    def puddle(self, cx, cy, rx, ry, rng, z=0.0, k=9):
        """An irregular puddle on the ground, as a polygon in world space."""
        pts = []
        for i in range(k):
            a = 2 * math.pi * i / k
            j = rng.uniform(.7, 1.15)
            pts.append((cx + rx * j * math.cos(a), cy + ry * j * math.sin(a), z))
        self.puddles.append(pts)

    def shade(self, albedo, nrm, p):
        c = mul(albedo, self.amb)
        md, mc = self.moon
        ndl = nrm[0] * md[0] + nrm[1] * md[1] + nrm[2] * md[2]
        if ndl > 0:
            c = add(c, scale(mul(albedo, mc), ndl))
        for L in self.lights:
            k = L.at(p, nrm)
            if k:
                c = add(c, scale(mul(albedo, L.col), k))
        return c

    def _fill(self, f):
        """A fill for one face: a flat colour, or a gradient if the light varies across it."""
        pts, nrm, al, em = f["pts"], f["n"], f["albedo"], f["emit"]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        cz = sum(p[2] for p in pts) / len(pts)

        def at(p):
            c = tone(self.shade(al, nrm, p), self.exposure)
            return add(c, em) if em else c

        mid = srgb(at((cx, cy, cz)))
        if f["flat"] or not self.lights:
            return mid
        cs = [at(p) for p in pts]
        lum = [.3 * c[0] + .59 * c[1] + .11 * c[2] for c in cs]
        hi, lo = lum.index(max(lum)), lum.index(min(lum))
        if lum[hi] - lum[lo] < .012:
            return mid
        a, b = self.p(*pts[hi]), self.p(*pts[lo])
        if math.hypot(a[0] - b[0], a[1] - b[1]) < 3:
            return mid
        g = self.gid()
        self.defs.append(f'<linearGradient id="{g}" gradientUnits="userSpaceOnUse" x1="{n1(a[0])}" y1="{n1(a[1])}" '
                         f'x2="{n1(b[0])}" y2="{n1(b[1])}"><stop offset="0" stop-color="{srgb(cs[hi])}"/>'
                         f'<stop offset="1" stop-color="{srgb(cs[lo])}"/></linearGradient>')
        return f"url(#{g})"

    # ordering
    def _ranges(self, b):
        x0, y0, z0, x1, y1, z1 = b
        sx, a1, a2 = [], [], []
        for x in (x0, x1):
            for y in (y0, y1):
                for z in (z0, z1):
                    px, py = self.p(x, y, z)
                    sx.append(px)
                    a1.append(py - .5 * px)
                    a2.append(py + .5 * px)
        return (min(sx), max(sx), min(a1), max(a1), min(a2), max(a2))

    @staticmethod
    def _overlap(r, q, e=.3):
        return (r[0] < q[1] - e and q[0] < r[1] - e and r[2] < q[3] - e and q[2] < r[3] - e
                and r[4] < q[5] - e and q[4] < r[5] - e)

    @staticmethod
    def _depth(b):
        return TOWARD[0] * (b[0] + b[3]) + TOWARD[1] * (b[1] + b[4]) + TOWARD[2] * (b[2] + b[5])

    def _order(self, nodes):
        """Back to front: a topological sort of the boxes, nearest-last as the tie breaker."""
        if len(nodes) < 2:
            return list(nodes)
        # Resolve cycles inside each layer before starting the next one.
        # Otherwise an unobstructed foreground item can leave the heap while
        # a cyclic shelf/wall group is still pending and be painted over.
        layers = {}
        for node in nodes:
            layers.setdefault(node.layer, []).append(node)
        if len(layers) > 1:
            return [nd for layer in sorted(layers) for nd in self._order(layers[layer])]
        bs = [nd.bbox() for nd in nodes]
        rs = [self._ranges(b) for b in bs]
        ds = [self._depth(b) for b in bs]
        nxt = [[] for _ in nodes]
        deg = [0] * len(nodes)
        e = 1e-6
        for i in range(len(nodes)):
            A = bs[i]
            for j in range(i + 1, len(nodes)):
                if not self._overlap(rs[i], rs[j]):
                    continue
                B = bs[j]
                sense = set()
                for k in range(3):
                    if A[k + 3] <= B[k] + e:
                        sense.add(-1)       # A behind B
                    elif B[k + 3] <= A[k] + e:
                        sense.add(1)
                if len(sense) == 2:
                    continue                # separated both ways: neither can hide the other
                s = sense.pop() if sense else (-1 if ds[i] <= ds[j] else 1)
                a, b = (i, j) if s == -1 else (j, i)
                nxt[a].append(b)
                deg[b] += 1
        heap = [(nodes[i].layer, ds[i], i) for i in range(len(nodes)) if deg[i] == 0]
        heapq.heapify(heap)
        out, done = [], [False] * len(nodes)
        while len(out) < len(nodes):
            if not heap:  # a cycle: break it at the farthest node left
                i = min((k for k in range(len(nodes)) if not done[k]), key=lambda k: (nodes[k].layer, ds[k]))
                deg[i] = 0
                heap.append((nodes[i].layer, ds[i], i))
            _, _, i = heapq.heappop(heap)
            if done[i]:
                continue
            done[i] = True
            out.append(nodes[i])
            for j in nxt[i]:
                deg[j] -= 1
                if deg[j] == 0 and not done[j]:
                    heapq.heappush(heap, (nodes[j].layer, ds[j], j))
        return out

    # drawing
    def _node_svg(self, nd, out, refl, glow):
        if nd.wrap:
            out.append(f"<g {nd.wrap}>")
        for kind, P in nd.parts:
            if kind == "face":
                fill = self._fill(P)
                d = self.path(P["pts"])
                op = f' opacity="{P["op"]}"' if P["op"] < 1 else ""
                cls = f' class="{P["cls"]}"' if P["cls"] else ""
                # Break up flat walls and paving. Leave screens, glass and
                # animated overlays clear so the demo itself stays legible.
                area = 0
                if len(P["pts"]) == 4 and not (op or cls or P["emit"]):
                    a, b, _, c = [self.p(*pt) for pt in P["pts"]]
                    area = abs((b[0]-a[0])*(c[1]-a[1]) - (c[0]-a[0])*(b[1]-a[1]))
                ident = self.gid("face") if area > 700 else ""
                if ident:
                    self.defs.append(f'<path id="{ident}" d="{d}"/>')
                    out.append(f'<use href="#{ident}" fill="{fill}" stroke="{fill}" stroke-width=".6"/>'
                               f'<use href="#{ident}" fill="url(#grain)"/>')
                else:
                    out.append(f'<path{cls} d="{d}" fill="{fill}" stroke="{fill}" stroke-width=".6" stroke-linejoin="round"{op}/>')
                if P["reflect"]:
                    refl.append((min(p[2] for p in P["pts"]),
                                 f'<path d="{self.path([(x, y, -z) for x, y, z in P["pts"]])}" fill="{fill}"/>'))
                if P["glow"]:
                    glow.append(f'<path d="{d}" fill="{fill}" opacity="{P["glow"]}"/>')
            elif kind == "plane":
                m = self.matrix(P["o"], P["u"], P["v"])
                cls = f' class="{P["cls"]}"' if P["cls"] else ""
                if P["draw"]:
                    out.append(f'<g{cls} transform="{m}">{P["svg"]}</g>')
                if P["reflect"]:
                    o, u, v = P["o"], P["u"], P["v"]
                    mm = self.matrix((o[0], o[1], -o[2]), (u[0], u[1], -u[2]), (v[0], v[1], -v[2]))
                    refl.append((o[2], f'<g transform="{mm}">{P["svg"]}</g>'))
                if P["glow"]:
                    glow.append(f'<g transform="{m}" opacity="{P["glow"]}">{P["svg"]}</g>')
            elif kind == "line":
                (ax, ay), (bx, by) = self.p(*P["a"]), self.p(*P["b"])
                w = max(P["w"], self.line_min)
                op = P["op"] * min(1.0, P["w"] / w) ** .5 if w > P["w"] else P["op"]
                out.append(f'<path d="M{n1(ax)} {n1(ay)}L{n1(bx)} {n1(by)}" stroke="{P["color"]}" '
                           f'stroke-width="{n1(w)}" stroke-opacity="{op:.2f}" stroke-linecap="butt"/>')
            else:
                out.append(P)
        for k in self._order(nd.kids):
            self._node_svg(k, out, refl, glow)
        if nd.wrap:
            out.append("</g>")

    def render(self, reflect_op=.42, glow_blur=5.0, puddle="#0a0912", wet_op=.16):
        """Returns (defs, ground, body, glow): put fx between body and glow, HUD on top."""
        out, refl, glow = [], [], []
        ground = [nd for nd in self.nodes if nd.layer < 0]
        rest = [nd for nd in self.nodes if nd.layer >= 0]
        g_out = []
        for nd in sorted(ground, key=lambda nd: nd.layer):
            self._node_svg(nd, g_out, [], glow)
        for nd in self._order(rest):
            self._node_svg(nd, out, refl, glow)
        pid, rid, bid, gid = self.gid("pud"), self.gid("rb"), self.gid("gb"), self.gid("sh")
        ground_svg = "".join(g_out)
        refl.sort(key=lambda t: -t[0])
        if self.wet and refl:
            wid, wb = self.gid("wet"), self.gid("wb")
            wd = "".join(self.path(p) for p in self.wet)
            self.defs.append(f'<clipPath id="{wid}"><path d="{wd}"/></clipPath>'
                             f'<filter id="{wb}" x="-20%" y="-20%" width="140%" height="140%">'
                             f'<feGaussianBlur stdDeviation="1.2 5"/></filter>')
            ground_svg += (f'<g clip-path="url(#{wid})"><g filter="url(#{wb})" opacity="{wet_op}">'
                           + "".join(t[1] for t in refl) + "</g></g>")
        if self.puddles:
            pd = "".join(self.path(p) for p in self.puddles)
            self.defs.append(f'<clipPath id="{pid}"><path d="{pd}"/></clipPath>'
                             f'<filter id="{rid}" x="-20%" y="-20%" width="140%" height="140%">'
                             f'<feGaussianBlur stdDeviation=".6 2.2"/></filter>')
            ground_svg += (f'<path d="{pd}" fill="{puddle}" opacity=".85"/>'
                           f'<g clip-path="url(#{pid})"><g class="ripple" filter="url(#{rid})" opacity="{reflect_op}">'
                           + "".join(t[1] for t in refl) + "</g></g>")
        glow_svg = ""
        if glow:
            self.defs.append(f'<filter id="{bid}" x="-50%" y="-50%" width="200%" height="200%">'
                             f'<feGaussianBlur stdDeviation="{glow_blur}"/></filter>')
            glow_svg = f'<g filter="url(#{bid})" style="mix-blend-mode:screen">' + "".join(glow) + "</g>"
        return "".join(self.defs), ground_svg, "".join(out), glow_svg

    def outline(self, nd):
        """Keep visibility switches on the mesh so only the active outfit scans."""
        d = "".join(self.path(part["pts"]) for kind, part in nd.parts if kind == "face")
        edges = f'<path d="{d}"/>' if d else ""
        edges += "".join(self.outline(k) for k in nd.kids)
        return f'<g {nd.wrap}>{edges}</g>' if nd.wrap else edges

    def pool(self, x, y, r, color, op=.5, z=0.0):
        """A soft disc of light on the ground (an iso ellipse with a radial gradient)."""
        cx, cy = self.p(x, y, z)
        g = self.gid("pl")
        self.defs.append(f'<radialGradient id="{g}"><stop offset="0" stop-color="{color}" stop-opacity="{op}"/>'
                         f'<stop offset=".45" stop-color="{color}" stop-opacity="{op * .35}"/>'
                         f'<stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient>')
        return (f'<ellipse cx="{n1(cx)}" cy="{n1(cy)}" rx="{n1(r * self.s * 1.414)}" ry="{n1(r * self.s * .707)}" '
                f'fill="url(#{g})"/>')


# ------------------------------------------------------------------ kit

def figure(x, y, z, rng, coat, legs="#16151f", skin="#c98f78", hood=True, umbrella=None, phone=False,
           h=1.0, light=None):
    """
    A low-poly person seen from behind, looking away from the camera (at a
    sign, a screen, the rain). Built from boxes, about 1.7 units tall.
    Returns a Node, plus the phone's light if they're holding one up.
    """
    k = h
    w, d = .2 * k, .14 * k
    nd = Node()
    lz = .78 * k
    nd.add(box(x - w, y - d * .6, z, x - .03, y + d * .6, z + lz, legs))
    nd.add(box(x + .03, y - d * .6, z, x + w, y + d * .6, z + lz, legs))
    tz = z + lz + .62 * k
    nd.add(box(x - w - .04, y - d, z + lz - .05, x + w + .04, y + d, tz, coat, edge=.16))
    nd.add(box(x - w - .13, y - d * .7, z + lz + .05, x - w - .04, y + d * .5, tz - .05, coat))   # arms
    nd.add(box(x + w + .04, y - d * .7, z + lz + .05, x + w + .13, y + d * .5, tz - .05, coat))
    hz = tz + .3 * k
    if hood:
        nd.add(box(x - .13 * k, y - .13 * k, tz - .02, x + .13 * k, y + .13 * k, hz + .02, coat, edge=.18))
    else:
        nd.add(box(x - .11 * k, y - .11 * k, tz, x + .11 * k, y + .11 * k, hz, skin))
        nd.add(box(x - .12 * k, y - .12 * k, hz - .08, x + .12 * k, y + .12 * k, hz + .03, "#1a1418"))  # hair
    if umbrella:
        nd.add(box(x + w + .06, y - .02, tz - .1, x + w + .09, y + .01, hz + .55, "#222"))
        if umbrella == "clear":   # a clear one, catching the neon
            nd.add(cone(x + .1, y, hz + .45, hz + .75, .78, 8, "#b8c6ff", rot=rng.uniform(0, 1), emit="#2a2a48", op=.55))
        else:
            nd.add(cone(x + .1, y, hz + .45, hz + .75, .78, 8, umbrella, rot=rng.uniform(0, 1)))
    if phone:
        nd.add(box(x - .06, y - d - .06, tz - .25, x + .06, y - d - .04, tz - .05, "#111", emit={"left": "#9fd8ff"}))
    return nd


# ------------------------------------------------------------------ street props

def slab(S, x0, y0, x1, y1, depth=.8, top="#24223a", side="#1a1828", rng=None, grid=True):
    """A floating piece of wet street: the paving, and the earth and pipes under it."""
    nd = box(x0, y0, -depth, x1, y1, 0, side, top=top, right="#15131f", left="#1d1a2c", edge=.1, layer=-2)
    # strata on the cut faces
    for z, c in ((-.18, "#2b2840"), (-.5, "#110f19")):
        nd.line((x1, y0, z), (x1, y1, z), c, 1.2, 1)
        nd.line((x0, y1, z), (x1, y1, z), c, 1.2, 1)
    if grid:
        for x in range(int(x0) + 1, int(x1)):
            nd.line((x, y0, 0), (x, y1, 0), "#ffffff", .5, .045)
        for y in range(int(y0) + 1, int(y1)):
            nd.line((x0, y, 0), (x1, y, 0), "#ffffff", .5, .045)
    # a kerb along the two near edges
    nd.line((x1 - .25, y0 + .05, .01), (x1 - .25, y1 - .25, .01), "#3a3756", .9, 1)
    nd.line((x0 + .05, y1 - .25, .01), (x1 - .25, y1 - .25, .01), "#3a3756", .9, 1)
    S.add(nd)
    return nd


def lamp(S, x, y, h=2.6, color="#ffb35c", power=1.8, radius=4.0, arm=(-.45, 0)):
    """A street lamp: a post, an arm, a lit head. Lights the scene and the puddles."""
    S.add(box(x - .06, y - .06, 0, x + .06, y + .06, h, "#14131c", edge=.15))
    ax, ay = x + arm[0], y + arm[1]
    S.add(box(min(x, ax) - .04, min(y, ay) - .04, h - .08, max(x, ax) + .04, max(y, ay) + .04, h, "#14131c"))
    S.add(box(ax - .14, ay - .1, h - .2, ax + .14, ay + .1, h - .05, "#14131c",
              emit={"left": color, "right": color}, reflect=True, glow=.8))
    S.light((ax, ay, h - .4), color, power, radius)


def ground_fx(S, rng, n=10, area=(0, 0, 6, 6)):
    pts = [(rng.uniform(area[0] + .3, area[2] - .3), rng.uniform(area[1] + .3, area[3] - .3), 0) for _ in range(n)]
    return splashes(S, pts, rng)


def board_top(nd, cx, cy, z, width, depth=.25, color="#16151e"):
    """The cap on top of a camera-facing board, so it reads as a solid slab."""
    hw = width / 2 / math.sqrt(2)
    d = depth / math.sqrt(2)
    a, b = (cx - hw, cy + hw, z), (cx + hw, cy - hw, z)
    nd.face([(a[0] - d, a[1] - d, z), (b[0] - d, b[1] - d, z), b, a], (0, 0, 1), color)


def board_side(nd, cx, cy, z0, z1, width, depth=.25, color="#0d0c14"):
    """The right end of a camera-facing board (the left end is hidden)."""
    hw = width / 2 / math.sqrt(2)
    d = depth / math.sqrt(2)
    b = (cx + hw, cy - hw)
    nd.face([(b[0] - d, b[1] - d, z1), (b[0], b[1], z1), (b[0], b[1], z0), (b[0] - d, b[1] - d, z0)],
            (.7071, -.7071, 0), color)


def car(S, x, y, length=3.4, width=1.6, paint="#3a3f52", lights=True):
    """A boxy sedan parked along x, nose toward +x: body, cabin with glass, wheels, lamps."""
    L, Wd = length, width
    for wx in (x + .45, x + L - .85):
        for wy in (y - .04, y + Wd - .32):
            S.add(box(wx, wy, 0, wx + .5, wy + .36, .42, "#0b0b10", top="#16161e"))
    body = box(x, y, .22, x + L, y + Wd, .78, paint, edge=.18, reflect=True)
    if lights:
        for yy in (y + .12, y + Wd - .42):
            body.face([(x + L + .01, yy, .7), (x + L + .01, yy + .3, .7), (x + L + .01, yy + .3, .58), (x + L + .01, yy, .58)],
                      (1, 0, 0), "#000", emit="#fff2d6", flat=True, glow=.7, reflect=True)
        body.face([(x + .1, y + Wd + .01, .7), (x + .4, y + Wd + .01, .7), (x + .4, y + Wd + .01, .6), (x + .1, y + Wd + .01, .6)],
                  (0, 1, 0), "#000", emit="#ff2a3a", flat=True, glow=.6, reflect=True)
    S.add(body)
    cab = box(x + .8, y + .1, .78, x + L - .9, y + Wd - .1, 1.28, paint, top=paint, edge=.15)
    glass = "#1a2236"
    cab.face([(x + L - .89, y + .18, 1.22), (x + L - .89, y + Wd - .18, 1.22), (x + L - .89, y + Wd - .18, .84), (x + L - .89, y + .18, .84)],
             (1, 0, 0), glass, emit="#121a30", flat=True)
    cab.face([(x + .9, y + Wd - .09, 1.22), (x + L - 1.0, y + Wd - .09, 1.22), (x + L - 1.0, y + Wd - .09, .84), (x + .9, y + Wd - .09, .84)],
             (0, 1, 0), glass, emit="#101628", flat=True)
    S.add(cab)


def rain(w, h, n, rng, color="#a9b4ff", op=.5, length=(7, 13), slant=.18, dur=(.55, .9), layers=3, cls="rn"):
    """Rain over the whole frame: tiled streak layers falling at different speeds."""
    css, out = [], []
    for L in range(layers):
        d = []
        for _ in range(n // layers):
            x, y = rng.uniform(-20, w + 20), rng.uniform(0, h)
            ln = rng.uniform(*length) * (.6 + .4 * L / max(layers - 1, 1))
            d.append(f"M{n1(x)} {n1(y)}l{n1(-ln * slant)} {n1(ln)}")
        path = "".join(d)
        t = dur[1] - (dur[1] - dur[0]) * L / max(layers - 1, 1)
        o = op * (.45 + .55 * L / max(layers - 1, 1))
        out.append(f'<g class="{cls}{L}"><path d="{path}" stroke="{color}" stroke-opacity="{o:.2f}" stroke-width="{.6 + .3 * L:.1f}" stroke-linecap="round"/>'
                   f'<path d="{path}" transform="translate({n1(h * slant)} {-h})" stroke="{color}" stroke-opacity="{o:.2f}" stroke-width="{.6 + .3 * L:.1f}" stroke-linecap="round"/></g>')
        css.append(f".{cls}{L} {{ animation: {cls}{L} {t:.2f}s linear infinite }}"
                   f"@keyframes {cls}{L} {{ from {{ transform: translate(0,0) }} to {{ transform: translate({-h * slant:.1f}px,{h}px) }} }}")
    return "\n".join(css), "".join(out)


def splashes(scene, pts, rng, color="#c9cfff", cls="sp", dur=1.1):
    """Little rings where drops hit the wet ground."""
    css = (f".{cls} {{ transform-box: fill-box; transform-origin: center; animation: {cls} {dur}s ease-out infinite backwards }}"
           f"@keyframes {cls} {{ 0% {{ transform: scale(.1); opacity: .9 }} 70% {{ opacity: .25 }} 100% {{ transform: scale(1); opacity: 0 }} }}")
    out = []
    for (x, y, z) in pts:
        cx, cy = scene.p(x, y, z)
        r = rng.uniform(2.2, 4.2) * scene.s / 10
        out.append(f'<ellipse class="{cls}" cx="{n1(cx)}" cy="{n1(cy)}" rx="{n1(r)}" ry="{n1(r / 2)}" fill="none" '
                   f'stroke="{color}" stroke-width=".7" style="animation-delay:{-rng.uniform(0, dur):.2f}s"/>')
    return css, "".join(out)


def steam(scene, x, y, z, rng, n=7, cls="st", color="#b9a8e6", dur=5.0, rise=40, size=1.0, peak=.5):
    """Soft puffs rising from a vent or a mug, fading as they go."""
    cx, cy = scene.p(x, y, z)
    f = scene.gid("stb")
    defs = f'<filter id="{f}" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="{n1(2.5 * size)}"/></filter>'
    css = (f".{cls} {{ animation: {cls} {dur}s linear infinite backwards }}"
           f"@keyframes {cls} {{ 0% {{ transform: translate(0,0) scale(.4); opacity: 0 }} 25% {{ opacity: {peak} }} "
           f"100% {{ transform: translate(6px,-{rise}px) scale(1.4); opacity: 0 }} }}")
    out = [f'<g filter="url(#{f})">']
    for i in range(n):
        r = rng.uniform(4, 7) * size
        out.append(f'<g transform="translate({n1(cx + rng.uniform(-4, 4) * size)} {n1(cy)})"><ellipse class="{cls}" rx="{n1(r)}" ry="{n1(r * .8)}" '
                   f'fill="{color}" style="animation-delay:{-dur * i / n:.2f}s"/></g>')
    out.append("</g>")
    return defs, css, "".join(out)


def windows(nd, face, x0, x1, z0, z1, cols, rows, lit, rng, dark="#141421", frame=.12, at=None, inset=.01,
            gap=(.35, .35), glow=.0, reflect=False):
    """
    A grid of windows on one face of a box node. `face` is 'right' (+x) or
    'left' (+y); `at` is that face's x (or y). `lit` is a list of colours (or
    None) chosen per window by the caller's rng.
    """
    out = []
    W, H = (x1 - x0) / cols, (z1 - z0) / rows
    for r in range(rows):
        for c in range(cols):
            a0, a1 = x0 + c * W + W * gap[0] / 2, x0 + (c + 1) * W - W * gap[0] / 2
            b0, b1 = z0 + r * H + H * gap[1] / 2, z0 + (r + 1) * H - H * gap[1] / 2
            colr = lit[r * cols + c] if lit else None
            if face == "right":
                pts = [(at + inset, a1, b1), (at + inset, a0, b1), (at + inset, a0, b0), (at + inset, a1, b0)]
                nrm = (1, 0, 0)
            else:
                pts = [(a0, at + inset, b1), (a1, at + inset, b1), (a1, at + inset, b0), (a0, at + inset, b0)]
                nrm = (0, 1, 0)
            if colr:
                nd.face(pts, nrm, "#000000", emit=colr, flat=True, glow=glow, reflect=reflect)
            else:
                nd.face(pts, nrm, dark)
            out.append(pts)
    return out


def iso_text_plane(nd, face, at, a0, z_top, svg, px_per_unit):
    """Map 2D SVG (in px, top-left origin) onto the right (+x) or left (+y) face of a box."""
    k = 1 / px_per_unit
    if face == "right":
        nd.plane((at + .012, a0, z_top), (0, -k, 0), (0, 0, -k), svg)
    else:
        nd.plane((a0, at + .012, z_top), (k, 0, 0), (0, 0, -k), svg)


def facing_plane(nd, cx, cy, z_top, width_units, svg, px_w, reflect=False, glow=0.0, cls=None, draw=True):
    """
    Map 2D SVG onto a vertical plane that faces the camera head on (rotated 45
    degrees), so text on it reads straight: billboards and screens.
    """
    unit = width_units / px_w            # world units per px, both ways
    k = unit / math.sqrt(2)
    o = (cx - width_units / 2 / math.sqrt(2), cy + width_units / 2 / math.sqrt(2), z_top)
    nd.plane(o, (k, -k, 0), (0, 0, -unit), svg, reflect=reflect, glow=glow, cls=cls, draw=draw)


def sky(w, h, top="#0b0918", bottom="#140d26", gid="sky", stars=0, rng=None):
    out = [f'<linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{top}"/>'
           f'<stop offset="1" stop-color="{bottom}"/></linearGradient>']
    body = [f'<rect width="{w}" height="{h}" fill="url(#{gid})"/>']
    if stars and rng:
        body.append("".join(f'<rect x="{n1(rng.uniform(0, w))}" y="{n1(rng.uniform(0, h * .6))}" width="1" height="1" '
                            f'fill="#c8c8ff" opacity="{rng.uniform(.15, .5):.2f}"/>' for _ in range(stars)))
    return "".join(out), "".join(body)


def surface_grain():
    """Station-style paint chips, broken seams and pockets of checker shading."""
    rng = random.Random(91)
    layers = []
    for color, opacity, count in [("#081127", .28, 40), ("#d4e2fc", .07, 21)]:
        marks = []
        for _ in range(count):
            x, y = 2*rng.randrange(32), 2*rng.randrange(32)
            width = rng.choice((2, 2, 2, 4, 6))
            marks.append(f"M{x} {y}h{width}v2h-{width}z")
        layers.append(f'<path fill="{color}" opacity="{opacity}" d="{"".join(marks)}"/>')
    shading = "".join(f"M{2*x} {2*y}h2v2h-2z"
                      for y in range(6) for x in range(16-y*2) if (x+y) % 2)
    return ('<pattern id="grain" width="64" height="64" patternUnits="userSpaceOnUse">'
            f'{"".join(layers)}<path d="{shading}" fill="#060e19" opacity=".28"/></pattern>')


def pixel_filter():
    """One lookup per channel, preserving coloured light and banding gradients.

    Keep the empty background outside this group. Crisp edges are rasterised
    at the device scale, so the art also works at fractional README widths.
    """
    palette = ["0a1220", "19293a", "2e4151", "46586a", "616e7d", "7c8291",
               "9395a1", "ada8ad", "bfbbbd", "d4c9ca", "e6d5ce", "f1e0d4",
               "f8e8da", "fceedd", "fdf2e1", "fff7e7"]
    curves = []
    for i, channel in enumerate("RGB"):
        values = " ".join(f"{int(c[i*2:i*2+2], 16)/255:.3f}" for c in palette)
        curves.append(f'<feFunc{channel} type="discrete" tableValues="{values}"/>')
    return ('<filter id="px" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB">'
            '<feColorMatrix type="matrix" values=".93 .055 .015 0 0 .04 .93 .03 0 0 .055 .115 .76 0 0 0 0 0 1 0"/>'
            f'<feComponentTransfer>{"".join(curves)}</feComponentTransfer></filter>')


def pixel_rain(w, h, n, rng, p, color="#b4bcff", op=.3, cls="rn", dur=(.5, .8), lit=None):
    """
    Rain as one-pixel streaks on the pixel grid, in two speeds. `lit` is a
    list of (x0, x1, colour) bands where lamps tint the rain.
    """
    css, out = [], []
    for L in range(2):
        d = {}
        for _ in range(n // 2):
            x = n1(rng.randrange(int(w / p)) * p)
            y = n1(rng.randrange(int(h / p)) * p)
            ln = n1(p * rng.randint(2, 5 + 2 * L))
            c = color
            if lit:   # rain falling through a lamp's light takes its colour
                for a, b2, ya, yb, lc in lit:
                    if a <= float(x) <= b2 and ya <= float(y) <= yb and rng.random() < .8:
                        c = lc
            d.setdefault(c, []).append(f"M{x} {y}h{p}v{ln}h-{p}z")
        t = dur[1] - (dur[1] - dur[0]) * L
        o = op * (.6 + .4 * L)
        paths = "".join(f'<path d="{"".join(v)}" fill="{c}" opacity="{o:.2f}"/>' for c, v in d.items())
        out.append(f'<g class="{cls}{L}">{paths}<g transform="translate(0 {-h})">{paths}</g></g>')
        css.append(f".{cls}{L} {{ animation: {cls}{L} {t:.2f}s linear infinite }}"
                   f"@keyframes {cls}{L} {{ from {{ transform: translateY(0) }} to {{ transform: translateY({h}px) }} }}")
    return "\n".join(css), "".join(out)


def snap(v, p):
    return round(v / p) * p


def facing_rect(S, cx, cy, z_top, width_units, px_w, px_h):
    """Where a camera-facing board lands on screen: x, y, width, height (it is an upright rectangle there)."""
    x, y = S.p(cx - width_units / 2 / math.sqrt(2), cy + width_units / 2 / math.sqrt(2), z_top)
    return x, y, px_w, px_h * ZK / math.sqrt(2)


def check_svg(name, text, *, kitchen=False):
    """
    Raise if `text` isn't well-formed XML. Browsers parse an SVG loaded
    through <img> as strict XML and show nothing at all if it fails.
    """
    import re
    import xml.etree.ElementTree as ET
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        line, col = e.position
        bad = text.splitlines()[line - 1][max(0, col - 60):col + 40]
        raise ValueError(f"{name} is not valid XML ({e}): ...{bad}...") from None
    ids = {node.get("id") for node in root.iter()}
    references = set(re.findall(r"url\(#([^)]+)\)", text))
    kitchen_images = 0
    for node in root.iter():
        tag = node.tag.split("}")[-1]
        if tag == "image" and kitchen and node.get("href", "").startswith("data:image/jpeg;base64,"):
            kitchen_images += 1
            continue
        if tag in {"image", "feImage", "foreignObject", "script"}:
            raise ValueError(f"{name} contains a forbidden element: {tag}")
        for key, value in node.attrib.items():
            if key.split("}")[-1] == "href":
                if not value.startswith("#"):
                    raise ValueError(f"{name} contains a non-local link")
                references.add(value[1:])
    if kitchen_images != int(kitchen) or re.search(r"url\((?!#)|@import", text, re.I):
        raise ValueError(f"{name} contains an unexpected image or external resource")
    if references - ids:
        raise ValueError(f"{name} has undefined SVG references: {sorted(references - ids)}")
    return text


def rng_of(seed):
    return random.Random(seed)
