# Simulations and design

Use this folder to choose a converter model, screen component losses, estimate PCB temperatures, or look up component and power-budget calculations. The [power-stage modeling slides](../UT%20Robomasters%20%E2%80%93%20Supercap%20Power%20Stage%20Modeling.pptx) explain the converter and control models. The [system overview](../UT%20Robomasters%20%E2%80%93%20Supercap%20System%20Overview.pptx) gives the project context.

## Circuit simulations

### PLECS

Open the model in PLECS Standalone with support for the saved 5.0 format. Each model keeps its component values, initial conditions, and controller settings in its initialization commands. Run the model and inspect the built-in scopes. The four models have different settings and simulation durations.

| Open | Use it to study |
| --- | --- |
| [Boost Mode](Circuit%20Simulations/PLECS/Power%20Stage%20Simulation%20-%20Boost%20Mode.plecs) | Boost-mode regulation and battery current, inductor current, and supercapacitor voltage. |
| [H-Bridge Switched Model](Circuit%20Simulations/PLECS/Power%20Stage%20Simulation%20-%20H-Bridge%20Switched%20Model.plecs) | Individual switches, gate commands, and the supercapacitor network. |
| [Toy Model](Circuit%20Simulations/PLECS/Power%20Stage%20Simulation%20-%20Toy%20Model.plecs) | Simplified converter and control behavior using an ideal transformer. |
| [Comprehensive Simulation - CT Control](Circuit%20Simulations/PLECS/Comprehensive%20Simulation%20-%20CT%20Control.plecs) | Continuous-time control with the model's own duty and capacitor-voltage thresholds. |

The [experimental C PLECS replica](https://github.com/ut-ras/rm_electrical-supercap_v2/tree/shreyansh/supercap-simulation/Sims_and_Design/Plecs_replica) lives on the `shreyansh/supercap-simulation` branch.

### Simulink

Use MATLAB with Simulink and a release that can open an R2026a model. Set the MATLAB Current Folder to [Circuit Simulations/Simulink](Circuit%20Simulations/Simulink/), run [Simulink_Params.m](Circuit%20Simulations/Simulink/Simulink_Params.m) to populate the base workspace, then open and run [Converter_simulink.slx](Circuit%20Simulations/Simulink/Converter_simulink.slx). This model shows converter and current-controller behavior. The script sets the bus voltage, initial inductor current and capacitor voltage, component values, and PI gains. Inspect the model scopes for results. [Simulink_Params.mat](Circuit%20Simulations/Simulink/Simulink_Params.mat) is a saved `Simulink.SimulationData.Dataset`. Use the script to initialize the scalar parameters.

### Control and sizing calculations

Run [Capcitance_Values.m](Circuit%20Simulations/Control%20and%20Sizing/Capcitance_Values.m) in MATLAB to estimate input capacitance from the assumed ripple current, switching frequency, maximum duty ratio, and allowed voltage rise. The estimate prints in the Command Window. Run [Sensitivity_Error_Values.m](Circuit%20Simulations/Control%20and%20Sizing/Sensitivity_Error_Values.m) to read the stored sensitivity and error equations as MATLAB figure annotations. The [sensitivity equations PDF](Circuit%20Simulations/Control%20and%20Sizing/Sensitivity%20Equations%20%28RM%20Electrical%29.pdf) is a companion reference.

## Loss analysis

Use [Loss_Analysis.m](Loss%20Analysis/Loss_Analysis.m) to screen inductor and MOSFET combinations for steady-state CCM converter losses and operating limits. Use MATLAB R2021a or newer as recommended in the [analysis notes](Loss%20Analysis/Loss_Analysis_Notes.txt). From [Loss Analysis](Loss%20Analysis/), run `test_loss_analysis` for the import and numerical regression checks and `Loss_Analysis` for the component sweep. Set operating conditions at the top of the script. The run leaves imported tables and results in the MATLAB workspace and writes the per-point comparison, component summary, imported-part tables, and gate-resistor bypass estimate as CSVs in `Loss Analysis/Loss_Results/`. The notes explain how unknown loss terms affect screening.

The scripts expect these exact filenames under `Loss Analysis/Loss_Data/`.

| Input | Status |
| --- | --- |
| [Power_Inductor.xlsx](Loss%20Analysis/Loss_Data/Power_Inductor.xlsx) | Restored using the byte-identical Coilcraft workbook from the selection folder. MATLAB imported 561 parts, starting with `XGL3020-101`. |
| [Wurth_Power_Inductors.xlsx](Loss%20Analysis/Loss_Data/Wurth_Power_Inductors.xlsx) | Restored using the byte-identical Würth workbook from the selection folder. MATLAB imported 16 parts, starting with `74437636352702`. |
| `Mouser_MOSFETs.csv` | Missing. The notes identify the source as `MouserSearchDownload (1).csv`, a Mouser export for `IQE020N04LM6CGSCATMA1`. The source file could not be located. |
| `MOSFET_candidates.csv` | Missing. This is the curated datasheet table in canonical SI columns. The notes and regression test describe some expected values. No matching CSV was located. |

The two restored workbooks match the historical inputs in commit `9677f67`. The full sweep and regression require both missing CSVs. Recover the original vendor export and datasheet table before rerunning them.

[Magnetics_Design.m](Inductor%20Design%20%26%20Selection/Magnetics_Design.m) defines `RR` as **half** the peak-to-peak ripple divided by average inductor current. [Loss_Analysis.m](Loss%20Analysis/Loss_Analysis.m) defines `rippleRatio` as the **full** peak-to-peak ripple divided by average inductor current. For the same waveform, `rippleRatio = 2 * RR`. An `RR` of 0.20 corresponds to a loss-analysis ratio of 0.40. The scripts retain their existing defaults.

## PCB heat calculation

Use the [heat calculator README](PCB_HeatCalculation/README.md) to estimate MOSFET temperature and screen current limits across PCB and chassis-cooling cases. In [PCB_HeatCalculation](PCB_HeatCalculation/), install the Python dependencies from [requirements.txt](PCB_HeatCalculation/requirements.txt) and run [main.py](PCB_HeatCalculation/main.py). The settings in `main.py` and the supplied [thermal matrices](PCB_HeatCalculation/thermal_matrices.npz) are the inputs. The [matrix metadata](PCB_HeatCalculation/matrix_metadata.json) records the matrix assumptions. Results go to `results/screen.csv` and `results/equilibrium.csv` beside the script. The [verification record](PCB_HeatCalculation/results/verification.txt) and [run log](PCB_HeatCalculation/run_log.txt) describe the previous run and numerical comparison.

## Inductor design and selection

Run [Magnetics_Design.m](Inductor%20Design%20%26%20Selection/Magnetics_Design.m) in MATLAB for the winding and air-gap estimates. Edit the operating and core assumptions in the script and read the estimates in the Command Window. Open [3A Isat.xlsx](Inductor%20Design%20%26%20Selection/3A%20Isat.xlsx) in Excel to browse the inductor export by inductance, current rating, saturation current, and resistance. Use the verified workbooks in [Loss_Data](Loss%20Analysis/Loss_Data/) to browse the Coilcraft and Würth candidates used by the loss screen.

The [alternate Coilcraft export](Inductor%20Design%20%26%20Selection/Alternate%20Vendor%20Exports/Power%20Inductor.xlsx) and [alternate Würth export](Inductor%20Design%20%26%20Selection/Alternate%20Vendor%20Exports/Power%20Inductors2.xlsx) contain different data. Their roles in the selection process are open for review.

## Pi filter

- Open the [design workbook](Pi%20Filter/PI%20Filter%20Values%20%28RM_Electrical%20%2726%29.xlsx) in Excel for saved component calculations. The [saved solutions](Pi%20Filter/pi_filter_solutions.xlsx) are a separate six-column result set.
- Run [PI_Filter_Values.m](Pi%20Filter/PI_Filter_Values.m) in MATLAB to sweep capacitor and resistor values for the inductor and frequency set in the script. It writes the three-column `pi_filter_sweep.xlsx` beside the script, keeping the saved solutions available for comparison.
- Run [Bode_plotting.m](Pi%20Filter/Bode_plotting.m) in MATLAB to plot the specified transfer function. Run [RobomasterFilter.m](Pi%20Filter/RobomasterFilter.m) with Control System Toolbox to evaluate filter damping and frequency response from the inline component and ESR values. Results appear in figures and, for `RobomasterFilter.m`, the Command Window.

## Power budget

Open [Power Consumption, Efficiency.xlsx](Power%20Budget/Power%20Consumption%2C%20Efficiency.xlsx) in Excel and use the Housekeeping Calculations worksheet. Edit component supply currents, quantities, switching frequency, and gate charge there. The worksheet calculates per-rail current and total housekeeping power.

## Review with BaRho80

- Recover the two missing loss CSVs and confirm the intended use of the alternate inductor exports.
- Compare the [boost autosave](Circuit%20Simulations/PLECS/Review/Power%20Stage%20Simulation%20-%20Boost%20Mode.plecs.autosave), [sensitivity autosave](Circuit%20Simulations/Control%20and%20Sizing/Review/Sensitivity_Error_Values.asv), and [filter autosave](Pi%20Filter/Review/PI_Filter_Values.asv) with their saved models or scripts. They contain substantive differences. The filter autosave still uses the historical workbook filename.
- Confirm the role of the [R2025b Simulink copy](Circuit%20Simulations/Simulink/Review/Converter_simulink.slx.r2025b), [scalar parameter backup](Circuit%20Simulations/Simulink/Review/Simulink_Params.mat.backup), and [historical Model Advisor report](Circuit%20Simulations/Simulink/Review/Model%20Advisor%20report.html). The main model was saved in R2026a and has different settings from the older copy.
- Review the [C test stub](Review/StepSimulation.c) and [audio scratch files](Review/Audio%20Scratch/) for eventual removal. The MATLAB audio script and the published chirp PDF contain different code.
