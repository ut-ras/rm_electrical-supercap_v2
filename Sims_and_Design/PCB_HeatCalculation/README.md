# Supercap thermal model

Step-by-step Python rewrite of the Lead Review version. Same equations and data, with ordinary dictionaries instead of custom classes, explicit loops, and smaller functions in the main runner. AI-assisted model for engineering review, not hardware qualification.

## Run it

Open this folder in VS Code. In its terminal, run:

    python -m pip install -r requirements.txt
    python main.py

Change inputs at the top of main.py. The two CSV result files are recalculated and overwritten on each run; they are never used as model inputs.

## Read the code in this order

1. main.py: the settings at the top, then find_commands (loop over M), check_temperature (calculate heat and temperature), highest_current (choose the largest passing current), and equilibrium_temperature (iterate the selected case). run connects them all.
2. electrical.py: begin with rms_current and half_bridge_loss. These are the lecture equations. Next read conversion_point, split_period, solve_cycle and operating_point. Each PWM phase stores its switch states, voltage, resistance, and integrals in a dictionary. The exact RL solution gives the current at the end of each interval; chaining intervals and setting start equal to end gives the periodic current. Five-point numerical integration gives mean current and mean-square current. RMS is the square root of the mean square. dc_losses, switching_losses and gate_and_driver_losses calculate the heat.
3. thermal.py: start with tab_resistance (thickness divided by conductivity times area) and temperature (sum heat from each source times its thermal resistance). add_chassis and add_tab_paths use linear algebra to connect the heat paths. solve updates temperature until the electrical and thermal predictions agree.

The NumPy matrices and the SciPy root solver are retained because replacing these with a much simpler approximation would change the model. The default discrete sweep does not need the optional unquantized current root solver, but it remains available. The stored PCB matrices are inputs from the earlier geometry analysis, not temperature lookup tables. Rebuilding the PCB mesh requires the original engineering package.

## Output

- results/screen.csv: current-valid screening cases with RMS, losses, temperature indicator and pass/fail flags.
- results/equilibrium.csv: iterated temperatures for the selected commands.
- results/verification.txt: comparison of this rewrite against Lead Review.
- run_log.txt: console output from a fresh default run.

## Inputs and equations

Confirmed inputs: 24 V battery, 3 A average battery current magnitude, 150 kHz, and the complementary PWM scheme D1=(1+M)/2, D2=(1-M)/2. We interpret 0.002 resolution as the increment in M; the implementation of the resulting 0.001 per-leg change still needs verification. This is not an active-time fraction. M is a conversion command, not necessarily the loaded voltage ratio. Current is solved at each discrete command rather than set independently.

Assumed inputs: 26.67 A instantaneous inductor peak limit (meaning unconfirmed), 27 uH, 100 ns dead time, 40 ns minimum pulse (in electrical.py), 40 C ambient, 100 C junction target, 1/2/2.76/3 V internal capacitor voltages, and continuous operation at each command. Actual current bursts and controller behavior have not been established. Only CCM and useful power transfer in the requested direction are considered. No transient or DCM model.

Lecture single-half-bridge losses: Irms = sqrt(Iavg^2 + ripple_pp^2/12); P = Irms^2 * Ron + 2 * Coss * Vbus^2 * fs. The lecture comparison doubles this for two switching legs. Detailed losses include numerical waveform conduction, dead-time diode, Coss, overlap, reverse recovery and gate losses. The lecture-hybrid thermal case changes only the FET loss inputs, not the battery power balance or other heat sources.

Thermal model: T = Tambient + Z * P, where Z is a matrix of self and mutual thermal responses in K/W and P contains board heat sources. The tab-to-chassis path includes a 0.25 mm compressed pad, 6 W/mK conductivity, 5 mm^2 effective area per FET, 0.6 mm aluminum spacer, one sheet interface and estimated contact resistances. Chassis air/spreading resistance is assumed 3+1 K/W. The 1 oz ground-contact data assume about 324 mm^2 and 0.0007 m^2 K/W areal resistance; the improved 2 oz case assumes 380 mm^2, different contact locations and 0.0001 m^2 K/W. Copper thickness, ground location and ground interface improvements are bundled in the stored matrices, not independently adjustable here. Final PCB routing, contact area, chassis cooling, insulation and tolerances still need validation. Device variants modeled are IQE020N04LM6CGSC and IQE013N04LM6CGSC.

## Interpreting the results

The screen evaluates losses at uniform target junction temperature and estimates a heat-balance indicator. It is not the actual equilibrium temperature; very high indicators are failures, not physical temperature predictions. The cold check tests current limits at ambient, not startup dynamics. For every cooling group the detailed model iterates the highest-current command passing both initial checks. Four of 96 selected equilibria still exceed the target slightly. The script does not try lower commands after a failed equilibrium or certify the entire allowed range. Both current constraints and actual converged junction temperature must pass. No firmware limits or fabrication approval should be based on these numbers alone.

The default run was repeated after rewriting: all 1,760 screening rows and 96 selected equilibrium rows matched Lead Review exactly in the exported numerical values and flags. 92 selected cases met the modeled limits. The same scope and limitations apply; the full rejected-command export, unquantized benchmark and exhaustive equilibrium option remain in Supercap_Model_PWM. This is regression testing, not physical validation.
