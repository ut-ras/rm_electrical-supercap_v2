# Simulations and design

Use the [power-stage modeling slides](../UT%20Robomasters%20%E2%80%93%20Supercap%20Power%20Stage%20Modeling.pptx) alongside the converter models. The [system overview](../UT%20Robomasters%20%E2%80%93%20Supercap%20System%20Overview.pptx) shows how the supercap board fits into the robot.

## Run a circuit simulation

### PLECS

Open one of these files in PLECS Standalone. The files are saved in format 5.0. Run the model and open its scopes to see the traces. Change component values, initial conditions, or controller settings in the model's initialization commands.

| Open | Use it to see |
| --- | --- |
| [Power Stage Simulation - Boost Mode.plecs](Circuit%20Simulations/PLECS/Power%20Stage%20Simulation%20-%20Boost%20Mode.plecs) | Boost regulation, battery and inductor current, and supercap voltage. |
| [Power Stage Simulation - H-Bridge Switched Model.plecs](Circuit%20Simulations/PLECS/Power%20Stage%20Simulation%20-%20H-Bridge%20Switched%20Model.plecs) | The individual switches, gate commands, and supercap network. |
| [Power Stage Simulation - Toy Model.plecs](Circuit%20Simulations/PLECS/Power%20Stage%20Simulation%20-%20Toy%20Model.plecs) | A simpler converter and controller built around an ideal transformer. |
| [Comprehensive Simulation - CT Control.plecs](Circuit%20Simulations/PLECS/Comprehensive%20Simulation%20-%20CT%20Control.plecs) | Continuous-time control with its own duty and capacitor-voltage thresholds. |

The [experimental C PLECS replica](https://github.com/ut-ras/rm_electrical-supercap_v2/tree/shreyansh/supercap-simulation/Sims_and_Design/Plecs_replica) is on `shreyansh/supercap-simulation`.

### Simulink

Use MATLAB with Simulink and a release that can open an R2026a model. Set the MATLAB Current Folder to [Circuit Simulations/Simulink](Circuit%20Simulations/Simulink/) and enter these commands in the Command Window.

```matlab
Simulink_Params
open_system('Converter_simulink.slx')
```

Click **Run** and open the model scopes to see how the converter and current controller respond. Edit [Simulink_Params.m](Circuit%20Simulations/Simulink/Simulink_Params.m) to change the bus voltage, initial current or voltage, component values, and PI gains. [Simulink_Params.mat](Circuit%20Simulations/Simulink/Simulink_Params.mat) contains a saved simulation dataset.

## Screen converter losses

Open [Loss_Analysis.m](Loss%20Analysis/Loss_Analysis.m) to compare inductors and MOSFETs in steady-state CCM. The [analysis notes](Loss%20Analysis/Loss%20Analysis%20Notes.txt) recommend MATLAB R2021a or newer. Set operating conditions at the top of the script.

Both commands below need the same four files under [Loss Analysis/Loss Data](Loss%20Analysis/Loss%20Data/). The two MOSFET CSVs are still missing.

| Input | Status |
| --- | --- |
| [Coilcraft Power Inductor.xlsx](Loss%20Analysis/Loss%20Data/Coilcraft%20Power%20Inductor.xlsx) | Present. MATLAB imported 561 Coilcraft parts. |
| [Wurth Power Inductors.xlsx](Loss%20Analysis/Loss%20Data/Wurth%20Power%20Inductors.xlsx) | Present. MATLAB imported 16 Würth parts. |
| `Mouser_MOSFETs.csv` | Missing. The notes name `MouserSearchDownload (1).csv` as the source export for `IQE020N04LM6CGSCATMA1`. |
| `MOSFET_candidates.csv` | Missing. This is the curated MOSFET datasheet table in SI columns. |

Once both CSVs are in place, set the MATLAB Current Folder to [Loss Analysis](Loss%20Analysis/) and run the following commands.

```matlab
test_loss_analysis
Loss_Analysis
```

The first command checks imports and calculations. The second leaves tables in the workspace and writes CSVs to `Loss Results/` beside the script. Start with `component_summary.csv` for the component comparison and `component_comparison.csv` for the individual operating points.

When comparing results with [Magnetics_Design.m](Inductor%20Design%20%26%20Selection/Magnetics_Design.m), check the ripple convention. Its `RR` is **half** the peak-to-peak ripple divided by average inductor current. In `Loss_Analysis.m`, `rippleRatio` uses the **full** peak-to-peak ripple. For the same waveform, `RR = 0.20` means `rippleRatio = 0.40`.

## Estimate PCB temperatures

Run `python main.py` from `PCB Heat Calculation` to screen MOSFET temperatures and current limits for different cooling setups. The [PCB heat calculator README](PCB%20Heat%20Calculation/README.md) has the Python setup, input settings, CSV paths, and instructions for reading the results.

## Size and select components

- Run [Magnetics_Design.m](Inductor%20Design%20%26%20Selection/Magnetics_Design.m) in MATLAB for winding and air-gap estimates. Edit the operating and core assumptions in the script. The estimates print in the Command Window.
- Open [3A Isat.xlsx](Inductor%20Design%20%26%20Selection/3A%20Isat.xlsx) in Excel to browse inductor ratings. The loss screen uses the two workbooks in `Loss Analysis/Loss Data/`. The [alternate vendor exports](Inductor%20Design%20%26%20Selection/Alternate%20Vendor%20Exports/) contain different data and still need a decision on how to use them.
- Run [Capcitance_Values.m](Circuit%20Simulations/Control%20and%20Sizing/Capcitance_Values.m) in MATLAB for an input capacitance estimate. Edit the current, switching frequency, duty limit, and allowed voltage rise in the script and read the estimate in the Command Window.
- Run [Sensitivity_Error_Values.m](Circuit%20Simulations/Control%20and%20Sizing/Sensitivity_Error_Values.m) in MATLAB to see the stored sensitivity and error equations as figure annotations. [Sensitivity Equations (RM Electrical).pdf](Circuit%20Simulations/Control%20and%20Sizing/Sensitivity%20Equations%20%28RM%20Electrical%29.pdf) is the companion reference.

## Design the Pi filter

- Open [PI Filter Values (RM Electrical '26).xlsx](Pi%20Filter/PI%20Filter%20Values%20%28RM%20Electrical%20%2726%29.xlsx) in Excel for the component calculations and [Pi Filter Solutions.xlsx](Pi%20Filter/Pi%20Filter%20Solutions.xlsx) for the saved six-column result set.
- Run [PI_Filter_Values.m](Pi%20Filter/PI_Filter_Values.m) in MATLAB to sweep capacitance and resistance. Set the inductor and target frequency in the script. It writes `Pi Filter Sweep.xlsx` beside the script.
- Run [Bode_plotting.m](Pi%20Filter/Bode_plotting.m) in MATLAB for the transfer-function plot. For damping and frequency response based on the component and ESR values in the script, run [RobomasterFilter.m](Pi%20Filter/RobomasterFilter.m) with Control System Toolbox. It shows figures and prints the filter characteristics in the Command Window.

## Check the power budget

Open [Power Consumption, Efficiency.xlsx](Power%20Budget/Power%20Consumption%2C%20Efficiency.xlsx) in Excel. On **Housekeeping Calculations**, enter component supply currents, quantities, switching frequency, and gate charge. Read each rail's current and the total housekeeping power on that sheet.

## Files to review with BaRho80

- The [boost](Circuit%20Simulations/PLECS/Review/Power%20Stage%20Simulation%20-%20Boost%20Mode.plecs.autosave), [sensitivity](Circuit%20Simulations/Control%20and%20Sizing/Review/Sensitivity_Error_Values.asv), and [Pi filter](Pi%20Filter/Review/PI_Filter_Values.asv) autosaves differ from their saved workflows. The filter autosave still writes `pi_filter_solutions.xlsx` in its working folder.
- The [R2025b model copy](Circuit%20Simulations/Simulink/Review/Converter_simulink.slx.r2025b), [scalar parameter backup](Circuit%20Simulations/Simulink/Review/Simulink_Params.mat.backup), and [historical Model Advisor report](Circuit%20Simulations/Simulink/Review/Model%20Advisor%20report.html) are kept with the Simulink files.
- The [C test stub](Review/StepSimulation.c) and [audio scratch files](Review/Audio%20Scratch/) are kept for review. The script and PDF in the audio folder contain different code.
