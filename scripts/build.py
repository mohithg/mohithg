"""Builds the animated SVGs for the GitHub profile README.

Everything is static SVG with CSS keyframes: no JavaScript and no third-party
image service, so nothing here can go down. Fonts are subset and embedded,
because an SVG shown as an <img> cannot load web fonts.

    pip install fonttools brotli
    python scripts/build.py
"""

import base64
import io
import math
import os

from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'assets')
FONTS = os.path.join(ROOT, 'fonts')

INK, INK2, INK3, INK4 = '#0A0A0F', '#111118', '#1A1A24', '#232333'
PAPER, DIM, MUTED = '#F5F5F0', '#9B9B9B', '#6E6E76'
VIOLET, VIOLET_SOFT, MINT, PINK = '#7C5CFF', '#A088FF', '#00E5A0', '#FF5C8A'


def font_face(family, file, text):
    font = TTFont(os.path.join(FONTS, file))
    opts = subset.Options()
    opts.flavor = 'woff2'
    opts.layout_features = ['kern', 'liga']
    sub = subset.Subsetter(opts)
    sub.populate(text=text)
    sub.subset(font)
    buf = io.BytesIO()
    font.flavor = 'woff2'
    font.save(buf)
    data = base64.b64encode(buf.getvalue()).decode()
    return f"@font-face{{font-family:'{family}';src:url(data:font/woff2;base64,{data}) format('woff2');}}"


ASCII = ''.join(chr(c) for c in range(32, 127)) + '·×'


def mono_face():
    return font_face('GM', 'geist-mono-latin-400-normal.woff2', ASCII)


def sans_face(text):
    return font_face('GS', 'geist-sans-latin-700-normal.woff2', text)


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def write(name, svg):
    path = os.path.join(OUT, name)
    with open(path, 'w') as f:
        f.write(svg)
    print(f'{name}: {os.path.getsize(path) // 1024} KB')


def card(w, h):
    return (
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="18" fill="{INK}" stroke="#ffffff1a"/>'
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="18" fill="url(#grid)" opacity=".5"/>'
    )


def grid_pattern(step=32):
    return (
        f'<pattern id="grid" width="{step}" height="{step}" patternUnits="userSpaceOnUse">'
        f'<path d="M{step} 0H0V{step}" fill="none" stroke="#ffffff" stroke-opacity=".035"/></pattern>'
    )


def corner_ticks(w, h, inset=22, size=14, color='#ffffff40'):
    s = []
    for x, y, dx, dy in [(inset, inset, 1, 1), (w - inset, inset, -1, 1), (inset, h - inset, 1, -1), (w - inset, h - inset, -1, -1)]:
        s.append(f'<path d="M{x} {y + dy * size}V{y}H{x + dx * size}" fill="none" stroke="{color}"/>')
    return ''.join(s)


# ---------------------------------------------------------------- header ---

def torus_frames(n_frames, cols, rows, aspect):
    """donut.c, with seams cut into the ring so the rotation reads at a glance."""
    chars = '.,-~:;=!*#$@'
    r1, r2, k2 = 1.0, 2.0, 5.0
    k1 = cols * k2 * 3 / (8 * (r1 + r2)) * 0.86
    frames = []
    for f in range(n_frames):
        a = 2 * math.pi * f / n_frames + 0.9
        b = 4 * math.pi * f / n_frames
        out = [[' '] * cols for _ in range(rows)]
        lum = [[-1] * cols for _ in range(rows)]
        zbuf = [[0.0] * cols for _ in range(rows)]
        ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
        theta = 0.0
        while theta < 2 * math.pi:
            ct, st = math.cos(theta), math.sin(theta)
            phi = 0.0
            while phi < 2 * math.pi:
                cp, sp = math.cos(phi), math.sin(phi)
                cx, cy = r2 + r1 * ct, r1 * st
                x = cx * (cb * cp + sa * sb * sp) - cy * ca * sb
                y = cx * (sb * cp - sa * cb * sp) + cy * ca * cb
                z = k2 + ca * cx * sp + cy * sa
                ooz = 1 / z
                xp = int(cols / 2 + k1 * ooz * x)
                yp = int(rows / 2 - k1 * aspect * ooz * y)
                l = cp * ct * sb - ca * ct * sp - sa * st + cb * (ca * st - ct * sa * sp)
                if 0 <= xp < cols and 0 <= yp < rows and ooz > zbuf[yp][xp]:
                    zbuf[yp][xp] = ooz
                    li = max(0, min(11, int(l * 8)))
                    if math.cos(phi * 12) > 0.93:  # seams
                        li = max(0, li - 6)
                    out[yp][xp] = chars[li]
                    lum[yp][xp] = li
                phi += 0.03
            theta += 0.09
        frames.append((out, lum))
    return frames


def frame_svg(out, lum, x0, y0, cw, lh):
    """One <text> per row. Spaces ride along in the current run, so no tspan
    needs its own x and the frame stays small."""
    def cls(li):
        return 'd' if li < 4 else ('v' if li < 8 else 'm')

    lines = []
    for r, row in enumerate(out):
        text = ''.join(row).rstrip()
        if not text.strip():
            continue
        lead = len(text) - len(text.lstrip())
        spans, cur, buf = [], None, ''
        for c in range(lead, len(text)):
            k = cur if text[c] == ' ' else cls(lum[r][c])
            if k != cur and buf:
                spans.append(f'<tspan class="{cur}">{esc(buf)}</tspan>')
                buf = ''
            cur = k
            buf += text[c]
        spans.append(f'<tspan class="{cur}">{esc(buf)}</tspan>')
        lines.append(f'<text x="{x0 + lead * cw:.1f}" y="{y0 + r * lh:.1f}">{"".join(spans)}</text>')
    return ''.join(lines)


def line_field(w, h, n, period, amp, opacity, y_from, y_to):
    paths = []
    for k in range(n):
        y = y_from + (y_to - y_from) * k / (n - 1)
        pts = []
        x = -period
        while x <= w + period:
            yy = y + amp * math.sin(2 * math.pi * x / period + k * 0.35) * (0.6 + 0.4 * math.sin(k * 0.5))
            pts.append(f'{x:.0f},{yy:.1f}')
            x += 16
        paths.append(f'<polyline points="{" ".join(pts)}"/>')
    return (
        f'<g class="field" fill="none" stroke="{VIOLET_SOFT}" stroke-opacity="{opacity}" stroke-width="1">{"".join(paths)}</g>',
        period,
    )


def header():
    w, h = 1280, 440
    n_frames, cols, rows = 40, 66, 30
    cw, lh = 6.6, 11.2
    tx, ty = 975 - cols * cw / 2, 52
    dur = 9.0
    frames = torus_frames(n_frames, cols, rows, aspect=cw / lh * 0.95)
    step = 100 / n_frames

    frame_groups = []
    for i, (out, lum) in enumerate(frames):
        frame_groups.append(
            f'<g class="f" style="animation-delay:{-dur + i * dur / n_frames:.3f}s">{frame_svg(out, lum, tx, ty, cw, lh)}</g>'
        )

    field, period = line_field(w, h, 22, 260, 18, 0.10, 40, 420)
    name, role = 'Mohith G', 'AI-native engineering leader'
    css = f"""
{mono_face()}
{sans_face(name + role + "I still ship product.")}
.mono{{font-family:GM,ui-monospace,Menlo,Consolas,monospace}}
.sans{{font-family:GS,system-ui,-apple-system,'Segoe UI',sans-serif}}
.torus text{{font-family:GM,ui-monospace,Menlo,Consolas,monospace;font-size:11px;white-space:pre}}
.d{{fill:{MUTED};fill-opacity:.7}} .v{{fill:{VIOLET_SOFT}}} .m{{fill:{MINT}}}
.f{{opacity:0;animation:fr {dur}s step-end infinite}}
@keyframes fr{{0%{{opacity:1}}{step:.4f}%{{opacity:0}}100%{{opacity:0}}}}
.field{{animation:drift 24s linear infinite}}
@keyframes drift{{to{{transform:translateX(-{period}px)}}}}
.cursor{{animation:blink 1.1s step-end infinite}}
@keyframes blink{{50%{{opacity:0}}}}
.rise{{opacity:0;animation:rise .9s cubic-bezier(.16,1,.3,1) forwards}}
@keyframes rise{{from{{opacity:0;transform:translateY(14px)}}to{{opacity:1;transform:none}}}}
@media (prefers-reduced-motion:reduce){{
  .f,.field,.cursor,.rise{{animation:none}} .f:first-child{{opacity:1}} .rise{{opacity:1}}
}}
"""
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Mohith G, AI-native engineering leader. I still ship product.">
<defs>
<style>{css}</style>
{grid_pattern()}
<linearGradient id="nameg" x1="0" x2="1" y1="0" y2="0"><stop offset="0" stop-color="{PAPER}"/><stop offset=".62" stop-color="{PAPER}"/><stop offset=".78" stop-color="{MINT}"/><stop offset="1" stop-color="{VIOLET_SOFT}"/></linearGradient>
<radialGradient id="glow" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="{VIOLET}" stop-opacity=".22"/><stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/></radialGradient>
<clipPath id="clip"><rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="17"/></clipPath>
</defs>
{card(w, h)}
<g clip-path="url(#clip)">
{field}
<ellipse cx="{tx + cols * cw / 2:.0f}" cy="{ty + rows * lh / 2:.0f}" rx="300" ry="190" fill="url(#glow)"/>
<g class="torus" xml:space="preserve">{''.join(frame_groups)}</g>
</g>
{corner_ticks(w, h)}
<g class="rise" style="animation-delay:.1s"><text class="mono" x="72" y="112" font-size="15" letter-spacing="4" fill="{MINT}">/ MOHITH G · BENGALURU</text></g>
<g class="rise" style="animation-delay:.25s"><text class="sans" x="68" y="232" font-size="118" font-weight="700" letter-spacing="-4.5" fill="url(#nameg)">{name}</text></g>
<g class="rise" style="animation-delay:.4s"><text class="sans" x="72" y="292" font-size="36" font-weight="700" letter-spacing="-1" fill="{PAPER}" fill-opacity=".88">{role}</text></g>
<g class="rise" style="animation-delay:.55s"><text class="mono" x="72" y="346" font-size="20" fill="{DIM}"><tspan fill="{MINT}">&gt;</tspan> I still ship product.<tspan class="cursor" fill="{MINT}">_</tspan></text></g>
<g class="rise" style="animation-delay:.7s"><text class="mono" x="72" y="392" font-size="13" letter-spacing="2.5" fill="{MUTED}">OPEN TO CTO · TECHNICAL CO-FOUNDER · FOUNDING ROLES</text></g>
</svg>"""
    write('header.svg', svg)


# ---------------------------------------------------------------- ticket ---

STEPS = [
    ('Ticket', 'src'), ('Context', 'ring'), ('Your style', 'diamond'), ('Tests & CI', 'hex'),
    ('Security', 'square'), ('QA', 'tri'), ('Review rules', 'pent'), ('Pull request', 'sink'),
]
CI = 3

CAPTIONS = [
    (0, 12, 'A ticket comes in from your tracker. One agent takes the whole of it.'),
    (12, 25, 'It reads what your company already knows, and writes the change your way.'),
    (25, 36, 'Then your CI says no, and nothing lands.'),
    (36, 53, 'Sent back. Here it costs minutes, and nobody has to chase it.'),
    (53, 75, 'The next pass clears every step your company already has.'),
    (75, 100, 'A pull request lands in your repo. A person on your team makes the call.'),
]


def glyph(kind, x, y, r=9):
    if kind == 'ring':
        return f'<ellipse cx="{x}" cy="{y}" rx="{r * .62:.1f}" ry="{r}"/>'
    if kind == 'diamond':
        return f'<path d="M{x} {y - r}L{x + r * .6:.1f} {y}L{x} {y + r}L{x - r * .6:.1f} {y}Z"/>'
    if kind == 'hex':
        pts = ' '.join(f'{x + r * .62 * math.cos(math.pi / 3 * i + math.pi / 2):.1f},{y + r * math.sin(math.pi / 3 * i + math.pi / 2):.1f}' for i in range(6))
        return f'<polygon points="{pts}"/>'
    if kind == 'square':
        return f'<path d="M{x - r * .5:.1f} {y - r * .55:.1f}L{x + r * .5:.1f} {y - r * .85:.1f}V{y + r * .55:.1f}L{x - r * .5:.1f} {y + r * .85:.1f}Z"/>'
    if kind == 'tri':
        return f'<path d="M{x} {y - r}L{x + r * .65:.1f} {y + r * .7:.1f}H{x - r * .65:.1f}Z"/>'
    if kind == 'pent':
        pts = ' '.join(f'{x + r * .62 * math.cos(2 * math.pi / 5 * i - math.pi / 2):.1f},{y + r * math.sin(2 * math.pi / 5 * i - math.pi / 2):.1f}' for i in range(5))
        return f'<polygon points="{pts}"/>'
    return ''


def ticket():
    w, h = 1280, 420
    x0, x7 = 96, 1184
    xs = [x0 + (x7 - x0) * i / 7 for i in range(8)]
    ys = [222 + (x - x0) * 0.055 for x in xs]
    loop_y = 330
    T = 15.0

    # Token waypoints: (percent, x, y).
    way = [
        (0, xs[0], ys[0]), (6, xs[0], ys[0]),
        (12, xs[1], ys[1]), (15, xs[1], ys[1]),
        (19, xs[2], ys[2]), (21, xs[2], ys[2]),
        (25, xs[3], ys[3]), (36, xs[3], ys[3]),
        (39, xs[3], loop_y), (47, xs[0], loop_y), (50, xs[0], ys[0]), (53, xs[0], ys[0]),
    ] + [(53 + 22 * i / 7, xs[i], ys[i]) for i in range(1, 8)] + [(94, xs[7], ys[7]), (100, xs[7], ys[7])]
    way.sort(key=lambda w: w[0])
    token_kf = ''.join(f'{p:.2f}%{{transform:translate({x:.1f}px,{y:.1f}px)}}' for p, x, y in way)
    token_op = '0%{opacity:0}2%{opacity:1}94%{opacity:1}99%{opacity:0}100%{opacity:0}'

    first = {0: 0, 1: 12, 2: 19, 3: 25}
    second = {i: 53 + 22 * i / 7 - 1.2 for i in range(8)}

    css_plates = []
    for i in range(1, 7):
        a = first.get(i)
        b = second[i]
        if i == CI:
            kf = (f'0%{{stroke:{MUTED};fill:{INK2}}}{a - .01:.2f}%{{stroke:{MUTED};fill:{INK2}}}'
                  f'{a:.2f}%{{stroke:{PINK};fill:#ff5c8a24}}36%{{stroke:{PINK};fill:#ff5c8a24}}'
                  f'40%{{stroke:{MUTED};fill:{INK2}}}{b - .01:.2f}%{{stroke:{MUTED};fill:{INK2}}}'
                  f'{b:.2f}%{{stroke:{MINT};fill:#00e5a014}}94%{{stroke:{MINT};fill:#00e5a014}}100%{{stroke:{MUTED};fill:{INK2}}}')
        elif a is not None:
            kf = (f'0%{{stroke:{MUTED}}}{a - .01:.2f}%{{stroke:{MUTED}}}{a:.2f}%{{stroke:{MINT}}}'
                  f'94%{{stroke:{MINT}}}100%{{stroke:{MUTED}}}')
        else:
            kf = (f'0%{{stroke:{MUTED}}}{b - .01:.2f}%{{stroke:{MUTED}}}{b:.2f}%{{stroke:{MINT}}}'
                  f'94%{{stroke:{MINT}}}100%{{stroke:{MUTED}}}')
        css_plates.append(f'@keyframes p{i}{{{kf}}}.p{i}{{animation:p{i} {T}s linear infinite}}')

    def window(cls, start, end, fade=1.0):
        a, b = max(start - fade, 0), min(end + fade, 100)
        return (f'@keyframes {cls}{{0%{{opacity:0}}{a:.2f}%{{opacity:0}}{start:.2f}%{{opacity:1}}'
                f'{end:.2f}%{{opacity:1}}{b:.2f}%{{opacity:0}}100%{{opacity:0}}}}.{cls}{{opacity:0;animation:{cls} {T}s linear infinite}}')

    css_caps = ''.join(window(f'c{i}', max(s, .5) if i == 0 else s, e - 1 if i < 5 else 93) for i, (s, e, _) in enumerate(CAPTIONS))
    css_caps += window('refused', 25, 52) + window('passed', second[CI], 93) + window('loop', 36, 50) + window('prglow', 75, 93)

    plates = []
    labels = []
    for i, (name, kind) in enumerate(STEPS):
        x, y = xs[i], ys[i]
        if kind in ('src', 'sink'):
            hw, hh, sk = 11, 30, 14
        else:
            hw, hh, sk = 18, 56, 24
        poly = f'{x - hw:.1f},{y - hh + sk:.1f} {x + hw:.1f},{y - hh - sk + sk:.1f} {x + hw:.1f},{y + hh - sk:.1f} {x - hw:.1f},{y + hh:.1f}'
        cls = f' class="p{i}"' if 0 < i < 7 else ''
        stroke = MINT if kind == 'sink' else (DIM if kind == 'src' else MUTED)
        plates.append(
            f'<polygon points="{x - hw + 6:.1f},{y - hh + sk + 6:.1f} {x + hw + 6:.1f},{y - hh + 6:.1f} {x + hw + 6:.1f},{y + hh - sk + 6:.1f} {x - hw + 6:.1f},{y + hh + 6:.1f}" fill="none" stroke="#ffffff14"/>'
            f'<polygon{cls} points="{poly}" fill="{INK2}" stroke="{stroke}" stroke-width="1.3"/>'
        )
        if kind not in ('src', 'sink'):
            plates.append(f'<g fill="none" stroke="{DIM}" stroke-opacity=".8" stroke-width="1.1">{glyph(kind, x, y)}</g>')
            plates.append(f'<text class="mono" x="{x - hw + 3:.1f}" y="{y + hh - 4:.1f}" font-size="10" fill="{VIOLET_SOFT}" fill-opacity=".8">0{i}</text>')
        top = y - hh - (sk if kind not in ('src', 'sink') else 0)
        ly = 118 if i % 2 == 0 else 132
        if i == CI:
            ly = 118
        labels.append(
            f'<path d="M{x + hw:.1f} {top + sk * .2:.1f}V{ly + 8}" stroke="#ffffff30" fill="none"/>'
            f'<circle cx="{x + hw:.1f}" cy="{top + sk * .2:.1f}" r="2" fill="{DIM}"/>'
            f'<text class="mono" x="{x + hw:.1f}" y="{ly}" font-size="14" fill="{PAPER if i in (0, 7) else DIM}" text-anchor="middle">{esc(name)}</text>'
        )

    bx1, bx2 = xs[1] - 30, xs[6] + 30
    bracket = (
        f'<path d="M{bx1} 78V88M{bx1} 83H{(bx1 + bx2) / 2 - 74}M{(bx1 + bx2) / 2 + 74} 83H{bx2}M{bx2} 78V88" stroke="{VIOLET}" stroke-opacity=".8" fill="none"/>'
        f'<text class="mono" x="{(bx1 + bx2) / 2}" y="88" font-size="13" letter-spacing="3" fill="{VIOLET_SOFT}" text-anchor="middle">YOUR PROCESS</text>'
    )
    axis = f'<path d="M{xs[0] - 50} {ys[0] - 50 * .055:.1f}L{xs[7] + 50} {ys[7] + 50 * .055:.1f}" stroke="{VIOLET}" stroke-opacity=".55" stroke-dasharray="10 5 2 5"/>'
    loop = (
        f'<g class="loop"><path d="M{xs[3]} {ys[3] + 60:.1f}V{loop_y}H{xs[0]}V{ys[0] + 32:.1f}" fill="none" stroke="{PINK}" stroke-dasharray="4 5" stroke-opacity=".8"/>'
        f'<text class="mono" x="{(xs[0] + xs[3]) / 2}" y="{loop_y + 22}" font-size="13" fill="{PINK}" text-anchor="middle">your CI says no: sent back</text></g>'
    )
    vx = xs[CI] + 18
    verdicts = (
        f'<text class="mono refused" x="{vx + 10}" y="150" font-size="13" fill="{PINK}">× refused</text>'
        f'<g class="passed"><path d="M{vx + 10} 145l4 4 8-9" fill="none" stroke="{MINT}" stroke-width="1.6"/>'
        f'<text class="mono" x="{vx + 28}" y="150" font-size="13" fill="{MINT}">passed</text></g>'
    )
    caps = ''.join(
        f'<text class="mono c{i}" x="72" y="{h - 34}" font-size="16" fill="{PAPER}">{esc(t)}</text>' for i, (_, _, t) in enumerate(CAPTIONS)
    )
    pr_glow = f'<circle class="prglow" cx="{xs[7]}" cy="{ys[7]}" r="34" fill="url(#tglow)"/>'

    css = f"""
{mono_face()}
.mono{{font-family:GM,ui-monospace,Menlo,Consolas,monospace}}
.token{{animation:tk {T}s cubic-bezier(.65,0,.35,1) infinite,to {T}s linear infinite}}
@keyframes tk{{{token_kf}}}
@keyframes to{{{token_op}}}
{''.join(css_plates)}
{css_caps}
@media (prefers-reduced-motion:reduce){{
  *{{animation:none!important}} .token{{transform:translate({xs[7]}px,{ys[7]:.1f}px)}}
  .c5,.passed,.prglow{{opacity:1}}
}}
"""
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="One ticket through your process: context, your style, tests and CI, security, QA, review rules, then a pull request. CI refuses the first pass and sends it back; the next pass clears every step.">
<defs>
<style>{css}</style>
{grid_pattern(28)}
<radialGradient id="tglow"><stop offset="0" stop-color="{MINT}" stop-opacity=".55"/><stop offset="1" stop-color="{MINT}" stop-opacity="0"/></radialGradient>
</defs>
{card(w, h)}
<text class="mono" x="40" y="44" font-size="13" letter-spacing="3.5" fill="{DIM}">ONE TICKET THROUGH YOUR PROCESS</text>
<text class="mono" x="{w - 40}" y="44" font-size="12" fill="{MUTED}" text-anchor="end">mohithg.com/ai-native</text>
<path d="M0 62H{w}" stroke="#ffffff14"/>
<path d="M0 {h - 74}H{w}" stroke="#ffffff14"/>
{bracket}
{axis}
{loop}
{''.join(labels)}
{''.join(plates)}
{verdicts}
{pr_glow}
<g class="token" style="transform:translate({xs[0]}px,{ys[0]:.1f}px)"><circle r="16" fill="url(#tglow)"/><circle r="5.5" fill="{PAPER}"/><circle r="9" fill="none" stroke="{MINT}" stroke-width="1.2"/></g>
<text class="mono" x="40" y="{h - 34}" font-size="16" fill="{MINT}">&gt;</text>
{caps}
</svg>"""
    write('ticket.svg', svg)


# -------------------------------------------------------------- terminal ---

def terminal():
    w, h = 1280, 356
    T = 14.0
    cmd = 'curl mohithg.com'
    out = [
        [(PAPER, 'Mohith G'), (MUTED, '  ·  '), (MINT, 'AI-native engineering leader')],
        [(DIM, '11+ years building products at YC-backed startups · Bengaluru')],
        [],
        [(VIOLET_SOFT, 'now     '), (PAPER, 'first engineer at PortfolioPilot')],
        [(VIOLET_SOFT, 'before  '), (PAPER, 'IntuitionAI (acq. Domino Data Lab) · Navya · Rippling · AthenaHealth')],
        [(VIOLET_SOFT, 'does    '), (PAPER, 'makes engineering teams AI-native, and still ships product')],
        [(VIOLET_SOFT, 'open to '), (MINT, 'CTO · technical co-founder · founding roles')],
    ]
    x, y0, lh = 48, 100, 30
    cw = 16 * 0.6
    type_start, per_char = 6.0, 1.6
    type_end = type_start + per_char * len(cmd)

    css = [
        mono_face(),
        '.mono{font-family:GM,ui-monospace,Menlo,Consolas,monospace;white-space:pre}',
        f'.typed{{animation:type {T}s steps(1) infinite}}',
    ]
    kf = [f'0%{{width:0}}{type_start:.2f}%{{width:0}}']
    for i in range(1, len(cmd) + 1):
        kf.append(f'{type_start + per_char * i:.2f}%{{width:{i * cw:.1f}px}}')
    kf.append(f'96%{{width:{len(cmd) * cw:.1f}px}}97%{{width:0}}100%{{width:0}}')
    css.append(f'@keyframes type{{{"".join(kf)}}}')

    rows = []
    for i, segs in enumerate(out):
        if not segs:
            continue
        start = type_end + 4 + i * 2.2
        css.append(
            f'@keyframes o{i}{{0%{{opacity:0}}{start:.2f}%{{opacity:0}}{start + .8:.2f}%{{opacity:1}}96%{{opacity:1}}97%{{opacity:0}}100%{{opacity:0}}}}'
            f'.o{i}{{opacity:0;animation:o{i} {T}s linear infinite}}'
        )
        spans = ''.join(f'<tspan fill="{c}">{esc(t)}</tspan>' for c, t in segs)
        rows.append(f'<text class="mono o{i}" x="{x + 20}" y="{y0 + lh * (i + 1.4):.1f}" font-size="16">{spans}</text>')
    last = type_end + 4 + (len(out) - 1) * 2.2 + 2
    css.append(
        f'@keyframes pr2{{0%{{opacity:0}}{last:.2f}%{{opacity:0}}{last + .5:.2f}%{{opacity:1}}96%{{opacity:1}}97%{{opacity:0}}100%{{opacity:0}}}}'
        f'.pr2{{opacity:0;animation:pr2 {T}s linear infinite}}'
        '.cur{animation:blink 1s step-end infinite}@keyframes blink{50%{opacity:0}}'
        f'@keyframes cur1{{0%{{transform:translateX(0)}}{type_start:.2f}%{{transform:translateX(0)}}'
        + ''.join(f'{type_start + per_char * i:.2f}%{{transform:translateX({i * cw:.1f}px)}}' for i in range(1, len(cmd) + 1))
        + f'{type_end + 2:.2f}%{{transform:translateX({len(cmd) * cw:.1f}px);opacity:1}}{type_end + 2.1:.2f}%{{opacity:0}}96%{{opacity:0}}97%{{opacity:1;transform:translateX(0)}}100%{{opacity:1;transform:translateX(0)}}}}'
        f'.cur1{{animation:cur1 {T}s steps(1) infinite}}'
        '@media (prefers-reduced-motion:reduce){*{animation:none!important}'
        f'.o0,.o1,.o3,.o4,.o5,.o6,.pr2{{opacity:1}}.typed{{width:{len(cmd) * cw:.1f}px}}.cur1{{opacity:0}}}}'
    )
    py = y0 + lh * (len(out) + 1.6)
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h + 0:.0f}" viewBox="0 0 {w} {h}" role="img" aria-label="A terminal running curl mohithg.com, which prints Mohith G's card: AI-native engineering leader, first engineer at PortfolioPilot, open to CTO, technical co-founder and founding roles.">
<defs>
<style>{''.join(css)}</style>
<clipPath id="tc"><rect class="typed" x="{x + 20 + 2 * cw:.1f}" y="{y0 - 22}" height="34" width="0"/></clipPath>
</defs>
<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="16" fill="{INK2}" stroke="#ffffff1a"/>
<path d="M1 56H{w - 1}" stroke="#ffffff12"/>
<circle cx="32" cy="28" r="6.5" fill="#ff5f57"/><circle cx="54" cy="28" r="6.5" fill="#febc2e"/><circle cx="76" cy="28" r="6.5" fill="#28c840"/>
<text class="mono" x="{w / 2}" y="33" font-size="13" fill="{MUTED}" text-anchor="middle">zsh · try it yourself</text>
<text class="mono" x="{x}" y="{y0}" font-size="16"><tspan fill="{MINT}">~</tspan></text>
<text class="mono" x="{x + 20}" y="{y0}" font-size="16" fill="{MINT}">$</text>
<text class="mono" x="{x + 20 + 2 * cw:.1f}" y="{y0}" font-size="16" fill="{PAPER}" clip-path="url(#tc)">{cmd}</text>
<rect class="cur1" x="{x + 20 + 2 * cw:.1f}" y="{y0 - 15}" width="{cw:.1f}" height="19" fill="{MINT}" fill-opacity=".85"/>
{''.join(rows)}
<g class="pr2"><text class="mono" x="{x + 20}" y="{py:.1f}" font-size="16" fill="{MINT}">$</text><rect class="cur" x="{x + 20 + 2 * cw:.1f}" y="{py - 15:.1f}" width="{cw:.1f}" height="19" fill="{MINT}" fill-opacity=".85"/></g>
</svg>"""
    write('terminal.svg', svg)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    header()
    ticket()
    terminal()
