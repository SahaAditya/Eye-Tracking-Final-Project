"""
Makes the long product page that scrolls past during recording, plus its AOIs.

    python make_page.py

Output:
    stimuli/product_page.png   one tall image, SCREEN_W_PX wide (about 8000 px tall)
    aois.json                  one AOI per page section, in page pixels

The page is an original, fictional phone shop page laid out like a typical
"buy a phone" page: offers, title, hero image, colour, storage and prices,
trade-in, payment, protection plan, delivery and Add to Bag, comparison, FAQ,
small print and footer. Sections are separated by >= 120 px so their AOIs stay
apart after AOI_MARGIN_DEG is added on each side.

Set the screen resolution in config.py before running this.
"""
import json
import os

from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont

import config as C

W = C.SCREEN_W_PX
X0, X1 = int(W * 0.135), int(W * 0.865)        # content column (260..1660 at 1920 px)
CW = X1 - X0
GAP = 120                                       # space between sections (AOIs)
PAGE_NAME = "product_page.png"

INK = (29, 29, 31)
GREY = (110, 110, 115)
LIGHT = (245, 245, 247)
LINE = (210, 210, 215)
BLUE = (0, 102, 204)

_fonts = {}


def font(size, bold=False):
    key = (size, bold)
    if key not in _fonts:
        path = font_manager.findfont(font_manager.FontProperties(
            family="DejaVu Sans", weight="bold" if bold else "normal"))
        _fonts[key] = ImageFont.truetype(path, size)
    return _fonts[key]


def wrap(d, text, f, max_w):
    lines, cur = [], ""
    for word in text.split():
        test = (cur + " " + word).strip()
        if d.textlength(test, font=f) <= max_w:
            cur = test
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def text_block(d, x, y, text, f, max_w, fill=INK, spacing=1.35):
    """Draw wrapped text with its top at y. Returns the y below the last line."""
    lh = int(f.size * spacing)
    for line in wrap(d, text, f, max_w):
        d.text((x, y), line, font=f, fill=fill)
        y += lh
    return y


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


def card(d, box, selected=False, fill="white"):
    d.rounded_rectangle(box, 22, fill=fill, outline=BLUE if selected else LINE,
                        width=4 if selected else 2)


def section_heading(d, y, bold_part, rest):
    f = font(44, True)
    d.text((X0, y), bold_part, font=f, fill=INK)
    x = X0 + d.textlength(bold_part + " ", font=f)
    d.text((x, y), rest, font=font(44), fill=GREY)
    return y + 80


def make_page():
    H = 8200                       # cropped to the content at the end
    page = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(page)
    aois = []

    def aoi(name, x0, y0, x1, y1):
        aois.append({"name": name, "x": int(x0), "y": int(y0), "w": int(x1 - x0), "h": int(y1 - y0)})

    # ------------------------------------------------------------ nav bar
    d.rectangle((0, 0, W, 80), fill=LIGHT)
    d.line((0, 80, W, 80), fill=LINE, width=2)
    d.text((X0, 40), "SAMPLE STORE", font=font(30, True), fill=INK, anchor="lm")
    x = X1
    for item in reversed(["Phones", "Tablets", "Watches", "Accessories", "Support", "Bag (0)"]):
        x -= d.textlength(item, font=font(24))
        d.text((x, 40), item, font=font(24), fill=GREY, anchor="lm")
        x -= 50
    aoi("nav", X0, 0, X1, 80)
    y = 80 + 100

    # ------------------------------------------------------------ network offers
    top = y
    d.rounded_rectangle((X0, y, X1, y + 290), 24, fill=LIGHT)
    d.text((X0 + 40, y + 30), "Save more with a network partner.", font=font(32, True), fill=INK)
    offers = [("Partner Mobile A", "Get up to €700 off Aurora Duo with an eligible trade-in.¹"),
              ("Partner Mobile B", "€500 bill credit when you switch and add a new line.²"),
              ("Partner Mobile C", "Half price on Aurora Duo with a 36-month unlimited plan.³")]
    yy = y + 100
    for name, txt in offers:
        d.text((X0 + 40, yy), name, font=font(26, True), fill=INK)
        d.text((X0 + 360, yy), txt, font=font(26), fill=GREY)
        d.text((X1 - 40, yy), "Shop ›", font=font(26), fill=BLUE, anchor="ra")
        yy += 56
    y += 290
    aoi("offers", X0, top, X1, y)
    y += GAP

    # ------------------------------------------------------------ title
    top = y
    d.text((X0, y), "Buy Aurora Duo", font=font(76, True), fill=INK)
    tw = d.textlength("Buy Aurora Duo", font=font(76, True))
    d.rounded_rectangle((X0 + tw + 30, y + 20, X0 + tw + 130, y + 66), 23, fill=(255, 241, 224))
    d.text((X0 + tw + 80, y + 43), "New", font=font(26, True), fill=(191, 72, 0), anchor="mm")
    d.text((X0, y + 110), "From €1,999 or €83.29/mo. for 24 mo.*", font=font(34), fill=GREY)
    y += 165
    aoi("title", X0, top, X1, y)
    y += GAP

    # ------------------------------------------------------------ hero image + highlights
    top = y
    img_w = 720
    d.rounded_rectangle((X0, y, X0 + img_w, y + img_w), 30, fill=LIGHT)
    draw_phone(d, X0 + img_w // 2, y + 110, 500)
    aoi("hero_image", X0, y, X0 + img_w, y + img_w)
    hx = X0 + img_w + 110
    hy = y + 40
    d.text((hx, hy), "Two screens. One phone.", font=font(46, True), fill=INK)
    hy += 90
    bullets = ["Two 6.4-inch OLED displays that open into one 12.8-inch canvas",
               "Hinge tested for 300,000 folds",
               "Triple 50 MP camera system with 5x optical zoom",
               "All-day battery: up to 29 hours of video playback",
               "Satellite messaging when you have no signal",
               "Made with 60% recycled aluminium"]
    for b in bullets:
        d.ellipse((hx, hy + 14, hx + 12, hy + 26), fill=BLUE)
        hy = text_block(d, hx + 34, hy, b, font(30), X1 - hx - 34) + 22
    aoi("highlights", hx, y, X1, y + img_w)
    y += img_w + GAP

    # ------------------------------------------------------------ colour
    top = y
    y = section_heading(d, y, "Finish.", "Pick your favourite.")
    cw = (CW - 40) // 2
    for k, (name, col) in enumerate([("Night Graphite", (55, 58, 66)), ("Glacier White", (232, 232, 228))]):
        bx = X0 + k * (cw + 40)
        card(d, (bx, y, bx + cw, y + 170), selected=(k == 0))
        d.ellipse((bx + 40, y + 45, bx + 120, y + 125), fill=col, outline=LINE, width=3)
        d.text((bx + 160, y + 85), name, font=font(34, True), fill=INK, anchor="lm")
    y += 170
    aoi("colour", X0, top, X1, y)
    y += GAP

    # ------------------------------------------------------------ storage and prices
    top = y
    y = section_heading(d, y, "Storage.", "How much space do you need?")
    tiers = [("256 GB", "€1,999", "€83.29"), ("512 GB", "€2,199", "€91.62"),
             ("1 TB", "€2,599", "€108.29"), ("2 TB", "€3,199", "€133.29")]
    cw = (CW - 40) // 2
    for k, (gb, price, month) in enumerate(tiers):
        bx = X0 + (k % 2) * (cw + 40)
        by = y + (k // 2) * 230
        card(d, (bx, by, bx + cw, by + 200), selected=(k == 0))
        d.text((bx + 40, by + 40), gb, font=font(46, True), fill=INK)
        d.text((bx + 40, by + 115), f"{price} or {month}/mo. for 24 mo.*", font=font(30), fill=GREY)
    y += 2 * 230 - 30
    d.text((X0, y + 20), "Storage figures are before formatting; the system uses about 18 GB.",
           font=font(24), fill=GREY)
    y += 60
    aoi("storage_prices", X0, top, X1, y)
    y += GAP

    # ------------------------------------------------------------ trade-in
    top = y
    y = section_heading(d, y, "Trade-in.", "Get credit toward your new phone.")
    cw = (CW - 40) // 2
    opts = [("Yes, trade in my phone", "Get €80–€650 credit, applied at checkout.⁴"),
            ("No trade-in", "Keep your current phone.")]
    for k, (a, b) in enumerate(opts):
        bx = X0 + k * (cw + 40)
        card(d, (bx, y, bx + cw, y + 190))
        d.text((bx + 40, y + 40), a, font=font(34, True), fill=INK)
        d.text((bx + 40, y + 110), b, font=font(28), fill=GREY)
    y += 190
    y = text_block(d, X0, y + 25, "Credit depends on the model, condition and age of your phone. "
                   "We send a free prepaid trade-in kit.", font(24), CW, GREY)
    aoi("trade_in", X0, top, X1, y)
    y += GAP

    # ------------------------------------------------------------ payment
    top = y
    y = section_heading(d, y, "Payment.", "Buy outright or pay monthly.")
    opts = [("Buy outright", "€1,999", "Pay the full price today."),
            ("Pay monthly", "€83.29/mo.", "24 months at 0% APR. Subject to a credit check.⁵")]
    for k, (a, p, b) in enumerate(opts):
        bx = X0 + k * (cw + 40)
        card(d, (bx, y, bx + cw, y + 230), selected=(k == 1))
        d.text((bx + 40, y + 35), a, font=font(34, True), fill=INK)
        d.text((bx + 40, y + 95), p, font=font(44, True), fill=INK)
        d.text((bx + 40, y + 165), b, font=font(26), fill=GREY)
    y += 230
    aoi("payment", X0, top, X1, y)
    y += GAP

    # ------------------------------------------------------------ protection plan
    top = y
    y = section_heading(d, y, "Protection.", "Cover drops, spills and battery wear.")
    opts = [("Aurora Care+", "€299 or €14.99/mo.",
             "Unlimited repairs for accidental damage (€29 screen, €99 other damage), "
             "battery service and 24/7 priority support."),
            ("No coverage", "", "You still get the standard one-year limited warranty.")]
    for k, (a, p, b) in enumerate(opts):
        bx = X0 + k * (cw + 40)
        card(d, (bx, y, bx + cw, y + 270))
        d.text((bx + 40, y + 35), a, font=font(34, True), fill=INK)
        if p:
            d.text((bx + 40, y + 90), p, font=font(30, True), fill=INK)
        text_block(d, bx + 40, y + (145 if p else 95), b, font(26), cw - 80, GREY)
    y += 270
    aoi("protection", X0, top, X1, y)
    y += GAP

    # ------------------------------------------------------------ delivery
    top = y
    d.rounded_rectangle((X0, y, X1, y + 210), 24, fill=LIGHT)
    d.text((X0 + 40, y + 35), "Delivery", font=font(30, True), fill=INK)
    d.text((X0 + 40, y + 85), "Free delivery. Arrives in 2–4 working days.", font=font(28), fill=GREY)
    d.text((X0 + 40, y + 135), "Free returns within 14 days.", font=font(28), fill=GREY)
    mx = X0 + CW // 2 + 20
    d.text((mx, y + 35), "Pick up", font=font(30, True), fill=INK)
    d.text((mx, y + 85), "Available tomorrow at Helsinki Centre.", font=font(28), fill=GREY)
    d.text((mx, y + 135), "Check another store ›", font=font(28), fill=BLUE)
    y += 210
    aoi("delivery", X0, top, X1, y)
    y += GAP

    # ------------------------------------------------------------ total + Add to Bag
    top = y
    d.text((X0, y + 10), "Aurora Duo 256 GB, Night Graphite", font=font(32), fill=GREY)
    d.text((X0, y + 70), "€1,999", font=font(64, True), fill=INK)
    d.text((X0, y + 155), "or €83.29/mo. for 24 mo.*", font=font(28), fill=GREY)
    bw = 520
    d.rounded_rectangle((X1 - bw, y + 45, X1, y + 155), 55, fill=BLUE)
    d.text((X1 - bw // 2, y + 100), "Add to Bag", font=font(40, True), fill="white", anchor="mm")
    y += 200
    aoi("add_to_bag", X0, top, X1, y)
    y += GAP + 40

    # ------------------------------------------------------------ comparison
    top = y
    d.text((W // 2, y), "Which phone is right for you?", font=font(52, True), fill=INK, anchor="ma")
    y += 110
    models = [("Aurora Duo", "€1,999", "Two 6.4\" displays", ["Folds open to 12.8\"", "Triple 50 MP camera", "Up to 29 h video"], True),
              ("Aurora Pro", "€1,299", "6.9\" display", ["Titanium frame", "Triple 48 MP camera", "Up to 33 h video"], False),
              ("Aurora Air", "€1,049", "6.5\" display", ["5.6 mm thin", "Single 48 MP camera", "Up to 27 h video"], False),
              ("Aurora", "€849", "6.3\" display", ["Aluminium frame", "Dual 48 MP camera", "Up to 30 h video"], False)]
    cw4 = (CW - 3 * 30) // 4
    for k, (name, price, disp, specs, duo) in enumerate(models):
        bx = X0 + k * (cw4 + 30)
        card(d, (bx, y, bx + cw4, y + 640), fill=LIGHT)
        cx = bx + cw4 // 2
        draw_phone(d, cx, y + 40, 220, open_=duo)
        d.text((cx, y + 300), name, font=font(34, True), fill=INK, anchor="ma")
        d.text((cx, y + 352), f"From {price}", font=font(28), fill=INK, anchor="ma")
        d.text((cx, y + 410), disp, font=font(26), fill=GREY, anchor="ma")
        sy = y + 470
        for s in specs:
            d.text((cx, sy), s, font=font(24), fill=GREY, anchor="ma")
            sy += 42
    y += 640 + 40
    d.text((W // 2, y), "Compare all models ›", font=font(28), fill=BLUE, anchor="ma")
    y += 50
    aoi("compare", X0, top, X1, y)
    y += GAP + 40

    # ------------------------------------------------------------ FAQ
    top = y
    d.text((X0, y), "Questions? Answers.", font=font(52, True), fill=INK)
    y += 110
    faq = [("Is Aurora Duo unlocked?", "Yes. Phones bought here work with any network. You can add a SIM or eSIM from any provider."),
           ("Can I move my data from my old phone?", "Yes. During setup you can copy apps, photos and messages over Wi-Fi or with a cable."),
           ("How does the monthly plan work?", "You pay 24 equal monthly instalments at 0% APR. A credit check is needed and the first payment is taken at checkout."),
           ("How long does delivery take?", "Most orders arrive in 2–4 working days. You get a tracking link by email when your order ships."),
           ("What is your return policy?", "You can return the phone within 14 days of delivery for a full refund, as long as it is undamaged."),
           ("How does the trade-in credit work?", "We estimate the value online. After we receive and check your old phone, the final credit is refunded to your payment method."),
           ("What does Aurora Care+ cover?", "Accidental damage repairs, battery replacement below 80% capacity, and priority support for two years."),
           ("Is the hinge durable?", "The hinge has been tested for 300,000 open-and-close cycles, about 100 folds a day for eight years.")]
    for q, a in faq:
        d.line((X0, y, X1, y), fill=LINE, width=2)
        d.text((X0, y + 25), q, font=font(32, True), fill=INK)
        d.text((X1, y + 25), "–", font=font(32, True), fill=GREY, anchor="ra")
        y = text_block(d, X0, y + 80, a, font(27), CW - 80, GREY) + 30
    d.line((X0, y, X1, y), fill=LINE, width=2)
    aoi("faq", X0, top, X1, y)
    y += GAP

    # ------------------------------------------------------------ footnotes (small print)
    top = y
    notes = ["* Monthly price for 24 months at 0% APR with an approved credit check. Total cost equals the cash price. Missed payments may affect your credit score.",
             "¹ Partner Mobile A: credit applied as monthly bill credits over 36 months. Requires an eligible trade-in in good condition and a new unlimited plan. Credits stop if the line is cancelled.",
             "² Partner Mobile B: credit for new lines only. Paid within 8 weeks after activation. Taxes and activation fee extra.",
             "³ Partner Mobile C: 50% discount spread over 36 monthly credits on a premium unlimited plan. Early cancellation ends remaining credits.",
             "⁴ Trade-in values vary by condition, year and configuration. You must be at least 18. Not every device qualifies for credit.",
             "⁵ Financing provided by a third-party lender. Subject to credit approval. Other terms may apply.",
             "Battery life varies by use and configuration. Satellite messaging needs a clear view of the sky and is free for two years after activation. Display sizes are measured as rectangles; the visible area is smaller."]
    for n in notes:
        y = text_block(d, X0, y, n, font(21), CW, GREY) + 14
    aoi("footnotes", X0, top, X1, y)
    y += GAP - 20

    # ------------------------------------------------------------ footer
    d.rectangle((0, y, W, y + 330), fill=LIGHT)
    top = y
    cols = [("Shop", ["Phones", "Tablets", "Watches", "Accessories"]),
            ("Services", ["Trade-in", "Financing", "Aurora Care+", "Order status"]),
            ("About", ["Stores", "Careers", "Sustainability", "Contact"])]
    for k, (h, items) in enumerate(cols):
        fx = X0 + k * 420
        d.text((fx, y + 40), h, font=font(24, True), fill=INK)
        for j, it in enumerate(items):
            d.text((fx, y + 85 + j * 40), it, font=font(22), fill=GREY)
    d.text((X0, y + 270), "Sample Store is a fictional shop made for an eye-tracking study.",
           font=font(20), fill=GREY)
    y += 330
    aoi("footer", X0, top, X1, y)

    page = page.crop((0, 0, W, y))
    return page, aois


def main():
    os.makedirs(C.STIMULI_DIR, exist_ok=True)
    page, aois = make_page()
    page.save(os.path.join(C.STIMULI_DIR, PAGE_NAME))
    with open(C.AOI_FILE, "w") as f:
        json.dump({PAGE_NAME: aois}, f, indent=2)
    scroll = page.height - C.SCREEN_H_PX
    secs = C.HOLD_TOP_S + scroll / C.SCROLL_SPEED_PX_S + C.HOLD_BOTTOM_S
    print(f"Saved {C.STIMULI_DIR}/{PAGE_NAME} ({page.width} x {page.height} px, {len(aois)} AOIs) "
          f"and {C.AOI_FILE}. One run takes {secs:.0f} s at {C.SCROLL_SPEED_PX_S} px/s.")


if __name__ == "__main__":
    main()
