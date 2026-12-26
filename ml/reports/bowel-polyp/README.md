# Bowel polyp: model report

Marks polyps in colonoscopy footage and follows each one from frame to frame.

Version `57daea02c3`, yolo11s, passed its quality gates.

**Use:** learning and research. **Not for:** diagnosis, treatment decisions, or people unlike those described below.

## 1. Data

|  |  |
|---|---|
| Source | [Kvasir-SEG, Kvasir and HyperKvasir (Simula)](https://datasets.simula.no/kvasir-seg/) |
| Who | 1,000 bowel endoscopy frames with a polyp and 500 of a normal bowel, from hospitals in Norway |
| Size | 1,456 images from 1,448 groups of near copies |
| Fingerprint | `ba1715993d892141` |

## 2. Decisions

| What we saw | What we did | Result |
|---|---|---|
| Pictures of the same person, or near copies, look alike. | Everything known to belong together is kept in one split. | Known copies cannot flatter the test. Where the data does not name patients, that is listed under the limits. |
| The polyp images contain no normal bowel, so false alarms could not be measured. | Added normal frames from Kvasir and videos from HyperKvasir. | Tested on frames with and without polyps, and on whole videos. |
| One of the two healthy test videos was marked several times. | Kept the model on, because it passes the gates set beforehand, and listed the false alarms under its limits. | The next version needs more healthy footage, and a gate on false marks in videos. |

## 3. Model

| Setting | Value |
|---|---|
| base model | yolo11s.pt |
| image size | 320 |
| batch | 16 |
| epochs | 80 |
| patience | 20 |

Boxes scoring 0.25 or more are shown.

## 4. Results

291 images held out of training and threshold setting, and 12 videos.

| Measure | Value | 95% interval |
|---|---|---|
| Sensitivity (cases caught) | 0.920 | 0.875 to 0.956 |
| Specificity (healthy cleared) | 0.967 | 0.923 to 1.000 |
| Box overlap (IoU) | 0.825 | 0.800 to 0.849 |
| Polyp videos where something was marked | 1.000 | 0.723 to 1.000 |
| False boxes per image | 0.058 | 0.031 to 0.089 |

Test images: 91 normal, 200 polyp.

The videos have no marked positions, so the marks in them could not be checked one by one.

| Test video | Shows | Frames read | Marks followed |
|---|---|---|---|
| 1 | normal | 96 | 0 |
| 2 | normal | 271 | 5 |
| 3 | polyp | 143 | 1 |
| 4 | polyp | 225 | 3 |
| 5 | polyp | 245 | 2 |
| 6 | polyp | 251 | 5 |
| 7 | polyp | 295 | 1 |
| 8 | polyp | 60 | 1 |
| 9 | polyp | 209 | 5 |
| 10 | polyp | 201 | 9 |
| 11 | polyp | 224 | 5 |
| 12 | polyp | 226 | 6 |

## 5. Quality gates

| Measure | Needed | Got |  |
|---|---|---|---|
| Sensitivity (cases caught) | at least 0.8 | 0.920 | passed |
| Specificity (healthy cleared) | at least 0.85 | 0.967 | passed |
| Box overlap (IoU) | at least 0.55 | 0.825 | passed |
| Polyp videos where something was marked | at least 0.75 | 1.000 | passed |

## 6. Limits

- The normal frames all show one part of the bowel, the caecum. False alarms elsewhere may be more common.
- The data does not say which frames or videos come from the same person, so the results may be somewhat too good.
- Flat and very small polyps, which doctors also miss most often, are rare in the training data.
- It marked 5 spots that were not there in 1 of 2 test videos of healthy people.

## 7. Rebuild

```bash
cd ml && dvc repro image-report@bowel-polyp
```
