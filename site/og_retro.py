"""Generate the 1200x630 Open Graph preview image for /2026 and /retrospectiva.

Uses Pillow with Windows/Linux condensed bold font fallbacks. Output: site/og/retro-2026.jpg.
Usage: python -X utf8 og_retro.py
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
OUT = HERE / "og" / "retro-2026.jpg"
W, H = 1200, 630


def load_font(size, bold=True, stamp=False):
    if stamp:
        candidates = [
            HERE / "fonts" / "HoltwoodOneSC-Regular.ttf",
            HERE / "fonts" / "SairaSemiCondensed-ExtraBold.ttf",
        ]
    elif bold:
        candidates = [
            HERE / "fonts" / "SairaSemiCondensed-ExtraBold.ttf",
            HERE / "fonts" / "SairaSemiCondensed-Bold.ttf",
            Path("C:/Windows/Fonts/impact.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf"),
        ]
    else:
        candidates = [
            HERE / "fonts" / "SairaSemiCondensed-SemiBold.ttf",
            Path("C:/Windows/Fonts/arial.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        ]
    for p in candidates:
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except OSError:
                continue
    return ImageFont.load_default()


def main():
    img = Image.new("RGB", (W, H), (13, 16, 14))
    d = ImageDraw.Draw(img)

    # Subtle floodlight pitch lines
    line_col = (34, 42, 36)
    d.rectangle((42, 42, W - 42, H - 42), outline=line_col, width=2)
    d.line((W // 2 + 230, 42, W // 2 + 230, H - 42), fill=line_col, width=2)
    d.ellipse((W // 2 + 95, H // 2 - 135, W // 2 + 365, H // 2 + 135), outline=line_col, width=2)

    # Warm gold / crimson / lime editorial ribbon stripe on left edge
    d.rectangle((0, 0, 22, H), fill=(255, 59, 99))
    d.rectangle((22, 0, 32, H), fill=(244, 191, 56))
    d.rectangle((32, 0, 38, H), fill=(184, 242, 68))

    # Top kicker pill
    f_kicker = load_font(21, bold=True)
    d.rounded_rectangle((84, 72, 424, 114), radius=6, fill=(244, 191, 56))
    d.text((104, 80), "EDIÇÃO ESPECIAL · BIOFUT UFRGS", font=f_kicker, fill=(18, 16, 12))

    # Main masthead (left column: 84..740, zero overlap with right card)
    f_big = load_font(92, bold=True)
    f_year = load_font(212, bold=True)
    d.text((84, 168), "RETROSPECTIVA", font=f_big, fill=(245, 240, 230))
    d.text((80, 260), "2026", font=f_year, fill=(184, 242, 68))

    # Right-side cream stamp block (770..1118)
    d.rounded_rectangle((770, 162, 1118, 440), radius=16, fill=(245, 240, 230))
    d.rounded_rectangle((770, 162, 1118, 178), radius=4, fill=(255, 59, 99))
    d.text((810, 206), "PÉROLAS", font=load_font(58, True), fill=(20, 18, 16))
    d.text((810, 270), "DO ANO", font=load_font(58, True), fill=(204, 21, 68))
    d.line((810, 352, 1078, 352), fill=(20, 18, 16), width=3)
    d.text((810, 372), "SEU BIOFUT + PRÊMIOS", font=load_font(23, True), fill=(72, 66, 60))

    # Footer row (read live stats from retro2026.json if built)
    import json
    stat_line = "2026 completo · Pérolas, Seu BioFut e Prêmios ao vivo"
    rp = HERE / "data" / "retro2026.json"
    if rp.exists():
        rd = json.loads(rp.read_text(encoding="utf-8"))
        g = rd["football"]["games"]
        m = rd["chat"]["total_msgs"]
        stat_line = f"{g} jogos · {m:,}".replace(",", ".") + " mensagens · Votação aberta"
    d.line((84, 514, 1118, 514), fill=(52, 60, 54), width=2)
    d.text((84, 538), stat_line, font=load_font(27, bold=False), fill=(195, 198, 190))
    d.text((842, 538), "biofut.h-brain.org/2026", font=load_font(26, bold=True), fill=(244, 191, 56))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT, "JPEG", quality=90, optimize=True)
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
