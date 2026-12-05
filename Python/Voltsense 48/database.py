import hashlib, datetime as dt
import mysql.connector

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "1234",
}
DB_NAME = "ev_brain_v2"


def conn():
    return mysql.connector.connect(database=DB_NAME, **DB_CONFIG)


def _h(p):
    return hashlib.sha256(p.encode()).hexdigest()


def now():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def init():
    # 1) create the database if it doesn't exist
    c0 = mysql.connector.connect(**DB_CONFIG)
    c0.cursor().execute(f"CREATE DATABASE IF NOT EXISTS {DB_NAME}")
    c0.close()
    # 2) create tables
    c = conn(); cur = c.cursor()
    for q in [
        "CREATE TABLE IF NOT EXISTS Users(username VARCHAR(50) PRIMARY KEY, password VARCHAR(64))",
        """CREATE TABLE IF NOT EXISTS Sensor_Readings(id INT AUTO_INCREMENT PRIMARY KEY, ts DATETIME,
            cell_id VARCHAR(10), module VARCHAR(12), voltage DOUBLE, current DOUBLE, temperature DOUBLE,
            resistance DOUBLE, soc DOUBLE, soh DOUBLE, status VARCHAR(10), INDEX(ts))""",
        """CREATE TABLE IF NOT EXISTS Battery_Health(id INT AUTO_INCREMENT PRIMARY KEY, ts DATETIME,
            pack_voltage DOUBLE, soc DOUBLE, soh DOUBLE, avg_temp DOUBLE, max_temp DOUBLE)""",
        """CREATE TABLE IF NOT EXISTS Fault_Logs(id INT AUTO_INCREMENT PRIMARY KEY, ts DATETIME,
            cell_id VARCHAR(10), fault VARCHAR(50), severity VARCHAR(10))""",
        """CREATE TABLE IF NOT EXISTS Maintenance(id INT AUTO_INCREMENT PRIMARY KEY, ts DATETIME,
            cell_id VARCHAR(10), note TEXT)""",
    ]:
        cur.execute(q)
    #cur.execute("INSERT IGNORE INTO Users VALUES(%s,%s)", ("admin", _h("admin123")))
    cur.execute("INSERT IGNORE INTO Users(username, password) VALUES(%s,%s)", ("admin", _h("admin123")))
    c.commit(); c.close()


def _run(sql, args=(), many=False, fetch=False):
    c = conn(); cur = c.cursor()
    try:
        cur.executemany(sql, args) if many else cur.execute(sql, args)
        out = cur.fetchall() if fetch else None
        c.commit()
        return out
    finally:
        c.close()


def check_login(u, p):
    return bool(_run("SELECT 1 FROM Users WHERE username=%s AND password=%s", (u, _h(p)), fetch=True))


def save_snapshot(snap):
    ts, s = now(), snap["summary"]
    rows = [(ts, c["Cell_ID"], c["Module"], c["Voltage"], s["Current"], c["Temp"],
             c.get("Rm", c["R"]), c["SOC"], c["SOH"], c["Status"]) for c in snap["cells"]]
    c = conn(); cur = c.cursor()
    try:
        cur.executemany("INSERT INTO Sensor_Readings(ts,cell_id,module,voltage,current,temperature,"
                        "resistance,soc,soh,status) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", rows)
        cur.execute("INSERT INTO Battery_Health(ts,pack_voltage,soc,soh,avg_temp,max_temp) "
                    "VALUES(%s,%s,%s,%s,%s,%s)",
                    (ts, s["PackVoltage"], s["SOC"], s["SOH"], s["AvgTemp"], s["MaxTemp"]))
        c.commit()
    finally:
        c.close()


def log_fault(cell_id, fault, severity):
    _run("INSERT INTO Fault_Logs(ts,cell_id,fault,severity) VALUES(%s,%s,%s,%s)",
         (now(), cell_id, fault, severity))


def recent_faults(n=100):
    rows = _run("SELECT ts,cell_id,fault,severity FROM Fault_Logs ORDER BY id DESC LIMIT %s", (n,), fetch=True)
    return [(str(r[0]),) + tuple(r[1:]) for r in rows]


def latest_readings():
    return _run("""SELECT cell_id,module,voltage,current,temperature,resistance,soc,soh,status
        FROM Sensor_Readings WHERE ts=(SELECT MAX(ts) FROM Sensor_Readings) ORDER BY cell_id""", fetch=True)


def soh_history(n=300):
    rows = _run("SELECT soh FROM Battery_Health ORDER BY id DESC LIMIT %s", (n,), fetch=True)
    return [r[0] for r in rows][::-1]


init()



