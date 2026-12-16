"""Team-by-team workbook of the full-health rotation.

The blank "Your MPG" column is scratch space for reading the board.
Nothing in this file is read back into the allocation.
"""

from __future__ import annotations

import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from src.minutes_engine.allocate import OUT_DIR, RAW_DIR

GROUP_ORDER = {"G": 0, "W": 1, "B": 2}
POS_ORDER = {"PG": 0, "SG": 1, "SF": 2, "PF": 3, "C": 4}
GROUP_NAME = {"G": "Guards", "W": "Wings", "B": "Bigs"}

NAVY = "1F2937"
WHITE = "FFFFFF"
INK = "111827"
MUTED = "6B7280"
ZEBRA = "F8FAFC"
GUARD = "DBEAFE"
WING = "FEF3C7"
BIG = "DCFCE7"
ZERO = "E5E7EB"
NOTE = "FFFBEB"
NEG = "FECACA"
THIN = Border(
    left=Side(style="thin", color="E5E7EB"),
    right=Side(style="thin", color="E5E7EB"),
    top=Side(style="thin", color="E5E7EB"),
    bottom=Side(style="thin", color="E5E7EB"),
)
HEADER_FONT = Font(name="Calibri", bold=True, color=WHITE, size=11)
BODY = Font(name="Calibri", size=11, color=INK)
BOLD = Font(name="Calibri", size=11, color=INK, bold=True)
TITLE = Font(name="Calibri", size=16, bold=True, color=NAVY)
SUB = Font(name="Calibri", size=11, color=MUTED)

COLUMNS = [
    ("player", "Player", 24),
    ("pos", "Pos", 8),
    ("age", "Age", 8),
    ("g", "G", 8),
    ("gs", "GS", 8),
    ("mpg_observed", "MPG played", 13),
    ("mpg_claim", "Claim", 10),
    ("proj_mpg", "Engine", 10),
    ("your_mpg", "Your MPG", 12),
    ("ws", "WS", 8),
    ("ws_per48", "WS/48", 10),
    ("bpm", "BPM", 8),
]


def rotation_frame(season: int) -> pd.DataFrame:
    minutes = pd.read_csv(OUT_DIR / f"player_minutes_{season}.csv")
    teams = pd.read_csv(OUT_DIR / f"team_minutes_{season}.csv")
    advanced = pd.read_csv(RAW_DIR / f"player_advanced_{season}.csv")
    rates = advanced[["player_id", "ws", "ws_per48", "bpm"]].drop_duplicates("player_id")
    frame = minutes.merge(rates, on="player_id", how="left")
    frame = frame.merge(
        teams[["team", "unnamed_minutes", "team_games"]],
        on="team",
        how="left",
        suffixes=("", "_team"),
    )
    frame["your_mpg"] = pd.NA
    frame["group_order"] = frame["group"].map(GROUP_ORDER)
    frame["pos_order"] = frame["pos"].map(POS_ORDER)
    return frame.sort_values(
        ["team", "group_order", "pos_order", "proj_mpg", "player"],
        ascending=[True, True, True, False, True],
    )


def _sheet_title(team: str) -> str:
    return team.title()[:31]


def _paint_header(ws, row: int, ncol: int) -> None:
    for col in range(1, ncol + 1):
        cell = ws.cell(row, col)
        cell.font = HEADER_FONT
        cell.fill = PatternFill("solid", fgColor=NAVY)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN
    ws.row_dimensions[row].height = 22


def _write_player_row(ws, row: int, record: dict, zebra: bool) -> None:
    group_fill = {"G": GUARD, "W": WING, "B": BIG}[record["group"]]
    base = PatternFill("solid", fgColor=ZEBRA if zebra else WHITE)
    values = [record[key] for key, _, _ in COLUMNS]
    for col, value in enumerate(values, start=1):
        cell = ws.cell(row, col, None if pd.isna(value) else value)
        cell.font = BODY
        cell.border = THIN
        cell.fill = base
        key = COLUMNS[col - 1][0]
        if key == "pos":
            cell.fill = PatternFill("solid", fgColor=group_fill)
            cell.alignment = Alignment(horizontal="center")
            cell.font = BOLD
        elif key in {"age", "g", "gs"}:
            cell.number_format = "0"
            cell.alignment = Alignment(horizontal="center")
        elif key in {"mpg_observed", "mpg_claim", "proj_mpg", "your_mpg", "ws", "bpm"}:
            cell.number_format = "0.0"
            cell.alignment = Alignment(horizontal="center")
        elif key == "ws_per48":
            cell.number_format = "0.000"
            cell.alignment = Alignment(horizontal="center")
        if key == "your_mpg":
            cell.fill = PatternFill("solid", fgColor=NOTE)
        if key == "proj_mpg" and (value or 0) <= 0:
            cell.fill = PatternFill("solid", fgColor=ZERO)
            cell.font = Font(name="Calibri", size=11, color=MUTED)


def _shade_rates(ws, first: int, last: int) -> None:
    ws_col = get_column_letter(COLUMNS.index(("ws", "WS", 8)) + 1)
    rate_col = get_column_letter(COLUMNS.index(("ws_per48", "WS/48", 10)) + 1)
    bpm_col = get_column_letter(COLUMNS.index(("bpm", "BPM", 8)) + 1)
    red = PatternFill("solid", fgColor=NEG)
    font = Font(name="Calibri", size=11, color="991B1B")
    for col in (ws_col, rate_col, bpm_col):
        ws.conditional_formatting.add(
            f"{col}{first}:{col}{last}",
            CellIsRule(operator="lessThan", formula=["0"], fill=red, font=font),
        )


def _write_team_sheet(wb: Workbook, team: str, roster: pd.DataFrame) -> None:
    ws = wb.create_sheet(_sheet_title(team))
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1
    ws.page_setup.paperSize = ws.PAPERSIZE_TABLOID
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "1:4"
    ws.page_setup.horizontalCentered = True
    ws.sheet_view.zoomScale = 110

    unnamed = float(roster["unnamed_minutes"].iloc[0] or 0)
    games = int(roster["team_games"].iloc[0])
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(COLUMNS))
    ws["A1"] = team.title()
    ws["A1"].font = TITLE
    ws.row_dimensions[1].height = 24

    by_pos = roster.groupby("pos")["proj_mpg"].sum()
    guards = float(roster.loc[roster["group"] == "G", "proj_mpg"].sum())
    wings = float(roster.loc[roster["group"] == "W", "proj_mpg"].sum())
    bigs = float(roster.loc[roster["group"] == "B", "proj_mpg"].sum())
    pieces = [
        f"Guards {guards:.0f} (PG {float(by_pos.get('PG', 0)):.0f}, SG {float(by_pos.get('SG', 0)):.0f})",
        f"Wings {wings:.0f} (SF {float(by_pos.get('SF', 0)):.0f}, PF {float(by_pos.get('PF', 0)):.0f})",
        f"Bigs {bigs:.0f}",
    ]
    dual = []
    for pos, label in (("PG", "point guards"), ("SG", "shooting guards"), ("SF", "small forwards"), ("PF", "power forwards")):
        extra = float(by_pos.get(pos, 0)) - 48.0
        if extra > 0.5:
            dual.append(f"{extra:.0f} minutes are two {label}")
    if guards > 96.5:
        dual.append(f"{guards - 96:.0f} guard minutes are borrowed from the wing")
    if wings > 96.5:
        dual.append(f"{wings - 96:.0f} wing minutes are borrowed from next door")
    if bigs > 48.5:
        dual.append(f"{bigs - 48:.0f} center minutes are borrowed from the wing")
    if unnamed > 0.05:
        pieces.append(f"Unnamed {unnamed:.0f}")
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(COLUMNS))
    ws["A2"] = (
        f"2026–27 roster through {games} team games. "
        + "  ·  ".join(pieces)
        + (". " + ". ".join(dual) + "." if dual else ".")
        + " Yellow cells are yours to mark. The engine does not read them."
    )
    ws["A2"].font = SUB
    ws["A2"].alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[2].height = 36

    header_row = 4
    for col, (_, label, width) in enumerate(COLUMNS, start=1):
        ws.cell(header_row, col, label)
        ws.column_dimensions[get_column_letter(col)].width = width
    _paint_header(ws, header_row, len(COLUMNS))
    ws.freeze_panes = "A5"
    ws.auto_filter.ref = f"A4:{get_column_letter(len(COLUMNS))}{4 + len(roster)}"

    for i, record in enumerate(roster.to_dict("records")):
        _write_player_row(ws, header_row + 1 + i, record, zebra=i % 2 == 1)
    last = header_row + len(roster)
    _shade_rates(ws, header_row + 1, last)

    total_row = last + 1
    ws.cell(total_row, 1, "Team").font = BOLD
    engine_col = COLUMNS.index(("proj_mpg", "Engine", 10)) + 1
    claim_col = COLUMNS.index(("mpg_claim", "Claim", 10)) + 1
    ws.cell(total_row, engine_col, f"=SUM({get_column_letter(engine_col)}5:{get_column_letter(engine_col)}{last})")
    ws.cell(total_row, claim_col, f"=SUM({get_column_letter(claim_col)}5:{get_column_letter(claim_col)}{last})")
    for col in range(1, len(COLUMNS) + 1):
        cell = ws.cell(total_row, col)
        cell.font = BOLD
        cell.border = THIN
        cell.fill = PatternFill("solid", fgColor="E5E7EB")
        if col in {engine_col, claim_col}:
            cell.number_format = "0.0"
            cell.alignment = Alignment(horizontal="center")

    your_col = get_column_letter(COLUMNS.index(("your_mpg", "Your MPG", 12)) + 1)
    check = DataValidation(type="decimal", operator="between", formula1="0", formula2="36", allow_blank=True)
    check.error = "Minutes have to sit between 0 and 36."
    check.errorTitle = "Your MPG"
    check.add(f"{your_col}5:{your_col}{last}")
    ws.add_data_validation(check)
    ws.print_options.horizontalCentered = True
    ws.page_margins.left = 0.4
    ws.page_margins.right = 0.4
    ws.page_margins.top = 0.6
    ws.page_margins.bottom = 0.5
    ws.oddHeader.left.text = ""


def write_rotations_workbook(season: int = 2027) -> str:
    frame = rotation_frame(season)
    wb = Workbook()
    index = wb.active
    index.title = "Teams"

    index.sheet_view.showGridLines = False
    index["A1"] = f"{season - 1}–{str(season)[-2:]} rotations"
    index["A1"].font = TITLE
    index.merge_cells("A2:H2")
    index["A2"] = (
        "Each team is a full-health 240. Guards and wings start at 96 and bigs at 48, "
        "then a thin group can borrow from the neighbor that had minutes trimmed. "
        "PG 55 and SG 41 means 7 minutes are two point guards. Nobody plays over 36. "
        "Engine is what the minutes model currently assigns. "
        "MPG played is minutes per game in the games he actually appeared. "
        "A red WS, WS/48, or BPM is below replacement. "
        "Your MPG is a blank column for marking a rotation by hand."
    )
    index["A2"].font = SUB
    index["A2"].alignment = Alignment(wrap_text=True, vertical="center")
    index.row_dimensions[2].height = 48

    headers = ["Team", "On the roster", "Getting minutes", "Zeroed", "Unnamed", "Guards", "Wings", "Bigs"]
    for col, label in enumerate(headers, start=1):
        cell = index.cell(4, col, label)
        cell.font = HEADER_FONT
        cell.fill = PatternFill("solid", fgColor=NAVY)
        cell.alignment = Alignment(horizontal="center")
    widths = [24, 16, 18, 12, 12, 12, 12, 12]
    for col, width in enumerate(widths, start=1):
        index.column_dimensions[get_column_letter(col)].width = width

    teams = list(dict.fromkeys(frame["team"].tolist()))
    for i, team in enumerate(teams):
        roster = frame[frame["team"] == team]
        row = 5 + i
        link = index.cell(row, 1, team.title())
        link.hyperlink = f"#'{_sheet_title(team)}'!A1"
        link.font = Font(name="Calibri", size=11, color="1D4ED8", bold=True)
        seated = roster["proj_mpg"] > 0
        values = [
            int(len(roster)),
            int(seated.sum()),
            int((~seated).sum()),
            float(roster["unnamed_minutes"].iloc[0] or 0),
            float(roster.loc[roster["group"] == "G", "proj_mpg"].sum()),
            float(roster.loc[roster["group"] == "W", "proj_mpg"].sum()),
            float(roster.loc[roster["group"] == "B", "proj_mpg"].sum()),
        ]
        for col, value in enumerate(values, start=2):
            cell = index.cell(row, col, value)
            cell.font = BODY
            cell.alignment = Alignment(horizontal="center")
            cell.number_format = "0" if col < 5 else "0.0"
            if i % 2:
                cell.fill = PatternFill("solid", fgColor=ZEBRA)
                if col == 1:
                    link.fill = PatternFill("solid", fgColor=ZEBRA)
        if values[3] > 0.05:
            index.cell(row, 5).fill = PatternFill("solid", fgColor=WING)
        _write_team_sheet(wb, team, roster)

    index.freeze_panes = "A5"
    index.auto_filter.ref = f"A4:H{4 + len(teams)}"
    index.page_setup.orientation = "landscape"
    index.page_setup.fitToPage = True
    index.page_setup.fitToWidth = 1
    index.page_setup.fitToHeight = 1
    index.sheet_properties.pageSetUpPr.fitToPage = True
    index.print_title_rows = "1:4"
    index.page_setup.horizontalCentered = True

    # League sheet for sorting across teams. Same columns, team first.
    league = wb.create_sheet("Everyone", 1)
    league.sheet_view.showGridLines = False
    league_cols = [("team", "Team", 22)] + COLUMNS
    for col, (_, label, width) in enumerate(league_cols, start=1):
        league.cell(1, col, label)
        league.column_dimensions[get_column_letter(col)].width = width
    _paint_header(league, 1, len(league_cols))
    for i, record in enumerate(frame.to_dict("records")):
        row = 2 + i
        record = {"team": record["team"].title(), **record}
        for col, (key, _, _) in enumerate(league_cols, start=1):
            value = record[key]
            cell = league.cell(row, col, None if pd.isna(value) else value)
            cell.font = BODY
            cell.border = THIN
            if key == "pos":
                cell.fill = PatternFill("solid", fgColor={"G": GUARD, "W": WING, "B": BIG}[record["group"]])
                cell.alignment = Alignment(horizontal="center")
            elif key in {"age", "g", "gs"}:
                cell.number_format = "0"
                cell.alignment = Alignment(horizontal="center")
            elif key == "your_mpg":
                cell.number_format = "0.0"
                cell.alignment = Alignment(horizontal="center")
                cell.fill = PatternFill("solid", fgColor=NOTE)
            elif key in {"mpg_observed", "mpg_claim", "proj_mpg", "ws", "bpm"}:
                cell.number_format = "0.0"
                cell.alignment = Alignment(horizontal="center")
            elif key == "ws_per48":
                cell.number_format = "0.000"
                cell.alignment = Alignment(horizontal="center")
            elif key == "your_mpg":
                cell.fill = PatternFill("solid", fgColor=NOTE)
    last = 1 + len(frame)
    league.auto_filter.ref = f"A1:{get_column_letter(len(league_cols))}{last}"
    league.freeze_panes = "A2"
    league.auto_filter.ref = f"A1:{get_column_letter(len(league_cols))}{last}"
    for key in ("ws", "ws_per48", "bpm"):
        col = get_column_letter(next(i for i, (name, _, _) in enumerate(league_cols, start=1) if name == key))
        league.conditional_formatting.add(
            f"{col}2:{col}{last}",
            CellIsRule(
                operator="lessThan",
                formula=["0"],
                fill=PatternFill("solid", fgColor=NEG),
                font=Font(name="Calibri", size=11, color="991B1B"),
            ),
        )
    # Players still drawing a real role with a negative rate.
    engine_col = get_column_letter(next(i for i, (name, _, _) in enumerate(league_cols, start=1) if name == "proj_mpg"))
    bpm_col = get_column_letter(next(i for i, (name, _, _) in enumerate(league_cols, start=1) if name == "bpm"))
    league.conditional_formatting.add(
        f"A2:{get_column_letter(len(league_cols))}{last}",
        FormulaRule(
            formula=[f"AND({engine_col}2>=20,{bpm_col}2<0)"],
            fill=PatternFill("solid", fgColor="FFEDD5"),
        ),
    )

    path = OUT_DIR / f"rotations_{season}.xlsx"
    wb.save(path)
    return str(path)
