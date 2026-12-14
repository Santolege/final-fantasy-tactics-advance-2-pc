import math
import os
import shutil
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ASSETS_DIR = r"D:\AI\ffta2-pc\assets"
HD_DIR = r"D:\AI\ffta2-pc\hd_textures"
os.makedirs(ASSETS_DIR, exist_ok=True)
os.makedirs(HD_DIR, exist_ok=True)

FONT_CINZEL = r"C:\Windows\Fonts\Cinzel-Black.ttf"
FONT_PALAB = r"C:\Windows\Fonts\palab.ttf"
FONT_CONSTANB = r"C:\Windows\Fonts\constanb.ttf"


def make_metallic_text_layer(size, text, font, pos, top_col, mid_col, bot_col, stroke_col=(28, 18, 8, 255), stroke_w=4, glow_col=None):
    w, h = size
    # Render mask
    mask_img = Image.new("L", (w, h), 0)
    mdraw = ImageDraw.Draw(mask_img)
    mdraw.text(pos, text, font=font, fill=255, anchor="mm")

    # Bounding box for vertical metallic gradient
    bbox = mask_img.getbbox()
    if not bbox:
        return Image.new("RGBA", (w, h), (0, 0, 0, 0))
    x0, y0, x1, y1 = bbox
    th = max(1, y1 - y0)

    grad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grad)
    for y in range(y0, y1 + 1):
        t = (y - y0) / th
        if t < 0.45:
            u = t / 0.45
            c = tuple(int(top_col[i] * (1 - u) + mid_col[i] * u) for i in range(3)) + (255,)
        else:
            u = (t - 0.45) / 0.55
            c = tuple(int(mid_col[i] * (1 - u) + bot_col[i] * u) for i in range(3)) + (255,)
        gdraw.line([(x0, y), (x1, y)], fill=c)

    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    # Optional outer glow
    if glow_col:
        glow = Image.new("RGBA", (w, h), glow_col)
        glow_mask = mask_img.filter(ImageFilter.GaussianBlur(10))
        out.paste(glow, (0, 0), glow_mask)

    # Drop shadow
    shadow = Image.new("RGBA", (w, h), (6, 8, 18, 220))
    shadow_mask = mask_img.filter(ImageFilter.GaussianBlur(4))
    out.paste(shadow, (4, 6), shadow_mask)

    # Stroke outline
    if stroke_w > 0:
        stroke_img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(stroke_img)
        sdraw.text(pos, text, font=font, fill=stroke_col, anchor="mm", stroke_width=stroke_w, stroke_fill=stroke_col)
        out = Image.alpha_composite(out, stroke_img)

    # Composite gradient fill through mask
    fill_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fill_layer.paste(grad, (0, 0), mask_img)
    out = Image.alpha_composite(out, fill_layer)

    # Specular highlight line near top
    hi_mask = Image.new("L", (w, h), 0)
    hdraw = ImageDraw.Draw(hi_mask)
    hdraw.text((pos[0], pos[1] - 1), text, font=font, fill=90, anchor="mm")
    hi_layer = Image.new("RGBA", (w, h), (255, 252, 230, 120))
    hi_cut = Image.new("L", (w, h), 0)
    cdraw = ImageDraw.Draw(hi_cut)
    cdraw.rectangle([x0, y0, x1, y0 + int(th * 0.32)], fill=255)
    # intersect
    hi_final = Image.composite(hi_mask, Image.new("L", (w, h), 0), hi_cut)
    out.paste(hi_layer, (0, 0), hi_final)
    return out


def draw_crystal_crest(img, cx, cy, scale=1.0):
    w, h = img.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    # Soft magical cyan-gold aura behind crest
    aura = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ad = ImageDraw.Draw(aura)
    for r, col in [
        (int(175 * scale), (20, 95, 165, 55)),
        (int(125 * scale), (50, 175, 225, 85)),
        (int(80 * scale), (255, 215, 110, 95)),
    ]:
        ad.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    aura = aura.filter(ImageFilter.GaussianBlur(int(24 * scale)))
    img.alpha_composite(aura)

    # Ornate compass / grimoire ring
    r_outer = int(148 * scale)
    r_inner = int(128 * scale)
    d.ellipse([cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer], outline=(228, 185, 88, 220), width=max(2, int(4 * scale)))
    d.ellipse([cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner], outline=(120, 210, 245, 180), width=max(1, int(2 * scale)))

    # 8-point star rays
    for i in range(8):
        ang = math.radians(i * 45)
        length = (165 if i % 2 == 0 else 115) * scale
        half_w = (12 if i % 2 == 0 else 7) * scale
        px = cx + math.cos(ang) * length
        py = cy + math.sin(ang) * length
        perp = ang + math.pi / 2
        p1 = (cx + math.cos(perp) * half_w, cy + math.sin(perp) * half_w)
        p2 = (cx - math.cos(perp) * half_w, cy - math.sin(perp) * half_w)
        col = (242, 206, 112, 205) if i % 2 == 0 else (110, 205, 240, 175)
        d.polygon([p1, (px, py), p2], fill=col)

    # Stylized Grimoire / Open Book wings
    bw = int(112 * scale)
    bh = int(68 * scale)
    left_page = [(cx, cy + int(18 * scale)), (cx - bw, cy + int(42 * scale)), (cx - int(bw * 0.88), cy - bh), (cx, cy - int(32 * scale))]
    right_page = [(cx, cy + int(18 * scale)), (cx + bw, cy + int(42 * scale)), (cx + int(bw * 0.88), cy - bh), (cx, cy - int(32 * scale))]
    d.polygon(left_page, fill=(32, 52, 92, 215), outline=(235, 194, 98, 245))
    d.polygon(right_page, fill=(24, 42, 78, 215), outline=(235, 194, 98, 245))

    # Central Crystal Sword
    sw_top = (cx, cy - int(170 * scale))
    sw_left = (cx - int(22 * scale), cy - int(18 * scale))
    sw_right = (cx + int(22 * scale), cy - int(18 * scale))
    sw_bot = (cx, cy + int(130 * scale))
    # Left facet (bright ice-blue)
    d.polygon([sw_top, sw_left, sw_bot, (cx, cy)], fill=(155, 232, 255, 240))
    # Right facet (deep azure)
    d.polygon([sw_top, (cx, cy), sw_bot, sw_right], fill=(55, 145, 215, 240))
    # Gold crossguard
    cg_y = cy + int(58 * scale)
    d.polygon([
        (cx - int(54 * scale), cg_y - int(8 * scale)),
        (cx + int(54 * scale), cg_y - int(8 * scale)),
        (cx + int(42 * scale), cg_y + int(10 * scale)),
        (cx - int(42 * scale), cg_y + int(10 * scale)),
    ], fill=(245, 200, 92, 255), outline=(90, 58, 18, 255))
    # Pommel gem
    gr = int(12 * scale)
    d.ellipse([cx - gr, cy + int(118 * scale) - gr, cx + gr, cy + int(118 * scale) + gr], fill=(80, 235, 255, 255), outline=(245, 205, 100, 255), width=max(2, int(3 * scale)))

    img.alpha_composite(layer)


def generate_banner_logo():
    w, h = 1024, 512
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw_crystal_crest(img, w // 2, h // 2 - 14, scale=1.18)

    # Ornate horizontal divider rules
    rules = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rules)
    rd.line([(120, 234), (904, 234)], fill=(238, 198, 102, 220), width=3)
    rd.line([(180, 344), (844, 344)], fill=(120, 215, 250, 200), width=2)
    img.alpha_composite(rules)

    f_ff = ImageFont.truetype(FONT_CINZEL, 82)
    f_ta = ImageFont.truetype(FONT_CINZEL, 60)
    f_pc = ImageFont.truetype(FONT_CINZEL, 42)
    f_sub = ImageFont.truetype(FONT_PALAB, 22)

    t1 = make_metallic_text_layer(
        (w, h), "FINAL FANTASY", f_ff, (w // 2, 174),
        top_col=(255, 248, 210), mid_col=(242, 194, 84), bot_col=(168, 112, 28),
        stroke_col=(20, 14, 10, 255), stroke_w=5, glow_col=(255, 210, 95, 140)
    )
    t2 = make_metallic_text_layer(
        (w, h), "TACTICS ADVANCE 2", f_ta, (w // 2, 288),
        top_col=(255, 255, 255), mid_col=(218, 238, 255), bot_col=(128, 182, 235),
        stroke_col=(14, 22, 42, 255), stroke_w=4, glow_col=(85, 190, 255, 150)
    )

    # Sleek PC badge pill
    badge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bd = ImageDraw.Draw(badge)
    bx0, by0, bx1, by1 = w // 2 - 96, 366, w // 2 + 96, 428
    bd.rounded_rectangle([bx0, by0, bx1, by1], radius=18, fill=(14, 28, 56, 235), outline=(242, 198, 92, 255), width=3)
    img.alpha_composite(t1)
    img.alpha_composite(t2)
    img.alpha_composite(badge)

    t3 = make_metallic_text_layer(
        (w, h), "PC", f_pc, (w // 2, 397),
        top_col=(255, 250, 220), mid_col=(250, 205, 95), bot_col=(185, 125, 32),
        stroke_col=(12, 18, 34, 255), stroke_w=3, glow_col=(100, 220, 255, 120)
    )
    t4 = make_metallic_text_layer(
        (w, h), "GRIMOIRE OF THE RIFT  •  WINDOWS 11 NATIVE PORT", f_sub, (w // 2, 462),
        top_col=(235, 245, 255), mid_col=(185, 220, 248), bot_col=(135, 180, 225),
        stroke_col=(10, 14, 26, 255), stroke_w=2
    )
    img.alpha_composite(t3)
    img.alpha_composite(t4)

    out_path = os.path.join(ASSETS_DIR, "logo.png")
    img.save(out_path)
    shutil.copyfile(out_path, os.path.join(HD_DIR, "title_logo_hd.png"))
    print("Saved banner logo:", out_path)


def generate_app_icon():
    s = 1024
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Rounded square royal-navy gradient shield background
    bg = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bg)
    for y in range(48, s - 48):
        t = (y - 48) / (s - 96)
        r = int(12 + 18 * (1 - t))
        g = int(22 + 34 * (1 - t))
        b = int(52 + 64 * (1 - t))
        bd.line([(48, y), (s - 48, y)], fill=(r, g, b, 255))

    mask = Image.new("L", (s, s), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([48, 48, s - 48, s - 48], radius=180, fill=255)
    img.paste(bg, (0, 0), mask)

    # Gold outer & inner border
    d.rounded_rectangle([48, 48, s - 48, s - 48], radius=180, outline=(242, 198, 92, 255), width=22)
    d.rounded_rectangle([76, 76, s - 76, s - 76], radius=156, outline=(95, 195, 240, 180), width=6)

    # Crystal sword & grimoire crest centered
    draw_crystal_crest(img, s // 2, s // 2 - 45, scale=2.25)

    # Bold readable "FFTA2" + "PC" ribbon at bottom so it reads crisply even on taskbar!
    ribbon = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ribbon)
    rd.rounded_rectangle([120, 620, s - 120, 888], radius=42, fill=(10, 18, 40, 225), outline=(240, 196, 88, 255), width=10)
    img.alpha_composite(ribbon)

    f_big = ImageFont.truetype(FONT_CINZEL, 152)
    f_pc = ImageFont.truetype(FONT_CINZEL, 82)
    t_main = make_metallic_text_layer(
        (s, s), "FFTA2", f_big, (s // 2, 712),
        top_col=(255, 250, 215), mid_col=(246, 198, 86), bot_col=(170, 112, 24),
        stroke_col=(16, 10, 6, 255), stroke_w=10, glow_col=(255, 208, 90, 130)
    )
    t_pc = make_metallic_text_layer(
        (s, s), "PC", f_pc, (s // 2, 834),
        top_col=(245, 255, 255), mid_col=(145, 225, 255), bot_col=(65, 155, 225),
        stroke_col=(10, 18, 36, 255), stroke_w=7
    )
    img.alpha_composite(t_main)
    img.alpha_composite(t_pc)

    png_path = os.path.join(ASSETS_DIR, "icon.png")
    ico_path = os.path.join(ASSETS_DIR, "ffta2_pc.ico")
    img.save(png_path)
    img.save(ico_path, format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (24, 24), (16, 16)])
    print("Saved icon PNG & ICO:", png_path, ico_path)


if __name__ == "__main__":
    generate_banner_logo()
    generate_app_icon()
