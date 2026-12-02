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
.card{{width:{W}px;height:{H}px;padding:112px 104px;display:flex;flex-direction:column;color:{C['ink']};font-family:'Didact Gothic',sans-serif;}}
.fit{{flex:1;display:flex;flex-direction:column;justify-content:center;overflow:hidden;min-height:0}}
p{{margin:0}}
.body p+p{{margin-top:40px}}
.body{{font-size:48px;line-height:1.55}}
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

def slide_html(s):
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
        return f'<div class="fit"><div class="{cls}" data-fit>{paras(s["text"])}</div></div>{tag}'
    if t == "line":
        return f'<div class="fit"><div class="plain" data-fit>{paras(s["text"])}</div></div>{tag}'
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
    return f'<div class="fit"><div class="body{extra}" data-fit>{paras(s["text"], em)}</div></div>{tag}'

def page(s):
    return f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div class="card">{slide_html(s)}</div></body></html>'

def render(post, out_dir):
    out_dir = Path(out_dir).resolve(); out_dir.mkdir(parents=True, exist_ok=True)
    files = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=CHROME, args=["--allow-file-access-from-files"])
        pg = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        for i, s in enumerate(post["slides"], 1):
            tmp = out_dir / f".slide{i}.html"
            tmp.write_text(page(s), encoding="utf-8")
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
