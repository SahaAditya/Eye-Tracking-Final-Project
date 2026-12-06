"""
Makes FAKE recordings of the scrolling product page so you can test the whole
analysis before recording. Run make_page.py first.

    python make_test_data.py
    python run_analysis.py --demo

Writes demo/data/ in the same format as record_session.py: 5 people, 33 Hz gaze
on the screen with noise, blinks and glances off screen, while the page scrolls
at the speed set in config.py. The numbers mean nothing. Delete demo/ when you
have real data.
"""
import json
import os

import numpy as np
import pandas as pd

import config as C

rng = np.random.default_rng(7)
W, H = C.SCREEN_W_PX, C.SCREEN_H_PX
HZ = 33
PAGE = "product_page.png"

with open(C.AOI_FILE) as f:
    AOIS = json.load(f)[PAGE]
from PIL import Image  # noqa: E402
PAGE_H = Image.open(os.path.join(C.STIMULI_DIR, PAGE)).height
MAX_SCROLL = PAGE_H - H
TOTAL_S = C.HOLD_TOP_S + MAX_SCROLL / C.SCROLL_SPEED_PX_S + C.HOLD_BOTTOM_S

# how attractive each section is (fake)
WEIGHT = {"nav": .2, "offers": 1, "title": 1.5, "hero_image": 2, "highlights": 2, "colour": 1,
          "storage_prices": 3, "trade_in": 1, "payment": 1.5, "protection": .8, "delivery": .6,
          "add_to_bag": 1.2, "compare": 1.5, "faq": 1, "footnotes": .3, "footer": .2}
os.makedirs("demo/data", exist_ok=True)

people = pd.DataFrame({"id": [f"P0{k}" for k in range(1, 6)],
                       "name": ["Demo A", "Demo B", "Demo C", "Demo D", "Demo E"],
                       "gender": ["female", "male", "male", "female", "male"],
                       "age": [24, 27, 31, 22, 26],
                       "glasses": ["none", "glasses", "none", "contacts", "none"]})
people.to_csv("demo/data/participants.csv", index=False)


def scroll_at(t_rel):
    return int(round(min(max(0.0, (t_rel - C.HOLD_TOP_S) * C.SCROLL_SPEED_PX_S), MAX_SCROLL)))


for pid in people["id"]:
    t0 = 1_796_000_000_000.0 + rng.uniform(0, 1e8)      # Unix time in ms
    rows = []
    t = t0 - 1000                                       # 1 s fixation cross first
    while t < t0:
        rows.append((t, W / 2 + rng.normal(0, 8), H / 2 + rng.normal(0, 8), True, 0))
        t += 1000 / HZ
    while t < t0 + TOTAL_S * 1000:
        sc = scroll_at((t - t0) / 1000)
        visible = [a for a in AOIS if a["y"] < sc + H - 60 and a["y"] + a["h"] > sc + 60]
        if not visible:
            visible = AOIS
        w = np.array([WEIGHT.get(a["name"], 1) for a in visible])
        a = visible[rng.choice(len(visible), p=w / w.sum())]
        lo, hi = max(a["y"], sc + 40), min(a["y"] + a["h"], sc + H - 40)
        px = rng.uniform(a["x"] + 20, a["x"] + a["w"] - 20)
        py = rng.uniform(lo, hi) if hi > lo else a["y"] + a["h"] / 2
        for _ in range(max(3, int(rng.gamma(4, 0.25 / 4) * HZ))):     # one fixation on the page
            sc = scroll_at((t - t0) / 1000)
            rows.append((t, px + rng.normal(0, 8), py - sc + rng.normal(0, 8), True, sc))
            t += 1000 / HZ
        if rng.random() < 0.07:                                        # blink
            for _ in range(5):
                rows.append((t, np.nan, np.nan, False, scroll_at((t - t0) / 1000)))
                t += 1000 / HZ
        if rng.random() < 0.02:                                        # glance off screen
            rows.append((t, W / 2, H + 100, True, scroll_at((t - t0) / 1000)))
            t += 1000 / HZ
    end = t
    rec = pd.DataFrame(rows, columns=["timestamp", "x", "y", "valid", "scroll_y"]).round(2)
    rec.to_csv(f"demo/data/{pid}.csv", index=False)
    pd.DataFrame([{"participant": pid, "trial": 1, "stimulus": PAGE, "condition": "all",
                   "start_ms": round(t0, 2), "end_ms": round(end, 2),
                   "scroll_speed_px_s": C.SCROLL_SPEED_PX_S, "page_height_px": PAGE_H}]
                 ).to_csv(f"demo/data/trials_{pid}.csv", index=False)

print("Fake recordings written to demo/data/. Now run:  python run_analysis.py --demo")
