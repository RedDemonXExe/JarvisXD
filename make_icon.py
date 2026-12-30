from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


SIZE = 256
BG = "#070B14"
CYAN = "#06B6D4"
CYAN_LIGHT = "#38BDF8"
WHITE = "#F8FAFC"


def make_icon() -> None:
    canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    glow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(glow)

    # Soft cyan halo around a rounded squircle.
    draw.rounded_rectangle((18, 18, 238, 238), radius=58, fill=(6, 182, 212, 38))
    glow = glow.filter(ImageFilter.GaussianBlur(12))
    canvas.alpha_composite(glow)

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle((18, 18, 238, 238), radius=58, fill=BG)
    draw.rounded_rectangle((18, 18, 238, 238), radius=58, outline=CYAN, width=5)

    # Reactor rings.
    draw.ellipse((42, 42, 214, 214), outline=(56, 189, 248, 90), width=3)
    draw.ellipse((55, 55, 201, 201), outline=CYAN, width=7)
    draw.ellipse((72, 72, 184, 184), outline=(56, 189, 248, 150), width=3)
    draw.ellipse((83, 83, 173, 173), fill=(6, 182, 212, 35), outline=CYAN_LIGHT, width=5)

    # Segmented ring accents.
    for angle in (0, 45, 90, 135, 180, 225, 270, 315):
        import math

        cx, cy = 128, 128
        r1, r2 = 81, 94
        x1 = cx + r1 * math.cos(math.radians(angle))
        y1 = cy + r1 * math.sin(math.radians(angle))
        x2 = cx + r2 * math.cos(math.radians(angle))
        y2 = cy + r2 * math.sin(math.radians(angle))
        draw.line((x1, y1, x2, y2), fill=CYAN_LIGHT, width=5)

    font_path = None
    for candidate in (
        "C:/Windows/Fonts/arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    ):
        if Path(candidate).exists():
            font_path = candidate
            break
    font = ImageFont.truetype(font_path or "arial.ttf", 42)
    text = "J-xD"
    box = draw.textbbox((0, 0), text, font=font)
    text_width = box[2] - box[0]
    text_height = box[3] - box[1]
    draw.text(
        ((SIZE - text_width) / 2, (SIZE - text_height) / 2 - 5),
        text,
        font=font,
        fill=WHITE,
        stroke_width=1,
        stroke_fill=CYAN,
    )

    logo = canvas.convert("RGB")
    logo.save("logo.png", optimize=True)
    sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    logo.save("jarvisxd.ico", sizes=sizes, optimize=True)


if __name__ == "__main__":
    make_icon()
