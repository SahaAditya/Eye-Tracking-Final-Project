# Eye-tracking final project

Five people each view three product pages, 15 s each, in a random order. Each
page fits on one screen and does not scroll. A Tobii Eye Tracker 5 records where
they look.

**Research question:** Does a scarcity label placed directly above the Add to
Cart button draw attention, how quickly, and does that change with how the label
is worded? How does attention spread over the rest of the product page?

- Stimuli: `stimuli/product_page_1.png` to `_3.png`, each exactly one screen (2256 x 1504). Original, fictional "Sample Store" pages with the same standard layout: image gallery on the left; title and rating, price, colour, storage, the scarcity label, Add to Cart and delivery info on the right.

  | page | product | price | scarcity label |
  |---|---|---|---|
  | 1 | Aurora Duo (dual-screen phone) | €1,999 | Only 2 left in stock – hurry up! |
  | 2 | Aurora Pro (phone) | €1,299 | Hurry! Just 3 items left |
  | 3 | Aurora Tab (tablet) | €799 | Almost sold out: last one in stock! |

  Products, values and label texts are set in `PRODUCTS` in `make_page.py`.
- Each person sees all three pages in a random order. Each page is shown for `VIEW_S` = 15 s, after a 1 s fixation cross.
- AOIs (9 per page): nav, gallery, title_rating, price, colour, storage, add_to_cart, scarcity_label, delivery. Stored in `aois.json`. The label and the button sit close together, so their AOIs overlap after the margin; a fixation in the overlap counts as add_to_cart.
- In the analysis each page is its own condition (`product_page_1` etc.), so the results compare the three label wordings.

## Install

    python -m pip install -r requirements.txt

(On Python 3.14 use `pygame-ce`, as listed. It is imported as `pygame`.)

Tobii Experience must be installed and the Eye Tracker 5 plugged in. The recorder reads
the gaze through Tobii's own Stream Engine library, so Hengam is not needed.

## 1. Settings and pages

Edit `config.py`:
- `SCREEN_W_PX` and `SCREEN_H_PX`: the resolution of the screen with the tracker (currently 2256 x 1504). `SCREEN_W_CM`: measure the visible width with a ruler. `VIEW_DISTANCE_CM`: about 60.
- `VIEW_S`: how long each page is shown (15 s).
- `TOBII_CALIBRATE_ARGS`: `-G` runs a fresh guest calibration for each person.

Then build the pages and their AOIs. Run this again whenever you change the resolution:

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
4. **Pages.** Press SPACE. The three pages follow in a random order, each after a 1 s fixation cross, 15 s each (about 48 s in total). ESC stops the run without saving.
5. **Saved.** Press **N** for the next person, **E** to export everything to one CSV and quit, or Q to quit without exporting.

Files written:

| file | content |
|---|---|
| `data/P01.csv` ... | gaze: `timestamp` (Unix ms), `x`, `y` (screen px), `valid` |
| `data/trials_P01.csv` | which page was on screen when (one row per page, in the order shown) |
| `data/participants.csv` | id, name, age, gender, glasses, date, accuracy, precision, % valid, sampling rate |
| `export/eye_tracking_export_<date>.csv` | everyone in one file, plus the page on screen and the AOI looked at |

You can quit and restart between people. IDs continue from the last one in `data/`.

Tips: sit about 60 cm away and keep the head still. Turn off the Tobii gaze overlay or bubble so it is not visible during the recording. Close other apps that use the tracker.

## 4. Analysis

    python run_analysis.py            # everyone
    python run_analysis.py P01        # one person (check after the first recording)

### Outputs

`results/`

| file | content |
|---|---|
| participants_summary.txt | N, gender, age, glasses, for the Method section |
| recordings.csv | sampling rate and % valid per person |
| data_quality.csv | valid, off-screen and usable share; excluded yes/no |
| fixations.csv | every fixation: time, duration, page x/y, AOI |
| trial_measures.csv | number of fixations, fixation rate, mean fixation duration, saccade amplitude, scanpath length |
| aoi_measures.csv | per person and AOI: fixated, fixations, visits, dwell time and share, time to first fixation |
| summary_aoi.csv | mean and SD over people per AOI |
| **key_measures_summary.csv** | the measures in `config.KEY_MEASURES` |

`plots/`
- `raw/`: raw gaze on the page plus x and y over time
- `scanpaths/`: numbered fixations on the page, one per person
- `heatmaps/`: duration-weighted heatmap of all people, one per page
- `aoi_time_to_first_fix.png`, `aoi_fixated.png`, `aoi_dwell_share.png`
- `key_measures.png`

With 5 people, report the results descriptively (mean, SD, per-person dots).

## Files

| file | what it does |
|---|---|
| `make_page.py` | builds the three product pages and `aois.json` |
| `record_session.py` | asks for the name, calibrates, shows the pages, records, and exports |
| `tobii_gaze.py` | reads gaze from the Tobii Eye Tracker 5 (Stream Engine), or the mouse for testing |
| `run_analysis.py`, `eyetracking.py` | the analysis |
| `make_test_data.py` | fake data for testing |
| `old_scarcity_study/` | the earlier 8-product scarcity design (not used) |

## Data rules
`data/`, `export/`, `results/` and `plots/` contain names or data derived from the recordings. They are in `.gitignore`. Never upload them or put them in the submission zip. Delete all recordings by 11 January 2027.
