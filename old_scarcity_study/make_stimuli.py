"""
Makes the product-page stimuli for the scarcity study, the AOI file and the A/B lists.

    python make_stimuli.py

Output:
    stimuli/p01_scarcity.png, stimuli/p01_neutral.png, ... (8 products x 2 versions)
    stimuli/practice.png
    aois.json     image, title, price, badge, button for every page
    lists.csv     list A / B: which version of each product a participant sees

The two versions of a product are identical except for the badge text:
    scarcity: "Only 2 left in stock"
    neutral:  "In stock, ready to ship"
Same badge size, colour and position, so only the meaning differs.

Want real product photos instead of drawings? Put them in product_photos/ named
p01.jpg ... p08.jpg (and practice.jpg) and run this script again.
"""
import csv
import json
import os

from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont

import config as C

W, H = C.SCREEN_W_PX, C.SCREEN_H_PX
SCARCITY_TEXT = "Only 2 left in stock"
NEUTRAL_TEXT = "In stock, ready to ship"

# Layout in screen pixels. Gaps between AOIs are >= 90 px (~1.5 deg) so they
# stay apart even after AOI_MARGIN_DEG is added on each side.
IMG = (120, 160, 900, 940)            # x0, y0, x1, y1
RX0, RX1 = 1020, 1800
TITLE = (RX0, 160, RX1, 260)
PRICE = (RX0, 350, RX1, 470)
BADGE = (RX0, 560, RX0 + 620, 660)
BUTTON = (RX0, 750, RX0 + 620, 870)

PRODUCTS = [
    ("p01", "Ceramic Coffee Mug", "19.90", "mug", (70, 110, 160)),
    ("p02", "Everyday Backpack 22 L", "69.00", "backpack", (90, 120, 80)),
    ("p03", "Wooden Desk Lamp", "54.90", "lamp", (190, 150, 90)),
    ("p04", "Wireless Headphones", "89.00", "headphones", (60, 60, 70)),
    ("p05", "Steel Water Bottle 0.75 L", "24.90", "bottle", (40, 140, 150)),
    ("p06", "Minimal Wristwatch", "79.00", "watch", (150, 100, 70)),
    ("p07", "Plant Pot with Saucer", "29.90", "plant", (180, 110, 90)),
    ("p08", "Organic Cotton T-Shirt", "34.90", "shirt", (200, 80, 80)),
]
PRACTICE = ("practice", "Scented Candle", "14.90", "candle", (200, 170, 120))


def font(size, bold=False):
    path = font_manager.findfont(font_manager.FontProperties(
        family="DejaVu Sans", weight="bold" if bold else "normal"))
    return ImageFont.truetype(path, size)


# ------------------------------------------------------------------ product drawings
def draw_product(kind, col, size=780):
    im = Image.new("RGB", (size, size), (238, 238, 236))
    d = ImageDraw.Draw(im)
    dark = tuple(max(0, c - 50) for c in col)
    if kind == "mug":
        d.rounded_rectangle((220, 230, 500, 590), 30, fill=col)
        d.ellipse((440, 320, 610, 500), outline=col, width=40)
        d.ellipse((220, 205, 500, 255), fill=dark)
    elif kind == "backpack":
        d.arc((300, 120, 480, 280), 180, 360, fill=dark, width=24)
        d.rounded_rectangle((200, 190, 580, 650), 70, fill=col)
        d.rounded_rectangle((260, 420, 520, 610), 30, fill=dark)
        d.line((300, 470, 480, 470), fill=col, width=8)
    elif kind == "lamp":
        d.ellipse((230, 600, 550, 660), fill=dark)
        d.line((390, 620, 330, 380), fill=dark, width=22)
        d.line((330, 380, 470, 230), fill=dark, width=22)
        d.polygon([(410, 150), (580, 150), (640, 330), (350, 330)], fill=col)
    elif kind == "headphones":
        d.arc((190, 140, 590, 560), 180, 360, fill=col, width=40)
        d.rounded_rectangle((160, 330, 280, 560), 40, fill=dark)
        d.rounded_rectangle((500, 330, 620, 560), 40, fill=dark)
    elif kind == "bottle":
        d.rounded_rectangle((300, 260, 480, 680), 60, fill=col)
        d.rectangle((340, 190, 440, 270), fill=col)
        d.rounded_rectangle((325, 120, 455, 200), 20, fill=dark)
    elif kind == "watch":
        d.rectangle((330, 90, 450, 690), fill=dark)
        d.ellipse((240, 240, 540, 540), fill=(230, 230, 230), outline=col, width=30)
        d.line((390, 390, 390, 300), fill=(40, 40, 40), width=10)
        d.line((390, 390, 460, 420), fill=(40, 40, 40), width=8)
    elif kind == "plant":
        for box in [(250, 160, 390, 400), (390, 150, 530, 390), (320, 100, 460, 360)]:
            d.ellipse(box, fill=(80, 150, 80))
        d.polygon([(250, 400), (530, 400), (490, 620), (290, 620)], fill=col)
        d.rounded_rectangle((230, 620, 550, 660), 15, fill=dark)
    elif kind == "shirt":
        d.polygon([(260, 170), (340, 140), (390, 190), (440, 140), (520, 170), (640, 280),
                   (570, 360), (520, 320), (520, 650), (260, 650), (260, 320), (210, 360),
                   (140, 280)], fill=col)
    elif kind == "candle":
        d.rounded_rectangle((280, 330, 500, 640), 30, fill=col)
        d.line((390, 330, 390, 290), fill=(50, 50, 50), width=6)
        d.ellipse((365, 200, 415, 295), fill=(250, 170, 50))
    return im


def product_image(pid, kind, col):
    for ext in (".jpg", ".jpeg", ".png"):
        path = os.path.join("product_photos", pid + ext)
        if os.path.exists(path):
            im = Image.open(path).convert("RGB")
            side = min(im.size)
            im = im.crop(((im.width - side) // 2, (im.height - side) // 2,
                          (im.width + side) // 2, (im.height + side) // 2))
            return im.resize((IMG[2] - IMG[0], IMG[3] - IMG[1]))
    return draw_product(kind, col, IMG[2] - IMG[0])


# ------------------------------------------------------------------ page
def make_page(product, badge_text):
    pid, title, price, kind, col = product
    page = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(page)
    d.rectangle((0, 0, W, 90), fill=(245, 245, 245))
    d.line((0, 90, W, 90), fill=(220, 220, 220), width=2)
    d.text((120, 45), "SAMPLE SHOP", font=font(34, True), fill=(40, 40, 40), anchor="lm")
    d.text((W - 120, 45), "Cart (0)", font=font(28), fill=(90, 90, 90), anchor="rm")

    page.paste(product_image(pid, kind, col), IMG[:2])

    d.text((TITLE[0], (TITLE[1] + TITLE[3]) // 2), title, font=font(52, True),
           fill=(30, 30, 30), anchor="lm")
    d.text((PRICE[0], (PRICE[1] + PRICE[3]) // 2), f"{price} EUR", font=font(80, True),
           fill=(30, 30, 30), anchor="lm")
    d.rounded_rectangle(BADGE, 18, fill=(255, 236, 200), outline=(230, 150, 40), width=3)
    cy = (BADGE[1] + BADGE[3]) // 2
    d.ellipse((BADGE[0] + 30, cy - 14, BADGE[0] + 58, cy + 14), fill=(230, 120, 20))
    d.text((BADGE[0] + 80, cy), badge_text, font=font(40, True), fill=(120, 60, 0), anchor="lm")
    d.rounded_rectangle(BUTTON, 18, fill=(30, 30, 30))
    d.text(((BUTTON[0] + BUTTON[2]) // 2, (BUTTON[1] + BUTTON[3]) // 2), "Add to cart",
           font=font(44, True), fill="white", anchor="mm")
    return page


def aoi_list():
    def box(name, r):
        return {"name": name, "x": r[0], "y": r[1], "w": r[2] - r[0], "h": r[3] - r[1]}
    return [box("image", IMG), box("title", TITLE), box("price", PRICE),
            box("badge", BADGE), box("button", BUTTON)]


def main():
    os.makedirs(C.STIMULI_DIR, exist_ok=True)
    aois, lists = {}, []
    make_page(PRACTICE, NEUTRAL_TEXT).save(os.path.join(C.STIMULI_DIR, "practice.png"))
    aois["practice.png"] = aoi_list()
    for lst in "AB":
        lists.append({"list": lst, "stimulus": "practice.png", "product": "practice",
                      "condition": "practice"})

    for k, product in enumerate(PRODUCTS):
        pid = product[0]
        for cond, text in [("scarcity", SCARCITY_TEXT), ("neutral", NEUTRAL_TEXT)]:
            name = f"{pid}_{cond}.png"
            make_page(product, text).save(os.path.join(C.STIMULI_DIR, name))
            aois[name] = aoi_list()
        # List A: products 1-4 scarcity, 5-8 neutral. List B: the reverse.
        a_cond = "scarcity" if k < 4 else "neutral"
        b_cond = "neutral" if k < 4 else "scarcity"
        lists.append({"list": "A", "stimulus": f"{pid}_{a_cond}.png", "product": pid, "condition": a_cond})
        lists.append({"list": "B", "stimulus": f"{pid}_{b_cond}.png", "product": pid, "condition": b_cond})

    with open(C.AOI_FILE, "w") as f:
        json.dump(aois, f, indent=2)
    with open("lists.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["list", "stimulus", "product", "condition"])
        w.writeheader()
        w.writerows(lists)
    print(f"Saved {len(aois)} pages to {C.STIMULI_DIR}/, plus {C.AOI_FILE} and lists.csv")


if __name__ == "__main__":
    main()
