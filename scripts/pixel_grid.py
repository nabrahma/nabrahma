"""Integer pixel drawing for the 2:1 dioramas. No bitmap assets or libraries."""
import random
from collections import defaultdict

# Material ramps, from deep shadow to the sunlit edge.
IRON = ("#0a1020", "#14243a", "#2a405b", "#496384", "#8dabc6")
STONE = ("#101429", "#1b2339", "#2b3852", "#425777", "#91accb")
RUST = ("#1c1324", "#392231", "#733d39", "#a3573b", "#d89257")
IVY = ("#071325", "#0b2530", "#154444", "#327068", "#73a788")
GOLD = ("#141933", "#233855", "#385778", "#688ba5", "#a0ced8")
INK = "#060b16"
CREAM = "#fff2bf"
AMBER = "#ffb454"


class PixelGrid:
    def __init__(self, width, height, seed):
        self.rng = random.Random(seed)
        self.width, self.height = width, height
        self.rows = [[None] * width for _ in range(height)]

    def dot(self, x, y, c):
        if 0 <= x < self.width and 0 <= y < self.height:
            self.rows[y][x] = c

    def rect(self, x, y, w, h, c):
        for v in range(y, y+h):
            for u in range(x, x+w):
                self.dot(u, v, c)

    def line(self, start, end, c):
        x, y = start
        dx, dy = end[0]-x, end[1]-y
        n = max(abs(dx), abs(dy), 1)
        for k in range(n+1):
            self.dot(x+round(k*dx/n), y+round(k*dy/n), c)

    def cable(self, x, y, x2, y2, sag, c=INK):
        last = (x, y)
        for i in range(1, x2-x+1):
            t = i/(x2-x)
            pt = x+i, round(y+(y2-y)*t+4*sag*t*(1-t))
            self.line(last, pt, c)
            last = pt

    def ivy(self, x, y, length, lit=False):
        """Irregular clusters alternate sides of the hanging stem."""
        r = self.rng
        for j in range(length):
            if r.random() < .3:
                x += r.choice([-1, 1])
            self.dot(x, y+j, IVY[1])
            if j < 3 or r.random() < .56:
                side = r.choice([-1, 1])
                u = x + side
                k = r.choice([1, 2]) + lit
                self.rect(u-1, y+j, 3, 2, IVY[k])
                self.dot(u, y+j+2, IVY[k-1])
                self.dot(u+side, y+j, IVY[k+1])

    def grass(self, x, y, h, lit):
        r = self.rng
        for _ in range(10):
            u = x+r.randint(-3, 3)
            v = y-r.randint(2, h)
            ramp = GOLD if lit and r.random() < .7 else IVY
            tip = u+r.randint(-1, 3)
            self.line((u, y), (tip, v), ramp[r.choice([1, 2])+lit])
            if r.random() < .58:
                self.dot(tip, v, ramp[4 if lit else 3])

    def paths(self):
        # The run for a horizontal stroke of width 1 covers exactly one row.
        groups = defaultdict(list)
        for y, row in enumerate(self.rows):
            i = 0
            while i < self.width:
                j = i+1
                while j < self.width and row[j] == row[i]:
                    j += 1
                if row[i]:
                    groups[row[i]].append(f"M{i} {y}h{j-i}")
                i = j
        paths = "".join(f'<path stroke="{c}" d="{"".join(runs)}"/>' for c, runs in groups.items())
        return f'<g shape-rendering="crispEdges" transform="translate(0 .5)" fill="none">{paths}</g>'
