"""
Functions for loading, cleaning, fixation detection, AOI measures and plots.
run_analysis.py calls these in order; you normally don't need to edit this file.
"""
import glob
import json
import math
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
import pandas as pd
from scipy.ndimage import gaussian_filter

import config as C


# =====================================================================
# Geometry
# =====================================================================
def px_per_degree():
    """Pixels per degree of visual angle at the screen centre."""
    screen_deg = 2 * math.degrees(math.atan((C.SCREEN_W_CM / 2) / C.VIEW_DISTANCE_CM))
    return C.SCREEN_W_PX / screen_deg


# =====================================================================
# Loading
# =====================================================================
def _to_bool(series):
    if series.dtype == bool:
        return series
    return series.astype(str).str.strip().str.lower().isin(["true", "1", "1.0", "yes"])


def _time_factor_to_ms(t):
    """Return the factor that converts the time column to milliseconds."""
    unit = C.TIME_UNIT
    if unit == "auto":
        dt = np.nanmedian(np.diff(t))
        if dt < 0.1:
            unit = "s"       # e.g. 0.0167 s between samples
        elif dt < 200:
            unit = "ms"      # e.g. 16.7 ms
        else:
            unit = "us"
    return {"s": 1000.0, "ms": 1.0, "us": 0.001}[unit], unit


def load_recording(path):
    """Load one gaze recording and return it with time in ms and gaze in screen pixels."""
    df = pd.read_csv(path)
    missing = [c for c in (C.TIME_COL, C.X_COL, C.Y_COL, C.VALID_COL) if c not in df.columns]
    if missing:
        raise ValueError(f"{path}: missing columns {missing}. Found: {list(df.columns)}. "
                         f"Fix the column names in config.py.")

    out = pd.DataFrame()
    raw_t = pd.to_numeric(df[C.TIME_COL], errors="coerce").to_numpy(float)
    factor, unit = _time_factor_to_ms(raw_t)
    out["t_raw"] = raw_t
    out["t"] = raw_t * factor
    out["x"] = pd.to_numeric(df[C.X_COL], errors="coerce")
    out["y"] = pd.to_numeric(df[C.Y_COL], errors="coerce")
    out["valid"] = _to_bool(df[C.VALID_COL]) & out["x"].notna() & out["y"].notna()
    if C.STIMULUS_COL:
        out["stimulus"] = df[C.STIMULUS_COL]
    scroll_col = getattr(C, "SCROLL_COL", None)
    if scroll_col and scroll_col in df.columns:
        out["scroll"] = pd.to_numeric(df[scroll_col], errors="coerce").fillna(0)

    coord = C.COORD_UNIT
    if coord == "auto":
        v = out.loc[out["valid"], ["x", "y"]].abs()
        coord = "norm" if len(v) and v.quantile(0.95).max() <= 2 else "px"
    if coord == "norm":
        out["x"] *= C.SCREEN_W_PX
        out["y"] *= C.SCREEN_H_PX

    out = out.sort_values("t").reset_index(drop=True)
    info = {"time_unit": unit, "time_factor": factor, "coord_unit": coord,
            "sampling_rate_hz": round(1000.0 / np.nanmedian(np.diff(out["t"])), 1)}
    return out, info


def load_participants():
    path = os.path.join(C.DATA_DIR, "participants.csv")
    return pd.read_csv(path) if os.path.exists(path) else None


def load_trials():
    files = sorted(glob.glob(os.path.join(C.DATA_DIR, "trials*.csv")))
    if not files:
        return None
    trials = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    trials["participant"] = trials["participant"].astype(str)
    if "condition" not in trials.columns:
        trials["condition"] = trials["stimulus"].map(C.STIMULUS_CONDITIONS).fillna("all")
    return trials


def load_aois():
    if not os.path.exists(C.AOI_FILE):
        return {}
    with open(C.AOI_FILE) as f:
        return json.load(f)


def trials_from_stimulus_column(rec, participant):
    """Build a trials table from a stimulus column in the recording (runs of equal values)."""
    s = rec["stimulus"].astype(str).replace({"nan": None, "": None})
    rows, trial, start_i = [], 0, None
    for i in range(len(rec) + 1):
        cur = s.iloc[i] if i < len(rec) else None
        prev = s.iloc[i - 1] if i > 0 else None
        if i > 0 and cur != prev and prev is not None:
            trial += 1
            rows.append({"participant": participant, "trial": trial, "stimulus": prev,
                         "condition": C.STIMULUS_CONDITIONS.get(prev, "all"),
                         "start_ms": rec["t"].iloc[start_i], "end_ms": rec["t"].iloc[i - 1]})
        if cur is not None and cur != prev:
            start_i = i
    return pd.DataFrame(rows)


def trial_windows(trials, participant, rec, info):
    """Trial start/end for one participant, in the same ms clock as rec['t']."""
    tr = trials[trials["participant"] == participant].copy()
    offset = rec["t"].iloc[0] if C.TRIAL_TIMES_RELATIVE else 0.0
    if "start_ms" in tr.columns:          # written by show_stimuli.py (Unix time in ms)
        tr["start_ms"] = tr["start_ms"] + offset
        tr["end_ms"] = tr["end_ms"] + offset
    else:                                 # same unit as the recording's time column
        f = info["time_factor"]
        tr["start_ms"] = tr["start"] * f + offset
        tr["end_ms"] = tr["end"] * f + offset
    tr["start_ms"] += C.TRIAL_TIME_OFFSET_MS + C.TRIAL_SKIP_START_MS
    tr["end_ms"] += C.TRIAL_TIME_OFFSET_MS
    return tr.reset_index(drop=True)


# =====================================================================
# Cleaning
# =====================================================================
def clean(samples):
    """Keep valid samples that fall on the screen.
    For a scrolling page the on-screen check uses screen coordinates, then y is
    converted to page coordinates (y + scroll) so fixations land on the page content."""
    on_screen = samples["x"].between(0, C.SCREEN_W_PX) & samples["y"].between(0, C.SCREEN_H_PX)
    samples = samples.assign(on_screen=on_screen & samples["valid"])
    if "scroll" in samples:
        samples = samples.assign(screen_y=samples["y"], y=samples["y"] + samples["scroll"])
    return samples[samples["on_screen"]].copy(), samples


def quality(samples_all):
    n = len(samples_all)
    if n == 0:
        return {"n_samples": 0, "valid_share": 0.0, "offscreen_share": 0.0, "usable_share": 0.0}
    valid = samples_all["valid"].sum()
    usable = samples_all["on_screen"].sum()
    return {"n_samples": n,
            "valid_share": round(valid / n, 3),
            "offscreen_share": round((valid - usable) / n, 3),
            "usable_share": round(usable / n, 3)}


# =====================================================================
# Fixation detection: I-DT (Salvucci & Goldberg, 2000)
# =====================================================================
def detect_fixations_idt(t, x, y, dispersion_px, min_duration_ms, max_gap_ms):
    """
    Dispersion-threshold identification.
    Dispersion = (max x - min x) + (max y - min y) of the samples in the window.
    Windows are never extended over a gap larger than max_gap_ms.
    Returns a list of (start_index, end_index) pairs, inclusive.
    """
    t, x, y = map(np.asarray, (t, x, y))
    n = len(t)
    fixations = []
    breaks = np.where(np.diff(t) > max_gap_ms)[0]
    seg_starts = np.r_[0, breaks + 1]
    seg_ends = np.r_[breaks, n - 1]

    for s0, s1 in zip(seg_starts, seg_ends):
        i = s0
        while i <= s1:
            # smallest window that covers the minimum duration
            j = i
            while j <= s1 and t[j] - t[i] < min_duration_ms:
                j += 1
            if j > s1:
                break
            xmin, xmax = x[i:j + 1].min(), x[i:j + 1].max()
            ymin, ymax = y[i:j + 1].min(), y[i:j + 1].max()
            if (xmax - xmin) + (ymax - ymin) <= dispersion_px:
                # grow the window while dispersion stays under the threshold
                while j + 1 <= s1:
                    nxmin, nxmax = min(xmin, x[j + 1]), max(xmax, x[j + 1])
                    nymin, nymax = min(ymin, y[j + 1]), max(ymax, y[j + 1])
                    if (nxmax - nxmin) + (nymax - nymin) > dispersion_px:
                        break
                    xmin, xmax, ymin, ymax = nxmin, nxmax, nymin, nymax
                    j += 1
                fixations.append((i, j))
                i = j + 1
            else:
                i += 1
    return fixations


def fixations_for_trial(clean_samples, trial_start):
    disp_px = C.IDT_DISPERSION_DEG * px_per_degree()
    t = clean_samples["t"].to_numpy()
    x = clean_samples["x"].to_numpy()
    y = clean_samples["y"].to_numpy()
    idx = detect_fixations_idt(t, x, y, disp_px, C.IDT_MIN_DURATION_MS, C.MAX_GAP_MS)
    sample_ms = np.median(np.diff(t)) if len(t) > 1 else 0
    rows = []
    for k, (i, j) in enumerate(idx, start=1):
        rows.append({"fix_index": k,
                     "start_ms": t[i] - trial_start,
                     "end_ms": t[j] - trial_start,
                     # + one sample interval: the last sample also lasts one sample
                     "duration_ms": t[j] - t[i] + sample_ms,
                     "x": x[i:j + 1].mean(),
                     "y": y[i:j + 1].mean(),
                     "n_samples": j - i + 1})
    return pd.DataFrame(rows, columns=["fix_index", "start_ms", "end_ms", "duration_ms",
                                       "x", "y", "n_samples"])


# =====================================================================
# AOIs and measures
# =====================================================================
def assign_aoi(fix, aois):
    """Name of the AOI each fixation lands in ('none' if outside all AOIs)."""
    margin = C.AOI_MARGIN_DEG * px_per_degree()
    names = []
    for _, f in fix.iterrows():
        hit = "none"
        for a in aois:
            if (a["x"] - margin <= f["x"] <= a["x"] + a["w"] + margin and
                    a["y"] - margin <= f["y"] <= a["y"] + a["h"] + margin):
                hit = a["name"]
                break
        names.append(hit)
    return fix.assign(aoi=names)


def trial_measures(fix, trial_duration_ms):
    """Measures for one trial, independent of AOIs."""
    ppd = px_per_degree()
    n = len(fix)
    if n:
        amp = np.hypot(np.diff(fix["x"]), np.diff(fix["y"])) / ppd
    else:
        amp = np.array([])
    return {"n_fixations": n,
            "fixation_rate_per_s": n / (trial_duration_ms / 1000) if trial_duration_ms > 0 else np.nan,
            "mean_fix_duration_ms": fix["duration_ms"].mean() if n else np.nan,
            "total_fix_time_ms": fix["duration_ms"].sum(),
            "mean_saccade_amplitude_deg": amp.mean() if len(amp) else np.nan,
            "scanpath_length_deg": amp.sum()}


def aoi_visibility(samples_all, aois, trial_start):
    """For a scrolling page: when each AOI first came on screen (ms from trial start)
    and how long it was on screen in total. Uses the scroll value of every sample."""
    if "scroll" not in samples_all or samples_all.empty:
        return None
    t = samples_all["t"].to_numpy()
    sc = samples_all["scroll"].to_numpy()
    dt = np.diff(t, append=t[-1] + (np.median(np.diff(t)) if len(t) > 1 else 0))
    out = {}
    for a in aois:
        vis = (sc < a["y"] + a["h"]) & (sc + C.SCREEN_H_PX > a["y"])
        out[a["name"]] = (t[vis][0] - trial_start if vis.any() else np.nan, dt[vis].sum())
    return out


def aoi_measures(fix, aois, trial_duration_ms, visibility=None):
    """Per-AOI measures for one trial. With visibility (scrolling page) it adds:
    visible_ms, time_to_first_fix_after_visible_ms and dwell_share_of_visible."""
    rows = []
    total = fix["duration_ms"].sum()
    # a visit = an unbroken run of fixations in the same AOI
    run_id = (fix["aoi"] != fix["aoi"].shift()).cumsum() if len(fix) else pd.Series(dtype=int)
    for a in [x["name"] for x in aois]:
        in_aoi = fix[fix["aoi"] == a]
        hit = len(in_aoi) > 0
        rows.append({"aoi": a,
                     "fixated": int(hit),
                     "n_fixations": len(in_aoi),
                     "n_visits": run_id[fix["aoi"] == a].nunique() if hit else 0,
                     "dwell_time_ms": in_aoi["duration_ms"].sum(),
                     "dwell_share": in_aoi["duration_ms"].sum() / total if total > 0 else np.nan,
                     "time_to_first_fix_ms": in_aoi["start_ms"].iloc[0] if hit else np.nan,
                     "first_fix_duration_ms": in_aoi["duration_ms"].iloc[0] if hit else np.nan,
                     "mean_fix_duration_ms": in_aoi["duration_ms"].mean() if hit else np.nan})
        if visibility is not None:
            first_vis, vis_ms = visibility.get(a, (np.nan, 0.0))
            r = rows[-1]
            r["visible_ms"] = vis_ms
            r["time_to_first_fix_after_visible_ms"] = (r["time_to_first_fix_ms"] - first_vis
                                                       if hit else np.nan)
            r["dwell_share_of_visible"] = r["dwell_time_ms"] / vis_ms if vis_ms > 0 else np.nan
    return pd.DataFrame(rows)


def participant_summary(p):
    """Text block for the Method section."""
    if p is None:
        return "No data/participants.csv found."
    lines = [f"N = {len(p)}"]
    if "gender" in p:
        lines.append("Gender: " + ", ".join(f"{k}: {v}" for k, v in p["gender"].value_counts().items()))
    if "age" in p:
        a = p["age"].astype(float)
        lines.append(f"Age: M = {a.mean():.1f}, SD = {a.std(ddof=1):.1f}, range {a.min():.0f}-{a.max():.0f}")
    if "glasses" in p:
        lines.append("Vision correction: " + ", ".join(f"{k}: {v}" for k, v in p["glasses"].value_counts().items()))
    return "\n".join(lines)


# =====================================================================
# Plots
# =====================================================================
_img_cache = {}


def _load_img(stimulus):
    path = os.path.join(C.STIMULI_DIR, str(stimulus))
    if not os.path.exists(path):
        return None
    if path not in _img_cache:
        _img_cache[path] = plt.imread(path)
    return _img_cache[path]


def stim_size(stimulus):
    """(width, height) of the stimulus in px: the screen, or the whole page if it scrolls."""
    img = _load_img(stimulus)
    if img is None:
        return C.SCREEN_W_PX, C.SCREEN_H_PX
    return img.shape[1], img.shape[0]


def _figsize(stimulus, width=10):
    w, h = stim_size(stimulus)
    if h / w <= 1.2:
        return (width, 6)
    return (7, min(7 * h / w, 60))      # tall scrolling page


def _background(ax, stimulus):
    """Draw the stimulus. extent puts (0,0) at the top left, so y is inverted."""
    w, h = stim_size(stimulus)
    img = _load_img(stimulus)
    if img is not None:
        ax.imshow(img, extent=[0, w, h, 0])
    ax.set_xlim(0, w)
    ax.set_ylim(h, 0)   # inverted y-axis: 0 at the top like the gaze data
    ax.set_aspect("equal")
    ax.set_xlabel("x (px)")
    ax.set_ylabel("y (px)")


def _draw_aois(ax, aois):
    margin = C.AOI_MARGIN_DEG * px_per_degree()
    for a in aois:
        ax.add_patch(patches.Rectangle((a["x"], a["y"]), a["w"], a["h"],
                                       fill=False, ec="#1f77b4", lw=1.5))
        if margin > 0:
            ax.add_patch(patches.Rectangle((a["x"] - margin, a["y"] - margin),
                                           a["w"] + 2 * margin, a["h"] + 2 * margin,
                                           fill=False, ec="#1f77b4", lw=0.8, ls="--"))
        ax.text(a["x"] + 4, a["y"] + 4, a["name"], color="#1f77b4", va="top",
                fontsize=8, bbox=dict(fc="white", ec="none", alpha=0.7, pad=1))


def plot_raw(samples_all, fix, trial_start, stimulus, title, path):
    """Left: raw gaze over the stimulus. Right: x and y over time with fixations shaded."""
    fw, fh = _figsize(stimulus)
    tall = fh > 6
    fig, (a1, a2) = plt.subplots(1, 2, figsize=((fw + 6, fh) if tall else (15, 5)),
                                 gridspec_kw={"width_ratios": [fw, 6] if tall else [1.5, 1]})
    _background(a1, stimulus)
    sw, sh = stim_size(stimulus)
    ok = samples_all[samples_all["on_screen"]]
    off = samples_all[samples_all["valid"] & ~samples_all["on_screen"]]
    a1.plot(ok["x"], ok["y"], "-", color="red", lw=0.4, alpha=0.5)
    a1.scatter(ok["x"], ok["y"], s=4, color="red", label=f"valid on screen ({len(ok)})")
    if len(off):
        a1.scatter(off["x"].clip(0, sw), off["y"].clip(0, sh), s=12,
                   marker="x", color="orange", label=f"off screen ({len(off)})")
    a1.legend(loc="lower right", fontsize=8)
    a1.set_title(title)

    t = (samples_all["t"] - trial_start) / 1000
    xs = samples_all["x"].where(samples_all["valid"])
    ys = samples_all["y"].where(samples_all["valid"])
    a2.plot(t, xs, ".-", ms=2, lw=0.6, label="x")
    a2.plot(t, ys, ".-", ms=2, lw=0.6, label="y (page)" if "scroll" in samples_all else "y")
    if "scroll" in samples_all:
        a2.plot(t, samples_all["scroll"], "-", color="grey", lw=1, label="scroll position")
    for _, f in fix.iterrows():
        a2.axvspan(f["start_ms"] / 1000, f["end_ms"] / 1000, color="green", alpha=0.15, lw=0)
    inv = samples_all[~samples_all["valid"]]
    a2.plot((inv["t"] - trial_start) / 1000, np.zeros(len(inv)), "|", color="k", ms=8,
            label="invalid")
    a2.set_xlabel("time from trial start (s)")
    a2.set_ylabel("gaze position (px)")
    a2.set_title("gaze over time (green = fixations)")
    a2.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def plot_scanpath(fix, stimulus, aois, title, path):
    fig, ax = plt.subplots(figsize=_figsize(stimulus))
    _background(ax, stimulus)
    _draw_aois(ax, aois)
    if len(fix):
        ax.plot(fix["x"], fix["y"], "-", color="yellow", lw=1.5, alpha=0.9)
        sizes = 30 + fix["duration_ms"] * 1.2
        ax.scatter(fix["x"], fix["y"], s=sizes, color="red", alpha=0.5, ec="black")
        for _, f in fix.iterrows():
            ax.text(f["x"], f["y"], int(f["fix_index"]), ha="center", va="center",
                    fontsize=7, color="white", fontweight="bold")
    ax.set_title(f"{title}  ({len(fix)} fixations, circle size = duration)")
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def plot_heatmap(fix_all, stimulus, aois, title, path):
    """Duration-weighted fixation heatmap over all included participants."""
    sw, sh = stim_size(stimulus)
    grid = np.zeros((sh // 4, sw // 4))
    for _, f in fix_all.iterrows():
        gx, gy = int(f["x"] // 4), int(f["y"] // 4)
        if 0 <= gx < grid.shape[1] and 0 <= gy < grid.shape[0]:
            grid[gy, gx] += f["duration_ms"]
    grid = gaussian_filter(grid, sigma=C.HEATMAP_SIGMA_DEG * px_per_degree() / 4)
    fig, ax = plt.subplots(figsize=_figsize(stimulus))
    _background(ax, stimulus)
    if grid.max() > 0:
        grid = grid / grid.max()
        masked = np.ma.masked_less(grid, 0.05)
        im = ax.imshow(masked, extent=[0, sw, sh, 0], cmap="jet",
                       alpha=0.55, vmin=0, vmax=1)
        fig.colorbar(im, ax=ax, fraction=0.03, label="relative fixation time")
    _draw_aois(ax, aois)
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def plot_condition_bars(per_participant, measures, path, ylabel_map=None):
    """Mean over participants per condition, error bars = SD, dots = participants."""
    conds = sorted(per_participant["condition"].unique())
    fig, axes = plt.subplots(1, len(measures), figsize=(3.6 * len(measures), 4))
    axes = np.atleast_1d(axes)
    for ax, m in zip(axes, measures):
        means = [per_participant.loc[per_participant["condition"] == c, m].mean() for c in conds]
        sds = [per_participant.loc[per_participant["condition"] == c, m].std(ddof=1) for c in conds]
        ax.bar(range(len(conds)), means, yerr=sds, capsize=5, color="#9ecae1", ec="black")
        for k, c in enumerate(conds):
            vals = per_participant.loc[per_participant["condition"] == c, m]
            ax.scatter(np.full(len(vals), k) + np.random.uniform(-0.12, 0.12, len(vals)), vals,
                       color="black", s=14, zorder=3)
        ax.set_xticks(range(len(conds)))
        ax.set_xticklabels(conds, rotation=20)
        ax.set_title((ylabel_map or {}).get(m, m), fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


def plot_aoi_bars(aoi_pp, value, path, title, group="stimulus"):
    """Per stimulus (or condition): mean over participants per AOI, error bars = SD."""
    stims = sorted(aoi_pp[group].unique())
    n_aoi = aoi_pp["aoi"].nunique()
    fig, axes = plt.subplots(1, len(stims), figsize=(max(4, 0.6 * n_aoi) * len(stims), 4.5), squeeze=False)
    for ax, s in zip(axes[0], stims):
        d = aoi_pp[aoi_pp[group] == s].groupby("aoi", sort=False)[value].agg(["mean", "std"])
        ax.bar(d.index, d["mean"], yerr=d["std"], capsize=4, color="#fdae6b", ec="black")
        ax.set_title(str(s), fontsize=9)
        ax.tick_params(axis="x", rotation=45)
        plt.setp(ax.get_xticklabels(), ha="right")
    axes[0][0].set_ylabel(value)
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
