"""
Shows the product pages full screen and logs exactly when each one was on screen,
plus the participant's answer (Y = would buy, N = would not buy) and decision time.

    pip install pygame
    python show_stimuli.py P01 --list A
    python show_stimuli.py P02 --list B          (alternate A, B, A, B ...)

Options: --seconds 15 (max time per page), --cross 1 (fixation cross, s)

Start the eye-tracker recording first, then run this. It writes data/trials_P01.csv
with start_ms/end_ms in Unix time (ms). This lines up with the gaze data if the
tracker's timestamps are also Unix time. If they are not, see the README.

Keys: SPACE = start, Y / N = answer, ESC = quit.
"""
import argparse
import csv
import os
import random
import time

import pygame

import config as C

p = argparse.ArgumentParser()
p.add_argument("participant")
p.add_argument("--list", choices=["A", "B"], required=True)
p.add_argument("--seconds", type=float, default=15.0)
p.add_argument("--cross", type=float, default=1.0)
args = p.parse_args()

with open("lists.csv") as f:
    rows_in = [r for r in csv.DictReader(f) if r["list"] == args.list]
practice = [r for r in rows_in if r["condition"] == "practice"]
main_trials = [r for r in rows_in if r["condition"] != "practice"]
random.shuffle(main_trials)
sequence = practice + main_trials

pygame.init()
screen = pygame.display.set_mode((C.SCREEN_W_PX, C.SCREEN_H_PX), pygame.FULLSCREEN)
pygame.mouse.set_visible(False)
font = pygame.font.SysFont(None, 52)
W, H = screen.get_size()
if (W, H) != (C.SCREEN_W_PX, C.SCREEN_H_PX):
    print(f"WARNING: screen is {W}x{H}, config.py says {C.SCREEN_W_PX}x{C.SCREEN_H_PX}")

KEYS = {pygame.K_y: "yes", pygame.K_n: "no", pygame.K_SPACE: "space"}


def wait_key(accept=(), timeout=None):
    """Wait for one of the accepted keys. Returns its name, or None on timeout."""
    t0 = time.time()
    while timeout is None or time.time() - t0 < timeout:
        for e in pygame.event.get():
            if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                pygame.quit()
                raise SystemExit("Stopped with ESC")
            if e.type == pygame.KEYDOWN and e.key in accept:
                return KEYS[e.key]
        time.sleep(0.002)
    return None


def message(text):
    screen.fill((255, 255, 255))
    lines = text.split("\n")
    for i, line in enumerate(lines):
        s = font.render(line, True, (0, 0, 0))
        screen.blit(s, s.get_rect(center=(W // 2, H // 2 + (i - len(lines) / 2) * 60)))
    pygame.display.flip()


def cross():
    screen.fill((255, 255, 255))
    pygame.draw.line(screen, (0, 0, 0), (W // 2 - 20, H // 2), (W // 2 + 20, H // 2), 4)
    pygame.draw.line(screen, (0, 0, 0), (W // 2, H // 2 - 20), (W // 2, H // 2 + 20), 4)
    pygame.display.flip()


message("You will see product pages from an online shop.\n\n"
        "For each product, decide if you would buy it.\n"
        "Press Y for yes or N for no as soon as you have decided.\n\n"
        "Before each page, look at the cross in the middle.\n\n"
        "Press SPACE to start with a practice page.")
wait_key([pygame.K_SPACE])

rows = []
for k, r in enumerate(sequence):
    if k == len(practice) and practice:
        message("That was the practice.\n\nPress SPACE to start.")
        wait_key([pygame.K_SPACE])
    img = pygame.image.load(os.path.join(C.STIMULI_DIR, r["stimulus"])).convert()
    img = pygame.transform.smoothscale(img, (W, H))
    cross()
    wait_key(timeout=args.cross)
    screen.blit(img, (0, 0))
    pygame.display.flip()
    start = time.time()                                 # right after the flip
    answer = wait_key([pygame.K_y, pygame.K_n], timeout=args.seconds)
    end = time.time()
    rows.append({"participant": args.participant, "list": args.list, "trial": k,
                 "stimulus": r["stimulus"], "product": r["product"], "condition": r["condition"],
                 "start_ms": round(start * 1000, 1), "end_ms": round(end * 1000, 1),
                 "answer": answer or "timeout",
                 "response_time_ms": round((end - start) * 1000, 1) if answer else ""})

message("Done. Thank you!")
time.sleep(1.5)
pygame.quit()

os.makedirs(C.DATA_DIR, exist_ok=True)
out = os.path.join(C.DATA_DIR, f"trials_{args.participant}.csv")
with open(out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(f"Saved {out}")
