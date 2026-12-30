import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


BG = "#070B14"
CYAN = "#06B6D4"
CYAN_LIGHT = "#38BDF8"
WHITE = "#F8FAFC"
SIZE = 256


def _font(size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def make_icon() -> None:
    canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    glow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    glow_draw.rounded_rectangle(
        (14, 14, 242, 242), radius=62, fill=(6, 182, 212, 70)
    )
    glow = glow.filter(ImageFilter.GaussianBlur(13))
    canvas.alpha_composite(glow)

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(
        (18, 18, 238, 238), radius=58, fill=BG, outline=CYAN, width=5
    )
    draw.ellipse((40, 40, 216, 216), outline=(56, 189, 248, 110), width=3)
    draw.ellipse((54, 54, 202, 202), outline=CYAN, width=7)
    draw.ellipse((70, 70, 186, 186), outline=(56, 189, 248, 170), width=3)
    draw.ellipse((82, 82, 174, 174), fill=(6, 182, 212, 42), outline=CYAN_LIGHT, width=5)

    cx = cy = SIZE / 2
    for angle in range(0, 360, 45):
        radians = math.radians(angle)
        draw.line(
            (
                cx + 79 * math.cos(radians),
                cy + 79 * math.sin(radians),
                cx + 94 * math.cos(radians),
                cy + 94 * math.sin(radians),
            ),
            fill=CYAN_LIGHT,
            width=5,
        )

    font = _font(42)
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
