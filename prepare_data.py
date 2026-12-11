
from pathlib import Path
import pandas as pd

EXPORT = Path("export")
DATA = Path("data")

# Load the exported files
gaze = pd.read_csv(
    EXPORT / "eye_tracking_export_20261208_141826.csv"
)

participants = pd.read_csv(
    EXPORT / "eye_tracking_export_20261208_141826_participants.csv"
)

# Prevent accidental overwriting of original recordings
if DATA.exists():
    raise FileExistsError("The data folder already exists.")

DATA.mkdir()

# Save participant information without names
columns = [
    "id", "age", "gender", "glasses",
    "tracker", "accuracy_deg", "precision_deg",
    "valid_share", "sampling_rate_hz"
]

participants[
    [c for c in columns if c in participants.columns]
].to_csv(DATA / "participants.csv", index=False)

# Separate the recordings by participant
for pid, group in gaze.groupby("participant"):

    group = group.sort_values("timestamp")

    group[
        ["timestamp", "x", "y", "valid"]
    ].to_csv(DATA / f"{pid}.csv", index=False)

    trials = []

    # Ignore fixation crosses (trial 0)
    pages = group[
        (group["trial"] > 0) &
        group["stimulus"].notna()
    ]

    for trial, trial_data in pages.groupby("trial"):

        stimulus = trial_data["stimulus"].iloc[0]

        start = (
            trial_data["timestamp"]
            - trial_data["time_from_page_onset_ms"]
        ).median()

        end = trial_data["timestamp"].max()

        trials.append({
            "participant": pid,
            "trial": int(trial),
            "stimulus": stimulus,
            "condition": Path(stimulus).stem,
            "start_ms": start,
            "end_ms": end
        })

    pd.DataFrame(trials).to_csv(
        DATA / f"trials_{pid}.csv", index=False
    )

    print(f"{pid}: {len(group)} samples, {len(trials)} trials")

print("Data preparation completed successfully.")
