"""Grave Crown's HUD as pixel art (the user, 2026-12-15: "the UI can be pixel art too"; the fills didn't fit their frames).

    python Projects/GraveCrown/Tools/pixel_ui_generator.py

Writes res/UI/GraveCrownPixel/: the bar frames drawn pixel by pixel (their channel is exactly where the fill goes, the
numbers written into hud_style.json from the drawing itself), the fill (a ramp of light and shade), the slot frame, the
lock-on mark and the menu panel; the emblem and the icons brought down from the painted ones in res/UI/GraveCrown/
(averaged into big pixels, a small palette, hard alpha, a one pixel dark outline). Every picture is drawn SCALE times
bigger on the screen with hard pixels (the engine's HUD style "pixel_art"), the same size as the game's own pixels.
"""
import json
import os

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "res", "UI", "GraveCrown")
OUT = os.path.join(ROOT, "res", "UI", "GraveCrownPixel")
SCALE = 3  # screen pixels per pixel of the art (the game's pixel_size)

# The palette: iron in four steps, an outline darker than any of them, the king's violet fire, a little old gold
CLEAR = (0, 0, 0, 0)
INK = (12, 9, 15, 255)
IRON_0 = (30, 25, 36, 255)
IRON_1 = (52, 45, 60, 255)
IRON_2 = (84, 75, 96, 255)
IRON_3 = (128, 118, 142, 255)
GLINT = (178, 168, 192, 255)
VIOLET_0 = (58, 22, 92, 255)
VIOLET_1 = (112, 48, 176, 255)
VIOLET_2 = (176, 112, 255, 255)
VIOLET_3 = (232, 212, 255, 255)
GOLD_0 = (92, 64, 30, 255)
GOLD_1 = (158, 120, 62, 255)
GOLD_2 = (214, 182, 112, 255)


def canvas(width, height):
    return Image.new("RGBA", (width, height), CLEAR)


def put(image, x, y, color):
    if 0 <= x < image.width and 0 <= y < image.height:
        image.putpixel((x, y), color)


def hline(image, x0, x1, y, color):
    for x in range(x0, x1 + 1):
        put(image, x, y, color)


def vline(image, x, y0, y1, color):
    for y in range(y0, y1 + 1):
        put(image, x, y, color)


# ========== The bars ==========

def rails(image, x0, x1, top, channel_top, channel_bottom, bottom):
    """The iron rails above and below the channel: ink outside, a glint on the upper edge, darker below"""
    hline(image, x0, x1, top, INK)
    for y in range(top + 1, channel_top - 1):
        hline(image, x0, x1, y, IRON_2 if y == top + 1 else IRON_1)
    hline(image, x0, x1, channel_top - 1, INK)
    hline(image, x0, x1, channel_bottom + 1, INK)
    for y in range(channel_bottom + 2, bottom):
        hline(image, x0, x1, y, IRON_1 if y == channel_bottom + 2 else IRON_0)
    hline(image, x0, x1, bottom, INK)


def gem(image, cx, cy, radius, colors):
    """A cut gem in an iron socket: a diamond of the dark violet, lit from the top left"""
    dark, mid, light, shine = colors
    for dy in range(-radius - 1, radius + 2):
        for dx in range(-radius - 1, radius + 2):
            d = abs(dx) + abs(dy)
            if d == radius + 1:
                put(image, cx + dx, cy + dy, INK)
            elif d <= radius:
                color = mid
                if dx + dy <= -1:
                    color = light
                if dx + dy >= 2:
                    color = dark
                put(image, cx + dx, cy + dy, color)
    put(image, cx - 1, cy - 1, shine)


def spike(image, x, top, bottom, length):
    """The pointed end of a bar: an iron tip narrowing over 'length' pixels"""
    middle = (top + bottom) / 2.0
    for i in range(length):
        half = (bottom - top) / 2.0 * (1.0 - i / float(length))
        y0, y1 = int(round(middle - half)), int(round(middle + half))
        vline(image, x + i, y0, y1, IRON_1)
        put(image, x + i, y0, INK)
        put(image, x + i, y1, INK)
        if y1 - y0 >= 3:
            put(image, x + i, y0 + 1, IRON_3)
    put(image, x + length, int(middle), INK)


def bar_frame(height, channel_top, channel_bottom, cap_left, cap_right, middle, gem_colors, crown=False):
    """A bar frame: [cap_left | middle (stretched) | cap_right]; the channel rows are clear inside the middle"""
    width = cap_left + middle + cap_right
    image = canvas(width, height)
    top, bottom = channel_top - 3, channel_bottom + 3
    rails(image, cap_left - 2, cap_left + middle + 1, top, channel_top, channel_bottom, bottom)
    # The left end: a socket of iron round a gem, its rails running into it
    socket_right = cap_left - 1
    for x in range(1, socket_right + 1):
        for y in range(top, bottom + 1):
            put(image, x, y, IRON_1 if (y - top) > (bottom - top) // 2 else IRON_2)
        put(image, x, top, INK)
        put(image, x, bottom, INK)
    vline(image, 0, top, bottom, INK)
    vline(image, socket_right, channel_top, channel_bottom, INK)
    gem_radius = max((bottom - top) // 2 - 1, 2)
    gem(image, cap_left // 2, (top + bottom) // 2, gem_radius, gem_colors)
    if crown:
        # three spikes of a crown over the socket
        base = top - 1
        for i, cx in enumerate((cap_left // 2 - 4, cap_left // 2, cap_left // 2 + 4)):
            tall = 3 if i == 1 else 2
            for k in range(tall):
                put(image, cx, base - k, GOLD_1 if k < tall - 1 else GOLD_2)
                put(image, cx - 1, base - k, INK)
                put(image, cx + 1, base - k, INK)
            put(image, cx, base - tall, INK)
        hline(image, cap_left // 2 - 5, cap_left // 2 + 5, base + 1, GOLD_0)
    # The right end: an iron spike
    spike(image, cap_left + middle, top, bottom, cap_right - 1)
    # The channel itself stays clear (the engine draws its dark ground and the fill there)
    for y in range(channel_top, channel_bottom + 1):
        for x in range(cap_left, cap_left + middle):
            put(image, x, y, CLEAR)
    inner = [cap_left, channel_top, cap_right, height - channel_bottom - 1]
    return image, inner


def fill_ramp():
    """The fill: one column of light and shade, tinted by the bar's color (light on top, a dark lip at the bottom)"""
    values = [255, 214, 186, 160, 112]
    image = canvas(1, len(values))
    for y, v in enumerate(values):
        image.putpixel((0, y), (v, v, v, 255))
    return image


# ========== Frames and marks ==========

def slot_frame(size=28):
    image = canvas(size, size)
    for i in range(size):
        for j in range(size):
            edge = min(i, j, size - 1 - i, size - 1 - j)
            if edge == 0:
                color = INK
            elif edge == 1:
                color = IRON_3 if (i < size // 2 and j < size // 2) else IRON_1
            elif edge == 2:
                color = IRON_2 if (i + j) < size else IRON_0
            elif edge == 3:
                color = INK
            else:
                color = (14, 11, 18, 210)
            image.putpixel((i, j), color)
    # gold rivets in the corners
    for cx, cy in ((2, 2), (size - 3, 2), (2, size - 3), (size - 3, size - 3)):
        put(image, cx, cy, GOLD_2)
    return image


def lock_on(size=11):
    image = canvas(size, size)
    c = size // 2
    for d in range(c - 1):
        for (dx, dy) in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            pass
    # a diamond ring with a bright middle
    for dy in range(-c, c + 1):
        for dx in range(-c, c + 1):
            d = abs(dx) + abs(dy)
            if d == c:
                put(image, c + dx, c + dy, INK)
            elif d == c - 1:
                put(image, c + dx, c + dy, VIOLET_3 if dy < 0 else VIOLET_2)
    put(image, c, c, VIOLET_3)
    return image


def menu_panel(size=32, border=8):
    image = canvas(size, size)
    for i in range(size):
        for j in range(size):
            edge = min(i, j, size - 1 - i, size - 1 - j)
            if edge == 0:
                color = INK
            elif edge == 1:
                color = IRON_2 if j < size // 2 else IRON_1
            elif edge == 2:
                color = IRON_1
            elif edge == 3:
                color = INK
            elif edge == 4:
                color = GOLD_0
            elif edge == 5:
                color = INK
            else:
                color = (16, 12, 20, 236)
            image.putpixel((i, j), color)
    for cx, cy in ((2, 2), (size - 3, 2), (2, size - 3), (size - 3, size - 3)):
        put(image, cx, cy, GOLD_2)
    return image, border


# ========== Painted pictures brought down to pixels ==========

def nearest_color(color, palette):
    best, best_d = palette[0], 1e9
    for p in palette:
        d = sum((a - b) ** 2 for a, b in zip(color[:3], p[:3]))
        if d < best_d:
            best, best_d = p, d
    return best


def pixelize(name, size, colors):
    """A painted picture averaged into size x size big pixels, brought to a few colors, hard alpha, an ink outline"""
    source = Image.open(os.path.join(SOURCE, name)).convert("RGBA")
    small = source.resize((size, size), Image.BOX)
    palette = list(colors)
    image = canvas(size, size)
    for y in range(size):
        for x in range(size):
            r, g, b, a = small.getpixel((x, y))
            if a < 110:
                continue
            # (the average of a part covered only in part is darker: undo it)
            scale = 255.0 / max(a, 1)
            c = (min(int(r * scale), 255), min(int(g * scale), 255), min(int(b * scale), 255))
            image.putpixel((x, y), nearest_color(c, palette))
    # the outline: a clear pixel touching a solid one becomes ink
    outlined = image.copy()
    for y in range(size):
        for x in range(size):
            if image.getpixel((x, y))[3] == 0:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < size and 0 <= ny < size and image.getpixel((nx, ny))[3] > 0:
                        outlined.putpixel((x, y), INK)
                        break
    return outlined


PICTURE_COLORS = [INK, IRON_0, IRON_1, IRON_2, IRON_3, GLINT, VIOLET_0, VIOLET_1, VIOLET_2, VIOLET_3, GOLD_0, GOLD_1,
                  GOLD_2, (120, 28, 34, 255), (186, 52, 52, 255), (236, 226, 214, 255)]


def save(image, name):
    image.save(os.path.join(OUT, name))


def lift_icon(image, from_color, to_color, radius):
    """The icon inside a dark disc (pixels of 'from_color' within 'radius' of the middle) lifted to 'to_color': the
    empty crown emblem read as a black disc until the wrath filled it (visual review 2026-12-15 P2)"""
    size = image.width
    middle = (size - 1) * 0.5
    for y in range(size):
        for x in range(size):
            if ((x - middle) ** 2 + (y - middle) ** 2) ** 0.5 < radius and image.getpixel((x, y))[:3] == from_color:
                image.putpixel((x, y), to_color + (255,))
    return image


# All bars share the left edge and the socket width (the gems stand one under another), 2 art pixels apart
def main():
    os.makedirs(OUT, exist_ok=True)
    violet = (VIOLET_0, VIOLET_1, VIOLET_2, VIOLET_3)
    red = ((70, 12, 18, 255), (140, 26, 34, 255), (214, 70, 64, 255), (255, 200, 190, 255))
    gold = (GOLD_0, GOLD_1, GOLD_2, (255, 240, 200, 255))

    health, health_inner = bar_frame(16, 6, 10, 20, 8, 8, red)
    stamina, stamina_inner = bar_frame(12, 5, 7, 20, 6, 8, gold)
    wrath, wrath_inner = bar_frame(12, 5, 7, 20, 6, 8, violet)
    boss, boss_inner = bar_frame(16, 6, 10, 20, 8, 8, red)
    save(health, "health_frame.png")
    save(stamina, "stamina_frame.png")
    save(wrath, "wrath_frame.png")
    save(boss, "boss_frame.png")
    save(fill_ramp(), "bar_fill.png")
    save(slot_frame(), "slot_frame.png")
    save(lock_on(), "lock_on.png")
    panel, panel_border = menu_panel()
    save(panel, "menu_panel.png")
    save(lift_icon(pixelize("emblem.png", 32, PICTURE_COLORS), (30, 25, 36), (70, 62, 82), 11.5), "emblem.png")
    save(pixelize("emblem_lit.png", 32, PICTURE_COLORS), "emblem_lit.png")
    for icon in ("icon_vial.png", "icon_court.png", "icon_ash.png"):
        save(pixelize(icon, 24, PICTURE_COLORS), icon)

    def bar(file, image, inner, offset):
        return {"frame": "@game/UI/GraveCrownPixel/" + file, "cap_left": inner[0], "cap_right": inner[2],
                "inner": inner, "height": image.height * SCALE, "offset": offset}

    style = json.load(open(os.path.join(SOURCE, "hud_style.json"), encoding="utf-8"))
    style.update({
        "pixel_art": True, "pixel_scale": SCALE,
        "health": bar("health_frame.png", health, health_inner, [120, 18]),
        "stamina": bar("stamina_frame.png", stamina, stamina_inner, [120, 72]),
        "wrath": bar("wrath_frame.png", wrath, wrath_inner, [120, 114]),
        "boss": bar("boss_frame.png", boss, boss_inner, [0, 0]),
        "fill": "@game/UI/GraveCrownPixel/bar_fill.png",
        "emblem": "@game/UI/GraveCrownPixel/emblem.png", "emblem_lit": "@game/UI/GraveCrownPixel/emblem_lit.png",
        "emblem_size": [32 * SCALE, 32 * SCALE], "emblem_offset": [18, 24],
        "slot_frame": "@game/UI/GraveCrownPixel/slot_frame.png", "slot_size": [28 * SCALE, 28 * SCALE],
        "flask_icon": "@game/UI/GraveCrownPixel/icon_vial.png",
        "summon_icon": "@game/UI/GraveCrownPixel/icon_court.png",
        "currency_icon": "@game/UI/GraveCrownPixel/icon_ash.png", "icon_height": 24 * SCALE,
        "lock_on_mark": "@game/UI/GraveCrownPixel/lock_on.png", "lock_on_size": 11 * SCALE,
        "menu_panel": "@game/UI/GraveCrownPixel/menu_panel.png", "menu_panel_border": panel_border,
        # (brighter colors: the fill picture's ramp darkens them)
        "health_color": [0.78, 0.12, 0.14], "stamina_color": [0.78, 0.7, 0.46], "wrath_color": [0.7, 0.38, 1.0],
        # Pixel fonts (SIL OFL 1.1, Sarah Cadigan-Fried, Google Fonts): Jersey 10 for the text, the blackletter
        # Jacquard 12 for titles (a boss's name, death and victory) - crisp at whole multiples of their pixels instead
        # of a smooth serif on a pixel-art HUD (visual review 2026-12-15 P1)
        "font": "@game/UI/Fonts/Jersey10-Regular.ttf", "font_pixels_per_em": 18.6667,
        "title_font": "@game/UI/Fonts/Jacquard12-Regular.ttf", "title_font_pixels_per_em": 21.0, "title_spacing": 0.04,
        "font_min_pixel_size": 1, "title_font_min_pixel_size": 2,
        # lessons in one size, one pixel of the font per screen pixel (visual review R2: two sizes, too big)
        "hint_height": 20,
    })
    json.dump(style, open(os.path.join(OUT, "hud_style.json"), "w", encoding="utf-8"), indent=2)
    print("written", OUT)


if __name__ == "__main__":
    main()
