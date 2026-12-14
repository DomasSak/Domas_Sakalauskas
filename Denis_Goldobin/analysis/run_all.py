"""Run the whole analysis in order, then build report.pdf. Usage: python analysis/run_all.py"""
import make_report
import part1_data_quality
import part2_room_air
import part3_device_features
from common import RESULTS, ROOT

for part in (part1_data_quality, part2_room_air, part3_device_features):
    part.main()
print(f"All figures and tables written to {RESULTS.relative_to(ROOT)}/")
make_report.main()
