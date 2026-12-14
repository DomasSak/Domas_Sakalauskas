# Numerical and Experimental Investigation of Airbus A321 Fuel Efficiency

This project investigates the influence of airspeed, altitude, atmospheric conditions, and aerodynamic drag on the fuel efficiency of an Airbus A321-231 equipped with two IAE V2533-A5 engines.

The main objective is to determine the optimal airspeeds for **maximum endurance** (minimum hourly fuel consumption) and **maximum specific air range** (minimum fuel consumption per nautical mile).

The investigation combines simulated flight testing, atmospheric modeling, aerodynamic calculations, analytical optimization, numerical optimization using Brent's method, and uncertainty propagation.

**Author:** Ignas Tumas Derzanauskas  
**Institution:** Vilnius University, Faculty of Physics  
**Course:** CERN Methods of Data Analysis
---

### Experimental Conditions

| Parameter | Value |
|---|---|
| Aircraft | Airbus A321-231 |
| Engines | 2 × IAE V2533-A5 |
| Simulator | X-Plane 11 |
| Aircraft model | ToLiss A321 |
| Flight duration | 3 h 02 min |
| Flight distance | 1,023 NM |
| Initial fuel load | 18,500 kg |
| Zero-fuel weight | 47,780 kg |
| Investigated altitudes | 10,000, 20,000 and 30,000 ft |
| Investigated indicated airspeeds | 200–330 kt |
| Airspeed increment | 10 kt |
| Valid observations | 40 |
| Excluded overspeed observations | 2 |

The recorded quantities include:

- Flight altitude
- Indicated airspeed (IAS)
- True airspeed (TAS)
- Mach number
- Ground speed (GS)
- Aircraft mass
- Engine 1 fuel flow
- Engine 2 fuel flow

Aircraft configuration, fuel distribution, overhead panel configuration, flight instrumentation, and flight trajectory were documented using simulator screenshots.
The original flight trajectory and flight statistics are available through [Volanta](https://fly.volanta.app/flights/01a23704-047a-7030-ac73-2c5be1ed63c5/stats).
The original experimental data and Excel calculations are available in [Experimental_Data.xlsx](Data/A321_Analysis.xlsx).

## 2. Set Up the Environment

The analysis requires Python and the following libraries, listed in [requirements.txt](requirements.txt):

- NumPy
- Pandas
- SciPy
- Matplotlib
- IPython
- JupyterLab

## 3. Run the Analysis
Open [A321_Analysis.ipynb](Scripts/A321_Analysis.ipynb) in JupyterLab.

Press **Shift + Enter** which runs the code and reproduces the analysis.

The notebook performs the following operations in sequence:

1. Definition of aircraft specifications and physical constants.
2. Experimental data processing and exclusion of overspeed observations.
3. Conversion of experimental quantities into SI units.
4. International Standard Atmosphere (ISA) calculations.
5. Calculation of dynamic pressure, lift, and aerodynamic drag.
6. Calculation of fuel consumption, specific air range, and estimated thrust-specific fuel consumption (TSFC).
7. Investigation of relationships between aerodynamic forces and fuel performance.
8. Measurement uncertainty propagation using partial derivatives.
9. Analytical determination of optimal endurance and range velocities.
10. Numerical optimization using Brent's root-finding method.
11. Comparison of experimental, analytical, and numerical results.
12. Generation of scientific figures and final result tables.

### Generating Figures

To generate all figures, keep the following setting enabled:

```python
show_plots = True
```

To perform only the calculations and generate numerical tables:

```python
show_plots = False
```

---

## 4. Results

The experimental results demonstrate that maximum endurance and maximum specific air range occur at different airspeeds.

### 4.1. Experimental Results

| Quantity | FL100 | FL200 | FL300 |
|---|---:|---:|---:|
| Optimal recorded endurance IAS (kt) | 210 | 210 | 210 |
| Optimal recorded endurance TAS (kt) | 243 | 284 | 335 |
| Optimal recorded range IAS (kt) | 270 | 260 | 260 |
| Optimal recorded range TAS (kt) | 312 | 349 | 409 |
| Minimum fuel flow (kg/h) | 2220 | 2100 | 2000 |
| Minimum fuel consumption (kg/NM) | 8.077 | 6.762 | 5.575 |
| Maximum specific air range (NM/t) | 123.81 | 147.88 | 179.39 |

### 4.2. Analytical and Numerical Comparison

#### Maximum Endurance

| Flight level | Experimental TAS (kt) | Analytical TAS (kt) | Brent solution (kt) |
|---|---:|---:|---:|
| FL100 | 243 | 243.49 | 243.49 |
| FL200 | 284 | 281.97 | 281.97 |
| FL300 | 335 | 330.25 | 330.25 |

#### Maximum Specific Air Range

| Flight level | Experimental TAS (kt) | Analytical TAS (kt) | Brent solution (kt) |
|---|---:|---:|---:|
| FL100 | 312 | 320.45 | 320.45 |
| FL200 | 349 | 371.09 | 371.09 |
| FL300 | 409 | 434.64 | 434.64 |

### 4.3. Measurement Uncertainties

Measurement uncertainties were calculated using the partial-derivative error propagation method described in the Vilnius University laboratory methodology.

The following input uncertainties were assumed based on the apparent resolution of the recorded data:

| Measured quantity | Assigned uncertainty |
|---|---:|
| Indicated airspeed | ±1 kt |
| True airspeed | ±1 kt |
| Ground speed | ±1 kt |
| Aircraft mass | ±100 kg |
| Engine 1 fuel flow | ±10 kg/h |
| Engine 2 fuel flow | ±10 kg/h |
| Mach number | ±0.001 or ±0.01 |

The resulting uncertainties for the principal experimental results are presented below.

| Quantity | FL100 | FL200 | FL300 |
|---|---:|---:|---:|
| Minimum fuel flow (kg/h) | 2220 ± 14.1 | 2100 ± 14.1 | 2000 ± 14.1 |
| Minimum fuel consumption (kg/NM) | 8.077 ± 0.052 | 6.762 ± 0.045 | 5.575 ± 0.037 |
| Maximum specific air range (NM/t) | 123.81 ± 0.80 | 147.88 ± 0.98 | 179.39 ± 1.20 |

### 4.4. Principal Findings

- Minimum recorded hourly fuel consumption occurred at **210 kt IAS** at all three investigated altitudes.

- The lowest recorded fuel consumption per nautical mile occurred at **260–270 kt IAS**.

- Minimum observed fuel consumption per nautical mile decreased by approximately **31%** between FL100 and FL300, with aircraft mass also decreasing throughout the experiment.

- Aerodynamic drag modeling demonstrated the opposing behavior of induced and parasite drag and explained the existence of optimal airspeeds.

- Analytical and Brent numerical solutions demonstrated agreement, verifying the numerical implementation of the theoretical model.

- The mean deviation between experimental and analytical optimal velocities was approximately **0.79% for endurance** and **4.83% for specific air range**.

- Uncertainty analysis indicated that the FL300 range optimum is better described as an efficient operating region around **240–260 kt IAS**, rather than a uniquely determined velocity.

---

## 5. Project Files

| File | Description |
|---|---|
| [A321_Analysis.ipynb](Scripts/A321_Analysis.ipynb) | Complete Python analysis, numerical calculations, figures, and uncertainty propagation |
| [A321_Analysis.xlsx](Data/A321_Analysis.xlsx) | Original measurements, Excel calculations, and uncertainty analysis |
| [A321_Python_Analysis_Execution.mp4 (drive.google.com)](https://drive.google.com/file/d/1O0cwshxz70f84gIpdm1CMAMsZ7-mswCa/view?usp=sharing) | Screen recording of A321_Analysis.ipynb running on JupyterLab |
| [Flight_Documentation](Flight_Documentation/) | Cockpit screenshots and experimental flight documentation. |
| [A321_One_Page_Report.pdf](A321_One_Page_Report.pdf) | Summary of methodology, results, and conclusions. |
| [requirements.txt](requirements.txt) | Required python packages |
| [CANVA Presentation](https://canva.link/yoq0rrrcyuiqhp8) | 13 slides to display during the presentation of the project |
### Generated Scientific Figures

The main figures produced during the investigation include:

**Atmospheric Modeling**

- Atmospheric temperature versus altitude.
- Atmospheric pressure versus altitude.
- Atmospheric density versus altitude.
- Speed of sound versus altitude.
- Inferred atmospheric temperature deviation from ISA.

**Aerodynamic Analysis**

- Dynamic pressure versus true airspeed.
- Lift coefficient versus true airspeed.
- Induced drag coefficient versus true airspeed.
- Total drag coefficient versus true airspeed.
- Induced, parasite, and total aerodynamic drag versus airspeed.
- Aerodynamic drag versus dynamic pressure.
- Lift-to-drag ratio versus true airspeed.
- Aerodynamic power required versus true airspeed.

**Fuel Performance Analysis**

- Total fuel flow versus indicated and true airspeed.
- Total fuel flow versus aerodynamic drag.
- Total fuel flow versus dynamic pressure.
- Fuel consumption per nautical mile versus indicated airspeed, true airspeed, and Mach number.
- Fuel consumption per nautical mile versus dynamic pressure.
- Specific air range versus airspeed.
- Specific air range versus lift-to-drag ratio.
- Estimated thrust-specific fuel consumption versus true airspeed and Mach number.

**Numerical Optimization**

- Endurance optimization using Brent's root-finding method.
- Specific air range optimization using Brent's root-finding method.
- Derivative zero crossings at each investigated altitude.
- Comparison of experimental, analytical, and numerical optimal velocities.

**Uncertainty Analysis**

- Experimental and calculated quantities with propagated uncertainty bars.
- Absolute and relative uncertainties of aerodynamic and fuel performance quantities.
- Uncertainty of theoretical optimal velocities due to aircraft mass uncertainty.

All generated figures are available in the Python notebook and the research report.

---
## 6. Limitations

The experiment was conducted using a flight simulator rather than a physical aircraft. Atmospheric properties were calculated using the International Standard Atmosphere model, and aerodynamic forces were estimated using a simplified parabolic drag polar.

Aircraft mass varied throughout the experiment. Consequently, the observed improvements in fuel efficiency cannot be attributed exclusively to increasing altitude.

Engine thrust was not measured directly, and thrust-specific fuel consumption was therefore estimated from calculated aerodynamic drag.

Measurement uncertainties were assigned based on apparent digital recording resolution rather than verified instrument accuracy specifications.

Repeated measurements under identical flight conditions were not available, and the 10-knot sampling interval limits the precision of the experimentally determined optimal velocities.

The analytical and numerical optimization assumes constant TSFC, steady straight-and-level flight, and fixed aerodynamic coefficients at each investigated altitude.

Wave drag and additional aerodynamic resistance during banked turns were not explicitly included in the theoretical model.

Agreement between the analytical solution and Brent's numerical solution verifies the mathematical implementation but does not independently validate the physical aircraft performance model.

---

## 7. References

### Flight Simulation and Aircraft Systems

- https://toliss.com/pages/a321
- https://www.x-plane.com/desktop/how-x-plane-works/

### Original Experimental Flight and Data

- https://volanta.app/
- https://fly.volanta.app/flights/01a23704-047a-7030-ac73-2c5be1ed63c5/stats

### International Standard Atmosphere

- https://gso-sims-preview-doc-aws.s3-eu-west-1.amazonaws.com/iso-2533-1975-en.html

### Airspeed and Atmospheric Physics

- https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/role-of-the-mach-number/
- https://www.grc.nasa.gov/www/k-12/VirtualAero/BottleRocket/airplane/sound.html
- https://www.aircraftflightmechanics.com/AircraftPerformance/Airspeed.html
- https://www.aircraftflightmechanics.com/Prerequisites/AircraftPerformance/Airspeed.html

### Aircraft-Specific Aerodynamic Parameters

- https://raw.githubusercontent.com/junzis/openap/master/openap/data/aircraft/a321.yml
- https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/induced-drag-coefficient/

### Aerodynamic Force and Power Models

- https://openap.dev/drag_thrust.html#compute-the-aircraft-drag
- https://openstax.org/books/university-physics-volume-1/pages/7-key-equations

### Fuel Performance, Range and Endurance

- https://www.grc.nasa.gov/WWW/k-12/airplane/sfc.html
- https://www.aircraftflightmechanics.com/AircraftPerformance/RangeandEndurance.html

### Analytical Optimization

- https://openstax.org/books/calculus-volume-1/pages/4-3-maxima-and-minima

### Numerical Optimization — Brent's Method

- https://doi.org/10.1093/comjnl/14.4.422
- https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.brentq.html

### Experimental Discrete Optimization

- https://pandas.pydata.org/docs/reference/api/pandas.core.groupby.SeriesGroupBy.idxmin.html

### Measurement Uncertainty and Error Propagation

- https://www.nist.gov/pml/nist-technical-note-1297/nist-tn-1297-appendix-law-propagation-uncertainty
- Vilnius University — *Tikslumo įvertinimas – bendros paklaidų formulės*, Sections 2–3, Equation (3).

### Unit Conversions

- https://www.nist.gov/pml/special-publication-811/nist-guide-si-appendix-b-conversion-factors/nist-guide-si-appendix-b8


### Unit Conversions

- https://www.nist.gov/pml/special-publication-811/nist-guide-si-appendix-b-conversion-factors
