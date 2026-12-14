# Does my training show up in my body?

*Swimmer, Oura Ring data 2025-11-29 to 2026-12-05. Written by `scripts/report.py` from the results of the last rebuild.*

**Question.** Do hard swim sessions and early morning practices show up in my HRV, heart rate and sleep at night? And can the same data spot illness?

**Data.** 365 nights from my Oura Ring (HRV, lowest and average heart rate, breathing, skin temperature, sleep timing), downloaded through the Oura API by `scripts/oura_script.py`. My usual training week (hard Tue/Thu/Sat, double practice Mon/Wed/Fri, rest Sunday), 13 meets and a 5-week holiday without training, which serves as a control. Day length in Vilnius is calculated from the sun's position.

**Method.** Each night is compared with my own baseline (median of the previous 28 healthy nights). Means come with 95% bootstrap confidence intervals (fixed seed). Probably-ill nights (skin temperature at least +0.5 °C on 2+ nights in a row, or +1.0 °C on one night) are left out of the training comparisons.

## Findings

1. **Training lowers HRV; the rest day restores it.** After a training day my HRV is -5.2 ms [95% CI -7.9 to -2.6] and my lowest heart rate +2.0 bpm [95% CI +1.3 to +2.7] compared with after Sunday rest. The average heart rate through the night agrees: +2.1 bpm [95% CI +1.3 to +2.9]. Checked against the same weekdays in the holiday (no training), the training effect on HRV is -8.7 ms [95% CI -13.4 to -3.3], so it is training, not the weekday. Hard and double days do not differ: -0.7 ms [95% CI -2.0 to +0.8]. See `figures/fig03_weekend_slopes.png`.
2. **A 06:00 practice costs sleep.** The night before, I wake 3 h 05 min earlier but go to bed only 1 h 20 min earlier, so I sleep **1 h 25 min less** -1.41 h [95% CI -1.76 to -1.05]. See `figures/fig04_sleep_diary.png`.
3. **Illness is visible, but not in HRV.** I found 3 illnesses (12 nights). On those nights the lowest heart rate was +7.1 bpm [95% CI +2.3 to +14.5] and breathing +0.88 per min [95% CI -0.03 to +2.26]. Measured in typical night-to-night swings, skin temperature moved +3.5, average heart rate +2.7 and HRV only -0.4. See `figures/fig08_illness_fingerprint.png`.
4. **Explaining is not predicting.** A model of tonight's HRV confirms a hard day lowers it by 6.4 ms [95% CI -9.1 to -3.9], yet it predicts single nights no better than my baseline (error 7.1 vs 7.1 ms): night-to-night noise is bigger than the effect. See `figures/fig10_what_moves_hrv.png`.

## Limitations

Day types are my planned week; Oura saw the swim on only 146 of 258 planned training days, and only mornings with a swim seen count as practice mornings. The holiday control was also travel and lasted only five weeks. Every ± resamples whole weeks, because neighbouring nights are alike; with only three illnesses, the illness numbers are the least certain. The analysis reports many 95% intervals, so by chance about 1 in 20 could exclude 0 even without a real effect; a single interval that only just excludes 0 is a hint, not a finding. Ring measurements are estimates, not a medical ECG. One person, one year: the results describe me, not swimmers in general.

**Rebuild:** `python3 -m pip install -r requirements.txt` then `bash scripts/rebuild.sh` (details in `README.md`).
