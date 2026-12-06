"""
Full analysis: load -> clean -> fixations (I-DT) -> AOI measures -> tables and plots.

    python run_analysis.py              all participants in data/
    python run_analysis.py P01          only P01 (use this for the pilot)
    python run_analysis.py --no-plots   tables only (faster)
    python run_analysis.py --demo       run on the fake data from make_test_data.py
"""
import glob
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats

import config as C
import eyetracking as et

MEASURE_LABELS = {
    "n_fixations": "Number of fixations",
    "fixation_rate_per_s": "Fixations per second",
    "mean_fix_duration_ms": "Mean fixation duration (ms)",
    "total_fix_time_ms": "Total fixation time (ms)",
    "mean_saccade_amplitude_deg": "Mean saccade amplitude (deg)",
    "scanpath_length_deg": "Scanpath length (deg)",
}
AOI_MEASURES = ["fixated", "n_fixations", "n_visits", "dwell_time_ms", "dwell_share",
                "time_to_first_fix_ms", "first_fix_duration_ms", "mean_fix_duration_ms",
                # only for a scrolling page:
                "visible_ms", "time_to_first_fix_after_visible_ms", "dwell_share_of_visible"]


def key_name(aoi, measure):
    return f"{aoi}_{measure}" if aoi else measure


def key_measures(trial_df, aoi_df):
    """One row per participant and condition with the measures in config.KEY_MEASURES.
    Trials are averaged within each participant first."""
    parts = []
    for aoi, m, _ in C.KEY_MEASURES:
        if aoi is None:
            if m not in trial_df:
                continue
            d = trial_df.groupby(["participant", "condition"])[m].mean()
        else:
            if aoi_df.empty or m not in aoi_df:
                continue
            d = aoi_df[aoi_df["aoi"] == aoi].groupby(["participant", "condition"])[m].mean()
        parts.append(d.rename(key_name(aoi, m)))
    return pd.concat(parts, axis=1).reset_index() if parts else None


def paired_tests(pp, measures, path):
    """Paired t-test, Wilcoxon and Cohen's dz when there are exactly two conditions."""
    conds = sorted(pp["condition"].unique())
    if len(conds) != 2:
        return
    rows = []
    for m in measures:
        wide = pp.pivot(index="participant", columns="condition", values=m).dropna()
        if len(wide) < 2:
            continue
        a, b = wide[conds[0]], wide[conds[1]]
        diff = a - b
        row = {"measure": m, "n": len(wide), f"mean_{conds[0]}": a.mean(),
               f"mean_{conds[1]}": b.mean(), "mean_diff": diff.mean()}
        if diff.std(ddof=1) > 0:
            tt = stats.ttest_rel(a, b)
            row.update({"t": tt.statistic, "df": len(wide) - 1, "p_ttest": tt.pvalue,
                        "cohens_dz": diff.mean() / diff.std(ddof=1)})
            try:
                row["p_wilcoxon"] = stats.wilcoxon(a, b).pvalue
            except ValueError:
                row["p_wilcoxon"] = np.nan
        rows.append(row)
    pd.DataFrame(rows).round(4).to_csv(path, index=False)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    make_plots = "--no-plots" not in sys.argv
    if "--demo" in sys.argv:   # fake data from make_test_data.py, kept apart from your real data
        C.DATA_DIR, C.RESULTS_DIR, C.PLOTS_DIR = "demo/data", "demo/results", "demo/plots"
    for d in ["", "raw", "scanpaths", "heatmaps"]:
        os.makedirs(os.path.join(C.PLOTS_DIR, d), exist_ok=True)
    os.makedirs(C.RESULTS_DIR, exist_ok=True)

    aois_all = et.load_aois()
    trials = et.load_trials()
    participants = et.load_participants()

    files = sorted(f for f in glob.glob(os.path.join(C.DATA_DIR, "*.csv"))
                   if not os.path.basename(f).startswith(("trials", "participants")))
    if args:
        files = [f for f in files if os.path.splitext(os.path.basename(f))[0] in args]
    if not files:
        sys.exit(f"No recordings found in {C.DATA_DIR}/")

    print(f"Pixels per degree: {et.px_per_degree():.1f}  "
          f"(I-DT dispersion {C.IDT_DISPERSION_DEG} deg = "
          f"{C.IDT_DISPERSION_DEG * et.px_per_degree():.0f} px, min {C.IDT_MIN_DURATION_MS} ms)")

    rec_info, quality_rows, fix_rows, trial_rows, aoi_rows = [], [], [], [], []

    for path in files:
        pid = os.path.splitext(os.path.basename(path))[0]
        rec, info = et.load_recording(path)
        rec_info.append({"participant": pid, **info, "n_samples": len(rec),
                         "valid_share_whole_recording": round(rec["valid"].mean(), 3)})
        print(f"\n{pid}: {len(rec)} samples, ~{info['sampling_rate_hz']} Hz, "
              f"time unit '{info['time_unit']}', coordinates '{info['coord_unit']}', "
              f"{rec['valid'].mean():.0%} valid")

        if C.STIMULUS_COL:
            tr = et.trials_from_stimulus_column(rec, pid)
        elif trials is not None:
            tr = et.trial_windows(trials, pid, rec, info)
        else:
            sys.exit("No trial timing: add data/trials.csv or set STIMULUS_COL in config.py")
        if tr.empty:
            print(f"  ! no trials for {pid} in the trials file")
            continue

        tr = tr[~tr["condition"].isin(C.EXCLUDE_CONDITIONS)]
        for _, t in tr.iterrows():
            seg = rec[(rec["t"] >= t["start_ms"]) & (rec["t"] <= t["end_ms"])]
            stim = t["stimulus"]
            aois = aois_all.get(str(stim), [])
            dur = t["end_ms"] - t["start_ms"]
            if seg.empty:
                print(f"  ! trial {t['trial']} ({stim}): no samples in its time window. "
                      f"Check that trials.csv uses the same clock as the recording.")
            clean_seg, seg_all = et.clean(seg)
            q = et.quality(seg_all)
            excluded = q["usable_share"] < C.MIN_VALID_SHARE
            key = {"participant": pid, "trial": t["trial"], "stimulus": stim,
                   "condition": t["condition"]}
            quality_rows.append({**key, "duration_ms": dur, **q, "excluded": excluded})

            fix = et.fixations_for_trial(clean_seg, t["start_ms"])
            fix = et.assign_aoi(fix, aois)
            for _, f in fix.iterrows():
                fix_rows.append({**key, **f.to_dict()})

            if make_plots:
                title = f"{pid} trial {t['trial']} - {stim} ({t['condition']})"
                fname = f"{pid}_t{int(t['trial']):02d}_{os.path.splitext(str(stim))[0]}.png"
                et.plot_raw(seg_all, fix, t["start_ms"], stim,
                            title + f"  usable {q['usable_share']:.0%}" +
                            ("  EXCLUDED" if excluded else ""),
                            os.path.join(C.PLOTS_DIR, "raw", fname))
                et.plot_scanpath(fix, stim, aois, title, os.path.join(C.PLOTS_DIR, "scanpaths", fname))

            if excluded:
                print(f"  - trial {t['trial']} ({stim}) excluded: only {q['usable_share']:.0%} usable samples")
                continue
            extra = {}
            if "response_time_ms" in t:
                rt = pd.to_numeric(t["response_time_ms"], errors="coerce")
                extra["decision_time_ms"] = rt
            if "answer" in t:
                extra["bought"] = {"yes": 1, "no": 0}.get(str(t["answer"]), np.nan)
            trial_rows.append({**key, "duration_ms": dur, **extra, **et.trial_measures(fix, dur)})
            if aois:
                vis = et.aoi_visibility(seg_all, aois, t["start_ms"])
                am = et.aoi_measures(fix, aois, dur, vis)
                for _, r in am.iterrows():
                    aoi_rows.append({**key, **r.to_dict()})

    # ------------------------------------------------------------ tables
    R = C.RESULTS_DIR
    pd.DataFrame(rec_info).to_csv(f"{R}/recordings.csv", index=False)
    quality_df = pd.DataFrame(quality_rows)
    quality_df.to_csv(f"{R}/data_quality.csv", index=False)
    fix_df = pd.DataFrame(fix_rows)
    fix_df.round(2).to_csv(f"{R}/fixations.csv", index=False)
    trial_df = pd.DataFrame(trial_rows)
    trial_df.round(2).to_csv(f"{R}/trial_measures.csv", index=False)
    aoi_df = pd.DataFrame(aoi_rows)
    aoi_df.round(2).to_csv(f"{R}/aoi_measures.csv", index=False)

    with open(f"{R}/participants_summary.txt", "w") as f:
        f.write(et.participant_summary(participants) + "\n")
        f.write(f"\nTrials: {len(quality_df)} recorded, {int(quality_df['excluded'].sum())} excluded "
                f"(< {C.MIN_VALID_SHARE:.0%} usable samples)\n")

    if trial_df.empty:
        sys.exit("No usable trials. Look at plots/raw/ and results/data_quality.csv.")

    # Average trials within each participant first, then summarise across participants.
    measures = list(MEASURE_LABELS)
    pp = trial_df.groupby(["participant", "condition"])[measures].mean().reset_index()
    pp.round(2).to_csv(f"{R}/per_participant_by_condition.csv", index=False)
    summary = pp.groupby("condition")[measures].agg(["mean", "std"]).round(2)
    summary.to_csv(f"{R}/summary_by_condition.csv")

    if not aoi_df.empty:
        aoi_m = [m for m in AOI_MEASURES if m in aoi_df]
        aoi_pp = aoi_df.groupby(["participant", "condition", "aoi"], sort=False)[aoi_m].mean().reset_index()
        aoi_pp.round(3).to_csv(f"{R}/aoi_per_participant.csv", index=False)
        aoi_summary = aoi_pp.groupby(["condition", "aoi"], sort=False)[aoi_m].agg(["mean", "std"]).round(2)
        aoi_summary.to_csv(f"{R}/summary_aoi.csv")

    paired_tests(pp, measures, f"{R}/paired_tests.csv")

    # ------------------------------------------------------------ key measures
    key = key_measures(trial_df, aoi_df)
    if key is not None:
        key.round(3).to_csv(f"{R}/key_measures_per_participant.csv", index=False)
        cols = [c for c in key.columns if c not in ("participant", "condition")]
        key_summary = key.groupby("condition")[cols].agg(["mean", "std"]).round(2)
        key_summary.to_csv(f"{R}/key_measures_summary.csv")
        paired_tests(key, cols, f"{R}/key_measures_tests.csv")

    # ------------------------------------------------------------ group plots
    if make_plots:
        et.plot_condition_bars(pp, measures, f"{C.PLOTS_DIR}/measures_by_condition.png", MEASURE_LABELS)
        if key is not None:
            labels = {key_name(a, m): lab for a, m, lab in C.KEY_MEASURES}
            et.plot_condition_bars(key, cols, f"{C.PLOTS_DIR}/key_measures.png", labels)
        if not fix_df.empty:
            incl = quality_df.loc[~quality_df["excluded"], ["participant", "trial"]]
            fix_incl = fix_df.merge(incl, on=["participant", "trial"])
            for stim, g in fix_incl.groupby("stimulus"):
                et.plot_heatmap(g, stim, aois_all.get(str(stim), []),
                                f"{stim}: all participants (n = {g['participant'].nunique()})",
                                os.path.join(C.PLOTS_DIR, "heatmaps",
                                             f"{os.path.splitext(str(stim))[0]}.png"))
        if not aoi_df.empty:
            et.plot_aoi_bars(aoi_pp, "dwell_share", f"{C.PLOTS_DIR}/aoi_dwell_share.png",
                             "Share of fixation time per AOI (mean, SD over participants)", group="condition")
            et.plot_aoi_bars(aoi_pp, "time_to_first_fix_ms", f"{C.PLOTS_DIR}/aoi_time_to_first_fix.png",
                             "Time to first fixation per AOI (ms)", group="condition")
            et.plot_aoi_bars(aoi_pp, "fixated", f"{C.PLOTS_DIR}/aoi_fixated.png",
                             "Share of people who fixated each AOI", group="condition")
            if "dwell_share_of_visible" in aoi_pp:
                et.plot_aoi_bars(aoi_pp, "dwell_share_of_visible", f"{C.PLOTS_DIR}/aoi_dwell_share_of_visible.png",
                                 "Share of its on-screen time that each AOI was looked at", group="condition")
                et.plot_aoi_bars(aoi_pp, "time_to_first_fix_after_visible_ms",
                                 f"{C.PLOTS_DIR}/aoi_time_to_first_fix_after_visible.png",
                                 "Time from AOI coming on screen to first fixation (ms)", group="condition")
        if not fix_df.empty:
            # one heatmap per condition over all products (the layout is the same on every page)
            for cond, g in fix_incl.groupby("condition"):
                stim = sorted(g["stimulus"].unique())[0]
                et.plot_heatmap(g, stim, aois_all.get(str(stim), []),
                                f"{cond}: all products, all participants "
                                f"(n = {g['participant'].nunique()}, background: {stim})",
                                os.path.join(C.PLOTS_DIR, "heatmaps", f"condition_{cond}.png"))

    print("\n" + open(f"{R}/participants_summary.txt").read())
    print("Summary by condition (mean / SD over participants):")
    print(summary.to_string())
    if key is not None:
        print("\nKey measures (mean / SD over participants):")
        print(key_summary.T.to_string())
    print(f"\nTables in {R}/, figures in {C.PLOTS_DIR}/")


if __name__ == "__main__":
    main()
