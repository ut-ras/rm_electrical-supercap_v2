import csv
from pathlib import Path

from electrical import (make_config, conversion_point, battery_current,
                        within_limits, compare_loss_models)
from thermal import CASES, response, powers, temperature, solve_command

# Inputs (duty and conversion ratio are proportions, not percentages).
settings = {
    'bus_V': 24.0,
    'battery_limit_A': 3.0,
    'peak_inductor_limit_A': 26.6666667,  # assumed peak limit
    'frequency_Hz': 150000,
    'inductance_uH': 27,
    'deadtime_ns': 100,
    'ambient_C': 40,
    'junction_target_C': 100,
    'bank_voltages_V': [1.0, 2.0, 2.76, 3.0],
    'conversion_resolution': 0.002,
    'chassis_air_K_W': 3,
    'chassis_spreading_K_W': 1,
    'tab_pad_mm': 0.25,
    'tab_k_W_mK': 6,
    'tab_area_mm2': 5,
    'spacer_mm': 0.6,
    'spacer_k_W_mK': 167,
    'tab_other_contact_m2K_W': 0.0001,
    'sheet_interfaces': 1,
    'each_sheet_contact_m2K_W': 2e-5,
    'idle_board_W': 0.55,
}


def allowed(point, config, mode):
    if not point['feasible']:
        return False
    if not within_limits(point, config, settings):
        return False
    current = battery_current(point, config)
    if mode == 'charge':
        return current > 0
    return current < 0


def save_csv(name, rows):
    folder = Path(__file__).resolve().parent / 'results'
    folder.mkdir(exist_ok=True)
    columns = []
    for row in rows:
        for key in row:
            if key not in columns:
                columns.append(key)
    with (folder / name).open('w', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def find_commands(part, config, mode, voltage):
    # Test M = 0.002, 0.004, ... up to 1. Reject invalid current points.
    resolution = settings['conversion_resolution']
    if not 0 < resolution <= 1:
        raise ValueError('Conversion resolution must be between 0 and 1.')
    number_of_steps = int(1 / resolution + 1e-10)
    ambient = settings['ambient_C']
    target = settings['junction_target_C']
    commands = []
    for step in range(1, number_of_steps + 1):
        cold = conversion_point(part, ambient, mode, voltage, config, step, resolution)
        hot = conversion_point(part, target, mode, voltage, config, step, resolution)
        if allowed(hot, config, mode):
            cold_ok = allowed(cold, config, mode)
            commands.append((step, hot, cold_ok))
    return commands


def check_temperature(part, case, mode, voltage, config, z, commands, lecture):
    # Screen at the target junction temperature, not the actual equilibrium.
    ambient = settings['ambient_C']
    target = settings['junction_target_C']
    resolution = settings['conversion_resolution']
    model = 'detailed'
    if lecture:
        model = 'lecture_hybrid'
    rows = []
    for step, point, cold_ok in commands:
        M = step * resolution
        duty1 = (1 + M) / 2
        duty2 = (1 - M) / 2
        heat = powers(point, part, [target] * 4, config, settings, lecture=lecture)
        temperatures = temperature(z, heat, ambient)
        hottest_fet = float(max(temperatures[:4]))
        temperature_ok = hottest_fet <= target
        row = {
            'part': part,
            'case': case,
            'mode': mode,
            'bank_internal_V': voltage,
            'loss_model': model,
            'step': step,
            'M': M,
            'duty1': duty1,
            'duty2': duty2,
            'battery_A': battery_current(point, config),
            'inductor_avg_A': point['i_mean'],
            'inductor_rms_A': point['i_rms'],
            'inductor_peak_A': point['i_peak'],
            'FET_W': float(sum(heat[:4])),
            'PCB_W': float(sum(heat)),
            'thermal_indicator_C': hottest_fet,
            'max_ambient_at_reference_heat_C': target - (hottest_fet - ambient),
            'cold_limits_ok': cold_ok,
            'passes': temperature_ok,
            'passes_cold_and_target': cold_ok and temperature_ok,
        }
        losses = compare_loss_models(point, part, target, config)
        row.update(losses)
        rows.append(row)
    return rows


def highest_current(rows):
    best = None
    for row in rows:
        if not row['passes_cold_and_target']:
            continue
        if best is None:
            best = row
        elif abs(row['inductor_avg_A']) > abs(best['inductor_avg_A']):
            best = row
    return best


def equilibrium_temperature(part, case, mode, voltage, config, z, best):
    step = best['step']
    result, point = solve_command(z, part, config, settings, mode, voltage, step)
    row = {
        'part': part, 'case': case, 'mode': mode,
        'bank_internal_V': voltage, 'loss_model': 'detailed',
        'M': best['M'], 'step': step,
    }
    row.update(result)
    row['passes'] = False
    if point['feasible']:
        row['battery_A'] = battery_current(point, config)
        row['inductor_avg_A'] = point['i_mean']
        row['inductor_rms_A'] = point['i_rms']
        row['inductor_peak_A'] = point['i_peak']
        if result['Tj_C'] is not None:
            if result['Tj_C'] <= settings['junction_target_C']:
                row['passes'] = allowed(point, config, mode)
    return row


def run():
    screen_rows = []
    equilibrium_rows = []
    for part in ('IQE020', 'IQE013'):
        for copper in (35, 70):
            config = make_config(settings, copper)
            cases = []
            matrices = {}
            for case in CASES:
                if CASES[case]['copper_um'] == copper:
                    cases.append(case)
                    z, thickness = response(part, case, settings)
                    matrices[case] = z
            for mode in ('charge', 'discharge'):
                for voltage in settings['bank_voltages_V']:
                    commands = find_commands(part, config, mode, voltage)
                    for case in cases:
                        z = matrices[case]
                        for lecture in (False, True):
                            rows = check_temperature(part, case, mode, voltage,
                                                     config, z, commands, lecture)
                            screen_rows.extend(rows)
                            if not lecture:
                                best = highest_current(rows)
                                if best is not None:
                                    row = equilibrium_temperature(part, case, mode,
                                                                  voltage, config, z, best)
                                    equilibrium_rows.append(row)
    save_csv('screen.csv', screen_rows)
    save_csv('equilibrium.csv', equilibrium_rows)
    return screen_rows, equilibrium_rows


def print_results(screen, equilibrium):
    print('Worst reference-temperature screen at current-limited commands:')
    for part in ('IQE020', 'IQE013'):
        for case in CASES:
            temperatures = []
            for row in screen:
                if row['part'] == part and row['case'] == case:
                    if row['loss_model'] == 'detailed':
                        temperatures.append(row['thermal_indicator_C'])
            if temperatures:
                worst = max(temperatures)
                print(f'{part:7} {case:15} {worst:6.1f} C')
    passed = 0
    for row in equilibrium:
        if row['passes']:
            passed += 1
    print('Selected equilibria:', len(equilibrium))
    print('Passed all modeled limits:', passed)
    print('See results/screen.csv and results/equilibrium.csv')


if __name__ == '__main__':
    screen, equilibrium = run()
    print_results(screen, equilibrium)
