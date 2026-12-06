# Eye-tracking final project: analysis code

## Install

    pip install -r requirements.txt

## Study
**Research question:** Does a scarcity message ("Only 2 left in stock") on a product page change how people look at the price and how fast they decide to buy?

- 8 products, each in two versions that differ only in the badge text: scarcity ("Only 2 left in stock") or neutral ("In stock, ready to ship"). The badges have the same size, colour and position.
- Counterbalanced: list A has products 1-4 with scarcity and 5-8 neutral, list B the reverse. Give P01 and P03 list A, P02 and P04 list B. Nobody sees the same product twice.
- Task: "Would you buy this product?" Y or N, max 15 s per page. One practice page first (not analysed).
- AOIs: image, title, price, badge, button.

## 1. Make the stimuli and test the pipeline

    python make_stimuli.py          # stimuli/, aois.json, lists.csv
    python make_test_data.py        # fake recordings in demo/
    python run_analysis.py --demo

Open `demo/plots/` to see what you will get. The fake numbers mean nothing. Delete `demo/` once you have real data.

To use real product photos instead of the drawings, put square photos in `product_photos/` named p01.jpg ... p08.jpg and practice.jpg, then run `make_stimuli.py` again.

## 2. Settings

Edit `config.py`:
- screen resolution, screen width in cm and viewing distance. The stimuli are made at the resolution in config, so set it before running `make_stimuli.py`.
- the column names in your Hengam recording (open one CSV and check the header)
- `IDT_DISPERSION_DEG`: set it a bit above the accuracy you measured with the Lab 2 test

Write `data/participants.csv` (no names):

```
id,gender,age,glasses
P01,female,24,none
```

## 3. Record

1. Seat the participant about 60 cm from the screen and calibrate.
2. Start the Hengam recording.
3. Run `python show_stimuli.py P01 --list A` (P02 with `--list B`, and so on).
4. Stop the recording and save it as `data/P01.csv`.

`show_stimuli.py` writes `data/trials_P01.csv` with the exact on-screen time of each page, the answer and the decision time.

**Check the clocks in the pilot.** The trial times only line up with the gaze data if the Hengam timestamps are also Unix time. If `run_analysis.py` says "no samples in its time window":
- if the recording timestamps start near 0, set `TRIAL_TIMES_RELATIVE = True` and write trial times relative to the recording start, or
- shift them with `TRIAL_TIME_OFFSET_MS`.

## 4. Pilot

    python run_analysis.py P01

Look at `plots/raw/`: gaze should land on the image content, not shifted or spread out. Check `results/data_quality.csv` and `results/recordings.csv` (sampling rate, % valid). Adjust AOI size and the I-DT settings if needed.

## 5. Full analysis

    python run_analysis.py

### What it does
1. Loads each recording, converts time to ms and coordinates to pixels.
2. Cuts it into trials with the trials file.
3. Cleans: drops invalid samples and samples outside the screen. A trial with less than `MIN_VALID_SHARE` usable samples is excluded and listed.
4. Detects fixations with I-DT (Salvucci & Goldberg, 2000): dispersion `IDT_DISPERSION_DEG`, minimum duration `IDT_MIN_DURATION_MS`, never across gaps longer than `MAX_GAP_MS`.
5. Assigns each fixation to an AOI (AOIs grown by `AOI_MARGIN_DEG` for tracker inaccuracy).
6. Computes measures, averages trials within each participant, then gives mean and SD across participants.

### Outputs

`results/`
| file | content |
|---|---|
| participants_summary.txt | N, gender, mean age (SD, range), glasses: ready for the Method section |
| recordings.csv | sampling rate and % valid per recording |
| data_quality.csv | per trial: valid, off-screen and usable share, excluded yes/no |
| fixations.csv | every fixation: start, duration, x, y, AOI |
| trial_measures.csv | per trial: number of fixations, fixation rate, mean fixation duration, saccade amplitude, scanpath length |
| aoi_measures.csv | per trial and AOI: fixated, fixations, visits, dwell time and share, time to first fixation, first fixation duration |
| summary_by_condition.csv / summary_aoi.csv | mean and SD across participants |
| paired_tests.csv | paired t-test, Wilcoxon, Cohen's dz for the general measures |
| **key_measures_summary.csv** | the measures for the research question, mean and SD per condition |
| **key_measures_tests.csv** | scarcity vs neutral: paired t-test, Wilcoxon, Cohen's dz |

`plots/`
- `raw/`: raw gaze over the stimulus plus x/y over time with fixations shaded (y axis inverted)
- `scanpaths/`: numbered fixations, circle size = duration, AOIs drawn
- `heatmaps/`: duration-weighted heatmap per stimulus over all participants
- `heatmaps/condition_scarcity.png` and `condition_neutral.png`: all products together (same layout)
- **`key_measures.png`**: the main results figure
- `measures_by_condition.png`, `aoi_dwell_share.png`, `aoi_time_to_first_fix.png`

### Key measures (set in `config.KEY_MEASURES`)
| measure | why |
|---|---|
| time to first fixation on price | does the badge delay the price check? |
| share of fixation time on price | how much attention the price gets overall |
| visits to price | re-checking the price = careful comparison |
| badge fixated, dwell time on badge | is the scarcity message read more than the neutral one? |
| decision time | does scarcity rush the decision? |
| would buy | purchase intention (behavioural, not eye tracking) |

With 4 participants, treat the tests as descriptive. The Wilcoxon test cannot go below p = 0.125 with n = 4.

## Data rules
Do not put `data/` in the submission zip, and delete all recordings by 11 January 2027.
