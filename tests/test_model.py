from synthetic_oil.models import Inputs
from synthetic_oil.calculations import calculate

def test_document_example():
    r = calculate(Inputs())
    assert abs(r["F_CO_in"] - 125.0) < 1e-8
    assert abs(r["F_H2_in"] - 316.25) < 1e-8
    assert abs(r["F_H2_purge"] - 96.25) < 1e-8
    assert abs(r["m_liquid"] - 789.01875) < 1e-6
    assert abs(r["Q_dry"] - 658.8611111111) < 1e-5
    assert abs(r["Q_gas"] - 37970.1) < 1e-6
    assert all(abs(v) < 1e-8 for v in r["balances"].values())

if __name__ == "__main__":
    test_document_example()
    print("OK: демонстрационный пример пройден.")
