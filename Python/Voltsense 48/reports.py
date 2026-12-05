import database as db
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet

HEAD = ["Cell", "Module", "Voltage (V)", "Current (A)", "Temp (C)", "R (mOhm)", "SOC %", "SOH %", "Status"]


def _fmt(rows):
    return [[r[0], r[1]] + [round(x, 2) for x in r[2:8]] + [r[8]] for r in rows]


def to_excel(path):
    wb = Workbook()
    ws = wb.active; ws.title = "Latest Readings"
    ws.append(HEAD)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="1F4E78")
    for r in _fmt(db.latest_readings()): ws.append(r)
    w2 = wb.create_sheet("Fault Logs"); w2.append(["Time", "Cell", "Fault", "Severity"])
    for r in db.recent_faults(500): w2.append(list(r))
    wb.save(path)


def to_pdf(path):
    st = getSampleStyleSheet()
    rows = _fmt(db.latest_readings())
    t = Table([HEAD] + rows, repeatRows=1)
    style = [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
             ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTSIZE", (0, 0), (-1, -1), 7),
             ("GRID", (0, 0), (-1, -1), 0.25, colors.grey)]
    for i, r in enumerate(rows, 1):
        if r[-1] != "Normal":
            style.append(("BACKGROUND", (0, i), (-1, i),
                          colors.HexColor("#f5b7b1" if r[-1] == "Critical" else "#fdebd0")))
    t.setStyle(TableStyle(style))
    f = db.recent_faults(15)
    ft = Table([["Time", "Cell", "Fault", "Severity"]] + [list(x) for x in f]) if f else Paragraph("No faults logged.", st["Normal"])
    if f: ft.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("FONTSIZE", (0, 0), (-1, -1), 7)]))
    SimpleDocTemplate(path, pagesize=A4).build([
        Paragraph("EV-BRAIN Battery Report", st["Title"]), Paragraph(f"Generated: {db.now()} (simulated data)", st["Normal"]),
        Spacer(1, 10), t, Spacer(1, 14), Paragraph("Recent Faults", st["Heading2"]), ft])
