"""Card and icon textures for the 3D props (Pillow).  usage: python cards.py <project>
card: dark rounded panel, coloured border, emoji on top, big text, small sub line  -> cards/card_<line>_<prop>.png
icon: emoji only, transparent                                                   -> same name
"""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
FONT = str(HERE.parent / 'fonts' / 'Inter-Black.otf')
import os
# Windows: Segoe UI Emoji (vector COLR, any size). Linux/GitHub: Noto Color Emoji (bitmap CBDT, only size 109; upscaled).
EMOJI, ESIZE = next(((p, s) for p, s in [(os.environ.get('EMOJI_FONT', ''), int(os.environ.get('EMOJI_SIZE', '109'))),
                                         ('C:/Windows/Fonts/seguiemj.ttf', 400),
                                         ('/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf', 109)] if p and os.path.exists(p)),
                    ('C:/Windows/Fonts/seguiemj.ttf', 400))
COL = dict(gold=(255, 197, 61), red=(255, 76, 64), blue=(64, 156, 255), teal=(24, 190, 200), green=(80, 210, 110),
           white=(245, 245, 245), pink=(255, 110, 170), orange=(255, 140, 40), purple=(170, 110, 255))


def emoji_img(ch, size):
    f = ImageFont.truetype(EMOJI, ESIZE)
    tmp = Image.new('RGBA', (1000, 700), (0, 0, 0, 0)); ImageDraw.Draw(tmp).text((60, 60), ch, font=f, embedded_color=True)
    bb = tmp.getbbox()
    if not bb: raise ValueError(f'emoji "{ch}" did not render')
    tmp = tmp.crop(bb); k = size / max(tmp.size)
    return tmp.resize((max(1, int(tmp.width * k)), max(1, int(tmp.height * k))), Image.LANCZOS)


def fit_font(d, text, maxw, start):
    s = start
    while s > 30:
        f = ImageFont.truetype(FONT, s)
        if d.textlength(text, font=f) <= maxw: return f
        s -= 6
    return ImageFont.truetype(FONT, 30)


# Props are real objects in Kai's room (scene.py puts this print on a wooden easel sign or a round sign on a pole and
# lights it with the room), so the textures look like printed paper, not a glowing app screen.
PAPER, INK = (246, 239, 224), (30, 34, 46)


def paper(W, H):
    im = Image.new('RGBA', (W, H), (*PAPER, 255))
    grain = Image.effect_noise((W, H), 18).convert('L')                       # faint paper grain
    shade = Image.new('RGBA', (W, H), (120, 100, 70, 255)); shade.putalpha(grain.point(lambda v: max(0, v - 118) // 6))
    im.alpha_composite(shade); return im


def darker(c, k=.72): return tuple(int(v * k) for v in c)


def card(p, out):
    W = H = 900; im = paper(W, H); d = ImageDraw.Draw(im)
    col = COL.get(p.get('color', 'gold'), COL['gold'])
    d.rounded_rectangle((26, 26, W - 26, H - 26), radius=46, outline=col, width=18)    # printed colour frame
    text, sub, emo = p.get('text', ''), p.get('sub', ''), p.get('emoji', '')
    if emo:
        e = emoji_img(emo, 470 if not text else (360 if not sub else 330))
        top = (H - e.height) // 2 if not text else 70
        im.alpha_composite(e, ((W - e.width) // 2, top)); y = top + e.height + 30
    else:
        y = 220 if sub else 300
    if text:
        f = fit_font(d, text, W - 120, 190 if not emo else 160)
        tw = d.textlength(text, font=f); d.text(((W - tw) / 2, y), text, font=f, fill=INK); y += f.size + 18
        d.rounded_rectangle(((W - tw * .6) / 2, y, (W + tw * .6) / 2, y + 16), radius=8, fill=col); y += 40   # colour underline
    if sub:
        f = fit_font(d, sub, W - 140, 72)
        tw = d.textlength(sub, font=f); d.text(((W - tw) / 2, y), sub, font=f, fill=darker(col, .6))
    im.convert('RGB').save(out)


def icon(p, out):
    # round printed sign (scene.py mounts it on a pole); outside the circle is transparent
    col = COL.get(p.get('color', 'teal'), COL['teal'])
    S = 600; disc = paper(S, S); d = ImageDraw.Draw(disc)
    d.ellipse((22, 22, S - 22, S - 22), outline=col, width=22)
    e = emoji_img(p['emoji'], 380); disc.alpha_composite(e, ((S - e.width) // 2, (S - e.height) // 2))
    mask = Image.new('L', (S, S), 0); ImageDraw.Draw(mask).ellipse((4, 4, S - 4, S - 4), fill=255)
    im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); im.paste(disc, (0, 0), mask); im.save(out)


def main(P):
    S = json.load(open(P / 'script.json', encoding='utf-8-sig')); (P / 'cards').mkdir(exist_ok=True); n = 0
    for li, ln in enumerate(S['lines']):
        for pi, p in enumerate(ln.get('shot', {}).get('props', [])):
            out = P / 'cards' / f'card_{li}_{pi}.png'
            if p['type'] == 'card': card(p, out); n += 1
            elif p['type'] == 'icon': icon(p, out); n += 1
    print(f'cards: {n} textures')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
