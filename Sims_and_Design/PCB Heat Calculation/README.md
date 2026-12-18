# PCB heat calculator

Use this to estimate MOSFET junction temperatures and see which current commands pass for different PCB and chassis cooling setups. It uses the equations and inputs from Lead Review.

## Run it

Open a terminal in `Sims_and_Design/PCB Heat Calculation` and run these commands.

```sh
python -m pip install -r requirements.txt
python main.py
```

Change the settings at the top of [main.py](main.py). Keep [Thermal Matrices.npz](Thermal%20Matrices.npz) next to the script. It has the thermal responses from the board geometry. The assumptions are in [Matrix Metadata.json](Matrix%20Metadata.json). You'll need the original engineering files to rebuild the mesh.

Each run overwrites these two files.

- `results/screen.csv` has the current-valid cases, including RMS current, losses, a temperature indicator, and flags.
- `results/equilibrium.csv` has the settled temperatures for the selected commands.

## How to read the CSVs

Start with the flags in `screen.csv`. The screen assumes the FETs are at the target junction temperature and checks the estimated heat balance. A very high indicator means the case failed the screen. Use `equilibrium.csv` for the calculated junction temperature. The cold check only tests the current at ambient temperature.

For each cooling group, the script picks the highest-current command that passes the initial checks and solves for its equilibrium temperature. If that temperature is too high, the run stops there for that group. Check both current limits and the final junction temperature before counting a case as passing.

The [verification record](results/verification.txt) shows that the 1,760 screen rows and 96 equilibrium rows matched the Lead Review exports. In the [default run](Run%20Log.txt), 92 of the 96 selected cases met the modeled limits. Hardware still needs its own checks before these results can inform firmware limits or board approval.

## Model settings

The defaults use a 24 V battery, 3 A average battery current magnitude, and 150 kHz. The two PWM legs use `D1 = (1 + M)/2` and `D2 = (1 - M)/2`. Use `M` as the PWM command. The sweep changes it by 0.002 and solves the current at each step. That gives a 0.001 duty step on each leg. Check that the hardware can make that step.

The run assumes 27 µH, 100 ns dead time, a 40 ns minimum pulse in `electrical.py`, 40 °C ambient, and a 100 °C junction target. It uses internal supercap voltages of 1, 2, 2.76, and 3 V. It treats 26.67 A as the instantaneous inductor peak limit. Confirm what that limit means and how the controller handles current bursts. The model covers continuous-conduction, steady operation with power flowing in the requested direction.

[electrical.py](electrical.py) solves the periodic inductor waveform and calculates the FET and gate losses. The lecture comparison uses `Irms = sqrt(Iavg^2 + ripple_pp^2/12)` and `P = Irms^2 * Ron + 2 * Coss * Vbus^2 * fs` per half bridge. The detailed model also accounts for dead-time diode, overlap, and reverse-recovery losses. The lecture-hybrid case swaps only the FET losses.

[thermal.py](thermal.py) uses `T = Tambient + Z * P` to turn each heat source's power into a temperature rise. It adds the tab and chassis paths and iterates the losses and temperatures together. The modeled FETs are IQE020N04LM6CGSC and IQE013N04LM6CGSC.

The chassis path uses a 0.25 mm compressed pad at 6 W/mK, 5 mm² per FET, a 0.6 mm aluminum spacer, one sheet interface, and estimated contact resistances. Air and spreading resistances are assumed to be 3 and 1 K/W. The 1 oz ground case uses about 324 mm² of contact area and 0.0007 m² K/W of areal resistance. The 2 oz case uses 380 mm², different contact locations, and 0.0001 m² K/W. These differences are built into the matrices. Verify the final routing, contacts, cooling, insulation, and tolerances on the board.
