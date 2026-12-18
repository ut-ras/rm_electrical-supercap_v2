# Supercap sims and design

The [power-stage slides](../UT%20Robomasters%20%E2%80%93%20Supercap%20Power%20Stage%20Modeling.pptx) explain the models. The [system overview](../UT%20Robomasters%20%E2%80%93%20Supercap%20System%20Overview.pptx) shows where the board fits in the robot.

## PLECS

Pick a file below and open it in PLECS Standalone. The files use the 5.0 format. Run the sim and open the scopes. To change the starting voltages, part values, or controller settings, edit the model's initialization commands.

- [Power Stage Simulation - Toy Model.plecs](Circuit%20Simulations/PLECS/Power%20Stage%20Simulation%20-%20Toy%20Model.plecs) is a good place to start if you want to see how the controller works. It uses an ideal transformer.
- [Power Stage Simulation - Boost Mode.plecs](Circuit%20Simulations/PLECS/Power%20Stage%20Simulation%20-%20Boost%20Mode.plecs) shows boost regulation, battery and inductor current, and supercap voltage.
- [Power Stage Simulation - H-Bridge Switched Model.plecs](Circuit%20Simulations/PLECS/Power%20Stage%20Simulation%20-%20H-Bridge%20Switched%20Model.plecs) shows the individual switches, gate commands, and supercap network.
- [Comprehensive Simulation - CT Control.plecs](Circuit%20Simulations/PLECS/Comprehensive%20Simulation%20-%20CT%20Control.plecs) is the continuous-time control model. It has its own duty and capacitor voltage limits.

The [experimental C replica](https://github.com/ut-ras/rm_electrical-supercap_v2/tree/shreyansh/supercap-simulation/Sims_and_Design/Plecs_replica) is on `shreyansh/supercap-simulation`.

## Simulink

You'll need MATLAB with Simulink. The model was saved in R2026a. In MATLAB, set the Current Folder to [Circuit Simulations/Simulink](Circuit%20Simulations/Simulink/) and run these in the Command Window.

```matlab
Simulink_Params
open_system('Converter_simulink.slx')
```

Click **Run** and open the scopes for the converter and current controller. Edit [Simulink_Params.m](Circuit%20Simulations/Simulink/Simulink_Params.m) for the starting conditions, part values, and PI gains. [Simulink_Params.mat](Circuit%20Simulations/Simulink/Simulink_Params.mat) holds a saved dataset.

## Converter losses

Use [Loss_Analysis.m](Loss%20Analysis/Loss_Analysis.m) to compare inductors and MOSFETs in steady-state CCM. The [loss analysis notes](Loss%20Analysis/Loss%20Analysis%20Notes.txt) explain the equations and recommend MATLAB R2021a or newer.

[Loss Data](Loss%20Analysis/Loss%20Data/) already has [Coilcraft Power Inductor.xlsx](Loss%20Analysis/Loss%20Data/Coilcraft%20Power%20Inductor.xlsx) and [Wurth Power Inductors.xlsx](Loss%20Analysis/Loss%20Data/Wurth%20Power%20Inductors.xlsx). Both the sweep and the test still need these two CSVs in that folder.

- `Mouser_MOSFETs.csv` is the Mouser export for `IQE020N04LM6CGSCATMA1`. The notes call the original download `MouserSearchDownload (1).csv`.
- `MOSFET_candidates.csv` is the table of datasheet values in SI units.

Once you have both CSVs, set MATLAB's Current Folder to [Loss Analysis](Loss%20Analysis/). Edit the sweep settings at the top of `Loss_Analysis.m`, then run the test and the sweep.

```matlab
test_loss_analysis
Loss_Analysis
```

Look in `Loss Results/` for `component_summary.csv` and `component_comparison.csv`. The latter has one row per operating point and part combination. The tables also stay in the MATLAB workspace.

Watch the ripple settings when comparing with [Magnetics_Design.m](Inductor%20Design%20%26%20Selection/Magnetics_Design.m). It uses half the peak-to-peak ripple divided by average inductor current. The loss script uses the full peak-to-peak ripple. For the same waveform, `RR = 0.20` in the magnetics script means `rippleRatio = 0.40` in the loss script.

## PCB temperatures

Follow the [PCB heat calculator README](PCB%20Heat%20Calculation/README.md) to run `main.py` and check MOSFET temperatures for different cooling setups.

## Parts and sizing

- Run [Magnetics_Design.m](Inductor%20Design%20%26%20Selection/Magnetics_Design.m) in MATLAB for winding and air-gap estimates. Change the core and operating assumptions in the script. Results print in the Command Window.
- Open [3A Isat.xlsx](Inductor%20Design%20%26%20Selection/3A%20Isat.xlsx) in Excel to browse inductor ratings. The [alternate vendor exports](Inductor%20Design%20%26%20Selection/Alternate%20Vendor%20Exports/) have different data from the two sheets used by the loss script.
- Run [Capcitance_Values.m](Circuit%20Simulations/Control%20and%20Sizing/Capcitance_Values.m) in MATLAB for an input capacitance estimate. Set the current, switching frequency, duty limit, and allowed voltage rise in the script. The result prints in the Command Window.
- Run [Sensitivity_Error_Values.m](Circuit%20Simulations/Control%20and%20Sizing/Sensitivity_Error_Values.m) for the equation figures in MATLAB, or open [Sensitivity Equations (RM Electrical).pdf](Circuit%20Simulations/Control%20and%20Sizing/Sensitivity%20Equations%20%28RM%20Electrical%29.pdf) for the reference.

## Pi filter

- Open [PI Filter Values (RM Electrical '26).xlsx](Pi%20Filter/PI%20Filter%20Values%20%28RM%20Electrical%20%2726%29.xlsx) for the Excel calculations and [Pi Filter Solutions.xlsx](Pi%20Filter/Pi%20Filter%20Solutions.xlsx) for the older six-column result set.
- Run [PI_Filter_Values.m](Pi%20Filter/PI_Filter_Values.m) in MATLAB to sweep capacitance and resistance. Set the inductor and target frequency in the script. It writes `Pi Filter Sweep.xlsx` beside the script.
- Run [Bode_plotting.m](Pi%20Filter/Bode_plotting.m) to plot the transfer function in the script. For damping and frequency response from component and ESR values, run [RobomasterFilter.m](Pi%20Filter/RobomasterFilter.m) with Control System Toolbox. It opens figures and prints the filter characteristics.

## Power budget

Open [Power Consumption, Efficiency.xlsx](Power%20Budget/Power%20Consumption%2C%20Efficiency.xlsx) in Excel. On **Housekeeping Calculations**, enter currents, quantities, switching frequency, and gate charge. The totals are on the same sheet.

## Older files

- The [boost autosave](Circuit%20Simulations/PLECS/Review/Power%20Stage%20Simulation%20-%20Boost%20Mode.plecs.autosave), [sensitivity autosave](Circuit%20Simulations/Control%20and%20Sizing/Review/Sensitivity_Error_Values.asv), and [Pi filter autosave](Pi%20Filter/Review/PI_Filter_Values.asv) differ from the current versions. The Pi filter autosave still writes its old `pi_filter_solutions.xlsx` filename.
- The Simulink review folder has the [R2025b model copy](Circuit%20Simulations/Simulink/Review/Converter_simulink.slx.r2025b), [parameter backup](Circuit%20Simulations/Simulink/Review/Simulink_Params.mat.backup), and [saved Model Advisor report](Circuit%20Simulations/Simulink/Review/Model%20Advisor%20report.html).
- We kept the [audio scratch script](Review/Audio%20Scratch/untitled.m) and [chirp PDF](Review/Audio%20Scratch/untitled.pdf). We don't know what they were used for.
