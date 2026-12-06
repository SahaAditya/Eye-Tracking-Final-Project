"""
Settings for the eye-tracking analysis. Edit this file, not the other scripts.

Folder layout the scripts expect:

    data/
        P01.csv, P02.csv, ...     one gaze recording per participant
        trials.csv                which stimulus was on screen when (see below)
        participants.csv          id, gender, age, glasses (no names!)
    stimuli/
        image1.png, ...           the images you showed, full screen
    aois.json                     areas of interest per stimulus

Output goes to results/ (tables) and plots/ (figures).
"""

# ---------------------------------------------------------------- columns
# Open one recording and check the header. Change these names if they differ.
TIME_COL = "timestamp"
X_COL = "x"                 # gaze on the SCREEN in pixels
Y_COL = "y"
VALID_COL = "valid"
# Scroll position of the page (px) at each sample. Gaze is mapped to page
# coordinates as page_y = y + scroll. Set to None for pages that do not scroll.
SCROLL_COL = "scroll_y"

# Time unit of TIME_COL: "s", "ms", "us", or "auto" (guessed from the sampling interval)
TIME_UNIT = "auto"

# If the recording already has a column that says which stimulus was shown,
# put its name here and trials.csv is not needed. Otherwise leave None.
STIMULUS_COL = None

# Trial timing comes from data/trials.csv and/or data/trials_*.csv
# (show_stimuli.py writes data/trials_<participant>.csv for you).
# Columns: participant, trial, stimulus, condition, start, end
# start/end use the same clock and unit as TIME_COL in the recording.
# If they are relative to the start of the recording instead, set this to True.
TRIAL_TIMES_RELATIVE = False
# Shift added to every trial start/end (in ms) if the two clocks are slightly off.
TRIAL_TIME_OFFSET_MS = 0.0
# Skip this much at the start of every trial (the eyes are still moving to the new image).
TRIAL_SKIP_START_MS = 0.0

# Condition of each stimulus, used when trials.csv has no condition column
# or when STIMULUS_COL is used. Example: {"face_1.png": "faces", "text_1.png": "text"}
STIMULUS_CONDITIONS = {}

# ---------------------------------------------------------------- screen
SCREEN_W_PX = 2256
SCREEN_H_PX = 1504
SCREEN_W_CM = 28.5          # visible width of the display, measure it with a ruler
VIEW_DISTANCE_CM = 60.0     # eye to screen distance during recording

# Gaze coordinates: "px" for pixels, "norm" for 0..1, or "auto"
COORD_UNIT = "auto"

# ---------------------------------------------------------------- cleaning
# A trial is excluded when less than this share of its samples is valid and on screen.
MIN_VALID_SHARE = 0.70

# ---------------------------------------------------------------- fixations (I-DT)
# Dispersion threshold in degrees of visual angle, and minimum fixation duration.
# Set the dispersion a bit above your measured accuracy/precision from the Lab 2 test.
IDT_DISPERSION_DEG = 1.5
IDT_MIN_DURATION_MS = 100
# Samples further apart than this (e.g. a blink) are never joined into one fixation.
MAX_GAP_MS = 75

# ---------------------------------------------------------------- AOIs
# Grow every AOI by this many degrees on each side to absorb tracker inaccuracy.
# Keep it smaller than half the gap between neighbouring AOIs.
AOI_MARGIN_DEG = 0.5

# ---------------------------------------------------------------- recording (record_session.py)
# The page scrolls by itself: HOLD_TOP_S at the top, then SCROLL_SPEED_PX_S down
# to the end, then HOLD_BOTTOM_S at the bottom. Same for everyone.
SCROLL_SPEED_PX_S = 180
HOLD_TOP_S = 4.0
HOLD_BOTTOM_S = 3.0
# Tobii calibration tool and how it is started: -G = guest calibration (one fresh
# calibration per person, your own Tobii profile is not changed), -C = recalibrate
# the current profile, -N = new profile.
TOBII_CONFIG_EXE = r"C:\Program Files\Tobii\Tobii EyeX\Tobii.Configuration.exe"
TOBII_CALIBRATE_ARGS = ["-G"]
TOBII_STREAM_ENGINE_DLL = r"C:\Program Files\Tobii\Tobii EyeX\tobii_stream_engine.dll"
# Accuracy check after calibration: points shown for this long each (s).
VALIDATION_POINT_S = 1.5

# ---------------------------------------------------------------- study
# Trials with these conditions are not analysed.
EXCLUDE_CONDITIONS = ["practice"]

# The measures that answer the research question:
# (AOI or None for a trial-level measure, column name, label)
# On a scrolling page every section is on screen for a different time, so the
# "..._after_visible" and "..._of_visible" measures correct for that.
KEY_MEASURES = [
    ("storage_prices", "time_to_first_fix_after_visible_ms", "Prices: time to first fixation after visible (ms)"),
    ("storage_prices", "dwell_share_of_visible", "Prices: share of their on-screen time looked at"),
    ("offers", "dwell_share_of_visible", "Partner offers: share of on-screen time looked at"),
    ("hero_image", "dwell_share_of_visible", "Hero image: share of on-screen time looked at"),
    ("faq", "dwell_share_of_visible", "FAQ: share of on-screen time looked at"),
    ("footnotes", "fixated", "Small print fixated (share of people)"),
]

# ---------------------------------------------------------------- plots
HEATMAP_SIGMA_DEG = 1.5     # blur of the heatmap
STIMULI_DIR = "stimuli"
DATA_DIR = "data"
AOI_FILE = "aois.json"
RESULTS_DIR = "results"
PLOTS_DIR = "plots"
