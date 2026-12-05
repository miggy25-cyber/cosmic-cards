#!/usr/bin/env python3
"""Render Content Hopper posts into Instagram card PNGs (1080x1350).

Usage: python3 render.py post.json [out_dir]

post.json
{
  "id": "HOP-1",
  "slides": [
    {"type": "hook", "style": "Soft 70s serif", "text": "Different conclusions, same assumption."},
    {"type": "body", "text": "First paragraph.\n\nSecond with [[an accent]].", "accent": "Pink underline", "tag": "Psalm 8"},
    {"type": "line", "text": "You cannot subcontract a calling."},
    {"type": "quote", "text": "Quote words.", "author": "Tim Keller", "take": "Matt's sentences."},
    {"type": "label", "label": "Half-baked idea of the day", "text": "One line."},
    {"type": "numbered", "n": 1, "text": "First point."},
    {"type": "word", "word": "telos", "note": "Greek", "text": "Matt's definition."}
  ]
}
Inline *...* sets italics. Inline [[...]] marks the accent words (pink, yellow or red depending on style,
or the pink underline on body slides). Blank lines split paragraphs.
Optional per slide: "bg" (stars, orbits, bands, galaxy, lights, lights-tr; combine with +) and "color" for [[...]]
on body and line slides (yellow, pink, orange, red, blue, green). Hooks take "fg" and "shadow"; underlined body
slides take "ucolor"; "photo" slides take "src" (local image path) plus a short line; and "size": "big" (same body font, larger, for short statements). Optional per post: "theme": "christmas" (retro red, green, gold and cream).
All words come from Matt. This script only sets type.
"""
import html, json, os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
FONTS = HERE / "fonts"
W, H = 1080, 1350
CHROME = os.environ.get("CHROME_PATH", "/usr/bin/google-chrome")

C = dict(ground="#121010", ink="#F2E8D5", muted="#A69C8C", hair="#3A3532", yellow="#F2C230",
         pink="#E04FB8", shadow="#C23FA8", orange="#F08A24", red="#E8432E", green="#5FBF5A", blue="#4AB3E0")

STYLE_CLASS = {"Plain": "plain", "Soft 70s serif": "soft70s", "Wide caps": "widecaps", "Bold geometric": "boldgeo",
               "Rounded 70s": "rounded70s", "Color echo": "echo", "Condensed deco": "deco", "Classic serif": "classic",
               "Label plus line": "plain"}

import math, random

def _star(r, cx, cy):
    """Four-point sparkle, the brand's star shape."""
    pts=[]
    for i in range(8):
        a=math.pi/2*i/2 - math.pi/2
        rr=r if i%2==0 else r*0.28
        pts.append(f"{cx+rr*math.cos(a):.1f},{cy+rr*math.sin(a):.1f}")
    return "M"+" L".join(pts)+" Z"

XMAS = dict(red="#D8392B", green="#3FA45B", gold="#F2C230", cream="#F2E8D5", blue="#4AB3E0", orange="#F08A24")

def _bulb(x, y, ang, col):
    """One retro C9 bulb hanging from the wire at (x, y), pointing along ang (degrees)."""
    return (f'<g transform="translate({x:.1f},{y:.1f}) rotate({ang:.1f})">'
            f'<rect x="-7" y="-4" width="14" height="14" rx="2" fill="#2E4A33"/>'
            f'<path d="M0,8 C16,14 15,40 0,52 C-15,40 -16,14 0,8 Z" fill="{col}"/>'
            f'<path d="M-4,18 C-8,26 -7,34 -4,40" stroke="#FFFFFF" stroke-opacity=".55" stroke-width="3.5" fill="none" stroke-linecap="round"/>'
            f'</g>')

def _lights(w, corner):
    """A cartoon string of Christmas lights. corner: 'top' drapes across the top edge, 'tr' hangs in the top right."""
    if corner == "tr":
        p0, c, p1, n = (560, -6), (840, 150), (w+10, 210), 7
    else:
        p0, c, p1, n = (-20, 18), (w/2, 150), (w+20, 18), 11
    wire = f'<path d="M{p0[0]},{p0[1]} Q{c[0]},{c[1]} {p1[0]},{p1[1]}" stroke="#2E4A33" stroke-width="5" fill="none"/>'
    cols = [XMAS["red"], XMAS["gold"], XMAS["green"], XMAS["blue"], XMAS["orange"]]
    out = wire
    for i in range(n):
        t = (i + 0.5) / n
        x = (1-t)**2*p0[0] + 2*(1-t)*t*c[0] + t*t*p1[0]
        y = (1-t)**2*p0[1] + 2*(1-t)*t*c[1] + t*t*p1[1]
        dx = 2*(1-t)*(c[0]-p0[0]) + 2*t*(p1[0]-c[0]); dy = 2*(1-t)*(c[1]-p0[1]) + 2*t*(p1[1]-c[1])
        ang = math.degrees(math.atan2(dy, dx)) + (0 if i % 2 else 8) - (0 if i % 2 else 16)
        out += _bulb(x, y, ang, cols[i % len(cols)])
    return out

def background_svg(kind, seed=1, theme=None):
    """Brand backgrounds from the kit: stars, orbits, bands, plus galaxy and lights for the Christmas theme.
    Kinds can be combined with '+', for example 'galaxy+lights'."""
    if not kind or kind == "none":
        return ""
    parts = kind.split("+")
    if len(parts) > 1:
        inner = "".join(re.sub(r'^<svg[^>]*>|</svg>$', '', background_svg(k, seed, theme)) for k in parts)
        return f'<svg class="bg" xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">{inner}</svg>'
    rnd = random.Random(seed); w, h = W, H; out = ""
    sparkle_cols = [XMAS["gold"], XMAS["red"], XMAS["cream"], XMAS["green"]] if theme == "christmas" else [C["yellow"], C["pink"], C["ink"], C["blue"]]
    if kind == "galaxy":
        g1, g2 = (XMAS["green"], XMAS["red"]) if theme == "christmas" else (C["blue"], C["pink"])
        out += (f'<defs><radialGradient id="n1"><stop offset="0" stop-color="{g1}" stop-opacity=".16"/><stop offset="1" stop-color="{g1}" stop-opacity="0"/></radialGradient>'
                f'<radialGradient id="n2"><stop offset="0" stop-color="{g2}" stop-opacity=".12"/><stop offset="1" stop-color="{g2}" stop-opacity="0"/></radialGradient></defs>'
                f'<ellipse cx="{w*0.08:.0f}" cy="{h*0.9:.0f}" rx="560" ry="420" fill="url(#n1)"/>'
                f'<ellipse cx="{w*0.95:.0f}" cy="{h*0.1:.0f}" rx="520" ry="380" fill="url(#n2)"/>')
        kind = "stars"
    if kind in ("lights", "lights-tr"):
        out += _lights(w, "tr" if kind == "lights-tr" else "top")
    elif kind == "stars":
        for _ in range(170):
            x, y = rnd.random()*w, rnd.random()*h
            r = rnd.choice([1, 1, 1, 1.4, 1.8, 2.2])
            out += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{C["ink"]}" opacity="{rnd.choice([.18,.25,.35,.5])}"/>'
        for col in sparkle_cols:
            # sparkles stay near the edges, away from the text block
            # sparkles live in the side margins only, so they never touch the text
            x = rnd.choice([rnd.uniform(26, 56), rnd.uniform(w-56, w-26)])
            y = rnd.uniform(70, h-70)
            out += f'<path d="{_star(rnd.choice([14,18,22]), x, y)}" fill="{col}" opacity=".9"/>'
    elif kind == "orbits":
        cx, cy, m = w*1.0, h*0.05, max(w, h)
        for rr in [.35, .55, .75, .95, 1.15]:
            out += f'<circle cx="{cx}" cy="{cy}" r="{rr*m:.0f}" fill="none" stroke="{C["ink"]}" stroke-opacity=".10" stroke-width="2"/>'
        for deg, rr, r, col in [(128, .75, 14, C["pink"]), (100, .55, 9, C["yellow"])]:
            a = math.radians(deg)
            out += f'<circle cx="{cx+rr*m*math.cos(a):.0f}" cy="{cy+rr*m*math.sin(a):.0f}" r="{r}" fill="{col}"/>'
    elif kind == "bands":
        bh = h*0.012
        for i, col in enumerate([C["yellow"], C["orange"], C["red"], C["pink"]]):
            out += f'<rect x="0" y="{h-bh*(4-i)-bh*1.5:.1f}" width="{w}" height="{bh:.1f}" fill="{col}"/>'
    return f'<svg class="bg" xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{out}</svg>'

EM_COLORS = {"yellow": "yellow", "pink": "pink", "orange": "orange", "red": "red", "blue": "blue", "green": "green"}
THEME_EM = {"christmas": {"red": "#D8392B", "green": "#3FA45B", "yellow": "#F2C230", "gold": "#F2C230"}}

def font_face(family, file, weight="100 900", style="normal"):
    return f"@font-face{{font-family:'{family}';src:url('file://{FONTS/file}') format('woff2');font-weight:{weight};font-style:{style};}}"

FACES = "".join([
    font_face("Fraunces", "fraunces-latin-full-normal.woff2"),
    font_face("Fraunces", "fraunces-latin-full-italic.woff2", style="italic"),
    font_face("Didact Gothic", "didact-gothic-latin-400-normal.woff2", "400"),
    font_face("Michroma", "michroma-latin-400-normal.woff2", "400"),
    font_face("Poppins", "poppins-latin-700-normal.woff2", "700"),
    font_face("Righteous", "righteous-latin-400-normal.woff2", "400"),
    font_face("Archivo Black", "archivo-black-latin-400-normal.woff2", "400"),
    font_face("Big Shoulders Display", "big-shoulders-display-latin-900-normal.woff2", "900"),
    font_face("DM Serif Display", "dm-serif-display-latin-400-normal.woff2", "400"),
])

CSS = f"""
{FACES}
*{{box-sizing:border-box}}
html,body{{margin:0;width:{W}px;height:{H}px;background:{C['ground']};}}
.bg{{position:absolute;left:0;top:0;z-index:0}}
.card{{position:relative;z-index:1;width:{W}px;height:{H}px;padding:112px 104px;display:flex;flex-direction:column;color:{C['ink']};font-family:'Didact Gothic',sans-serif;}}
.fit{{flex:1;display:flex;flex-direction:column;justify-content:center;overflow:hidden;min-height:0}}
p{{margin:0}}
.body p+p{{margin-top:40px}}
.body{{font-size:48px;line-height:1.55}}
.photo-wrap{{display:flex;justify-content:center;margin:28px 0 44px}}
.photo{{width:600px;border:16px solid {C['ink']};border-bottom-width:22px;transform:rotate(-2deg);box-shadow:0 18px 40px rgba(0,0,0,.6)}}
.body.big{{font-size:68px;line-height:1.4}}
.body .em{{color:var(--em,{C['yellow']})}}
.u{{text-decoration:underline;text-decoration-color:{C['pink']};text-decoration-thickness:6px;text-underline-offset:12px}}
.first-yellow p:first-child{{color:{C['yellow']}}}
.tag{{font-family:Michroma,sans-serif;font-size:22px;letter-spacing:.2em;text-transform:uppercase;color:{C['muted']};margin-top:24px}}
.plain{{font-family:Fraunces,serif;font-variation-settings:'SOFT' 100;font-weight:400;font-size:92px;line-height:1.15}}
.plain .em{{color:{C['yellow']}}}
.soft70s{{font-family:Fraunces,serif;font-variation-settings:'SOFT' 100;font-weight:900;font-size:120px;line-height:1.05;color:{C['yellow']};text-shadow:8px 8px 0 {C['shadow']}}}
.widecaps{{font-family:Michroma,sans-serif;font-size:60px;line-height:1.55;letter-spacing:.06em;text-transform:uppercase}}
.widecaps .em{{color:{C['yellow']}}}
.boldgeo{{font-family:Poppins,sans-serif;font-weight:700;font-size:108px;line-height:1.08;letter-spacing:-.02em}}
.boldgeo .em{{color:{C['pink']}}}
.rounded70s{{font-family:Righteous,sans-serif;font-size:104px;line-height:1.12;color:{C['orange']}}}
.deco{{font-family:'Big Shoulders Display',sans-serif;font-weight:900;font-size:208px;line-height:.92;text-transform:uppercase;color:{C['red']}}}
.classic{{font-family:'DM Serif Display',serif;font-size:124px;line-height:1.05}}
.classic .em{{color:{C['red']}}}
.echo-wrap{{position:relative}}
.echo{{font-family:'Archivo Black',sans-serif;font-size:124px;line-height:1.02;text-transform:uppercase}}
.echo.layer{{position:absolute;left:0;top:0}}
.label{{font-family:Michroma,sans-serif;font-size:26px;letter-spacing:.2em;text-transform:uppercase;color:{C['yellow']};margin-bottom:44px}}
.quote{{font-family:Fraunces,serif;font-style:italic;font-variation-settings:'SOFT' 100;font-size:1em;line-height:1.4}}
.author{{font-size:.56em;letter-spacing:.04em;color:{C['muted']};margin-top:28px}}
.rule{{height:2px;background:{C['hair']};margin:40px 0 36px}}
.take{{font-size:.8em;line-height:1.55}}
.num{{font-family:Fraunces,serif;font-variation-settings:'SOFT' 100;font-weight:600;font-size:150px;line-height:1;color:{C['yellow']};margin-bottom:36px}}
.word{{font-family:Fraunces,serif;font-variation-settings:'SOFT' 100;font-weight:700;font-size:140px;line-height:1}}
.note{{font-family:Michroma,sans-serif;font-size:24px;letter-spacing:.2em;text-transform:uppercase;color:{C['muted']};margin:28px 0 48px}}
"""

XMAS_CSS = f"""
.u{{text-decoration-color:var(--u,{XMAS['red']})}}
.soft70s{{color:{XMAS['gold']};text-shadow:8px 8px 0 {XMAS['red']}}}
.rounded70s{{color:{XMAS['red']}}}
.classic .em{{color:{XMAS['green']}}}
.plain .em{{color:var(--em,{XMAS['gold']})}}
.boldgeo .em{{color:{XMAS['red']}}}
"""

FIT_JS = """
() => {
  for (const box of document.querySelectorAll('.fit')) {
    const t = box.querySelector('[data-fit]');
    if (!t) continue;
    let s = parseFloat(getComputedStyle(t).fontSize);
    const min = s * 0.45;
    const layers = box.querySelectorAll('[data-layer]');
    const over = () => t.scrollHeight + (layers.length ? 3*s*0.12 : 0) > box.clientHeight || t.scrollWidth > box.clientWidth + 1;
    while (over() && s > min) {
      s -= 2; t.style.fontSize = s + 'px';
      layers.forEach(l => { l.style.fontSize = s + 'px'; });
    }
    layers.forEach((l, i) => { l.style.top = ((i+1) * s * 0.12) + 'px'; });
  }
  return true;
}
"""

def inline(text, em_class="em"):
    out = html.escape(text)
    out = re.sub(r"\[\[(.+?)\]\]", lambda m: f'<span class="{em_class}">{m.group(1)}</span>', out)
    # *word* renders in italics (Fraunces italic is already loaded)
    return re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r'<i style="font-style:italic">\1</i>', out)

def paras(text, em_class="em"):
    return "".join(f"<p>{inline(p.strip(), em_class).replace(chr(10), '<br>')}</p>"
                   for p in re.split(r"\n\s*\n", text.strip()) if p.strip())

def _col(name, theme=None):
    if name.startswith("#"):
        return name
    if theme in THEME_EM and name in THEME_EM[theme]:
        return THEME_EM[theme][name]
    if name in ("cream", "ink"):
        return C["ink"]
    return C.get(EM_COLORS.get(name, "yellow"), name)

def slide_html(s, theme=None):
    t = s.get("type", "body")
    tag = f'<div class="tag">{html.escape(s["tag"])}</div>' if s.get("tag") else ""
    if t == "hook":
        cls = STYLE_CLASS.get(s.get("style", "Plain"), "plain")
        if s.get("style") == "Label plus line" and s.get("label"):
            return f'<div class="fit"><div class="label">{html.escape(s["label"])}</div><div class="plain" data-fit>{paras(s["text"])}</div></div>{tag}'
        if cls == "echo":
            txt = paras(s["text"])
            layers = "".join(f'<div class="echo layer" data-layer style="color:{col};z-index:{3-i}" aria-hidden="true">{txt}</div>'
                             for i, col in enumerate([C["pink"], C["green"], C["orange"]]))
            return (f'<div class="fit"><div class="echo-wrap">{layers}'
                    f'<div class="echo" data-fit style="position:relative;z-index:9;color:{C["ink"]}">{txt}</div></div></div>{tag}')
        st = ""
        if s.get("fg"): st += f"color:{_col(s['fg'], theme)};"
        if s.get("shadow"): st += f"text-shadow:8px 8px 0 {_col(s['shadow'], theme)};"
        return f'<div class="fit"><div class="{cls}" style="{st}" data-fit>{paras(s["text"])}</div></div>{tag}'
    if t == "photo":
        cls = STYLE_CLASS.get(s.get("style", "Plain"), "plain")
        st = "font-size:70px;"
        if s.get("fg"): st += f"color:{_col(s['fg'], theme)};"
        return (f'<div class="photo-wrap"><img class="photo" src="file://{html.escape(s["src"])}"></div>'
                f'<div class="fit"><div class="{cls}" style="{st}" data-fit>{paras(s["text"])}</div></div>{tag}')
    if t == "line":
        return f'<div class="fit"><div class="plain" style="--em:{_col(s.get("color", "yellow"), theme)}" data-fit>{paras(s["text"])}</div></div>{tag}'
    if t == "label":
        return f'<div class="fit"><div class="label">{html.escape(s["label"])}</div><div class="plain" data-fit>{paras(s["text"])}</div></div>{tag}'
    if t == "quote":
        take = f'<div class="rule"></div><div class="take">{paras(s["take"])}</div>' if s.get("take") else ""
        return (f'<div class="fit"><div data-fit style="font-size:54px"><div class="quote">{paras(s["text"])}</div>'
                f'<div class="author">{html.escape(s.get("author", ""))}</div>{take}</div></div>{tag}')
    if t == "numbered":
        return f'<div class="fit"><div class="num">{int(s["n"])}.</div><div class="body" data-fit>{paras(s["text"])}</div></div>{tag}'
    if t == "word":
        note = f'<div class="note">{html.escape(s["note"])}</div>' if s.get("note") else '<div style="height:48px"></div>'
        return f'<div class="fit"><div class="word">{html.escape(s["word"])}</div>{note}<div class="body" data-fit>{paras(s["text"])}</div></div>{tag}'
    # body
    accent = s.get("accent", "None")
    em = "u" if accent == "Pink underline" else "em"
    extra = " first-yellow" if accent == "Yellow first sentence" else ""
    if s.get("size") == "big": extra += " big"
    col = _col(s.get("color", "yellow"), theme)
    ucol = _col(s.get("ucolor", "red"), theme) if theme == "christmas" else C["pink"]
    return f'<div class="fit"><div class="body{extra}" style="--em:{col};--u:{ucol}" data-fit>{paras(s["text"], em)}</div></div>{tag}'

def page(s, seed=1, theme=None):
    bg = background_svg(s.get("bg"), seed, theme)
    css = CSS + (XMAS_CSS if theme == "christmas" else "")
    return f'<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body>{bg}<div class="card">{slide_html(s, theme)}</div></body></html>'

def render(post, out_dir):
    out_dir = Path(out_dir).resolve(); out_dir.mkdir(parents=True, exist_ok=True)
    files = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CHROME, args=["--allow-file-access-from-files"])
        pg = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        for i, s in enumerate(post["slides"], 1):
            tmp = out_dir / f".slide{i}.html"
            tmp.write_text(page(s, seed=i*7+len(post["id"]), theme=post.get("theme")), encoding="utf-8")
            pg.goto(tmp.as_uri())
            pg.evaluate("document.fonts.ready.then(()=>true)")
            pg.wait_for_timeout(150)
            pg.evaluate(FIT_JS)
            f = out_dir / f"{post['id']}-{i}.png"
            pg.screenshot(path=str(f), clip={"x": 0, "y": 0, "width": W, "height": H})
            tmp.unlink()
            files.append(str(f))
        browser.close()
    return files

if __name__ == "__main__":
    post = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print("\n".join(render(post, sys.argv[2] if len(sys.argv) > 2 else HERE / "out")))
