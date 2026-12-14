# Prediction model

## Predicting tonight's value in the evening (trained before 2026-09-01, tested on 96 nights after)

Mean absolute error on the test nights (lower is better):

- HRV: model 7.13 ms (R² -0.04); without training type 6.78; guess = my baseline 7.14; guess = last night 7.50
- RHR: model 1.83 bpm (R² 0.02); without training type 1.88; guess = my baseline 1.95; guess = last night 2.24

What moves tonight's HRV (ms per unit, all nights):

- my baseline (ms): +0.71 (95% CI +0.38 to +1.01)
- last night's HRV vs baseline (ms): +0.28 (95% CI +0.16 to +0.36)
- last night's sleep (h): +0.16 (95% CI -0.45 to +0.84)
- last night's skin temp (deg C): -2.50 (95% CI -5.35 to +0.41)
- day length (h): -0.30 (95% CI -0.73 to +0.18)
- hard day (vs rest): -6.41 (95% CI -9.07 to -3.85)
- double day (vs rest): -6.06 (95% CI -9.15 to -2.93)
- meet day (vs rest): -4.08 (95% CI -8.20 to +0.22)
- holiday day (vs rest): -3.70 (95% CI -7.08 to -0.17)

What moves tonight's RHR (bpm per unit, all nights):

- my baseline (bpm): +0.60 (95% CI +0.32 to +0.91)
- last night's RHR vs baseline (bpm): +0.28 (95% CI +0.18 to +0.37)
- last night's sleep (h): -0.10 (95% CI -0.42 to +0.16)
- last night's skin temp (deg C): +0.49 (95% CI -0.70 to +1.66)
- day length (h): -0.06 (95% CI -0.21 to +0.05)
- hard day (vs rest): +2.98 (95% CI +1.81 to +4.14)
- double day (vs rest): +2.58 (95% CI +1.67 to +3.29)
- meet day (vs rest): +3.41 (95% CI +1.95 to +5.03)
- holiday day (vs rest): +2.18 (95% CI +0.36 to +3.61)

## Reporting the HRV model

| What a reader needs | The HRV model |
| --- | --- |
| the model | tonight's HRV = a + b1·baseline + b2·last night's HRV vs baseline + b3·last night's sleep + b4·last night's skin temperature + b5·day length + one shift per day type (hard, double, meet, holiday; rest is the reference) |
| the data | 233 nights 2025-12-14 to 2026-08-31 to fit, 96 nights 2026-09-01 to 2026-12-05 to test; ill and Rest Mode nights left out |
| σ, and where it comes from | 7.3 ms: the scatter of the misses on the 233 fitting nights (10 parameters) |
| the method | least squares; each ± is a 95% bootstrap interval (5000 resamples of whole weeks, seed 2026) |
| each parameter ± uncertainty, unit | hard day -6.4 ms [-9.1 to -3.9], double day -6.1 ms [-9.1 to -2.9] compared with a rest day; all terms in the list above |
| how well it predicts | mean miss 7.1 ms on the test nights; guessing my baseline: 7.1 ms |
| a figure | `fig09_predicted_vs_actual.png` (each test night against the perfect line), `fig10_what_moves_hrv.png` (each term with its ±) |
| what the ± leaves out | (1) nights alike across more than a week (a whole training block, a season): drawing whole weeks only covers the likeness inside a week; (2) the ring's own measuring error; (3) the training actually done: the day type is the plan; (4) anything special about Sunday nights, since almost every rest day is a Sunday; (5) a model that is not a straight line or changes over the year |
