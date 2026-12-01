from .models import Inputs

LHV_H2 = 241.8
LHV_CO = 283.0
LHV_CH4 = 802.3
MW_C = 12.011
MW_H = 1.008

def validate(p: Inputs):
    errors = []
    if not 0 <= p.X_CO <= 1: errors.append("Конверсия CO должна быть от 0 до 1.")
    if not 0 <= p.r < 1: errors.append("Доля рециркуляции r должна быть от 0 включительно до 1 не включительно.")
    for name, value in (("S_L", p.S_L), ("S_G", p.S_G), ("S_CO2", p.S_CO2)):
        if not 0 <= value <= 1: errors.append(f"{name} должна быть от 0 до 1.")
    if abs(p.S_L + p.S_G + p.S_CO2 - 1) > 1e-8:
        errors.append("Сумма селективностей S_L + S_G + S_CO2 должна равняться 1.")
    for name in ("F_CO0", "F_H20", "F_CH40", "F_CO20", "biomass_wet"):
        if getattr(p, name) < 0: errors.append(f"{name}: расход не может быть отрицательным.")
    if not (0 <= p.x_out < p.x_in < 1):
        errors.append("Влажности должны удовлетворять условию 0 <= x_out < x_in < 1.")
    for name in ("eta_comb", "eta_transfer"):
        if not 0 < getattr(p, name) <= 1: errors.append(f"{name} должна быть в диапазоне (0; 1].")
    if not 0 <= p.b <= 1: errors.append("Доля сжигания b должна быть от 0 до 1.")
    if p.a < 0: errors.append("Параметр a не может быть отрицательным.")
    if p.min_liquid < 0: errors.append("Минимальная производительность не может быть отрицательной.")
    if not 0 <= p.r_max < 1: errors.append("r_max должен быть от 0 до 1 не включая 1.")
    if p.T_ev < p.T_in or p.T_v < p.T_ev or p.T_d < p.T_in:
        errors.append("Проверьте температуры: требуется T_ev >= T_in, T_v >= T_ev, T_d >= T_in.")
    for name in ("cp_w", "cp_v", "latent", "cp_b"):
        if getattr(p, name) < 0: errors.append(f"{name} не может быть отрицательной.")
    return errors

def calculate(p: Inputs):
    errors = validate(p)
    if errors:
        raise ValueError("\n".join(errors))

    den_co = 1 - p.r * (1 - p.X_CO)
    F_CO_in = p.F_CO0 / den_co
    F_CO_react = p.X_CO * F_CO_in
    F_CO_out = (1 - p.X_CO) * F_CO_in
    F_CO_purge = (1 - p.r) * F_CO_out

    h = 2*p.S_L + 3*p.S_G - p.S_CO2
    F_H2_react = h * F_CO_react
    F_H2_in = (p.F_H20 - p.r*F_H2_react) / (1-p.r)
    F_H2_out = F_H2_in - F_H2_react
    F_H2_purge = (1-p.r) * F_H2_out
    if F_H2_in < -1e-9 or F_H2_out < -1e-9:
        raise ValueError("Недостаточно водорода: F_H2,in или F_H2,out отрицателен. Измените исходные данные или r.")

    F_C_L = p.S_L * F_CO_react
    F_CH4_gen = p.S_G * F_CO_react
    F_CO2_gen = p.S_CO2 * F_CO_react

    F_CH4_in = (p.F_CH40 + p.r*F_CH4_gen)/(1-p.r)
    F_CH4_out = F_CH4_in + F_CH4_gen
    F_CH4_purge = (1-p.r)*F_CH4_out

    F_CO2_in = (p.F_CO20 + p.r*F_CO2_gen)/(1-p.r)
    F_CO2_out = F_CO2_in + F_CO2_gen
    F_CO2_purge = (1-p.r)*F_CO2_out

    MW_CHa = MW_C + MW_H*p.a
    if MW_CHa <= 0:
        raise ValueError("Молярная масса условного продукта должна быть положительной.")
    m_liquid = F_C_L * MW_CHa

    m_dry = p.biomass_wet*(1-p.x_in)
    m_water_in = p.biomass_wet*p.x_in
    m_water_out = m_dry*p.x_out/(1-p.x_out)
    m_evap = m_water_in-m_water_out
    if m_evap < -1e-9:
        raise ValueError("Получено отрицательное количество испаряемой воды.")

    Q_water = m_evap*(p.cp_w*(p.T_ev-p.T_in)+p.latent+p.cp_v*(p.T_v-p.T_ev))
    Q_solid = m_dry*p.cp_b*(p.T_d-p.T_in)
    Q_dry = (Q_water+Q_solid)/1000.0

    Q_gas = F_H2_purge*LHV_H2 + F_CO_purge*LHV_CO + F_CH4_purge*LHV_CH4
    eta_u = p.eta_comb*p.eta_transfer
    Q_recovered = p.b*eta_u*Q_gas
    Q_external = max(0.0, Q_dry-Q_recovered)
    b_required = Q_dry/(eta_u*Q_gas) if eta_u*Q_gas > 0 else float("inf")
    K_heat = min(Q_recovered/Q_dry, 1.0) if Q_dry > 0 else 1.0
    q_external = Q_external/m_liquid if m_liquid > 0 else float("inf")

    balances = {
        "Баланс CO, кмоль/ч": F_CO_in-p.F_CO0-p.r*F_CO_out,
        "Баланс H2, кмоль/ч": F_H2_in-F_H2_out-F_H2_react,
        "Баланс углерода, кмоль C/ч": F_CO_react-F_C_L-F_CH4_gen-F_CO2_gen,
    }
    return {
        "F_CO_in": F_CO_in, "F_CO_react": F_CO_react, "F_CO_out": F_CO_out, "F_CO_purge": F_CO_purge,
        "h": h, "F_H2_react": F_H2_react, "F_H2_in": F_H2_in, "F_H2_out": F_H2_out, "F_H2_purge": F_H2_purge,
        "F_C_L": F_C_L, "F_CH4_gen": F_CH4_gen, "F_CO2_gen": F_CO2_gen,
        "F_CH4_in": F_CH4_in, "F_CH4_out": F_CH4_out, "F_CH4_purge": F_CH4_purge,
        "F_CO2_in": F_CO2_in, "F_CO2_out": F_CO2_out, "F_CO2_purge": F_CO2_purge,
        "MW_CHa": MW_CHa, "m_liquid": m_liquid,
        "m_dry": m_dry, "m_water_in": m_water_in, "m_water_out": m_water_out, "m_evap": m_evap,
        "Q_water": Q_water/1000, "Q_solid": Q_solid/1000, "Q_dry": Q_dry,
        "Q_gas": Q_gas, "eta_u": eta_u, "Q_recovered": Q_recovered,
        "Q_external": Q_external, "b_required": b_required, "K_heat": K_heat,
        "q_external": q_external, "balances": balances,
    }

def optimize(p: Inputs, steps=181):
    """Перебор r; b автоматически выбирается для покрытия сушки, если топлива достаточно."""
    results = []
    n = max(2, int(steps))
    for i in range(n):
        r = p.r_max*i/(n-1)
        if r >= 1: continue
        candidate = Inputs(**{**p.__dict__, "r": r, "b": 1.0})
        try:
            res = calculate(candidate)
            b = min(1.0, res["b_required"]) if res["b_required"] != float("inf") else 1.0
            candidate.b = b
            res = calculate(candidate)
            if res["m_liquid"] >= p.min_liquid:
                results.append({"r": r, "b": b, **res})
        except ValueError:
            continue
    if not results:
        raise ValueError("Не найдено допустимых режимов. Проверьте ограничения и минимальную производительность.")
    # При равном q_external выбирается меньшая рециркуляция.
    return min(results, key=lambda x: (x["q_external"], x["r"])), results
