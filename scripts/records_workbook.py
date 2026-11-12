#!/usr/bin/env python3
"""Build the PEN navigator records workbook (an ordinary .xlsx, no macros).

    python3 scripts/records_workbook.py                        # empty workbook
    python3 scripts/records_workbook.py --csv export.csv       # with a Qualtrics export loaded
    python3 scripts/records_workbook.py --out "PEN records.xlsx"

Needs openpyxl (`pip install openpyxl`, best inside a virtual environment).
Nothing is sent anywhere: it only writes the file you name.

The workbook holds names and emails once it is in use, so it belongs in the
restricted UIC Box folder, never in this repository (`PEN records*.xlsx` is
gitignored). See scripts/qualtrics/README.md, section 4, for the counting rules.

Tabs
  Read me        what each tab is for and the weekly steps
  Summary        totals for the team (test navigators left out)
  Roster         code, name, email, consent date, status, link sent
  Dashboard      one row per Roster code: which modules are checked in
  Feedback       average rating, rating counts and the notes
  Check-ins      paste the Qualtrics CSV export here, at cell A1
  Check-in rows  formulas that read Check-ins; filter its Result column
  Settings       the site address, rating words and column positions

All formulas are plain Excel (COUNTIFS, INDEX/MATCH, MAXIFS), so the file works
in Excel for the web, desktop Excel and LibreOffice.
"""
import argparse
import csv
import datetime as dt
import importlib.util
import os
import re

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

HERE = os.path.dirname(os.path.abspath(__file__))

# Palette from assets/tokens.css (navy and cream; brick clay for the accent).
NAVY, BRICK, CREAM, WHITE = "1B2A3B", "9B3A26", "F6F2EA", "FFFFFF"

SITE = "https://ada-parc.github.io/PEN/"
ROSTER_ROWS = 300        # Roster and Dashboard rows (row 1 is the header)
CHECKIN_ROWS = 2000      # Check-ins rows read (the export, header rows included)
CALC_FIRST = 6           # first data row on Check-in rows
CALC_LAST = CALC_FIRST + CHECKIN_ROWS - 1
RATING_WORDS = ["Not at all useful", "Slightly useful", "Moderately useful",
                "Very useful", "Extremely useful"]
STATUSES = ["Active", "Withdrawn", "Test"]

FONT = "Calibri"
body = Font(name=FONT, size=12, color=NAVY)
bold = Font(name=FONT, size=12, color=NAVY, bold=True)
head = Font(name=FONT, size=12, color=WHITE, bold=True)
title = Font(name=FONT, size=18, color=NAVY, bold=True)
note = Font(name=FONT, size=12, color=NAVY, italic=True)
head_fill = PatternFill("solid", fgColor=NAVY)
band_fill = PatternFill("solid", fgColor=CREAM)
accent_fill = PatternFill("solid", fgColor=BRICK)
thin = Side(style="thin", color="93989B")
box = Border(left=thin, right=thin, top=thin, bottom=thin)


def load_codes():
    """Reuse the check-digit logic from navigator_codes.py."""
    spec = importlib.util.spec_from_file_location("navigator_codes", os.path.join(HERE, "navigator_codes.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.code_for


def style_header(ws, row, first_col, last_col):
    for c in range(first_col, last_col + 1):
        cell = ws.cell(row=row, column=c)
        cell.font, cell.fill = head, head_fill
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 34


def widths(ws, spec):
    for i, w in enumerate(spec, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


def put(ws, ref, value, font=body, fmt=None, fill=None, wrap=False):
    cell = ws[ref]
    cell.value = value
    cell.font = font
    if fmt:
        cell.number_format = fmt
    if fill:
        cell.fill = fill
    if wrap:
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    return cell


# ---------------------------------------------------------------- Settings
def build_settings(wb):
    ws = wb.create_sheet("Settings")
    widths(ws, [34, 40, 60])
    put(ws, "A1", "Settings", title)
    put(ws, "A2", "Change these only if the survey or the site changes.", note)
    put(ws, "A4", "Site address", bold)
    put(ws, "B4", SITE)
    put(ws, "C4", "Used to build each personal link on the Roster.", note)
    put(ws, "A5", "Rating words (as Qualtrics exports them)", bold)
    for i, w in enumerate(RATING_WORDS):
        put(ws, f"A{6 + i}", w)
        put(ws, f"B{6 + i}", i + 1)
    put(ws, "C6", "A numeric rating (1 to 5) is also accepted.", note)
    put(ws, "A12", "Statuses", bold)
    for i, s in enumerate(STATUSES):
        put(ws, f"A{13 + i}", s)
    put(ws, "C13", "Active: counted. Withdrawn: what was recorded stays. Test: left out of totals.", note)
    put(ws, "A17", "Column positions in Check-ins (found by header name)", bold)
    names = ["ResponseId", "code", "item", "Q2", "Q3", "EndDate", "Finished"]
    for i, n in enumerate(names):
        r = 18 + i
        put(ws, f"A{r}", n)
        put(ws, f"B{r}", f"=IFERROR(MATCH(A{r},'Check-ins'!$1:$1,0),0)")
        put(ws, f"C{r}", "0 means the column was not found in the export.", note) if i == 0 else None
    put(ws, "A26", "Modules in the series", bold)
    put(ws, "B26", 3)
    put(ws, "C26", "Modules 1 to 3. Changing this also needs new Dashboard columns.", note)
    dv = DataValidation(type="list", formula1="=Settings!$A$13:$A$15", allow_blank=True)
    return ws, dv


# ---------------------------------------------------------------- Roster
def build_roster(wb, dv):
    ws = wb.create_sheet("Roster")
    heads = ["Code", "Name", "Email", "Consent date", "Status", "Link sent", "Personal link", "Notes", "Code check"]
    for i, h in enumerate(heads, start=1):
        ws.cell(row=1, column=i, value=h)
    style_header(ws, 1, 1, len(heads))
    widths(ws, [14, 26, 32, 16, 14, 14, 52, 36, 18])
    code_for = load_codes()
    sample = [
        (code_for(0), "Test Navigator (code N-000-0)", "test@example.com", "Test", "Built-in test code"),
        (code_for(1), "Test Navigator A", "test.a@example.com", "Active", "Fake. Delete before real use."),
        (code_for(2), "Test Navigator B", "test.b@example.com", "Active", "Fake. Delete before real use."),
        (code_for(3), "Test Navigator C", "test.c@example.com", "Active", "Fake. Delete before real use."),
    ]
    for i, (code, name, email, status, notes) in enumerate(sample):
        r = 2 + i
        ws.cell(row=r, column=1, value=code)
        ws.cell(row=r, column=2, value=name)
        ws.cell(row=r, column=3, value=email)
        ws.cell(row=r, column=5, value=status)
        ws.cell(row=r, column=8, value=notes)
    for r in range(2, ROSTER_ROWS + 2):
        for c in range(1, 10):
            ws.cell(row=r, column=c).font = body
        ws.cell(row=r, column=4).number_format = "yyyy-mm-dd"
        ws.cell(row=r, column=6).number_format = "yyyy-mm-dd"
        ws.cell(row=r, column=7, value=f'=IF(A{r}="","",Settings!$B$4&"?nav="&A{r})')
        ws.cell(row=r, column=9, value=f'=IF(A{r}="","",IF(COUNTIF($A$2:$A${ROSTER_ROWS + 1},A{r})>1,"Duplicate code",""))')
    dv.add(f"E2:E{ROSTER_ROWS + 1}")
    ws.add_data_validation(dv)
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:I{ROSTER_ROWS + 1}"
    return ws


# ---------------------------------------------------------------- Check-ins
def build_checkins(wb, csv_path):
    ws = wb.create_sheet("Check-ins")
    ws.sheet_properties.tabColor = BRICK
    if csv_path:
        with open(csv_path, newline="", encoding="utf-8-sig") as f:
            rows = list(csv.reader(f))
        for r, row in enumerate(rows, start=1):
            if not any(row):
                continue
            is_data = len(row) > 7 and row[7].startswith("R_")
            for c, v in enumerate(row, start=1):
                ws.cell(row=r, column=c, value=convert(v) if is_data else v)
    return ws


def convert(v):
    """Mimic what Excel does when a CSV export is opened and pasted."""
    if re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", v):
        return dt.datetime.strptime(v, "%Y-%m-%d %H:%M:%S")
    if re.fullmatch(r"\d+", v):
        return int(v)
    if v in ("True", "False"):
        return v == "True"
    return v if v != "" else None


# ---------------------------------------------------------------- Check-in rows
SRC = "'Check-ins'!$A$1:$AZ$%d" % (CHECKIN_ROWS + 1)


def raw(pos):
    return f'IF(Settings!$B${pos}=0,"",INDEX({SRC},$A{{r}},Settings!$B${pos}))'


CALC = [  # (header, width, formula template using {r})
    ("Export row", 9, None),
    ("Response ID", 20, "=" + raw(18) + '&""'),
    ("Is a response", 10, '=IF(LEFT(B{r},2)="R_",1,0)'),
    ("Code", 12, '=IF(C{r}=0,"",UPPER(TRIM(' + raw(19) + '&"")))'),
    ("Item", 12, '=IF(C{r}=0,"",LOWER(TRIM(' + raw(20) + '&"")))'),
    ("Module", 9,
     '=IF(C{r}=0,"",IFERROR(IF(AND(LEFT(E{r},7)="module-",VALUE(MID(E{r},8,2))>=1,'
     'VALUE(MID(E{r},8,2))<=Settings!$B$26),VALUE(MID(E{r},8,2)),""),""))'),
    ("Rating as exported", 18, '=IF(C{r}=0,"",TRIM(' + raw(21) + '&""))'),
    ("Rating 1 to 5", 10,
     '=IF(OR(C{r}=0,G{r}=""),"",IFERROR(IF(AND(VALUE(G{r})>=1,VALUE(G{r})<=5),VALUE(G{r}),""),'
     'IFERROR(INDEX(Settings!$B$6:$B$10,MATCH(G{r},Settings!$A$6:$A$10,0)),"")))'),
    ("End date as exported", 20,
     '=IF(C{r}=0,"",IF(Settings!$B$23=0,"",IF(INDEX(' + SRC + ',$A{r},Settings!$B$23)="","",'
     'INDEX(' + SRC + ',$A{r},Settings!$B$23))))'),
    ("Date", 18,
     '=IF(I{r}="","",IF(ISNUMBER(I{r}),I{r},IFERROR(DATEVALUE(LEFT(I{r},10))+TIMEVALUE(MID(I{r},12,8)),'
     'IFERROR(DATEVALUE(LEFT(I{r},10)),""))))'),
    ("Finished as exported", 12,
     '=IF(C{r}=0,"",IF(Settings!$B$24=0,"",INDEX(' + SRC + ',$A{r},Settings!$B$24)&""))'),
    ("Finished", 9, '=IF(C{r}=0,"",IF(UPPER(K{r})="FALSE",0,1))'),
    ("Note", 40, '=IF(C{r}=0,"",TRIM(' + raw(22) + '&""))'),
    ("Valid", 7, '=IF(C{r}=0,0,IF(AND(D{r}<>"",F{r}<>"",H{r}<>"",L{r}=1),1,0))'),
    ("On Roster", 9, f'=IF(N{{r}}=1,IF(COUNTIF(Roster!$A$2:$A${ROSTER_ROWS + 1},D{{r}})>0,1,0),0)'),
    ("Roster status", 12,
     f'=IF(O{{r}}=1,INDEX(Roster!$E$2:$E${ROSTER_ROWS + 1},MATCH(D{{r}},Roster!$A$2:$A${ROSTER_ROWS + 1},0))&"","")'),
    ("Counted", 9,
     f'=IF(O{{r}}=1,IF(COUNTIFS($D${CALC_FIRST}:D{{r}},D{{r}},$F${CALC_FIRST}:F{{r}},F{{r}},$O${CALC_FIRST}:O{{r}},1)=1,1,0),0)'),
    ("Counted, not test", 10, '=IF(AND(Q{r}=1,P{r}<>"Test"),1,0)'),
    ("Note number", 10,
     f'=IF(AND(O{{r}}=1,P{{r}}<>"Test",M{{r}}<>""),MAX($S${CALC_FIRST - 1}:S{{prev}})+1,"")'),
    ("Result", 42,
     '=IF(C{r}=0,"",IF(AND(D{r}="",E{r}=""),"Ignored: opened without a PEN link",'
     'IF(D{r}="","Not counted: no code",IF(F{r}="","Not counted: module not recognised",'
     'IF(H{r}="","Not counted: no rating",IF(L{r}=0,"Not counted: survey not finished",'
     'IF(O{r}=0,"Not counted: code not on Roster",IF(Q{r}=0,"Repeat, counted once",'
     'IF(P{r}="Test","Counted (test navigator)",IF(P{r}="Withdrawn","Counted (withdrawn navigator)","Counted"))))))))))'),
]


def build_calc(wb):
    ws = wb.create_sheet("Check-in rows")
    put(ws, "A1", "Check-in rows", title)
    put(ws, "A2", "Formulas that read the Check-ins tab. Do not type here. "
                  "Use the filter on the Result column to see what was not counted and why.", note)
    put(ws, "A3", f"Reads up to {CHECKIN_ROWS - 1} responses. A row counts once per navigator and module.", note)
    for i, (h, w, _) in enumerate(CALC, start=1):
        ws.cell(row=CALC_FIRST - 1, column=i, value=h)
        ws.column_dimensions[get_column_letter(i)].width = w
    style_header(ws, CALC_FIRST - 1, 1, len(CALC))
    for n in range(1, CHECKIN_ROWS + 1):
        r = CALC_FIRST + n - 1
        ws.cell(row=r, column=1, value=n).font = body
        for i, (_, _, f) in enumerate(CALC[1:], start=2):
            cell = ws.cell(row=r, column=i, value=f.format(r=r, prev=r - 1))
            cell.font = body
        ws.cell(row=r, column=10).number_format = "yyyy-mm-dd hh:mm"
    ws.freeze_panes = ws.cell(row=CALC_FIRST, column=5)
    ws.auto_filter.ref = f"A{CALC_FIRST - 1}:T{CALC_LAST}"
    return ws


# ---------------------------------------------------------------- Dashboard
def rng(col):
    return f"'Check-in rows'!${col}${CALC_FIRST}:${col}${CALC_LAST}"


def build_dashboard(wb):
    ws = wb.create_sheet("Dashboard")
    heads = ["Code", "Name", "Status", "Module 1 checked in", "Module 2 checked in", "Module 3 checked in",
             "Modules checked in", "Certificate earned", "Last check-in"]
    for i, h in enumerate(heads, start=1):
        ws.cell(row=1, column=i, value=h)
    style_header(ws, 1, 1, len(heads))
    widths(ws, [14, 28, 13, 16, 16, 16, 14, 16, 16])
    for r in range(2, ROSTER_ROWS + 2):
        ws.cell(row=r, column=1, value=f'=IF(Roster!A{r}="","",Roster!A{r})')
        ws.cell(row=r, column=2, value=f'=IF(A{r}="","",Roster!B{r}&"")')
        ws.cell(row=r, column=3, value=f'=IF(A{r}="","",Roster!E{r}&"")')
        for m in (1, 2, 3):
            col = 3 + m
            ws.cell(row=r, column=col,
                    value=f'=IF($A{r}="","",IF(COUNTIFS({rng("D")},$A{r},{rng("F")},{m},{rng("Q")},1)>0,"Yes","Not yet"))')
        ws.cell(row=r, column=7, value=f'=IF(A{r}="","",COUNTIF(D{r}:F{r},"Yes"))')
        ws.cell(row=r, column=8, value=f'=IF(A{r}="","",IF(G{r}=Settings!$B$26,"Yes","No"))')
        ws.cell(row=r, column=9,
                value=f'=IF(A{r}="","",IF(G{r}=0,"",_xlfn.MAXIFS({rng("J")},{rng("D")},A{r},{rng("Q")},1)))')
        for c in range(1, 10):
            cell = ws.cell(row=r, column=c)
            cell.font = body
            if c >= 4:
                cell.alignment = Alignment(horizontal="center")
        ws.cell(row=r, column=9).number_format = "yyyy-mm-dd"
        if r % 2 == 0:
            for c in range(1, 10):
                ws.cell(row=r, column=c).fill = band_fill
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:I{ROSTER_ROWS + 1}"
    return ws


# ---------------------------------------------------------------- Summary
def build_summary(wb):
    ws = wb.create_sheet("Summary")
    widths(ws, [58, 16, 60])
    put(ws, "A1", "PEN navigator summary", title)
    put(ws, "A2", "Test navigators are left out of these totals unless a row says otherwise.", note)

    def section(row, text):
        put(ws, f"A{row}", text, head, fill=head_fill)
        ws[f"B{row}"].fill = head_fill
        ws[f"C{row}"].fill = head_fill

    def line(row, label, formula, hint=""):
        put(ws, f"A{row}", label)
        c = put(ws, f"B{row}", formula, bold)
        c.alignment = Alignment(horizontal="center")
        if hint:
            put(ws, f"C{row}", hint, note)

    R = f"Roster!$E$2:$E${ROSTER_ROWS + 1}"
    A = f"Roster!$A$2:$A${ROSTER_ROWS + 1}"
    D = f"Dashboard!$C$2:$C${ROSTER_ROWS + 1}"
    section(4, "Navigators")
    line(5, "On the Roster (not test)", f'=COUNTIFS({A},"<>",{R},"<>Test")')
    line(6, "Active", f'=COUNTIF({R},"Active")')
    line(7, "Withdrawn", f'=COUNTIF({R},"Withdrawn")', "What they recorded stays.")
    section(9, "Check-ins counted (one per navigator and module)")
    for m in (1, 2, 3):
        line(9 + m, f"Module {m}", f'=COUNTIFS({rng("F")},{m},{rng("R")},1)')
    line(13, "All modules", f"=SUM(B10:B12)")
    section(15, "Progress")
    line(16, "Navigators with at least one module checked in",
         f'=COUNTIFS(Dashboard!$G$2:$G${ROSTER_ROWS + 1},">0",{D},"<>Test")')
    line(17, "Navigators with every module checked in (certificate earned)",
         f'=COUNTIFS(Dashboard!$H$2:$H${ROSTER_ROWS + 1},"Yes",{D},"<>Test")')
    section(19, "Checks on the pasted export")
    line(20, "Responses in the export", f'=SUM({rng("C")})')
    line(21, "Counted, including test navigators", f'=SUM({rng("Q")})')
    line(22, "Counted for test navigators only", f'=B21-SUM({rng("R")})',
         "Delete the test rows before real use.")
    line(23, "Repeats (same code and module, counted once)", f'=COUNTIF({rng("T")},"Repeat*")')
    line(24, "Codes not on the Roster", f'=COUNTIF({rng("T")},"*code not on Roster")',
         "Typo or an edited link. See Check-in rows.")
    line(25, "Not counted for another reason", f'=COUNTIF({rng("T")},"Not counted*")-B24',
         "No rating, unknown module or unfinished.")
    line(26, "Opened without a PEN link", f'=COUNTIF({rng("T")},"Ignored*")')
    line(27, "Duplicate codes on the Roster", f'=COUNTIF(Roster!$I$2:$I${ROSTER_ROWS + 1},"Duplicate code")')
    line(28, "Is anything waiting for attention?",
         '=IF(B24+B27>0,"Yes","No")',
         "If Yes, filter the Result column on Check-in rows.")
    return ws


# ---------------------------------------------------------------- Feedback
def build_feedback(wb):
    ws = wb.create_sheet("Feedback")
    widths(ws, [14, 16, 12, 12, 12, 12, 12, 70])
    put(ws, "A1", "Feedback", title)
    put(ws, "A2", "Ratings and notes show codes, never names. Test navigators are left out.", note)
    heads = ["Module", "Check-ins", "Average", "1", "2", "3", "4", "5"]
    for i, h in enumerate(heads, start=1):
        ws.cell(row=4, column=i, value=h)
    style_header(ws, 4, 1, 8)
    for m in (1, 2, 3):
        r = 4 + m
        put(ws, f"A{r}", f"Module {m}", bold)
        put(ws, f"B{r}", f'=COUNTIFS({rng("F")},{m},{rng("R")},1)')
        put(ws, f"C{r}", f'=IFERROR(AVERAGEIFS({rng("H")},{rng("F")},{m},{rng("R")},1),"No ratings yet")', fmt="0.0")
        for k in range(1, 6):
            col = get_column_letter(3 + k)
            put(ws, f"{col}{r}", f'=COUNTIFS({rng("F")},{m},{rng("H")},{k},{rng("R")},1)')
        for c in range(1, 9):
            ws.cell(row=r, column=c).alignment = Alignment(horizontal="center") if c > 1 else Alignment()
    put(ws, "A9", "Columns 1 to 5 count each rating. 1 is Not at all useful, 5 is Extremely useful.", note)
    put(ws, "A11", "Notes", bold)
    heads = ["Number", "Module", "Code", "Rating", "Date", "", "", "Note"]
    for i, h in enumerate(heads, start=1):
        ws.cell(row=12, column=i, value=h)
    style_header(ws, 12, 1, 8)
    for n in range(1, 201):
        r = 12 + n
        ws.cell(row=r, column=1, value=n)
        m = f"MATCH($A{r},{rng('S')},0)"
        ws.cell(row=r, column=2, value=f'=IFERROR("Module "&INDEX({rng("F")},{m}),"")')
        ws.cell(row=r, column=3, value=f'=IFERROR(INDEX({rng("D")},{m}),"")')
        ws.cell(row=r, column=4, value=f'=IFERROR(INDEX({rng("H")},{m}),"")')
        ws.cell(row=r, column=5, value=f'=IFERROR(INDEX({rng("J")},{m}),"")')
        ws.cell(row=r, column=8, value=f'=IFERROR(INDEX({rng("M")},{m}),"")')
        ws.cell(row=r, column=5).number_format = "yyyy-mm-dd"
        for c in range(1, 9):
            cell = ws.cell(row=r, column=c)
            cell.font = body
            cell.alignment = Alignment(vertical="top", wrap_text=(c == 8))
    ws.freeze_panes = "A5"
    return ws


# ---------------------------------------------------------------- Read me
def build_readme(wb):
    ws = wb.active
    ws.title = "Read me"
    widths(ws, [24, 100])
    put(ws, "A1", "PEN navigator records", title)
    put(ws, "A2", "Restricted. This file holds names and emails once it is in use. Keep it in the "
                  "restricted Box folder, share it only with staff named on the protocol, and never email it.",
        bold, wrap=True)
    ws.merge_cells("A2:B2")
    ws.row_dimensions[2].height = 48
    rows = [
        ("Tab", "What it is for"),
        ("Summary", "Totals for the team. Read only."),
        ("Roster", "One row per navigator: code, name, email, consent date, status, date the link was sent. "
                   "Type here. The personal link builds itself."),
        ("Dashboard", "One row per Roster code: which modules are checked in and whether the certificate is earned. "
                      "Read only."),
        ("Feedback", "Average rating per module, how many gave each rating, and every note. Read only."),
        ("Check-ins", "Paste the Qualtrics export here. This is the only tab you paste into."),
        ("Check-in rows", "Formulas. Filter the Result column to see what was not counted and why. Do not type here."),
        ("Settings", "Site address, rating words and column positions."),
    ]
    for i, (a, b) in enumerate(rows, start=4):
        put(ws, f"A{i}", a, head if i == 4 else bold, fill=head_fill if i == 4 else None)
        put(ws, f"B{i}", b, head if i == 4 else body, fill=head_fill if i == 4 else None, wrap=True)
        ws.row_dimensions[i].height = 22 if i == 4 else 36
    put(ws, "A13", "Adding a navigator", bold)
    put(ws, "B13", "1. A consent alert arrives by email.  2. On Roster, take the next unused code (codes are made "
                   "with scripts/navigator_codes.py).  3. Type the code, name, email and consent date, and set "
                   "Status to Active.  4. Email them their personal link (Roster column G) and enter the date in "
                   "Link sent.", body, wrap=True)
    ws.row_dimensions[13].height = 80
    put(ws, "A14", "Weekly update", bold)
    put(ws, "B14", "1. In Qualtrics, open the check-in survey, then Data & Analysis, Export & Import, Export Data, "
                   "CSV.  2. Open the file, select everything, copy.  3. On Check-ins, select all and delete, "
                   "click cell A1, paste.  4. Open Summary. If it says codes need a look, filter the Result column "
                   "on Check-in rows.", body, wrap=True)
    ws.row_dimensions[14].height = 80
    put(ws, "A15", "Counting rules", bold)
    put(ws, "B15", "A check-in counts when it has a code on the Roster, a module from 1 to 3 and a rating. "
                   "The same code and module counts once. Test navigators are left out of the Summary. "
                   "Withdrawn navigators keep what they recorded.", body, wrap=True)
    ws.row_dimensions[15].height = 64
    put(ws, "A16", "Before real use", bold)
    put(ws, "B16", "Delete the fake navigators (Test Navigator A, B, C) and clear Check-ins. "
                   "Keep N-000-0 as the test code.", body, wrap=True)
    ws.row_dimensions[16].height = 36
    return ws


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", help="a Qualtrics CSV export to load into Check-ins")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "..", "PEN records.xlsx"))
    args = ap.parse_args()

    wb = Workbook()
    build_readme(wb)
    summary = build_summary(wb)
    settings, dv = build_settings(wb)
    roster = build_roster(wb, dv)
    dash = build_dashboard(wb)
    fb = build_feedback(wb)
    checkins = build_checkins(wb, args.csv)
    calc = build_calc(wb)
    order = ["Read me", "Summary", "Roster", "Dashboard", "Feedback", "Check-ins", "Check-in rows", "Settings"]
    wb._sheets = [wb[n] for n in order]
    wb.active = 0
    for ws in wb.worksheets:
        ws.sheet_view.showGridLines = ws.title in ("Check-ins", "Roster", "Check-in rows")
    wb.calculation.fullCalcOnLoad = True
    wb.save(args.out)
    print("Wrote", os.path.abspath(args.out))


if __name__ == "__main__":
    main()
