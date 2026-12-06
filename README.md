# Eye-tracking final project

Five people each view one long, detailed phone product page while it scrolls from
top to bottom at a fixed speed. A Tobii Eye Tracker 5 records where they look.

**Research question:** How do people spread their attention over a long, detailed
product page? Which parts get looked at (prices, offers, product image, FAQ, small
print) and how quickly after they come on screen?

- Stimulus: `stimuli/product_page.png`. It is an original, fictional "Sample Store" page laid out like a typical online phone shop: partner offers, title, product image and highlights, colour, storage and prices, trade-in, payment, protection plan, delivery, Add to Bag, model comparison, FAQ, small print and footer.
- Everyone sees the same page. It stays at the top for 4 s, scrolls down at 180 px/s, then stays at the bottom for 3 s (about 43 s in total).
- AOIs: one per page section (16), stored in `aois.json`.

## Install

    python -m pip install -r requirements.txt

(On Python 3.14 use `pygame-ce`, as listed. It is imported as `pygame`.)

Tobii Experience must be installed and the Eye Tracker 5 plugged in. The recorder reads
the gaze through Tobii's own Stream Engine library, so Hengam is not needed.

## 1. Settings and page

Edit `config.py`:
- `SCREEN_W_PX` and `SCREEN_H_PX`: the resolution of the screen with the tracker (currently 2256 x 1504). `SCREEN_W_CM`: measure the visible width with a ruler. `VIEW_DISTANCE_CM`: about 60.
- `SCROLL_SPEED_PX_S`, `HOLD_TOP_S`, `HOLD_BOTTOM_S`: the scrolling.
- `TOBII_CALIBRATE_ARGS`: `-G` runs a fresh guest calibration for each person.

Then build the page and its AOIs. Run this again whenever you change the resolution:

    python make_page.py

## 2. Test without the tracker (optional)

    python make_test_data.py          # fake recordings for 5 people in demo/
    python run_analysis.py --demo     # results in demo/results, figures in demo/plots
    python record_session.py --mouse  # try the recorder, with the mouse as "gaze"

## 3. Record

    python record_session.py

For each person:
1. **Name.** Type the name of the person being tracked, then age, gender and glasses (Enter skips).
2. **Calibrate.** Press SPACE and the Tobii calibration opens. Follow the dots. S skips it.
3. **Accuracy check.** Look at 5 dots. The screen shows the accuracy in degrees and a live red gaze dot. SPACE continues, C calibrates again, V checks again. Aim for an accuracy below `IDT_DISPERSION_DEG` (1.5°).
4. **Page.** Press SPACE. A fixation cross appears for 1 s, then the page scrolls by itself. ESC stops the run without saving.
5. **Saved.** Press **N** for the next person, **E** to export everything to one CSV and quit, or Q to quit without exporting.

Files written:

| file | content |
|---|---|
| `data/P01.csv` ... | gaze: `timestamp` (Unix ms), `x`, `y` (screen px), `valid`, `scroll_y` |
| `data/trials_P01.csv` | when the page was on screen, scroll speed, page height |
| `data/participants.csv` | id, name, age, gender, glasses, date, accuracy, precision, % valid, sampling rate |
| `export/eye_tracking_export_<date>.csv` | everyone in one file, plus `page_x`, `page_y` (gaze on the page) and the AOI looked at |

You can quit and restart between people. IDs continue from the last one in `data/`.

Tips: sit about 60 cm away and keep the head still. Turn off the Tobii gaze overlay or bubble so it is not visible during the recording. Close other apps that use the tracker.

## 4. Analysis

    python run_analysis.py            # everyone
    python run_analysis.py P01        # one person (check after the first recording)

Because the page scrolls, gaze on the screen is mapped to the page: `page_y = y + scroll_y`.
Fixations (I-DT) are detected in page coordinates, so a fixation on text that moves up the screen stays one fixation.

### Outputs

`results/`

| file | content |
|---|---|
| participants_summary.txt | N, gender, age, glasses, for the Method section |
| recordings.csv | sampling rate and % valid per person |
| data_quality.csv | valid, off-screen and usable share; excluded yes/no |
| fixations.csv | every fixation: time, duration, page x/y, AOI |
| trial_measures.csv | number of fixations, fixation rate, mean fixation duration, saccade amplitude, scanpath length |
| aoi_measures.csv | per person and AOI: fixated, fixations, visits, dwell time and share, time to first fixation, plus the scrolling measures below |
| summary_aoi.csv | mean and SD over people per AOI |
| **key_measures_summary.csv** | the measures in `config.KEY_MEASURES` |

Scrolling measures (each section is on screen for a different time):
- `visible_ms`: how long the AOI was on screen.
- `time_to_first_fix_after_visible_ms`: time from the AOI coming on screen to the first fixation on it.
- `dwell_share_of_visible`: fixation time on the AOI divided by its on-screen time.

`plots/`
- `raw/`: raw gaze on the whole page plus x, y and scroll position over time
- `scanpaths/`: numbered fixations on the page, one per person
- `heatmaps/product_page.png`: duration-weighted heatmap of all people
- `aoi_dwell_share_of_visible.png`, `aoi_time_to_first_fix_after_visible.png`, `aoi_fixated.png`, `aoi_dwell_share.png`
- `key_measures.png`

With 5 people, report the results descriptively (mean, SD, per-person dots).

## Files

| file | what it does |
|---|---|
| `make_page.py` | builds the product page and `aois.json` |
| `record_session.py` | asks for the name, calibrates, runs the scrolling page, records, and exports |
| `tobii_gaze.py` | reads gaze from the Tobii Eye Tracker 5 (Stream Engine), or the mouse for testing |
| `run_analysis.py`, `eyetracking.py` | the analysis |
| `make_test_data.py` | fake data for testing |
| `old_scarcity_study/` | the earlier 8-product scarcity design (not used) |

## Data rules
`data/`, `export/`, `results/` and `plots/` contain names or data derived from the recordings. They are in `.gitignore`. Never upload them or put them in the submission zip. Delete all recordings by 11 January 2027.
