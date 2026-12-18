# Supercap thermal model

Use this Python model to estimate MOSFET junction temperatures and screen current limits for different PCB and chassis cooling setups. This version uses the Lead Review equations and inputs in Python.

## Run it

Open a terminal in `Sims_and_Design/PCB Heat Calculation` and run the following commands.

```sh
python -m pip install -r requirements.txt
python main.py
```

Edit the settings at the top of [main.py](main.py). Keep [Thermal%20Matrices.npz](Thermal%20Matrices.npz) beside the script. It contains the thermal-response matrices derived from the PCB geometry. [Matrix%20Metadata.json](Matrix%20Metadata.json) records their assumptions. Rebuilding the PCB mesh requires the original engineering package.

The script overwrites both CSVs in `results/` each time it runs.

- `results/screen.csv` lists the current-valid cases with RMS current, losses, a temperature indicator, and pass/fail flags.
- `results/equilibrium.csv` shows the iterated temperatures for the selected commands.

## Where to look in the code

- `main.py` sweeps the PWM command in `find_commands`, picks the highest current that passes the initial checks, and runs `equilibrium_temperature`.
- `electrical.py` calculates the periodic inductor current in `solve_cycle`, integrates the waveform for mean and RMS current, and calculates conduction, switching, and gate losses. The optional unquantized current solver uses SciPy.
- `thermal.py` applies the stored thermal matrices, adds the chassis and tab heat paths, and iterates the electrical and thermal predictions in `solve`.

## Inputs and equations

Confirmed inputs: 24 V battery, 3 A average battery current magnitude, 150 kHz, and the complementary PWM scheme D1=(1+M)/2, D2=(1-M)/2. We interpret 0.002 resolution as the increment in M; the implementation of the resulting 0.001 per-leg change still needs verification. This is not an active-time fraction. M is a conversion command, not necessarily the loaded voltage ratio. Current is solved at each discrete command rather than set independently.

Assumed inputs: 26.67 A instantaneous inductor peak limit (meaning unconfirmed), 27 uH, 100 ns dead time, 40 ns minimum pulse (in electrical.py), 40 C ambient, 100 C junction target, 1/2/2.76/3 V internal capacitor voltages, and continuous operation at each command. Actual current bursts and controller behavior have not been established. Only CCM and useful power transfer in the requested direction are considered. No transient or DCM model.

Lecture single-half-bridge losses: Irms = sqrt(Iavg^2 + ripple_pp^2/12); P = Irms^2 * Ron + 2 * Coss * Vbus^2 * fs. The lecture comparison doubles this for two switching legs. Detailed losses include numerical waveform conduction, dead-time diode, Coss, overlap, reverse recovery and gate losses. The lecture-hybrid thermal case changes only the FET loss inputs, not the battery power balance or other heat sources.

Thermal model: T = Tambient + Z * P, where Z is a matrix of self and mutual thermal responses in K/W and P contains board heat sources. The tab-to-chassis path includes a 0.25 mm compressed pad, 6 W/mK conductivity, 5 mm^2 effective area per FET, 0.6 mm aluminum spacer, one sheet interface and estimated contact resistances. Chassis air/spreading resistance is assumed 3+1 K/W. The 1 oz ground-contact data assume about 324 mm^2 and 0.0007 m^2 K/W areal resistance; the improved 2 oz case assumes 380 mm^2, different contact locations and 0.0001 m^2 K/W. Copper thickness, ground location and ground interface improvements are bundled in the stored matrices, not independently adjustable here. Final PCB routing, contact area, chassis cooling, insulation and tolerances still need validation. Device variants modeled are IQE020N04LM6CGSC and IQE013N04LM6CGSC.

## Interpreting the results

The screen evaluates losses at uniform target junction temperature and estimates a heat-balance indicator. It is not the actual equilibrium temperature; very high indicators are failures, not physical temperature predictions. The cold check tests current limits at ambient, not startup dynamics. For every cooling group the detailed model iterates the highest-current command passing both initial checks. Four of 96 selected equilibria still exceed the target slightly. The script does not try lower commands after a failed equilibrium or certify the entire allowed range. Both current constraints and actual converged junction temperature must pass. No firmware limits or fabrication approval should be based on these numbers alone.

The saved [verification record](results/verification.txt) compares this Python rewrite with Lead Review. All 1,760 screening rows and 96 selected equilibrium rows matched in the exported values and flags. In the [default run log](Run%20Log.txt), 92 of the 96 selected cases met the modeled limits. Hardware validation is still needed.
