
"""Random Forest (health class), Isolation Forest (anomalies), Linear Regression (SOH trend)."""
import os, numpy as np, pandas as pd, joblib
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import train_test_split

FEATURES = ["Voltage", "Temp", "Rm", "SOC", "SOH", "VDev"]
LABELS = ["Normal", "Warning", "Critical"]
MODEL = "ev_brain_models.joblib"


def _synthetic(n=8000, seed=1):
    r = np.random.default_rng(seed)
    d = pd.DataFrame({
        "Voltage": r.uniform(3.2, 4.2, n), "Temp": r.normal(36, 10, n).clip(20, 85),
        "Rm": r.gamma(4, 0.6, n) + 1, "SOC": r.uniform(10, 100, n),
        "SOH": r.uniform(70, 100, n), "VDev": r.normal(0, 0.12, n)})
    y = np.zeros(n, int)
    y[(d.Temp > 45) | (d.VDev.abs() > 0.15) | (d.Rm > 4) | (d.SOH < 80)] = 1
    y[(d.Temp > 60) | (d.VDev.abs() > 0.25) | (d.Rm > 6)] = 2
    flip = r.random(n) < 0.03  # label noise
    y[flip] = r.integers(0, 3, flip.sum())
    return d, y


class AIEngine:
    def __init__(self):
        if os.path.exists(MODEL):
            self.rf, self.iso, self.acc = joblib.load(MODEL)
        else:
            X, y = _synthetic()
            Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, random_state=1)
            self.rf = RandomForestClassifier(150, random_state=1, n_jobs=-1).fit(Xtr, ytr)
            self.acc = self.rf.score(Xte, yte)
            self.iso = IsolationForest(contamination=0.03, random_state=1).fit(X[y == 0])
            joblib.dump((self.rf, self.iso, self.acc), MODEL)

    def predict(self, cells):
        X = pd.DataFrame([{"Voltage": c["Voltage"], "Temp": c["Temp"], "Rm": c.get("Rm", c["R"]),
                           "SOC": c["SOC"], "SOH": c["SOH"], "VDev": c["VDev"]} for c in cells])[FEATURES]
        cls = self.rf.predict(X)
        prob = self.rf.predict_proba(X)
        anom = self.iso.predict(X) == -1
        for c, k, p, a in zip(cells, cls, prob, anom):
            c["AI"] = LABELS[k]
            c["FailRisk"] = float(p[1:].sum()) * 100 if p.shape[0] > 1 else 0
            c["Anomaly"] = bool(a)
            if k > LABELS.index(c["Status"]):  # AI escalates rule status
                c["Status"], c["Reason"] = LABELS[k], c["Reason"] if c["Reason"] != "-" else "AI-detected risk"
        return cells

    @staticmethod
    def soh_forecast(history, ahead=1000):
        """Linear regression on SOH history -> projected SOH after `ahead` more samples."""
        if len(history) < 20:
            return None
        x = np.arange(len(history)).reshape(-1, 1)
        m = LinearRegression().fit(x, history)
        return float(m.predict([[len(history) + ahead]])[0])



























