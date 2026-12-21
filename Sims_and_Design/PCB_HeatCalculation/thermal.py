"""Thermal side of the model.

The PCB is represented by precomputed matrices (thermal_matrices.npz) where
z[i, j] is the temperature rise at heat source i, in K, for 1 W put into
heat source j. This file adds the chassis and the FET tab cooling paths on
top of those, then iterates electrical and thermal results until they agree.
"""
from pathlib import Path

import numpy as np

from electrical import PARTS, board_heat_sources, compare_loss_models, conversion_point

ROOT = Path(__file__).resolve().parent

# The stored matrices already include this much junction-to-case resistance
# (K/W) in the FET diagonal terms.
MATRIX_RJC = 1.4

# Each case picks a stored matrix and says how heat gets out of the board.
#   cooling: 'board'        - board surface only
#            'ground'       - ground patches bonded to the chassis
#            'package_only' - only the FET drain tabs reach the chassis
#   tabs:    also cool the FET drain tabs through a pad
CASES = {
    'board_1oz':    dict(matrix='A_board',      cooling='board',        copper_um=35, tabs=False),
    'ground_1oz':   dict(matrix='E_ground_pad', cooling='ground',       copper_um=35, tabs=False),
    'tabs_1oz':     dict(matrix='A_board',      cooling='package_only', copper_um=35, tabs=True),
    'combined_1oz': dict(matrix='E_ground_pad', cooling='ground',       copper_um=35, tabs=True),
    'ground_2oz':   dict(matrix='new_ground',   cooling='ground',       copper_um=70, tabs=False),
    'combined_2oz': dict(matrix='new_ground',   cooling='ground',       copper_um=70, tabs=True),
}


def tab_interface(settings):
    """Area-normalised resistance (m^2 K/W) of everything between the FET
    tab and the chassis except the pad itself."""
    spacer_thickness = settings['spacer_mm'] / 1000
    spacer_resistance = spacer_thickness / settings['spacer_k_W_mK']
    sheet_resistance = (settings['sheet_interfaces']
                        * settings['each_sheet_contact_m2K_W'])
    other_contacts = settings['tab_other_contact_m2K_W']
    return spacer_resistance + sheet_resistance + other_contacts


def tab_resistance(part, pad_mm, conductivity, area_mm2, contacts):
    """Resistance in K/W from the junction through the top of the package,
    the pad and the contacts."""
    # R = thickness / (k * area), after converting mm and mm^2 to SI
    thickness = pad_mm / 1000
    area = area_mm2 / 1e6
    pad_resistance = thickness / conductivity / area
    contact_resistance = contacts / area
    return PARTS[part]['rjc_top'] + pad_resistance + contact_resistance


def add_chassis(z, cooling, settings):
    """Connect the chassis node to ambient (K/W of air plus spreading)."""
    chassis_resistance = (settings['chassis_air_K_W']
                          + settings['chassis_spreading_K_W'])

    if cooling == 'package_only':
        # This matrix has no chassis, so add one as a 20th port.
        bigger = np.zeros((20, 20))
        bigger[:19, :19] = z
        bigger[19, 19] = chassis_resistance
        return bigger

    if len(z) == 20:
        # The chassis is already the last port. Tying it to ambient through a
        # resistance is a rank-one update of the matrix.
        column = z[:, -1].copy()
        denominator = chassis_resistance + z[-1, -1]
        correction = np.outer(column, column) / denominator
        return z - correction

    return z


def add_tab_paths(z, part, settings):
    """Add the four parallel paths from each FET drain tab to the chassis."""
    resistance = tab_resistance(part, settings['tab_pad_mm'],
                                settings['tab_k_W_mK'],
                                settings['tab_area_mm2'],
                                tab_interface(settings))

    # One column per path: +1 at the FET, -1 at the chassis (port 19).
    links = np.zeros((20, 4))
    for fet in range(4):
        links[fet, fet] = 1
        links[19, fet] = -1

    # Solve all four paths together so the coupling between FETs through the
    # board and the chassis is kept.
    # Matrix multiplication is just sums of products. Keep NumPy for
    # the simultaneous equations so we don't have to write a solver.
    response_to_links = z @ links
    pad_resistances = resistance * np.eye(4)
    existing_paths = links.T @ z @ links
    link_matrix = pad_resistances + existing_paths
    link_flow = np.linalg.solve(link_matrix, response_to_links.T)
    correction = response_to_links @ link_flow
    return z - correction


def response(part, case, settings):
    """Thermal matrix for a part and cooling case. Also returns the copper
    thickness (um) that goes with the case."""
    info = CASES[case]
    with np.load(ROOT / 'thermal_matrices.npz') as matrices:
        z = matrices[info['matrix']].copy()

    # Correct the FET self-heating terms if this part's Rjc differs
    for fet in range(4):
        z[fet, fet] += PARTS[part]['rjc_bottom'] - MATRIX_RJC

    if info['cooling'] != 'board':
        z = add_chassis(z, info['cooling'], settings)
    if info['tabs']:
        z = add_tab_paths(z, part, settings)

    z = (z + z.T) / 2   # clean up round-off asymmetry
    return z, info['copper_um']


def powers(point, part, temps, config, settings, fraction=1, lecture=False):
    """Heat in each of the 19 board sources.

    fraction is the share of time the converter is active; the rest of the
    time the board is assumed to dissipate settings['idle_board_W'].
    """
    p = board_heat_sources(point)

    if lecture:
        # Swap in the lecture FET losses but keep everything else. This is
        # not a new power balance.
        losses = compare_loss_models(point, part, float(np.mean(temps)), config)
        for first in (0, 2):
            shares = point['conduction'][first:first + 2].copy()
            shares /= shares.sum()
            p[first:first + 2] = (losses['lecture_conduction_W'] / 2 * shares
                                  + losses['lecture_switching_W'] / 4)

    p *= fraction
    p[-1] += (1 - fraction) * settings['idle_board_W']
    return p


def temperature(z, p, ambient):
    """Temperature of every port: ambient plus the sum of each source's
    contribution, i.e. rise[i] = sum_j z[i, j] * p[j]."""
    if len(z) == 20:
        p = np.append(p, 0)     # the chassis node makes no heat

    temperatures = []
    for port in range(len(z)):
        rise = 0.0
        for source in range(len(p)):
            rise += z[port, source] * p[source]
        temperatures.append(ambient + rise)
    return np.array(temperatures)


def solve(z, part, config, settings, get_point, lecture=False):
    """Iterate until the FET temperatures stop changing.

    get_point(temps) returns the electrical operating point for those FET
    temperatures. Returns (result dict, last operating point).
    """
    ambient = settings['ambient_C']
    temps = np.full(4, float(ambient))

    for _ in range(100):
        point = get_point(temps)
        if not point['feasible']:
            return dict(status=point['reason'], Tj_C=None), point

        p = powers(point, part, temps, config, settings, lecture=lecture)
        new_temps = temperature(z, p, ambient)

        if (not np.all(np.isfinite(new_temps))
                or max(new_temps[:4]) > PARTS[part]['tj_max']):
            return dict(status='outside device temperature domain',
                        Tj_C=None), point

        if np.max(abs(new_temps[:4] - temps)) < 0.01:
            chassis = float(new_temps[-1]) if len(z) == 20 else None
            result = dict(status='converged',
                          Tj_C=float(max(new_temps[:4])),
                          PCB_W=float(sum(p)),
                          FET_W=float(sum(p[:4])),
                          chassis_node_C=chassis)
            return result, point

        # Move halfway to the new temperature, otherwise it can oscillate.
        for fet in range(4):
            temps[fet] = (temps[fet] + new_temps[fet]) / 2

    return dict(status='not converged', Tj_C=None), point


def solve_command(z, part, config, settings, mode, voltage, step):
    # A fixed PWM command is used throughout the temperature iteration.
    resolution = settings['conversion_resolution']

    def current_at_temperature(temps):
        return conversion_point(part, temps, mode, voltage, config, step, resolution)

    return solve(z, part, config, settings, current_at_temperature)
