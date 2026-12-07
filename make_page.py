"""
Makes the product pages shown during recording, plus their AOIs.

    python make_page.py

Output:
    stimuli/product_page_1.png ... _3.png   each exactly one screen (SCREEN_W_PX x SCREEN_H_PX)
    aois.json                               one AOI per page element, in screen pixels

Each page is an original, fictional shop page with the same clean, standard
product-page layout: image gallery on the left; title, rating, price, colour,
storage, a scarcity label directly above the Add to Cart button, and delivery
info on the right. The three pages differ in product, values and the wording of
the scarcity label (see PRODUCTS).

AOIs are kept at least 2 x AOI_MARGIN_DEG apart, except the scarcity label and
the Add to Cart button, which sit close together on purpose. Their AOIs overlap
after the margin is added; add_to_cart is listed first in aois.json, so a
fixation in the overlap counts as the button (the conservative choice for the
label).

Set the screen resolution in config.py before running this.
"""
import json
import math
import os

from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont

import config as C

W, H = C.SCREEN_W_PX, C.SCREEN_H_PX

# One dict per page. Values are fictional. "label" is the scarcity label text.
PRODUCTS = [
    {"file": "product_page_1.png", "image": "duo", "category": "Phones",
     "name": "Aurora Duo", "subtitle": "Dual-screen 5G smartphone, 256 GB",
     "rating": 4.6, "reviews": "1,284", "price": "€1,999", "monthly": "€83.29",
     "colours": [("Night Graphite", (55, 58, 66)), ("Glacier White", (232, 232, 228)),
                 ("Fjord Blue", (120, 140, 170))],
     "storage": [("256 GB", "€1,999"), ("512 GB", "€2,199"), ("1 TB", "€2,599")],
     "label": "Only 2 left in stock – hurry up!",
     "delivery": "Free delivery in 2–4 days  ·  Free 30-day returns"},
    {"file": "product_page_2.png", "image": "phone", "category": "Phones",
     "name": "Aurora Pro", "subtitle": "6.9-inch 5G smartphone, 128 GB",
     "rating": 4.4, "reviews": "2,671", "price": "€1,299", "monthly": "€54.13",
     "colours": [("Desert Titanium", (196, 170, 140)), ("Black Titanium", (50, 50, 52)),
                 ("Natural Titanium", (180, 180, 175))],
     "storage": [("128 GB", "€1,299"), ("256 GB", "€1,429"), ("512 GB", "€1,679")],
     "label": "Hurry! Just 3 items left",
     "delivery": "Free delivery in 1–3 days  ·  Free 30-day returns"},
    {"file": "product_page_3.png", "image": "tablet", "category": "Tablets",
     "name": "Aurora Tab", "subtitle": "11-inch Wi-Fi tablet, 128 GB",
     "rating": 4.8, "reviews": "512", "price": "€799", "monthly": "€33.29",
     "colours": [("Space Grey", (90, 92, 98)), ("Silver", (215, 216, 218)),
                 ("Sky Blue", (150, 185, 215))],
     "storage": [("128 GB", "€799"), ("256 GB", "€929"), ("512 GB", "€1,149")],
     "label": "Almost sold out: last one in stock!",
     "delivery": "Free delivery in 2–5 days  ·  Free 14-day returns"},
]


def s(v):
    """Scale a size designed for 2256 x 1504 to the configured screen."""
    return int(round(v * min(W / 2256, H / 1504)))


X0, X1 = s(150), W - s(150)                     # page margins
LX1 = s(1130)                                   # left column (gallery) ends here
RX0 = s(1260)                                   # right column (buy box) starts here

INK = (29, 29, 31)
GREY = (110, 110, 115)
LIGHT = (245, 245, 247)
LINE = (210, 210, 215)
BLUE = (0, 102, 204)
STAR = (255, 165, 0)
RED = (196, 30, 30)
RED_BG = (253, 236, 234)
GREEN = (20, 130, 60)

_fonts = {}


def font(size, bold=False):
    key = (size, bold)
    if key not in _fonts:
        path = font_manager.findfont(font_manager.FontProperties(
            family="DejaVu Sans", weight="bold" if bold else "normal"))
        _fonts[key] = ImageFont.truetype(path, s(size))
    return _fonts[key]


def draw_phone(d, cx, top, h, colour=(60, 64, 72), open_=True):
    """A simple dual-screen phone drawing (two panels joined by a hinge)."""
    pw = int(h * 0.48)
    if open_:
        left = (cx - pw - 6, top, cx - 6, top + h)
        right = (cx + 6, top, cx + pw + 6, top + h)
        for box in (left, right):
            d.rounded_rectangle(box, int(pw * 0.12), fill=colour)
            inset = int(pw * 0.06)
            d.rounded_rectangle((box[0] + inset, box[1] + inset, box[2] - inset, box[3] - inset),
                                int(pw * 0.08), fill=(150, 185, 230))
        d.rectangle((cx - 6, top + 20, cx + 6, top + h - 20), fill=(40, 40, 44))
        d.ellipse((right[0] + pw // 2 - 8, top + 18, right[0] + pw // 2 + 8, top + 34), fill=(25, 25, 28))
    else:
        d.rounded_rectangle((cx - pw // 2, top, cx + pw // 2, top + h), int(pw * 0.12), fill=colour)
        inset = int(pw * 0.06)
        d.rounded_rectangle((cx - pw // 2 + inset, top + inset, cx + pw // 2 - inset, top + h - inset),
                            int(pw * 0.08), fill=(150, 185, 230))


def draw_tablet(d, cx, top, h, colour=(90, 92, 98)):
    tw = int(h * 0.72)
    d.rounded_rectangle((cx - tw // 2, top, cx + tw // 2, top + h), int(tw * 0.07), fill=colour)
    inset = int(tw * 0.05)
    d.rounded_rectangle((cx - tw // 2 + inset, top + inset, cx + tw // 2 - inset, top + h - inset),
                        int(tw * 0.04), fill=(150, 185, 230))
    d.ellipse((cx - 6, top + inset // 2 - 6, cx + 6, top + inset // 2 + 6), fill=(25, 25, 28))


def draw_product(d, kind, cx, top, h, colour):
    if kind == "duo":
        draw_phone(d, cx, top, h, colour=colour, open_=True)
    elif kind == "phone":
        draw_phone(d, cx, top, h, colour=colour, open_=False)
    else:
        draw_tablet(d, cx, top, h, colour=colour)


def star(d, cx, cy, r, fill):
    pts = []
    for k in range(10):
        ang = -math.pi / 2 + k * math.pi / 5
        rr = r if k % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    d.polygon(pts, fill=fill)


def make_page(p):
    page = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(page)
    aois = []

    def aoi(name, x0, y0, x1, y1):
        aois.append({"name": name, "x": int(x0), "y": int(y0), "w": int(x1 - x0), "h": int(y1 - y0)})

    # ------------------------------------------------------------ nav bar
    nav_h = s(90)
    d.rectangle((0, 0, W, nav_h), fill=LIGHT)
    d.line((0, nav_h, W, nav_h), fill=LINE, width=2)
    d.text((X0, nav_h // 2), "SAMPLE STORE", font=font(32, True), fill=INK, anchor="lm")
    x = X1
    for item in reversed(["Phones", "Tablets", "Watches", "Accessories", "Support", "Cart (0)"]):
        x -= d.textlength(item, font=font(26))
        d.text((x, nav_h // 2), item, font=font(26), fill=GREY, anchor="lm")
        x -= s(50)
    aoi("nav", X0, 0, X1, nav_h)

    # breadcrumb (not an AOI, too close to the nav)
    d.text((X0, s(118)), f"Home  ›  {p['category']}  ›  {p['name']}", font=font(22), fill=GREY)

    # ------------------------------------------------------------ gallery (left)
    top, bot = s(200), s(1440)
    tw = s(130)                                     # thumbnails
    for k in range(4):
        ty = top + k * (tw + s(24))
        d.rounded_rectangle((X0, ty, X0 + tw, ty + tw), s(16), fill=LIGHT,
                            outline=BLUE if k == 0 else LINE, width=4 if k == 0 else 2)
        col = p["colours"][min(k, 3) - 1][1] if k >= 2 else p["colours"][0][1]
        draw_product(d, p["image"], X0 + tw // 2, ty + s(22), s(86), col)
    mx0 = X0 + tw + s(30)
    d.rounded_rectangle((mx0, top, LX1, bot), s(30), fill=LIGHT)
    img_h = s(760)
    draw_product(d, p["image"], (mx0 + LX1) // 2, (top + bot - img_h) // 2, img_h, p["colours"][0][1])
    aoi("gallery", X0, top, LX1, bot)

    # ------------------------------------------------------------ buy box (right)
    cw = X1 - RX0

    # title + rating
    y = s(200)
    d.text((RX0, y), p["name"], font=font(68, True), fill=INK)
    d.text((RX0, y + s(95)), p["subtitle"], font=font(30), fill=GREY)
    sy = y + s(170)
    for k in range(5):
        star(d, RX0 + s(18) + k * s(42), sy, s(17), STAR if k + 0.75 <= p["rating"] else (255, 210, 140))
    d.text((RX0 + s(230), sy), f"{p['rating']}  ({p['reviews']} reviews)", font=font(26), fill=BLUE, anchor="lm")
    aoi("title_rating", RX0, y, X1, sy + s(25))

    # price
    y = s(485)
    d.text((RX0, y), p["price"], font=font(72, True), fill=INK)
    d.text((RX0, y + s(98)), f"or {p['monthly']}/month for 24 months, 0% APR", font=font(28), fill=GREY)
    aoi("price", RX0, y, X1, y + s(140))

    # colour
    y = s(715)
    d.text((RX0, y), "Colour: ", font=font(28, True), fill=INK)
    d.text((RX0 + d.textlength("Colour: ", font=font(28, True)), y), p["colours"][0][0],
           font=font(28), fill=INK)
    sw = s(70)
    for k, (_, col) in enumerate(p["colours"]):
        bx = RX0 + k * (sw + s(30))
        by = y + s(55)
        if k == 0:
            d.ellipse((bx - 7, by - 7, bx + sw + 7, by + sw + 7), outline=BLUE, width=4)
        d.ellipse((bx, by, bx + sw, by + sw), fill=col, outline=LINE, width=2)
    aoi("colour", RX0, y, X1, y + s(55) + sw)

    # storage
    y = s(930)
    d.text((RX0, y), "Storage", font=font(28, True), fill=INK)
    chip_w, chip_h = (cw - 2 * s(24)) // 3, s(80)
    for k, (gb, pr) in enumerate(p["storage"]):
        bx = RX0 + k * (chip_w + s(24))
        by = y + s(50)
        d.rounded_rectangle((bx, by, bx + chip_w, by + chip_h), s(16), fill="white",
                            outline=BLUE if k == 0 else LINE, width=4 if k == 0 else 2)
        d.text((bx + chip_w // 2, by + chip_h // 2 - s(13)), gb, font=font(26, True), fill=INK, anchor="mm")
        d.text((bx + chip_w // 2, by + chip_h // 2 + s(18)), pr, font=font(20), fill=GREY, anchor="mm")
    aoi("storage", RX0, y, X1, y + s(50) + chip_h)

    # scarcity label, directly above the button
    y = s(1150)
    label = p["label"]
    f = font(30, True)
    lw = int(d.textlength(label, font=f)) + s(100)
    lh = s(58)
    d.rounded_rectangle((RX0, y, RX0 + lw, y + lh), lh // 2, fill=RED_BG, outline=RED, width=2)
    d.ellipse((RX0 + s(26), y + lh // 2 - s(9), RX0 + s(44), y + lh // 2 + s(9)), fill=RED)
    d.text((RX0 + s(64), y + lh // 2), label, font=f, fill=RED, anchor="lm")
    scarcity_box = (RX0, y, RX0 + lw, y + lh)

    # Add to Cart
    y = scarcity_box[3] + s(22)
    bh = s(110)
    d.rounded_rectangle((RX0, y, X1, y + bh), bh // 2, fill=BLUE)
    d.text(((RX0 + X1) // 2, y + bh // 2), "Add to Cart", font=font(42, True), fill="white", anchor="mm")
    aoi("add_to_cart", RX0, y, X1, y + bh)       # listed before the label: wins the overlap
    aoi("scarcity_label", *scarcity_box)

    # delivery
    y = y + bh + s(90)
    d.text((RX0, y), "✓", font=font(26, True), fill=GREEN)
    d.text((RX0 + s(36), y), p["delivery"], font=font(26), fill=GREY)
    aoi("delivery", RX0, y, X1, y + s(34))

    return page, aois


def check_gaps(aois):
    """Warn when AOIs (other than label/button) overlap after the margin is added."""
    ppd = W / (2 * math.degrees(math.atan((C.SCREEN_W_CM / 2) / C.VIEW_DISTANCE_CM)))
    m = C.AOI_MARGIN_DEG * ppd
    allowed = {frozenset(("scarcity_label", "add_to_cart"))}
    for i, a in enumerate(aois):
        for b in aois[i + 1:]:
            if frozenset((a["name"], b["name"])) in allowed:
                continue
            ox = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"]) + 2 * m
            oy = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"]) + 2 * m
            if ox > 0 and oy > 0:
                print(f"  note: AOIs {a['name']} and {b['name']} overlap by {min(ox, oy):.0f} px after the margin")


def main():
    os.makedirs(C.STIMULI_DIR, exist_ok=True)
    all_aois = {}
    for p in PRODUCTS:
        page, aois = make_page(p)
        page.save(os.path.join(C.STIMULI_DIR, p["file"]))
        all_aois[p["file"]] = aois
        print(f"Saved {C.STIMULI_DIR}/{p['file']} ({page.width} x {page.height} px, {len(aois)} AOIs): "
              f"{p['name']}, label \"{p['label']}\"")
        check_gaps(aois)
    with open(C.AOI_FILE, "w") as f:
        json.dump(all_aois, f, indent=2)
    print(f"Saved {C.AOI_FILE}. Each page is shown for {C.VIEW_S:.0f} s.")


if __name__ == "__main__":
    main()
