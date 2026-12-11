"""Custom thumbnail for the Short (1080x1920 JPEG, under 2 MB) -> review/thumb.jpg

Built from the opening close-up (frames/0000.jpg, no captions on it), so it always matches the video:
  - colour pop and a soft vignette
  - the hook tag in big type above Kai's head (line 1 white, line 2 yellow, thick outline)
  - the job's first emoji as a tilted paper sticker on Kai's shoulder
Usage: python thumb.py <project dir>
"""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from cards import FONT, PAPER, emoji_img                 # same font, paper colour and emoji renderer as the props

W, H = 1080, 1920
YELLOW, INK = (255, 215, 51), (16, 16, 20)


def colourfulness(ch):
    """Mean saturation x coverage of the rendered emoji: pale ones (thought bubble, cloud) vanish on paper."""
    try: e = emoji_img(ch, 200)
    except Exception: return -1
    import numpy as np
    a = np.asarray(e.getchannel('A')); s = np.asarray(e.convert('RGB').convert('HSV').getchannel('S'))
    m = a > 128
    return float(s[m].mean()) if m.any() else -1


def pick_emoji(S):
    """The first bold-coloured emoji of the job's props (earliest = closest to the hook); else the most colourful."""
    seen = []
    for line in S.get('lines', []):
        for p in (line.get('shot') or {}).get('props', []) or []:
            if p.get('emoji') and p['emoji'] not in seen: seen.append(p['emoji'])
    scored = [(colourfulness(c), c) for c in seen[:6]]
    for sc, c in scored:
        if sc >= 110: return c
    return max(scored)[1] if scored and max(scored)[0] > 40 else ''


def fit(text, maxw, start):
    d = ImageDraw.Draw(Image.new('L', (1, 1)))
    for s in range(start, 60, -4):
        f = ImageFont.truetype(FONT, s)
        if d.textlength(text, font=f, ) <= maxw: return f
    return ImageFont.truetype(FONT, 60)


def shade(img, top=760, bottom=520):
    """Darken the top (behind the text) and bottom (behind YouTube's own title/views) a little."""
    g = Image.new('L', (1, H))
    for y in range(H):
        a = 0
        if y < top: a = int(165 * (1 - y / top) ** 1.6)
        if y > H - bottom: a = max(a, int(120 * ((y - (H - bottom)) / bottom) ** 1.8))
        g.putpixel((0, y), a)
    black = Image.new('RGB', (W, H), (0, 0, 0))
    return Image.composite(black, img, g.resize((W, H)))


def vignette(img, k=0.55):
    m = Image.new('L', (W, H), 0); ImageDraw.Draw(m).ellipse((-W * .25, -H * .1, W * 1.25, H * 1.1), fill=255)
    m = m.filter(ImageFilter.GaussianBlur(160))
    return Image.composite(img, ImageEnhance.Brightness(img).enhance(k), m)


def headline(img, lines):
    d = ImageDraw.Draw(img)
    fonts = [fit(t, W - 170, 190) for t in lines]
    size = min(f.size for f in fonts); fonts = [ImageFont.truetype(FONT, size) for _ in lines]   # same size on every line
    y = 120 if len(lines) > 1 else 190
    for i, (t, f) in enumerate(zip(lines, fonts)):
        tw = d.textlength(t, font=f); x = (W - tw) / 2
        col = YELLOW if i == len(lines) - 1 and len(lines) > 1 else (255, 255, 255)
        d.text((x + 8, y + 12), t, font=f, fill=(0, 0, 0), stroke_width=14, stroke_fill=(0, 0, 0))    # drop shadow
        d.text((x, y), t, font=f, fill=col, stroke_width=14, stroke_fill=INK)
        y += int(size * 1.08)
    return img


def sticker(img, ch, cx=830, cy=1530, r=160, tilt=-11):
    e = emoji_img(ch, int(r * 1.25))
    S = r * 2 + 40
    st = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(st)
    d.ellipse((20, 20, S - 20, S - 20), fill=PAPER + (255,), outline=INK + (255,), width=10)
    st.alpha_composite(e, ((S - e.width) // 2, (S - e.height) // 2))
    st = st.rotate(tilt, resample=Image.BICUBIC, expand=True)
    sh = Image.new('RGBA', st.size, (0, 0, 0, 0)); sh.putalpha(st.getchannel('A').point(lambda a: int(a * .45)))
    sh = sh.filter(ImageFilter.GaussianBlur(14))
    img = img.convert('RGBA')
    img.alpha_composite(sh, (cx - st.width // 2 + 14, cy - st.height // 2 + 22))
    img.alpha_composite(st, (cx - st.width // 2, cy - st.height // 2))
    return img.convert('RGB')


def make(P):
    P = Path(P); S = json.load(open(P / 'script.json', encoding='utf-8'))
    img = Image.open(P / 'frames' / '0000.jpg').convert('RGB').resize((W, H))
    img = ImageEnhance.Color(img).enhance(1.22); img = ImageEnhance.Contrast(img).enhance(1.07)
    img = vignette(shade(img))
    tag = (S.get('hook_tag') or S.get('title', '')).upper()
    lines = [t.strip() for t in tag.split('|') if t.strip()][:3] or [S.get('title', '').upper()]
    img = headline(img, lines)
    emo = pick_emoji(S)
    if emo:
        try: img = sticker(img, emo)
        except Exception as ex: print('sticker skipped:', ex)
    out = P / 'review' / 'thumb.jpg'; out.parent.mkdir(exist_ok=True)
    for q in (92, 86, 80, 72):                                  # YouTube limit is 2 MB
        img.save(out, quality=q, optimize=True, progressive=True)
        if out.stat().st_size < 1_900_000: break
    print(f'thumb: {out} {out.stat().st_size} bytes, text {lines}, emoji {emo or "none"}')
    return out


if __name__ == '__main__':
    make(sys.argv[1])
