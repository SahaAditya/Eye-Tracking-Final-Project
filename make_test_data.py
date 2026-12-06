"""
Makes FAKE recordings for the scarcity study so you can test the whole pipeline
before recording. Run make_stimuli.py first.

    python make_test_data.py
    python run_analysis.py --demo

Writes demo/data/ (4 participants, lists A/B, 30 Hz gaze with noise, blinks and
off-screen samples). The fake effect is built in on purpose, so the numbers mean
nothing. Delete demo/ when you have real data.
"""
import csv
import json
import os

import numpy as np
import pandas as pd

import config as C

rng = np.random.default_rng(7)
W, H = C.SCREEN_W_PX, C.SCREEN_H_PX
HZ = 30

with open(C.AOI_FILE) as f:
    AOIS = json.load(f)
with open("lists.csv") as f:
    LISTS = list(csv.DictReader(f))
os.makedirs("demo/data", exist_ok=True)

pd.DataFrame({"id": ["P01", "P02", "P03", "P04"], "gender": ["female", "male", "male", "female"],
              "age": [24, 27, 31, 22], "glasses": ["none", "glasses", "none", "contacts"]}
             ).to_csv("demo/data/participants.csv", index=False)

# where people look: AOI probabilities per condition (fake)
P_LOOK = {"neutral": {"image": .35, "title": .2, "price": .25, "badge": .08, "button": .12},
          "scarcity": {"image": .33, "title": .17, "price": .17, "badge": .2, "button": .13},
          "practice": {"image": .4, "title": .2, "price": .2, "badge": .1, "button": .1}}

for n, pid in enumerate(["P01", "P02", "P03", "P04"]):
    lst = "A" if n % 2 == 0 else "B"
    seq = [r for r in LISTS if r["list"] == lst]
    seq = seq[:1] + list(rng.permutation(seq[1:]))
    t = 1_765_000_000.0 + rng.uniform(0, 1e5)          # Unix time in seconds
    ts, xs, ys, valid, trials = [], [], [], [], []

    def sample(x, y, ok=True):
        global t
        ts.append(t); xs.append(x); ys.append(y); valid.append(ok); t += 1 / HZ

    for k, r in enumerate(seq):
        cond = r["condition"]
        for _ in range(HZ):                             # fixation cross
            sample(W / 2 + rng.normal(0, 8), H / 2 + rng.normal(0, 8))
        start = t
        decision = min(14.0, rng.gamma(6, (4.2 if cond == "scarcity" else 5.0) / 6))
        p = P_LOOK[cond]
        boxes = {a["name"]: a for a in AOIS[r["stimulus"]]}
        first = True
        while t - start < decision:
            if first and cond == "scarcity" and rng.random() < 0.5:
                name = "badge"                          # scarcity badge grabs the first look
            else:
                name = rng.choice(list(p), p=list(p.values()))
            first = False
            b = boxes[name]
            cx = rng.uniform(b["x"] + 30, b["x"] + b["w"] - 30)
            cy = rng.uniform(b["y"] + 20, b["y"] + b["h"] - 20)
            for _ in range(max(3, int(rng.gamma(4, 0.27 / 4) * HZ))):
                sample(cx + rng.normal(0, 10), cy + rng.normal(0, 10))
            if rng.random() < 0.07:                     # blink
                for _ in range(5):
                    sample(np.nan, np.nan, False)
            if rng.random() < 0.02:                     # glance off screen
                sample(W + 80, H / 2)
            sample(cx + rng.normal(0, 60), cy + rng.normal(0, 60))  # saccade sample
        end = t
        bought = rng.random() < (0.55 if cond == "scarcity" else 0.4)
        trials.append({"participant": pid, "list": lst, "trial": k, "stimulus": r["stimulus"],
                       "product": r["product"], "condition": cond,
                       "start_ms": round(start * 1000, 1), "end_ms": round(end * 1000, 1),
                       "answer": "yes" if bought else "no",
                       "response_time_ms": round((end - start) * 1000, 1)})

    pd.DataFrame({"timestamp": np.round(ts, 4), "x": np.round(xs, 1), "y": np.round(ys, 1),
                  "valid": valid}).to_csv(f"demo/data/{pid}.csv", index=False)
    pd.DataFrame(trials).to_csv(f"demo/data/trials_{pid}.csv", index=False)

print("Fake recordings written to demo/data/. Now run:  python run_analysis.py --demo")
