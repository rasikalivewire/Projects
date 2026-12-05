"""48-cell EV battery pack digital twin (4 modules x 12 cells).
Physically-inspired: shared series current, SOC coulomb counting,
I*R voltage drop, I^2*R heating, injectable faults, Kalman SOC estimate."""
import math, random

CELLS, MODULES, CAPACITY_AH, TIME_ACCEL = 48, 4, 50.0, 40  # TIME_ACCEL speeds up SOC change


def ocv(soc):
    """Open-circuit voltage (3.0 V empty -> 4.2 V full)."""
    return 3.0 + 1.2 * (max(soc, 0) / 100) ** 0.9


class KalmanSOC:
    def __init__(self, x=90.0):
        self.x, self.p, self.q, self.r = x, 1.0, 0.01, 4.0

    def update(self, delta, measured):
        self.x += delta
        self.p += self.q
        k = self.p / (self.p + self.r)
        self.x += k * (measured - self.x)
        self.p *= (1 - k)
        return self.x


class BatteryPack:
    def __init__(self):
        self.t = 0
        self.current = 40.0
        self.kalman = KalmanSOC(90)
        self.faults = {}  # cell index -> fault kind
        self.cells = [{
            "Cell_ID": f"CELL_{i+1:02}", "Module": f"MODULE_{i//12+1}",
            "SOC": 90 + random.uniform(-1.5, 1.5), "SOH": random.uniform(94, 100),
            "R": random.uniform(1.6, 2.4), "Temp": 28 + random.uniform(-1, 1),
            "Voltage": 3.9, "Status": "Normal", "Reason": "-", "VDev": 0.0,
        } for i in range(CELLS)]

    # ---- fault injection ----
    def inject_fault(self, idx, kind):  # kind: overheat | imbalance | resistance
        self.faults[idx] = kind

    def clear_faults(self):
        self.faults.clear()

    # ---- simulation step ----
    def step(self, dt=1.0):
        self.t += dt
        self.current = max(5.0, 40 + 15 * math.sin(self.t / 20) + random.gauss(0, 1.5))
        I = self.current
        ds = I * dt * TIME_ACCEL / (CAPACITY_AH * 3600) * 100
        for i, c in enumerate(self.cells):
            f = self.faults.get(i)
            c["SOC"] -= ds * (1 + random.uniform(-0.02, 0.02))
            c["SOH"] -= random.uniform(0, 0.0015) * (3 if f == "resistance" else 1)
            r = c["R"] * (3 if f == "resistance" else 1)
            target = 26 + (I / 10) ** 2 * r * 0.15 + (30 if f == "overheat" else 0)
            c["Temp"] += (target - c["Temp"]) * 0.1 + random.gauss(0, 0.15)
            v = ocv(c["SOC"]) - I * r / 1000 + random.gauss(0, 0.003)
            c["Voltage"] = v - (0.35 if f == "imbalance" else 0)
            c["Rm"] = r
        if sum(c["SOC"] for c in self.cells) / CELLS < 15:  # auto "recharge"
            for c in self.cells:
                c["SOC"] = 95 + random.uniform(-1, 1)
        mean_v = sum(c["Voltage"] for c in self.cells) / CELLS
        for c in self.cells:
            c["VDev"] = c["Voltage"] - mean_v
            c["Status"], c["Reason"] = self._rules(c)
        soc_meas = sum(c["SOC"] for c in self.cells) / CELLS
        soc_est = self.kalman.update(-ds, soc_meas)
        temps = [c["Temp"] for c in self.cells]
        summary = {
            "PackVoltage": sum(c["Voltage"] for c in self.cells), "Current": I,
            "AvgTemp": sum(temps) / CELLS, "MaxTemp": max(temps),
            "SOC": soc_est, "SOH": sum(c["SOH"] for c in self.cells) / CELLS,
        }
        return {"cells": self.cells, "summary": summary}

    @staticmethod
    def _rules(c):
        if c["Temp"] > 60: return "Critical", "Overheating"
        if abs(c["VDev"]) > 0.25: return "Critical", "Voltage imbalance"
        if c["Rm"] > 6: return "Critical", "High resistance"
        if c["Temp"] > 45: return "Warning", "High temperature"
        if abs(c["VDev"]) > 0.15: return "Warning", "Voltage imbalance"
        if c["Rm"] > 4: return "Warning", "High resistance"
        if c["SOH"] < 80: return "Warning", "Low SOH"
        return "Normal", "-"


if __name__ == "__main__":
    p = BatteryPack()
    for _ in range(5): s = p.step()
    print(len(s["cells"]), "cells |", {k: round(v, 2) for k, v in s["summary"].items()})
