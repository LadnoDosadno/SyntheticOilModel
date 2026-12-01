from dataclasses import dataclass

@dataclass
class Inputs:
    F_CO0: float = 100.0
    F_H20: float = 220.0
    F_CH40: float = 2.0
    F_CO20: float = 5.0
    X_CO: float = 0.60
    S_L: float = 0.75
    S_G: float = 0.10
    S_CO2: float = 0.15
    r: float = 0.50
    a: float = 2.0

    biomass_wet: float = 1000.0
    x_in: float = 0.30
    x_out: float = 0.10
    T_in: float = 25.0
    T_ev: float = 100.0
    T_v: float = 120.0
    T_d: float = 100.0
    cp_w: float = 4.18
    cp_v: float = 2.00
    latent: float = 2257.0
    cp_b: float = 1.50

    eta_comb: float = 0.90
    eta_transfer: float = 0.75
    b: float = 1.0
    min_liquid: float = 0.0
    r_max: float = 0.90
