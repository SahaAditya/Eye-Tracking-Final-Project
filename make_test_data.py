"""
Makes FAKE recordings of the three product pages so you can test the whole
analysis before recording. Run make_page.py first.

    python make_test_data.py
    python run_analysis.py --demo

Writes demo/data/ in the same format as record_session.py: 5 people, 33 Hz gaze
on the screen with noise, blinks and glances off screen, for VIEW_S seconds. The numbers mean nothing. Delete demo/ when you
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
with open(C.AOI_FILE) as f:
    AOIS = json.load(f)                                 # {page file: [AOIs]}
TOTAL_S = C.VIEW_S

# how attractive each section is (fake)
WEIGHT = {"nav": .2, "gallery": 3, "title_rating": 1.5, "price": 2, "colour": 1, "storage": 1.2,
          "scarcity_label": 1.5, "add_to_cart": 1.2, "delivery": .5}
os.makedirs("demo/data", exist_ok=True)

people = pd.DataFrame({"id": [f"P0{k}" for k in range(1, 6)],
                       "name": ["Demo A", "Demo B", "Demo C", "Demo D", "Demo E"],
                       "gender": ["female", "male", "male", "female", "male"],
                       "age": [24, 27, 31, 22, 26],
                       "glasses": ["none", "glasses", "none", "contacts", "none"]})
people.to_csv("demo/data/participants.csv", index=False)


for pid in people["id"]:
    t = 1_796_000_000_000.0 + rng.uniform(0, 1e8)       # Unix time in ms
    rows, trials = [], []
    order = list(AOIS)
    rng.shuffle(order)                                  # random page order per person
    for k, page in enumerate(order):
        aois = AOIS[page]
        t0 = t + 1000
        while t < t0:                                   # 1 s fixation cross first
            rows.append((t, W / 2 + rng.normal(0, 8), H / 2 + rng.normal(0, 8), True))
            t += 1000 / HZ
        while t < t0 + TOTAL_S * 1000:
            w = np.array([WEIGHT.get(a["name"], 1) for a in aois])
            a = aois[rng.choice(len(aois), p=w / w.sum())]
            px = rng.uniform(a["x"] + 10, a["x"] + a["w"] - 10)
            py = rng.uniform(a["y"] + 5, a["y"] + a["h"] - 5)
            for _ in range(max(3, int(rng.gamma(4, 0.25 / 4) * HZ))):     # one fixation on the page
                rows.append((t, px + rng.normal(0, 8), py + rng.normal(0, 8), True))
                t += 1000 / HZ
            if rng.random() < 0.07:                                        # blink
                for _ in range(5):
                    rows.append((t, np.nan, np.nan, False))
                    t += 1000 / HZ
            if rng.random() < 0.02:                                        # glance off screen
                rows.append((t, W / 2, H + 100, True))
                t += 1000 / HZ
        trials.append({"participant": pid, "trial": k + 1, "stimulus": page,
                       "condition": os.path.splitext(page)[0],
                       "start_ms": round(t0, 2), "end_ms": round(t, 2), "view_s": C.VIEW_S})
    pd.DataFrame(rows, columns=["timestamp", "x", "y", "valid"]).round(2).to_csv(
        f"demo/data/{pid}.csv", index=False)
    pd.DataFrame(trials).to_csv(f"demo/data/trials_{pid}.csv", index=False)

print("Fake recordings written to demo/data/. Now run:  python run_analysis.py --demo")
