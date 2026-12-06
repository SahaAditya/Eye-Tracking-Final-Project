"""
Records the whole session, one person after another, with the Tobii Eye Tracker 5.

    python record_session.py              Tobii eye tracker
    python record_session.py --mouse      mouse instead of the tracker (to try it out)

For every person:
    1. Type the name of the person being tracked (plus optional age, gender, glasses).
    2. Calibrate: the Tobii calibration opens; the person follows the dots.
    3. Accuracy check: 5 dots. Shows the accuracy in degrees. C = calibrate again.
    4. The product page (stimuli/product_page.png) scrolls from top to bottom
       by itself while the gaze is recorded.
    5. Saved. Then: N = next person, E = export everything to one CSV and quit.

Files written:
    data/P01.csv            gaze: timestamp (ms), x, y (screen px), valid, scroll_y
    data/trials_P01.csv     when the page was on screen
    data/participants.csv   id, name, age, gender, glasses, accuracy
    export/eye_tracking_export_<date>.csv   all people in one file (on E)

Run make_page.py first. ESC during the scrolling stops that run without saving.
"""
import argparse
import ctypes
import glob
import json
import math
import os
import subprocess
import sys
import time
from datetime import datetime

import numpy as np
import pandas as pd

import config as C
import tobii_gaze as tg
from tobii_gaze import now_ms

PAGE_FILE = os.path.join(C.STIMULI_DIR, "product_page.png")
VALIDATION_POINTS = [(0.5, 0.5), (0.15, 0.15), (0.85, 0.15), (0.15, 0.85), (0.85, 0.85)]
BG = (128, 128, 128)
WHITE = (255, 255, 255)

ap = argparse.ArgumentParser()
ap.add_argument("--mouse", action="store_true", help="use the mouse instead of the eye tracker")
ap.add_argument("--selftest", action="store_true", help=argparse.SUPPRESS)  # automatic run, no keyboard
ap.add_argument("--tobii-selftest", action="store_true", help=argparse.SUPPRESS)
args = ap.parse_args()
SELFTEST = args.selftest or args.tobii_selftest
if SELFTEST:
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    C.DATA_DIR = "selftest/data"
    EXPORT_DIR = "selftest/export"
    C.SCROLL_SPEED_PX_S, C.HOLD_TOP_S, C.HOLD_BOTTOM_S, C.VALIDATION_POINT_S = 4000, 0.5, 0.5, 0.6
else:
    EXPORT_DIR = "export"

if sys.platform == "win32":
    try:   # real pixels, not Windows display scaling
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        ctypes.windll.user32.SetProcessDPIAware()

import pygame  # noqa: E402  (after the DPI setting)

W, H = C.SCREEN_W_PX, C.SCREEN_H_PX
_selftest_keys = []


# =====================================================================
# Display and input helpers
# =====================================================================
def open_window():
    pygame.display.init()
    flags = pygame.FULLSCREEN | pygame.SCALED
    try:
        scr = pygame.display.set_mode((W, H), flags, vsync=1)
    except pygame.error:
        scr = pygame.display.set_mode((W, H), flags)
    pygame.mouse.set_visible(args.mouse)
    pygame.key.start_text_input()
    return scr


def fonts():
    return {"big": pygame.font.SysFont("segoeui,arial", 56, bold=True),
            "mid": pygame.font.SysFont("segoeui,arial", 38),
            "small": pygame.font.SysFont("segoeui,arial", 28)}


def draw_lines(lines, y0=None, color=WHITE):
    """lines = [(text, font_key)], centred on the screen."""
    screen.fill(BG)
    heights = [F[k].get_linesize() + 14 for _, k in lines]
    y = y0 if y0 is not None else (H - sum(heights)) // 2
    for (text, k), h in zip(lines, heights):
        surf = F[k].render(text, True, color)
        screen.blit(surf, ((W - surf.get_width()) // 2, y))
        y += h


def check_quit(e):
    if e.type == pygame.QUIT:
        raise SystemExit("Window closed")


def wait_key(keys):
    """Wait for one of the keys (pygame key codes). Returns the key."""
    if SELFTEST:
        return _selftest_keys.pop(0) if _selftest_keys and _selftest_keys[0] in keys else keys[0]
    pygame.event.clear()
    while True:
        gaze.poll()
        for e in pygame.event.get():
            check_quit(e)
            if e.type == pygame.KEYDOWN and e.key in keys:
                return e.key
        pygame.time.wait(10)


def ask_text(question, hint="", default=""):
    """Simple text box. Enter confirms. Returns the typed text (stripped)."""
    if SELFTEST:
        return default
    text = ""
    pygame.event.clear()
    while True:
        draw_lines([(question, "big"), (text + "|", "mid"), (hint, "small")])
        pygame.display.flip()
        for e in pygame.event.get():
            check_quit(e)
            if e.type == pygame.TEXTINPUT:
                text += e.text
            elif e.type == pygame.KEYDOWN:
                if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    return text.strip()
                if e.key == pygame.K_BACKSPACE:
                    text = text[:-1]
                if e.key == pygame.K_ESCAPE:
                    return None
        pygame.time.wait(15)


def show(lines, seconds):
    draw_lines(lines)
    pygame.display.flip()
    t_end = time.time() + seconds
    while time.time() < t_end:
        gaze.poll()
        for e in pygame.event.get():
            check_quit(e)
        pygame.time.wait(10)


def px_per_degree():
    screen_deg = 2 * math.degrees(math.atan((C.SCREEN_W_CM / 2) / C.VIEW_DISTANCE_CM))
    return W / screen_deg


# =====================================================================
# Steps
# =====================================================================
def next_participant_id():
    used = {os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(C.DATA_DIR, "P*.csv"))}
    k = 1
    while f"P{k:02d}" in used:
        k += 1
    return f"P{k:02d}"


def calibrate():
    """Start the Tobii calibration and wait until it is closed."""
    global screen
    if SELFTEST or args.mouse:
        return
    draw_lines([("Calibration", "big"),
                ("Sit about 60 cm from the screen and keep your head still.", "mid"),
                ("Follow the dots with your eyes.", "mid"),
                ("", "small"), ("SPACE = start calibration     S = skip", "small")])
    pygame.display.flip()
    if wait_key([pygame.K_SPACE, pygame.K_s]) == pygame.K_s:
        return
    if not os.path.exists(C.TOBII_CONFIG_EXE):
        show([("Tobii calibration tool not found:", "mid"), (C.TOBII_CONFIG_EXE, "small"),
              ("Calibrate in Tobii Experience, then come back.", "mid")], 4)
        return
    pygame.display.quit()            # hand the screen to the Tobii calibration
    try:
        subprocess.run([C.TOBII_CONFIG_EXE, *C.TOBII_CALIBRATE_ARGS], check=False)
    finally:
        screen = open_window()


def validate():
    """Show 5 dots, compare gaze with the dot positions. Returns a dict with results."""
    ppd = px_per_degree()
    results = []
    show([("Accuracy check", "big"), ("Look at the centre of each dot.", "mid")], 2.0)
    for px, py in VALIDATION_POINTS:
        tx, ty = px * W, py * H
        if isinstance(gaze, tg.SimGaze):
            gaze.follow = (px, py)
        gaze.start_recording()
        t0 = time.time()
        while time.time() - t0 < C.VALIDATION_POINT_S:
            frac = (time.time() - t0) / C.VALIDATION_POINT_S
            screen.fill(BG)
            r = int(22 - 12 * min(1, frac * 2))
            pygame.draw.circle(screen, WHITE, (int(tx), int(ty)), r)
            pygame.draw.circle(screen, (0, 0, 0), (int(tx), int(ty)), 4)
            pygame.display.flip()
            gaze.poll()
            for e in pygame.event.get():
                check_quit(e)
            pygame.time.wait(5)
        samples = gaze.stop_recording()
        # skip the first 40% (eyes still moving to the dot)
        t_cut = samples[0][0] + 0.4 * C.VALIDATION_POINT_S * 1000 if samples else 0
        ok = np.array([(s[1] * W, s[2] * H) for s in samples if s[3] and s[0] >= t_cut])
        if len(ok) >= 3:
            mx, my = ok.mean(axis=0)
            acc = math.hypot(mx - tx, my - ty) / ppd
            prec = np.sqrt(np.mean(np.sum(np.diff(ok, axis=0) ** 2, axis=1))) / ppd
            results.append({"target": (tx, ty), "mean": (mx, my), "acc": acc, "prec": prec,
                            "valid": len(ok)})
        else:
            results.append({"target": (tx, ty), "mean": None, "acc": np.nan, "prec": np.nan, "valid": len(ok)})
    if isinstance(gaze, tg.SimGaze):
        gaze.follow = None
    accs = [r["acc"] for r in results if not np.isnan(r["acc"])]
    precs = [r["prec"] for r in results if not np.isnan(r["prec"])]
    return {"points": results,
            "accuracy_deg": round(float(np.mean(accs)), 2) if accs else np.nan,
            "precision_deg": round(float(np.mean(precs)), 2) if precs else np.nan,
            "points_ok": len(accs)}


def show_validation(v):
    """Result screen with live gaze dot. Returns the key: SPACE, C (recalibrate) or V (check again)."""
    pygame.event.clear()
    acc, prec = v["accuracy_deg"], v["precision_deg"]
    good = not np.isnan(acc) and acc <= C.IDT_DISPERSION_DEG and v["points_ok"] == len(VALIDATION_POINTS)
    verdict = "Good" if good else "Poor: calibrate again (C)"
    while True:
        screen.fill(BG)
        for r in v["points"]:
            tx, ty = r["target"]
            pygame.draw.circle(screen, WHITE, (int(tx), int(ty)), 10, 2)
            if r["mean"] is not None:
                mx, my = r["mean"]
                pygame.draw.line(screen, (255, 220, 0), (tx, ty), (mx, my), 2)
                pygame.draw.circle(screen, (255, 220, 0), (int(mx), int(my)), 6)
                lab = F["small"].render(f"{r['acc']:.1f}°", True, WHITE)
                screen.blit(lab, (tx + 16, ty + 10))
            else:
                lab = F["small"].render("no data", True, (255, 120, 120))
                screen.blit(lab, (tx + 16, ty + 10))
        acc_txt = "no gaze data" if np.isnan(acc) else f"{acc:.2f}°  (precision {prec:.2f}°)"
        lines = [(f"Accuracy: {acc_txt}", "mid"), (verdict, "mid"),
                 ("Red dot = your gaze now.   SPACE = continue   C = calibrate again   V = check again", "small")]
        y = int(H * 0.36)
        for text, k in lines:
            s = F[k].render(text, True, WHITE)
            screen.blit(s, ((W - s.get_width()) // 2, y))
            y += F[k].get_linesize() + 12
        gaze.poll()
        if gaze.latest and gaze.latest[3]:
            pygame.draw.circle(screen, (230, 40, 40), (int(gaze.latest[1] * W), int(gaze.latest[2] * H)), 12)
        pygame.display.flip()
        if SELFTEST:
            return pygame.K_SPACE
        for e in pygame.event.get():
            check_quit(e)
            if e.type == pygame.KEYDOWN and e.key in (pygame.K_SPACE, pygame.K_c, pygame.K_v):
                return e.key
        pygame.time.wait(15)


def run_page(page):
    """Fixation cross, then the page scrolls top to bottom. Returns (samples, frames, onset, offset)
    or None if stopped with ESC."""
    max_scroll = page.get_height() - H
    draw_lines([("The page will scroll by itself.", "big"),
                ("Imagine you are thinking about buying this phone.", "mid"),
                ("Look at the page as you normally would.", "mid"),
                ("", "small"), ("Press SPACE to start", "small")])
    pygame.display.flip()
    wait_key([pygame.K_SPACE])

    if hasattr(gaze, "sync_clock"):
        gaze.sync_clock()
    gaze.start_recording()
    screen.fill(BG)
    pygame.draw.line(screen, WHITE, (W // 2 - 25, H // 2), (W // 2 + 25, H // 2), 4)
    pygame.draw.line(screen, WHITE, (W // 2, H // 2 - 25), (W // 2, H // 2 + 25), 4)
    pygame.display.flip()
    t_cross = time.time()
    while time.time() - t_cross < 1.0:
        gaze.poll()
        pygame.event.pump()
        pygame.time.wait(5)

    frames = []                       # (time the frame was shown, scroll_y)
    scroll_s = max_scroll / C.SCROLL_SPEED_PX_S
    total_s = C.HOLD_TOP_S + scroll_s + C.HOLD_BOTTOM_S
    clock = pygame.time.Clock()
    t0 = None
    while True:
        t = 0.0 if t0 is None else (now_ms() - t0) / 1000.0
        if t > total_s:
            break
        scroll = int(round(min(max(0.0, (t - C.HOLD_TOP_S) * C.SCROLL_SPEED_PX_S), max_scroll)))
        screen.blit(page, (0, 0), area=pygame.Rect(0, scroll, W, H))
        pygame.display.flip()
        shown = now_ms()
        if t0 is None:
            t0 = shown               # page onset = first frame on screen
        frames.append((shown, scroll))
        gaze.poll()
        for e in pygame.event.get():
            check_quit(e)
            if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                gaze.stop_recording()
                return None
        clock.tick(240)
    offset = now_ms()
    samples = gaze.stop_recording()
    return samples, frames, t0, offset


def save_recording(pid, info, samples, frames, onset, offset, page_h, validation):
    os.makedirs(C.DATA_DIR, exist_ok=True)
    s = pd.DataFrame(samples, columns=["timestamp", "x", "y", "valid"])
    s["x"] = (s["x"] * W).round(1)
    s["y"] = (s["y"] * H).round(1)
    ft = np.array([f[0] for f in frames])
    fs = np.array([f[1] for f in frames])
    idx = np.searchsorted(ft, s["timestamp"].to_numpy(), side="right") - 1
    s["scroll_y"] = np.where(idx >= 0, fs[np.clip(idx, 0, len(fs) - 1)], 0)
    s["timestamp"] = s["timestamp"].round(2)
    s.to_csv(os.path.join(C.DATA_DIR, f"{pid}.csv"), index=False)

    pd.DataFrame([{"participant": pid, "trial": 1, "stimulus": os.path.basename(PAGE_FILE),
                   "condition": "all", "start_ms": round(onset, 2), "end_ms": round(offset, 2),
                   "scroll_speed_px_s": C.SCROLL_SPEED_PX_S, "page_height_px": page_h,
                   "frames": len(frames)}]).to_csv(
        os.path.join(C.DATA_DIR, f"trials_{pid}.csv"), index=False)

    in_trial = s[(s["timestamp"] >= onset) & (s["timestamp"] <= offset)]
    valid_share = float(in_trial["valid"].mean()) if len(in_trial) else 0.0
    dur = (offset - onset) / 1000
    row = {"id": pid, **info, "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
           "tracker": gaze.name, "accuracy_deg": validation.get("accuracy_deg", np.nan),
           "precision_deg": validation.get("precision_deg", np.nan),
           "valid_share": round(valid_share, 3),
           "sampling_rate_hz": round(len(in_trial) / dur, 1) if dur > 0 else np.nan}
    ppath = os.path.join(C.DATA_DIR, "participants.csv")
    old = pd.read_csv(ppath) if os.path.exists(ppath) else pd.DataFrame()
    pd.concat([old, pd.DataFrame([row])], ignore_index=True).to_csv(ppath, index=False)
    return row


def export_all():
    """All recordings in one CSV, with name and page coordinates and the AOI under the gaze."""
    os.makedirs(EXPORT_DIR, exist_ok=True)
    ppath = os.path.join(C.DATA_DIR, "participants.csv")
    if not os.path.exists(ppath):
        return None
    people = pd.read_csv(ppath).drop_duplicates("id", keep="last").set_index("id")
    aois = []
    if os.path.exists(C.AOI_FILE):
        with open(C.AOI_FILE) as f:
            aois = json.load(f).get(os.path.basename(PAGE_FILE), [])
    parts = []
    for pid in people.index:
        rec_path = os.path.join(C.DATA_DIR, f"{pid}.csv")
        tr_path = os.path.join(C.DATA_DIR, f"trials_{pid}.csv")
        if not os.path.exists(rec_path):
            continue
        r = pd.read_csv(rec_path)
        onset = pd.read_csv(tr_path)["start_ms"].iloc[0] if os.path.exists(tr_path) else r["timestamp"].iloc[0]
        r.insert(0, "name", people.loc[pid, "name"])
        r.insert(0, "participant", pid)
        r.insert(3, "time_from_page_onset_ms", (r["timestamp"] - onset).round(2))
        r["page_x"] = r["x"]
        r["page_y"] = r["y"] + r["scroll_y"]
        hit = np.array(["none"] * len(r), dtype=object)
        for a in reversed(aois):
            inside = (r["valid"].astype(bool) & r["page_x"].between(a["x"], a["x"] + a["w"]) &
                      r["page_y"].between(a["y"], a["y"] + a["h"]))
            hit[inside.to_numpy()] = a["name"]
        hit[~r["valid"].astype(bool).to_numpy()] = ""
        hit[(r["time_from_page_onset_ms"] < 0).to_numpy()] = "fixation_cross"
        r["aoi"] = hit
        parts.append(r)
    if not parts:
        return None
    out = os.path.join(EXPORT_DIR, f"eye_tracking_export_{datetime.now():%Y%m%d_%H%M%S}.csv")
    pd.concat(parts, ignore_index=True).to_csv(out, index=False)
    people.reset_index().to_csv(out.replace(".csv", "_participants.csv"), index=False)
    return out


# =====================================================================
# Main
# =====================================================================
def person():
    """One person, from name to saved recording. Returns the saved row or None."""
    name = ask_text("Who is being eye tracked?", "Type the name and press Enter.   ESC = cancel",
                    default="Selftest")
    if not name:
        return None
    age = ask_text("Age?", "Press Enter to skip.", default="25")
    gender = ask_text("Gender?", "Press Enter to skip.", default="")
    glasses = ask_text("Glasses or contact lenses?", "none / glasses / contacts.  Enter to skip.", default="none")
    info = {"name": name, "age": age or "", "gender": gender or "", "glasses": glasses or ""}

    calibrate()
    while True:
        v = validate()
        k = show_validation(v)
        if k == pygame.K_c:
            calibrate()
        elif k == pygame.K_SPACE:
            break

    while True:
        res = run_page(page)
        if res is not None:
            break
        draw_lines([("Stopped. Nothing saved.", "big"), ("R = run the page again    Q = cancel this person", "small")])
        pygame.display.flip()
        if wait_key([pygame.K_r, pygame.K_q]) == pygame.K_q:
            return None
    pid = next_participant_id()
    samples, frames, onset, offset = res
    return save_recording(pid, info, samples, frames, onset, offset, page.get_height(), v)


def main():
    global screen, F, gaze, page
    if not os.path.exists(PAGE_FILE):
        sys.exit("stimuli/product_page.png not found. Run:  python make_page.py")

    pygame.init()
    if args.mouse:
        gaze = tg.MouseGaze(W, H)
    elif args.selftest:
        gaze = tg.SimGaze()
    else:
        try:
            gaze = tg.TobiiGaze()
        except Exception as e:
            sys.exit(f"Could not start the Tobii eye tracker: {e}\n"
                     f"Check that it is plugged in and Tobii Experience is running, "
                     f"or try the program with --mouse.")
        print(f"Tobii eye tracker connected: {gaze.url}")

    screen = open_window()
    sw, sh = pygame.display.get_desktop_sizes()[0] if not SELFTEST else (W, H)
    if (sw, sh) != (W, H):
        print(f"WARNING: screen is {sw}x{sh}, config.py says {W}x{H}. Fix config.py and run make_page.py again.")
    F = fonts()
    page = pygame.image.load(PAGE_FILE).convert()
    if page.get_width() != W:
        sys.exit(f"Page is {page.get_width()} px wide but the screen is {W}. Run make_page.py again.")

    if SELFTEST:
        _selftest_keys.extend([pygame.K_n, pygame.K_e])
    try:
        while True:
            row = person()
            if row is not None:
                lines = [(f"Saved: {row['name']} ({row['id']})", "big"),
                         (f"Valid gaze samples: {row['valid_share']:.0%}    "
                          f"Accuracy: {row['accuracy_deg']}°", "mid")]
            else:
                lines = [("Nothing saved for this person.", "big")]
            done = len(glob.glob(os.path.join(C.DATA_DIR, "P*.csv")))
            lines += [(f"People recorded so far: {done}", "mid"), ("", "small"),
                      ("N = next person      E = export all to CSV and quit      Q = quit without export", "small")]
            draw_lines(lines)
            pygame.display.flip()
            k = wait_key([pygame.K_n, pygame.K_e, pygame.K_q])
            if k == pygame.K_n:
                continue
            if k == pygame.K_e:
                draw_lines([("Exporting ...", "big")])
                pygame.display.flip()
                out = export_all()
                msg = f"Exported to {out}" if out else "Nothing to export."
                print(msg)
                show([(msg, "mid"), ("Run  python run_analysis.py  for the analysis.", "small")], 3)
            break
    finally:
        gaze.close()
        pygame.quit()


if __name__ == "__main__":
    main()
