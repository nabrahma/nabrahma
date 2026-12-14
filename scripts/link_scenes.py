"""Four code-drawn street corners for the profile's independent links.

Each slab is 56 units square. Two steps across a wall rise one pixel. Paint
opaque surfaces back to front, then add local light and animated paths. The
static grid is exported as horizontal runs to keep the SVG small.
"""
import dotfont
import iso
from pixel_grid import AMBER, CREAM, GOLD, INK, IRON, IVY, RUST, STONE, PixelGrid

WIDTH, HEIGHT = 128, 112


def project(a, b, z=0):
    return 64 + a - b, 48 + (a + b) // 2 - z


class Street(PixelGrid):
    def __init__(self, seed):
        super().__init__(WIDTH, HEIGHT, seed)
        self.light = []
        self.motion = []
        self.css = []

    def box(self, a, b, z, w, d, h, ramp=IRON, *, seams=0):
        """Two walls with eave shadows, a narrow edge light and a tiled top."""
        for side, length in enumerate((w, d)):
            for i in range(length):
                x, y = project(a+w, b+i, z) if side else project(a+i, b+d, z)
                shade = 1+side
                if seams and i % seams == 0:
                    shade -= 1
                self.rect(x, y-h, 1, h, ramp[shade])
                if h > 5:
                    self.dot(x, y-1, ramp[0])
                    self.dot(x, y-h+1, ramp[shade-1 if shade else 0])
                    if self.rng.random() < .42:
                        self.dot(x, y-self.rng.randint(2, h-2), ramp[shade+1])
        for v in range(d):
            for u in range(w):
                x, y = project(a+u, b+v, z+h)
                self.dot(x, y, ramp[3 if u+v > w//2 else 2])
        for i in range(d):
            self.dot(*project(a+w, b+i, z+h), ramp[4])
        self.line(project(a+w, b+d, z+h), project(a+w, b+d, z), ramp[2])

    def window(self, a, b, z, w, h, color, side=1, panes=0):
        """Inlaid window. The origin is the bottom corner on the far end."""
        for i in range(w):
            x, y = project(a + (1-side)*i, b + side*i, z)
            self.rect(x, y-h, 1, h+1, INK)
            if i in (0, w-1) or (panes and i % panes == 0):
                continue
            self.rect(x, y-h+1, 1, h-1, color)
            self.dot(x, y-h+1, IRON[3])
            self.dot(x, y, STONE[3])
            if h >= 9:
                self.dot(x, y-h+4, IRON[1])
                self.dot(x, y-1, RUST[3] if color == AMBER else IRON[2])

    def slab(self):
        self.box(0, 0, -5, 56, 56, 5, IRON, seams=8)
        r = self.rng
        for a in range(56):
            for b in range(56):
                x, y = project(a, b)
                # Moonlight falls in bands across the platform.
                light = a > 33 and (a-b//2) % 22 > 5
                k = 3 if light else (1 if a < 32 else 2)
                if a % 14 == 0 or b % 14 == 0 or r.random() < .07:
                    k -= 1
                self.dot(x, y, STONE[k])
                if a in (53, 54) and b % 5:
                    self.dot(x, y, GOLD[3 if light else 1])
        for i in range(1, 56, 3):
            if r.random() < .7:
                self.grass(*project(1, i), r.randrange(6, 16), False)
            self.grass(*project(i, 1), r.randrange(6, 17), i > 28)

    def verge(self):
        for i in range(3, 55, 2):
            if i < 19 or i > 43:
                self.grass(*project(i, 54), self.rng.randint(3, 10), i > 39)
            if i < 14 or 31 < i < 38:
                self.grass(*project(52, i), self.rng.randint(5, 13), True)
        for i in (8, 11, 39, 42):
            self.ivy(*project(i, 55), self.rng.randint(2, 6))

        # Tall rye in front of the slab. Bend each group around its roots.
        for i in (4, 9, 34):
            x, y = project(53, i)
            stalks = []
            for j in range(8):
                u = x + self.rng.randint(-4, 3)
                v = y - self.rng.randint(5, 14)
                stalks.append(f'<path d="M{u} {y}L{u+2} {v}" stroke="{GOLD[1+j%3]}"/>'
                              f'<path d="M{u+2} {v}h1v-2h-1z" fill="{GOLD[3+j%2]}"/>')
            self.motion.append(f'<g class="rye" style="transform-origin:0 {y}px;animation-delay:-{i*.15:.2f}s">'
                               f'{"".join(stalks)}</g>')
        self.css.append("""
.rye {animation:breeze 3s steps(5) infinite alternate}
@keyframes breeze {from{transform:skewX(9deg)} to{transform:skewX(-12deg)}}
""")

    def glow(self, x, y, radius, color, name=""):
        # Additive light is separate from the solid pixel layer. Keep the
        # brightest core small so the halo doesn't swallow the line work.
        self.light.append(f'<circle class="{name}" cx="{x}" cy="{y}" r="{radius}" fill="{color}" mask="url(#falloff)"/>')

    def actor(self, x, y, coat):
        """Back view of a technician. The anchor is between their boots."""
        sprite = [
            "  hhhh   ",
            " hhhhhk  ",
            " hhhhhs  ",
            "  hhss   ",
            " ccccll  ",
            " cbccll  ",
            " ebbclls ",
            " sbccces ",
            "  bcccle ",
            "  bbbbc  ",
            "  pp pp  ",
            "  pp pp  ",
            "  pp pp  ",
            "  pp pp  ",
            "  kk kkk ",
        ]
        pal = dict(h="#272321", k=INK, s="#e7aa6d", c=coat, b="#243437",
                   l="#ead5a1", e="#b27755", p="#1d272b")
        self.line((x-12, y+1), (x+3, y), IRON[0])
        for j, row in enumerate(sprite):
            for i, token in enumerate(row):
                if token in pal:
                    self.dot(x+i-4, y+j-14, pal[token])

    def export(self, name, ink):
        # Backlit station signs hang from steel posts rising from the platform.
        backdrop = PixelGrid(WIDTH, 132, name)
        rng = backdrop.rng
        for y, edge, color in [(22, 39, "#10192d"), (39, 53, "#14233e"), (53, 61, "#203353")]:
            backdrop.rect(20, y, 88, edge-y, color)
        for i in range(28):
            backdrop.dot(rng.randrange(20, 108), rng.randrange(26, 53), rng.choice(("#567394", "#abbfda")))
        for x in range(20, 108, 7):
            roof = rng.randint(46, 58)
            backdrop.rect(x, roof, min(7, 108-x), 79-roof, "#101829")
            for y in range(roof+2, 66, 4):
                if rng.random() < .65:
                    backdrop.rect(x+2, y, 2, 1, rng.choice(("#3e5376", "#886047")))
        for x in range(20, 108, 2):
            y = rng.randint(62, 76)
            backdrop.rect(x, y, 2, 88-y, "#0c1524")
        for x in (19, 108):
            backdrop.rect(x-1, 9, 3, 80, IRON[1])
            backdrop.rect(x, 9, 1, 76, IRON[3])
            backdrop.rect(x-2, 8, 5, 3, IRON[2])
            backdrop.line((x, 34), (x + (11 if x < 64 else -11), 23), IRON[2])
        backdrop.rect(17, 12, 94, 4, IRON[2])
        backdrop.rect(21, 5, 86, 19, INK)
        backdrop.rect(22, 4, 84, 19, IRON[2])
        backdrop.rect(23, 5, 82, 17, "#10192a")
        backdrop.rect(25, 5, 78, 1, ink)
        for x in (23, 104):
            for y in (7, 19):
                backdrop.dot(x, y, ink)
        backdrop.rect(25, 21, 78, 1, ink)
        cell = 1.35
        left = (WIDTH-dotfont.width(name, cell))/2
        label = dotfont.dots(name, left, 8.75, cell, cell)
        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="256" height="264" viewBox="0 0 128 132" role="img">
<title>{name}</title>
<style>
{chr(10).join(self.css)}
@media (prefers-reduced-motion:reduce) {{ * {{animation-play-state:paused !important}} }}
</style>
<defs>
  <radialGradient id="lamp"><stop stop-color="white" stop-opacity=".7"/><stop offset=".42" stop-color="white" stop-opacity=".25"/><stop offset="1" stop-color="white" stop-opacity="0"/></radialGradient>
  <mask id="falloff" maskContentUnits="objectBoundingBox"><rect width="1" height="1" fill="url(#lamp)"/></mask>
</defs>
<path fill="{iso.PAGE}" d="M0 0h128v132H0z"/>
{backdrop.paths()}
<path fill="{ink}" d="{label}"/>
<g transform="translate(0 22)">
{self.paths()}
<g shape-rendering="crispEdges">{"".join(self.motion)}</g>
<g style="mix-blend-mode:screen">{"".join(self.light)}</g>
</g>
</svg>
"""


def gallery(s):
    """Framed prints on a converted platform, with a glowing drawing terminal."""
    s.box(3, 6, 0, 26, 40, 30, STONE, seams=6)
    s.window(7, 46, 0, 10, 24, IRON[1], side=0)
    s.window(19, 46, 9, 8, 14, AMBER, side=0, panes=4)
    for i, color in enumerate(("#efae69", "#92bdb2", "#f6d68c")):
        b = 8 + 12*i
        s.window(29, b, 6, 11, 19, color)
        for j in range(2, 9):
            x, y = project(29, b+j, 8)
            h = 3 + (j + 3*i) % 5
            s.rect(x, y-h, 1, h, ("#91462d", "#285556", "#af652c")[i])
        s.glow(*project(29, b+5, 17), 11, color, "lamps")
    s.box(1, 4, 29, 31, 44, 3, IRON)
    for i in range(5, 30, 4):
        s.line(project(i, 5, 32), project(i, 46, 32), IRON[1])
    # Trussed glass clerestory
    s.box(6, 10, 32, 15, 29, 6, IRON)
    for i in range(1, 15):
        for j in range(11, 38):
            c = ("#805139", "#d8843e", "#ffdb82")[0 if (i+j) % 15 < 3 else 1 if i < 8 else 2]
            s.dot(*project(6+i, j, 38), c)
    s.glow(52, 28, 21, "#ffb32c", "lamps")
    for b in range(11, 39, 5):
        s.line(project(6, b, 38), project(21, b, 38), IRON[1])
    s.line(project(13, 10, 38), project(13, 38, 38), IRON[3])
    for a in range(2, 19, 2):
        s.ivy(*project(a, 48, 33), s.rng.randrange(6, 26))
    for b in range(4, 24, 2):
        s.ivy(*project(32, b, 33), s.rng.randrange(3, 10), True)
    s.box(32, 28, 0, 9, 15, 9, IRON)
    s.box(32, 27, 9, 10, 17, 2, STONE)
    s.box(34, 31, 11, 6, 10, 8, STONE)
    s.window(40, 32, 12, 8, 6, INK)
    x, y = project(40, 38, 17)
    s.motion.append(f'<path class="crt" fill="#b5ffd3" d="M{x} {y}h4v1h-4zM{x} {y+2}h2v1h-2z"/>')
    s.glow(x+3, y+1, 10, "#63ffbb", "crt")
    s.actor(*project(45, 35), "#497488")
    # A few leaves peel away from the ivy in the same breeze as the grass.
    for n, (u, v) in enumerate([(80, 36), (26, 53), (90, 32)]):
        s.motion.append(f'<g transform="translate({u} {v})"><g class="leaf" style="animation-delay:-{n*2}s">'
                        f'<path fill="{GOLD[n+2]}" d="M0 0h2v1h1v1h-2v-1h-1z"/></g></g>')
    # Reflected glint travels across the window ribs.
    s.motion.append('<path class="shine" d="M60 17l8 4" stroke="#fffdde"/>')
    s.css.append("""
.leaf {animation:drift 6s steps(10) infinite}
@keyframes drift {
  0%,100%{opacity:0}
  12%{opacity:1}
  32%{transform:translate(9px,9px) rotate(75deg)}
  50%{transform:translate(6px,15px) rotate(-40deg)}
  79%{transform:translate(17px,25px) rotate(80deg);opacity:1}
  100%{transform:translate(18px,28px) rotate(120deg)}
}
.lamps {animation:warm 6s steps(6) infinite}
@keyframes warm {0%,100%{opacity:.35} 55%{opacity:1}}
.crt {animation:type 3s steps(1) infinite}
@keyframes type {30%,60%{opacity:.2} 38%,64%{opacity:1}}
.shine {animation:shine 6s steps(12) infinite}
@keyframes shine {0%,18%{opacity:0} 23%{opacity:1} 55%,100%{opacity:0;transform:translate(-20px,10px)}}
""")


def tower(s):
    """An office relay with a beacon and a moving lift behind the glass."""
    s.box(7, 11, 0, 27, 27, 46, IRON, seams=5)
    for z in (5, 15, 25, 35):
        for side in (0, 1):
            for i in range(4):
                a, b = (34, 13+6*i) if side else (9+6*i, 38)
                c = s.rng.choice(["#79d1e6", "#203961", "#2d6892", "#ffb560", IRON[1]])
                s.window(a, b, z, 5, 8, c, side=side)
    s.glow(44, 56, 16, "#52c7ff")
    s.box(5, 9, 45, 31, 31, 3, STONE)
    s.box(12, 15, 48, 11, 10, 6, IRON, seams=3)
    s.box(22, 31, 48, 8, 6, 4, STONE)
    for i in range(3):
        s.line(project(23+i*2, 32, 52), project(23+i*2, 36, 52), IRON[0])
    for a in range(6, 17, 2):
        s.ivy(*project(a, 40, 49), s.rng.randrange(10, 31))
    # External steel lift shaft and the illuminated carriage
    s.box(34, 24, 0, 5, 9, 46, RUST)
    s.window(39, 25, 2, 7, 42, INK)
    x, y = project(39, 30, 7)
    s.motion.append(f'<path class="lift" fill="#b8ffff" d="M{x} {y}l5-2v5l-5 2z"/>')
    s.glow(x+2, y+1, 8, "#49baff", "lift")
    x, y = project(17, 22, 54)
    y += 3
    s.rect(x, y-8, 2, 8, IRON[3])
    s.rect(x-2, y-4, 6, 1, STONE[3])
    s.rect(x, y-9, 2, 2, "#f36a45")
    s.glow(x+1, y-8, 8, "#ff6638", "ping")
    s.motion.append(f'<g transform="translate({x+1} {y-8})"><path class="signal" stroke="#8fe2dc" fill="none" d="M4-3l2 2v2l-2 2M-4-3l-2 2v2l2 2"/></g>')
    # Junction box and a passenger checking their phone.
    s.box(16, 40, 0, 13, 6, 11, IRON, seams=4)
    s.actor(*project(43, 24), "#a87c48")
    s.css.append("""
.lift {animation:lift 12s steps(30) infinite}
@keyframes lift {0%,12%,95%,100%{transform:translateY(0)} 43%,63%{transform:translateY(-30px)}}
.ping {animation:ping 3s steps(4) infinite}
@keyframes ping {0%,35%,100%{opacity:.05} 8%,15%{opacity:1}}
.signal {animation:signal 3s steps(10) infinite}
@keyframes signal {0%{opacity:0} 8%{opacity:1} 56%,100%{opacity:0;transform:scale(1.95)}}
""")


def arcade(s):
    """Open arcade, deep red canopy and a row of playable machines."""
    s.box(3, 6, 0, 27, 37, 28, RUST, seams=4)
    s.window(30, 8, 0, 32, 24, "#24131f")
    s.window(7, 43, 2, 19, 18, "#663332", side=0, panes=5)
    s.box(1, 4, 27, 34, 41, 4, IRON)
    for z in (26, 29):
        s.line(project(1, 45, z), project(35, 45, z), "#ff7651")
        s.line(project(35, 4, z), project(35, 45, z), "#ffb966")
    for i, c in enumerate(("#f88260", "#7cccd1", "#ffb340", "#f47256")):
        b = 9+i*8
        s.box(30, b, 0, 7, 7, 17, IRON)
        s.window(37, b, 8, 7, 8, INK)
        s.box(36, b, 6, 3, 7, 2, RUST)
        x, y = project(37, b+4, 12)
        s.rect(x-1, y, 3, 2, c)
        s.motion.append(f'<path class="game" style="animation-delay:-{i*.5}s" fill="{c}" d="M{x-1} {y-3}h3v2h-3Z"/>')
        s.glow(x, y, 8, c, "game")
    s.box(6, 10, 31, 10, 25, 6, STONE, seams=5)
    s.box(19, 9, 31, 10, 10, 4, IRON)
    for k in range(4):
        s.line(project(20, 10+k*2, 35), project(27, 10+k*2, 35), IRON[0])
    # Roof marquee, a little pixel invader with two poses.
    s.rect(47, 10, 34, 23, RUST[2])
    s.rect(48, 11, 32, 21, INK)
    s.rect(49, 12, 30, 19, "#421e25")
    for i in range(2):
        rows = ["00100000100", "00010001000", "00111111100", "01101110110",
                "11111111111", "10111111101", "10100000101", "00011011000"]
        if i:
            rows[4:] = ["11111111111", "00111111100", "01000000010", "11000000011"]
        glyph = dotfont.bitmap(rows, 53, 14, 2, 2)
        s.motion.append(f'<path class="pose{i}" fill="#ffad68" d="{glyph}"/>')
    s.glow(64, 22, 19, "#ff482c", "neon")
    for a in range(1, 15, 2):
        s.ivy(*project(a, 45, 32), s.rng.randrange(4, 23))
    # A chasing row of marquee bulbs along the eaves.
    for i in range(8):
        u, v = project(3+4*i, 45, 27)
        s.motion.append(f'<path class="bulb" style="animation-delay:-{i*.15:.2f}s" fill="{CREAM}" d="M{u} {v}h2v2h-2z"/>')
    s.actor(*project(43, 30), "#bf5744")
    s.css.append("""
.bulb {animation:chase 1.2s steps(1) infinite}
@keyframes chase {0%{opacity:1} 26%,100%{opacity:.2}}
.game {animation:play 2s steps(3) infinite alternate}
@keyframes play {to{transform:translateY(3px)}}
.pose0,.pose1 {animation:pose 1.5s steps(1) infinite}
.pose1 {animation-delay:-.75s}
@keyframes pose {50%{opacity:0}}
.neon {animation:neon 3s steps(4) infinite alternate}
@keyframes neon {from{opacity:.35}}
""")


def mail(s):
    """Mail counter in a former signal hut, with a sloped mossy roof."""
    s.box(6, 10, 0, 24, 32, 23, STONE, seams=4)
    s.window(9, 42, 0, 10, 19, IRON[0], side=0)
    s.window(21, 42, 7, 7, 11, AMBER, side=0)
    s.window(30, 12, 7, 27, 13, "#f3c774", panes=7)
    s.box(30, 11, 6, 4, 30, 2, RUST)
    # Tin roof with standing seams.
    for a in range(32):
        h = 24 + min(a, 31-a)
        for b in range(6, 47):
            x, y = project(2+a, b, h)
            c = IVY[1 if a < 16 else 2]
            if b % 5 == 0:
                c = IRON[0] if a < 16 else IVY[3]
            s.rect(x, y, 1, 3, c)
        x, y = project(2+a, 47, h)
        s.rect(x, y, 1, h-22, RUST[1 if a < 16 else 2])
        s.rect(x, y, 1, 2, STONE[3])
    s.box(9, 15, 31, 5, 6, 13, RUST, seams=3)
    s.box(8, 14, 44, 7, 8, 2, IRON)
    for b in range(10, 22, 2):
        s.ivy(*project(33, b, 26), s.rng.randrange(4, 12), True)
    # A low timber fence and the curling exhaust from the stove.
    for a in range(2, 20, 4):
        s.box(a, 50, 0, 2, 2, 9, RUST)
    for z in (2, 6):
        s.box(1, 51, z, 20, 1, 2, STONE)
    for i in range(4):
        s.motion.append(f'<path class="smoke" style="animation-delay:-{i*1.5}s" '
                        f'fill="#bfcdc1" d="M{56+i%2} 15h4v-2h3v4h-7z"/>')
    # A letter blows into the open post box.
    s.box(41, 14, 0, 7, 8, 13, RUST)
    s.box(40, 13, 13, 9, 10, 2, ("#411b1b", "#97312a", "#c33d29", "#d35538", "#ffba74"))
    x, y = project(48, 20, 11)
    s.rect(x-2, y-1, 5, 2, INK)
    s.motion.append(f'<g transform="translate({x} {y-2})"><g class="letter"><path fill="{CREAM}" d="M-4-5h8v5h-8z"/><path fill="none" stroke="#b8693c" d="M-4-5l4 3 4-3"/></g></g>')
    s.glow(*project(30, 26, 12), 17, AMBER, "warm")
    s.actor(*project(39, 34), "#598778")
    s.css.append("""
.smoke {animation:curl 6s steps(7) infinite}
@keyframes curl {
  0%,100%{opacity:0}
  17%{transform:translate(-2px,-3px);opacity:.45}
  55%{transform:translate(5px,-9px);opacity:.24}
  100%{transform:translate(14px,-12px)}
}
.letter {animation:send 6s steps(12) infinite}
@keyframes send {
  0%,8%{transform:translate(-6px,-48px);opacity:0}
  18%{opacity:1}
  37%{transform:translate(17px,-36px) rotate(-24deg)}
  60%{transform:translate(-6px,-21px) rotate(20deg)}
  82%{transform:translate(0,0)}
  88%,100%{transform:translateY(2px) scale(.3);opacity:0}
}
.warm {animation:warm 3s steps(5) infinite alternate}
@keyframes warm {from{opacity:.4}}
""")


def streetlight(s):
    # Insulators, two slightly differently tensioned wires and a hanging bulb.
    x, y = project(4, 49)
    s.rect(x-1, y-50, 3, 50, RUST[1])
    s.line((x+1, y-50), (x+1, y), STONE[3])
    s.rect(x-5, y-48, 12, 2, IRON[2])
    for u in (x-4, x+4):
        s.rect(u, y-50, 2, 3, IRON[3])
    s.cable(x-4, y-49, 43, 29, 7, IRON[2])
    s.cable(x+5, y-49, 48, 26, 12, IRON[1])
    s.rect(x+2, y-34, 8, 1, IRON[3])
    s.rect(x+8, y-33, 1, 3, INK)
    s.rect(x+6, y-31, 5, 2, IRON[2])
    s.rect(x+7, y-29, 3, 2, CREAM)
    s.glow(x+8, y-28, 16, AMBER)
    s.ivy(x, y-20, 15)


def fireflies(s):
    for i in range(7):
        x = s.rng.randrange(17, 36) if i % 2 else s.rng.randrange(80, 107)
        y = s.rng.randrange(43, 89)
        s.motion.append(f'<g class="fly" style="animation-delay:-{i*1.71:.2f}s">'
                        f'<path d="M{x} {y}h1v1h-1Z" fill="#fff5b1"/>'
                        f'<circle cx="{x}" cy="{y}" r="3" fill="#ffdb53" opacity=".16"/></g>')
    s.css.append("""
.fly {animation:fly 12s steps(12) infinite}
@keyframes fly {
  0%,100%{opacity:0}
  14%{transform:translate(3px,-8px);opacity:1}
  29%,43%{transform:translate(10px,-6px);opacity:0}
  51%{opacity:1}
  63%{transform:translate(8px,2px);opacity:.15}
  84%{transform:translate(-3px,6px);opacity:.8}
}
""")


def link_tiles():
    results = {}
    for i, (key, name, color, paint) in enumerate([
        ("portfolio", "Portfolio", "#f7d998", gallery),
        ("linkedin", "LinkedIn", "#a9d9dc", tower),
        ("itch", "itch.io", "#ff9d75", arcade),
        ("email", "Email", "#c4d99c", mail),
    ]):
        s = Street(40+i)
        s.slab()
        paint(s)
        if key in ("portfolio", "linkedin"):
            streetlight(s)
        fireflies(s)
        s.verge()
        # Pools of reflected window light on the wet paving.
        u, v = project(47, 21)
        s.light.append(f'<ellipse cx="{u}" cy="{v}" rx="10" ry="4" opacity=".46" fill="{color}" mask="url(#falloff)"/>')
        results[f"btn-{key}.svg"] = s.export(name, color)
    return results
