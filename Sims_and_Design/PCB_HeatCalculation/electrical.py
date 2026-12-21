# Electrical model: currents first, then power loss.
import math
from math import sqrt

import numpy as np
from scipy.optimize import brentq


# Device data

# Numbers from the Infineon datasheets (3.3x3.3 mm source-down package).
#   IQE020N04LM6CGSCATMA1, IQE013N04LM6CGSCATMA1
# Units: mOhm, pF, nC, ohm, volt, K/W and degrees C as named in the keys.
PARTS = {
    'IQE020': {
        'rds_max_mohm': 2.05,
        'coss_pf': 570,
        'qg_nc': 25,
        'qsw_nc': 4.9,
        'qoss_nc': 27,
        'qrr_nc': 60,
        'plateau_v': 2.6,
        'rg_ohm': 1.3,
        'rjc_bottom': 1.4,
        'rjc_top': 2.3,
        'tj_max': 175,
    },
    'IQE013': {
        'rds_max_mohm': 1.35,
        'coss_pf': 930,
        'qg_nc': 41,
        'qsw_nc': 7.7,
        'qoss_nc': 45,
        'qrr_nc': 62,
        'plateau_v': 2.6,
        'rg_ohm': 0.9,
        'rjc_bottom': 1.4,
        'rjc_top': 0.7,
        'tj_max': 175,
    },
}


# Default values, in SI units. make_config copies these for each case.
DEFAULT = {
    'bus': 24.0,  # V
    'current': 80 / 3,  # A, average inductor current to solve for
    'frequency': 150000.0,  # Hz
    'deadtime': 1e-07,  # s
    'minimum_pulse': 4e-08,  # s
    'inductance': 2.7e-05,  # H
    # Series resistances in the current path (ohm)
    'bank_esr': 0.009,
    'connector_r': 0.0016,
    'sensor_r': 0.0006,
    'inductor_dcr20': 0.00148,  # at 20 C
    'inductor_core_w': 0.3,  # W
    'series_copper_scale': 1.0,  # 35 um / actual copper thickness
    # Gate drive
    'drive': 12.0,  # V
    'bootstrap_drop': 0.7,  # V, high-side only
    'r_ext': 0.0,
    'driver_pullup': 1.0,
    'driver_pulldown_high': 0.5,
    'driver_pulldown_low': 0.35,
    'driver_peak_source': 4.0,  # A
    'driver_peak_sink_high': 5.0,
    'driver_peak_sink_low': 6.0,
    # Loss model fudge factors
    'rds_factor_100': 1.5,  # Rds(on) at 100 C relative to 25 C
    'rr_stored_fraction': 0.5,
    'charge_scale': 1.1,
    'eta12': 0.8,  # efficiency of the 12 V rail
    'diode_vf': 0.8,  # V
}

# Copper path geometry. Five nets, the first four carry the inductor current
# and the fifth is the ground return.
TRACE_NAMES = ['V_sw,1', 'I_L,-', 'V_sc,+', 'V_sw,2']
TRACE_LENGTH_MM = np.array([9.0, 10.3, 3.9, 33.8, 29.0])
TRACE_AREA_MM2 = np.array([[78, 112, 119, 81],
                           [149, 151, 146, 152],
                           [21, 20, 20, 20],
                           [193, 237, 231, 192],
                           [2018, 1845, 1837, 1977]])

# Small fixed heat sources on the board (W): logic, sensors, etc.
LOGIC_HEAT_W = (0.01815, 0.0463, 0.0969375, 0.06646, 0.33)

# Gauss-Legendre nodes and weights used to integrate i(t) over one phase
GAUSS_X, GAUSS_W = np.polynomial.legendre.leggauss(5)


def rds_on(part, temp_c, config=DEFAULT):
    """On-resistance in ohm. Goes linearly from the 25 C max to
    rds_factor_100 times that at 100 C."""
    factor = 1 + (config['rds_factor_100'] - 1) * (temp_c - 25) / 75
    if factor <= 0:
        raise ValueError('Rds temperature model out of range')
    return PARTS[part]['rds_max_mohm'] * 0.001 * factor


# Lecture equations (single half bridge, triangular ripple)

def rms_current(mean_a, ripple_pp_a):
    # The lecture's delta-i is half of the peak-to-peak ripple.
    return sqrt(mean_a**2 + ripple_pp_a**2 / 12)


def half_bridge_loss(mean_a, ripple_pp_a, ron, coss, voltage, frequency):
    rms = rms_current(mean_a, ripple_pp_a)
    tau_fom = ron * coss
    conduction = rms**2 * ron
    switching = 2 * tau_fom * voltage**2 * frequency / ron
    return rms, conduction, switching


def compare_loss_models(point, part, temp_c, config):
    """Lecture losses next to the detailed ones, for a solved point.

    Our converter has two legs that both switch the 24 V rail and both carry
    the inductor current, so we use two copies of the half bridge result.
    """
    ron = rds_on(part, temp_c, config)
    coss = PARTS[part]['coss_pf'] * 1e-12
    rms, conduction, switching = half_bridge_loss(
        point['i_mean'], point['ripple_pp'], ron, coss,
        config['bus'], config['frequency'])
    return dict(
        lecture_Irms_A=rms,
        lecture_conduction_W=2 * conduction,
        lecture_switching_W=2 * switching,
        lecture_total_W=2 * (conduction + switching),
        numerical_Irms_A=point['i_rms'],
        numerical_conduction_W=float(sum(point['conduction'])),
        numerical_Coss_W=float(sum(point['coss_loss'])),
        numerical_diode_W=float(sum(point['diode'])),
        numerical_overlap_W=float(sum(point['overlap'])),
        numerical_recovery_W=float(sum(point['reverse_recovery'])),
        numerical_gate_W=float(sum(point['gate_internal'])),
        numerical_total_W=float(sum(point['fet_loss'])),
    )


# Current limits and duty definitions

def make_config(settings, copper_um):
    config = DEFAULT.copy()
    config['bus'] = settings['bus_V']
    config['frequency'] = settings['frequency_Hz']
    config['inductance'] = settings['inductance_uH'] * 1e-6
    config['deadtime'] = settings['deadtime_ns'] * 1e-9
    config['series_copper_scale'] = 35 / copper_um
    return config


def battery_current(point, config):
    return point['bus_power'] / config['bus']


def solve_at_current(part, temps, mode, voltage, config, current):
    # Work on a copy so the caller's config isn't changed.
    trial = config.copy()
    trial['current'] = current
    return operating_point(part, temps, mode, voltage, config=trial)


def within_limits(point, config, settings):
    battery_limit = settings['battery_limit_A'] + 1e-6
    peak_limit = settings['peak_inductor_limit_A'] + 1e-6
    battery_ok = abs(battery_current(point, config)) <= battery_limit
    peak_ok = point['i_peak'] <= peak_limit
    return battery_ok and peak_ok


def limited_point(part, temps, mode, voltage, config, settings):
    """Highest-current operating point that respects both limits.

    The limits are the battery current (signed average, both directions) and
    the instantaneous inductor peak. The 26.67 A peak is a provisional
    reading of the requirement.
    """
    peak_cap = settings['peak_inductor_limit_A']
    battery_cap = settings['battery_limit_A']

    def solve_at(current):
        return solve_at_current(part, temps, mode, voltage, config, current)

    def margin(point):
        # Zero or below means both limits are met.
        return max(abs(battery_current(point, config)) / battery_cap,
                   point['i_peak'] / peak_cap) - 1

    # Easy case: the maximum current is already inside the limits.
    top = solve_at(peak_cap)
    if top['feasible'] and margin(top) <= 0:
        return top

    # Otherwise we need a valid point below the limit to start a root find.
    # Very close to zero the diode model breaks down, so don't go too low.
    low = None
    for fraction in (0.5, 0.25, 0.125, 0.0625, 0.03125):
        current = peak_cap * fraction
        point = solve_at(current)
        if point['feasible'] and margin(point) <= 0:
            low = current
            break
    if low is None or not top['feasible']:
        return dict(feasible=False,
                    reason='could not bracket a valid CCM current limit')

    def residual(current):
        point = solve_at(current)
        if not point['feasible']:
            raise ValueError('invalid CCM point in current bracket')
        return margin(point)

    try:
        limit_current = brentq(residual, low, peak_cap, xtol=1e-7)
    except ValueError as err:
        return dict(feasible=False, reason=str(err))
    return solve_at(limit_current)


def conversion_point(part, temps, mode, voltage, config, step, resolution):
    """Evaluate a real PWM command instead of solving for an arbitrary duty.

    M is the conversion ratio command. Both legs use the same PWM period.
    """
    M = step * resolution
    return operating_point(part, temps, mode, voltage, config=config,
                           fixed_control=M)


# Waveform solver

# Each phase and cycle is stored as a dictionary.
# H = high-side on, L = low-side on, D = dead time.

def leg_state(t, alpha, dead):
    """State of one half bridge at normalised time t within the period."""
    if t < dead:
        return 'D'
    if t < alpha:
        return 'H'
    if t < alpha + dead:
        return 'D'
    return 'L'


def split_period(control, mode, v_bank, config):
    """Cut the PWM period at every switching edge.

    control is the differential duty: leg 1 has alpha1 = (1 + control) / 2
    and leg 2 has alpha2 = (1 - control) / 2.
    """
    dead = config['deadtime'] * config['frequency']   # as a fraction of the period
    sign = 1
    if mode == 'discharge':
        sign = -1
    alpha1 = 0.5 + control / 2
    alpha2 = 0.5 - control / 2

    edges = [0.0, 1.0]
    for alpha in (alpha1, alpha2):
        edges += [dead, alpha, alpha + dead]
    edges = sorted(set(edges))

    phases = []
    for start, end in zip(edges[:-1], edges[1:]):
        if end <= start:
            continue
        if start < 0 or end > 1:
            raise ValueError('overlapping or negative switching intervals')

        middle = (start + end) / 2
        states = [leg_state(middle, alpha1, dead),
                  leg_state(middle, alpha2, dead)]

        active = []
        diodes = []
        bus_nodes = []
        for leg, state in enumerate(states):
            # Direction of the current leaving this leg's switch node.
            leaving = sign
            if leg == 1:
                leaving = -sign
            if state == 'H':
                active.append(2 * leg)
                bus_nodes.append(1)
            elif state == 'L':
                active.append(2 * leg + 1)
                bus_nodes.append(0)
            else:
                # Dead time: the current freewheels through a body diode.
                if leaving > 0:
                    diodes.append(2 * leg + 1)
                    bus_nodes.append(0)
                else:
                    diodes.append(2 * leg)
                    bus_nodes.append(1)

        bus_coef = bus_nodes[0] - bus_nodes[1]
        voltage = (config['bus'] * bus_coef - v_bank
                   - sign * config['diode_vf'] * len(diodes))
        phase = {
            'start': start,
            'end': end,
            'states': states,
            'active': active,
            'diodes': diodes,
            'bus_coef': bus_coef,
            'voltage': voltage,
        }
        phases.append(phase)

    return phases, (alpha1, alpha2)


def solve_cycle(control, mode, v_bank, r_fet, r_series, r_ground, config):
    """Find the periodic inductor current for one control value."""
    phases, alphas = split_period(control, mode, v_bank, config)

    # Inside a phase the current follows the exact RL solution, so
    # i_end = decay * i_start + offset. Chain the phases together to get
    # the same relation for the whole period.
    cycle_decay = 1.0
    cycle_offset = 0.0
    for phase in phases:
        phase['resistance'] = r_series
        for fet in phase['active']:
            phase['resistance'] += r_fet[fet]
        # Both legs low and no bus connection: current circulates in ground.
        phase['ground_circulation'] = (phase['bus_coef'] == 0
                                    and 'H' not in phase['states'])
        if phase['ground_circulation']:
            phase['resistance'] += r_ground

        phase['duration'] = (phase['end'] - phase['start']) / config['frequency']
        rate = phase['resistance'] / config['inductance']
        phase['decay'] = np.exp(-rate * phase['duration'])
        phase['offset'] = (phase['voltage'] / phase['resistance']
                        * -np.expm1(-rate * phase['duration']))
        cycle_decay = phase['decay'] * cycle_decay
        cycle_offset = phase['decay'] * cycle_offset + phase['offset']

    if abs(1 - cycle_decay) < 1e-14:
        raise ValueError('singular periodic state')

    # Periodic condition: current at the end of the period equals the start.
    i_start = cycle_offset / (1 - cycle_decay)

    current = i_start
    total_i = 0.0
    total_i2 = 0.0
    i_min = i_start
    i_max = i_start
    for phase in phases:
        t = (GAUSS_X + 1) / 2 * phase['duration']
        final = phase['voltage'] / phase['resistance']
        samples = current + (final - current) * -np.expm1(
            -phase['resistance'] / config['inductance'] * t)

        # Five-point Gauss integration of i and i^2 over this phase. These
        # are integrals over seconds, not averages over the period.
        sum_i = 0.0
        sum_i2 = 0.0
        for index in range(len(GAUSS_W)):
            weight = GAUSS_W[index]
            sample = samples[index]
            sum_i += weight * sample
            sum_i2 += weight * sample**2
        phase['integral_i'] = float(sum_i * phase['duration'] / 2)
        phase['integral_i2'] = float(sum_i2 * phase['duration'] / 2)

        current = phase['decay'] * current + phase['offset']
        total_i += phase['integral_i']
        total_i2 += phase['integral_i2']
        i_min = min(i_min, current)
        i_max = max(i_max, current)

    return {
        'mean': total_i * config['frequency'],
        'mean_square': total_i2 * config['frequency'],
        'phases': phases,
        'alphas': alphas,
        'i_min': i_min,
        'i_max': i_max,
        'i_start': i_start,
        'i_end': current,
    }


# Loss calculation

def path_resistances(temps, config):
    """Resistance of everything in the inductor current path except the FETs.

    Returns the series total, the copper resistance of each net and the
    inductor winding resistance.
    """
    avg_temp = float(np.mean(temps))
    copper_factor = 1 + 0.00393 * (avg_temp - 20)

    # R = rho * length^2 / area, with rho / thickness giving the sheet value
    sheet_resistance = 1.724e-8 / 3.5e-5
    copper = (sheet_resistance * copper_factor * TRACE_LENGTH_MM**2
              / TRACE_AREA_MM2.sum(1))
    copper = copper * config['series_copper_scale']

    r_inductor = config['inductor_dcr20'] * copper_factor
    r_series = (config['bank_esr'] + config['connector_r'] + config['sensor_r']
                + r_inductor + copper[:4].sum())
    return r_series, copper, r_inductor


def control_limits(config):
    """Smallest and largest differential control that keeps every pulse
    longer than the dead time plus the minimum pulse."""
    dead = config['deadtime'] * config['frequency']
    minimum = config['minimum_pulse'] * config['frequency']
    lower = -1 + 2 * (dead + minimum)
    upper = 1 - 2 * (dead + minimum)
    return lower, upper


def dc_losses(cycle, r_fet, r_ground, config):
    """Channel, body diode and ground-return losses, plus the power drawn
    from the bus, all from the phase current integrals."""
    conduction = np.zeros(4)
    diode = np.zeros(4)
    ground = 0.0
    bus_power = 0.0
    for phase in cycle['phases']:
        for fet in phase['active']:
            conduction[fet] += r_fet[fet] * phase['integral_i2'] * config['frequency']
        for fet in phase['diodes']:
            diode[fet] += config['diode_vf'] * abs(phase['integral_i']) * config['frequency']
        if phase['ground_circulation']:
            ground += r_ground * phase['integral_i2'] * config['frequency']
        bus_power += (config['bus'] * phase['bus_coef'] * phase['integral_i']
                      * config['frequency'])
    return conduction, diode, ground, bus_power


def gate_currents(part, config, high_side):
    """Average gate current (A) while turning on and off, set by the driver
    peak limit or by the resistance, whichever is lower."""
    p = PARTS[part]
    v_drive = config['drive']
    if high_side:
        v_drive -= config['bootstrap_drop']
    if high_side:
        pulldown = config['driver_pulldown_high']
        peak_sink = config['driver_peak_sink_high']
    else:
        pulldown = config['driver_pulldown_low']
        peak_sink = config['driver_peak_sink_low']

    r_on = config['driver_pullup'] + p['rg_ohm'] + config['r_ext']
    r_off = pulldown + p['rg_ohm'] + config['r_ext']
    i_on = min(config['driver_peak_source'], (v_drive - p['plateau_v']) / r_on)
    i_off = min(peak_sink, p['plateau_v'] / r_off)
    return i_on, i_off


def switching_losses(part, mode, config):
    """Overlap, Coss and reverse recovery loss for the hard-switched FETs."""
    p = PARTS[part]
    overlap = np.zeros(4)
    coss_loss = np.zeros(4)
    recovery = np.zeros(4)

    # Which two FETs hard switch depends on the current direction.
    if mode == 'charge':
        hard_switched = [0, 3]
    else:
        hard_switched = [1, 2]
    for fet in hard_switched:
        i_on, i_off = gate_currents(part, config, high_side=fet % 2 == 0)
        t_on = p['qsw_nc'] * 1e-09 * config['charge_scale'] / i_on
        t_off = p['qsw_nc'] * 1e-09 * config['charge_scale'] / i_off
        overlap[fet] = (0.5 * config['bus'] * config['current'] * config['frequency']
                        * (t_on + t_off))

        # Both FETs in a pair are the same part, so their Qoss is the same.
        q_oss = p['qoss_nc'] * 1e-09 * config['charge_scale']
        coss_loss[fet] = config['bus'] * q_oss * config['frequency']

        recovery[fet] = (config['bus'] * p['qrr_nc'] * 1e-09 * config['frequency']
                         * config['rr_stored_fraction'])
    return overlap, coss_loss, recovery


def gate_and_driver_losses(part, config):
    """Gate drive losses. Returns the part that heats the FET itself, the
    part that heats each driver and the total taken from the 12 V rail."""
    p = PARTS[part]
    gate_internal = np.zeros(4)
    drivers = np.zeros(2)
    gate_supply = 0.0

    for fet in range(4):
        high_side = fet % 2 == 0
        v_gate = config['drive']
        if high_side:
            v_gate -= config['bootstrap_drop']
        charge = p['qg_nc'] * 1e-09 * v_gate / 10
        supply_power = charge * config['drive'] * config['frequency']
        gate_supply += supply_power
        loop_power = charge * v_gate * config['frequency']
        bootstrap_power = supply_power - loop_power

        if high_side:
            pulldown = config['driver_pulldown_high']
        else:
            pulldown = config['driver_pulldown_low']
        rg = p['rg_ohm']
        # Share of the gate loop power that is burned in the FET's own Rg
        fet_share = 0.5 * (rg / (rg + config['r_ext'] + config['driver_pullup'])
                           + rg / (rg + config['r_ext'] + pulldown))
        gate_internal[fet] += loop_power * fet_share
        drivers[fet // 2] += loop_power * (1 - fet_share) + bootstrap_power

    # Driver quiescent current. Both legs toggle in this topology.
    i_quiescent = (0.00055 + (0.0029 - 0.00055) * config['frequency'] / 500000.0)
    for leg in range(2):
        drivers[leg] += 2 * i_quiescent * config['drive']
    return gate_internal, drivers, gate_supply


def operating_point(part, temps, mode='charge', v_bank=2.76, config=DEFAULT,
                    fixed_control=None):
    """Solve one continuous-conduction operating point and tally the losses.

    Without fixed_control it finds the duty that gives config['current'] as the
    average inductor current. With fixed_control it just evaluates that duty.
    Returns a dict, or one with feasible=False and a reason.
    """
    temps = np.broadcast_to(temps, (4,))
    r_fet = np.zeros(4)
    for fet in range(4):
        r_fet[fet] = rds_on(part, temps[fet], config)
    r_series, copper, r_inductor = path_resistances(temps, config)
    r_ground = copper[4]

    target = config['current']
    if mode == 'discharge':
        target = -target
    low, high = control_limits(config)

    def run(control):
        return solve_cycle(control, mode, v_bank, r_fet, r_series, r_ground,
                           config)

    try:
        if fixed_control is None:
            def current_error(control):
                return run(control).mean - target
            control = brentq(current_error, low, high, xtol=1e-12)
        else:
            control = float(fixed_control)
        if not low <= control <= high:
            raise ValueError('control outside timing limits')
    except ValueError:
        return dict(feasible=False,
                    reason='no nonnegative-duration periodic state at requested current')

    cycle = run(control)
    if cycle['i_min'] * cycle['i_max'] <= 0 or cycle['mean'] * target <= 0:
        return dict(feasible=False,
                    reason='DCM or wrong current direction outside model')

    if fixed_control is not None:
        # Switching losses depend on the current, so use the one we ended up with.
        config = config.copy()
        config['current'] = abs(cycle['mean'])

    # Losses that follow directly from the current waveform
    conduction, diode, ground, bus_power = dc_losses(cycle, r_fet, r_ground,
                                                     config)
    i2 = cycle['mean_square']
    passive = dict(
        bank=i2 * config['bank_esr'],
        connector=i2 * config['connector_r'],
        sensor=i2 * config['sensor_r'],
        L_copper=i2 * r_inductor,
    )
    for index in range(len(TRACE_NAMES)):
        name = TRACE_NAMES[index]
        resistance = copper[index]
        passive['Cu_' + name] = i2 * resistance
    passive['Cu_GNDPWR'] = ground

    phase_loss = float(conduction.sum() + diode.sum() + sum(passive.values()))
    balance = bus_power - v_bank * cycle['mean'] - phase_loss
    assert abs(balance) < 2e-06, (mode, balance)

    # Switching and gate drive
    overlap, coss_loss, recovery = switching_losses(part, mode, config)
    gate_internal, drivers, gate_supply = gate_and_driver_losses(part, config)

    overhead = float(drivers.sum() + gate_internal.sum() - gate_supply)
    rail12 = gate_supply + overhead
    reg12 = rail12 * (1 / config['eta12'] - 1)
    fet_loss = conduction + diode + overlap + coss_loss + recovery + gate_internal

    # Everything else that the battery has to supply
    switching_total = float(np.sum(overlap + coss_loss + recovery))
    extra = switching_total + config['inductor_core_w'] + rail12 / config['eta12']

    bus_avg = bus_power / config['bus']
    temp_factor = 1 + 0.00393 * (float(np.mean(temps)) - 20)
    logic = sum(LOGIC_HEAT_W)
    filter_copper = bus_avg**2 * 0.00131 * temp_factor
    bus_sensor = bus_avg**2 * 0.0006
    extra += logic + filter_copper + bus_sensor

    return dict(
        feasible=True,
        control=control,
        alphas=cycle['alphas'],
        i_mean=cycle['mean'],
        i_rms=math.sqrt(i2),
        i_peak=max(abs(cycle['i_min']), abs(cycle['i_max'])),
        ripple_pp=cycle['i_max'] - cycle['i_min'],
        conduction=conduction,
        diode=diode,
        overlap=overlap,
        coss_loss=coss_loss,
        reverse_recovery=recovery,
        gate_internal=gate_internal,
        fet_loss=fet_loss,
        drivers=drivers,
        reg12=reg12,
        passive=passive,
        inductor_loss=passive['L_copper'] + config['inductor_core_w'],
        filter_copper=filter_copper,
        bus_sensor=bus_sensor,
        total_loss=phase_loss + extra,
        bus_power=bus_power + extra,        # signed, battery side
        bank_power=v_bank * cycle['mean'],     # signed, capacitor side
        phase_balance=balance,
        v_terminal=v_bank + config['bank_esr'] * cycle['mean'],
        cycle=cycle,
    )


def board_heat_sources(point, inductor_share=0.5):
    """Heat (W) in each of the 19 PCB heat source ports.

    Ports 0-3 are the FETs. The capacitor bank heat stays off the board.
    inductor_share is the fraction of the inductor loss that goes into the PCB.
    """
    power = np.zeros(19)
    power[:4] = point['fet_loss']
    power[4] = inductor_share * point['inductor_loss']
    power[5:7] = point['drivers']
    power[7] = point['passive']['sensor'] + LOGIC_HEAT_W[0]
    power[8] = LOGIC_HEAT_W[1] + point['bus_sensor']
    power[9] = 0.5 * point['passive']['connector']
    power[10] = point['reg12']
    power[11] = LOGIC_HEAT_W[2]
    power[12] = LOGIC_HEAT_W[3]
    names = TRACE_NAMES + ['GNDPWR']
    for index in range(len(names)):
        port = 13 + index
        name = names[index]
        power[port] = point['passive']['Cu_' + name]
    power[18] = LOGIC_HEAT_W[4] + point['filter_copper']
    return power
