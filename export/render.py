import json
import os
from html import escape
from io import BytesIO
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.utils import PlotlyJSONEncoder

from export.tabular import safe_cell, spreadsheet


def html_report(title, items):
    body = []
    script = True
    for heading, value in items:
        body.append("<h2>" + escape(heading) + "</h2>")
        if isinstance(value, pd.DataFrame):
            body.append(
                "<div>"
                + value.to_html(
                    index=False, escape=True, float_format=lambda x: f"{x:,.4g}"
                )
                + "</div>"
            )
        elif isinstance(value, go.Figure):
            body.append(
                value.to_html(
                    full_html=False,
                    include_plotlyjs=script,
                    config={"displaylogo": False},
                )
            )
            script = False
        else:
            body.append("<p>" + escape(str(value)) + "</p>")
    return (
        """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>"""
        + escape(title)
        + """</title><style>body{margin:4em auto;padding:0 6%;max-width:980px;font:16px/1.6 Segoe UI,Arial;color:#243452;overflow-wrap:anywhere}header{font-weight:bold;letter-spacing:2px;color:#425fdb}h1{border-bottom:4px solid #6c8cff;padding-bottom:18px}h2{font-size:20px;margin-top:1.6em}body>div{overflow:auto}table{border-collapse:collapse;width:100%;border:0}td,th{border:0;padding:8px 14px;text-align:left}th{background:#202630;color:white}tr:nth-child(even){background:#eff3fa}</style><header>DATASCOPE / LOCAL REPORT</header><h1>"""
        + escape(title)
        + "</h1>"
        + "".join(body)
        + "</html>"
    ).encode()


def metadata(title, items, analysis):
    def serialize(value):
        if isinstance(value, pd.DataFrame):
            return json.loads(value.to_json(orient="split", date_format="iso"))
        if isinstance(value, go.Figure):
            return json.loads(value.to_json())
        return value

    return json.dumps(
        dict(
            title=title,
            analysis=analysis,
            sections=[dict(title=h, content=serialize(v)) for h, v in items],
        ),
        cls=PlotlyJSONEncoder,
        ensure_ascii=False,
        indent=2,
    ).encode()


def png(fig):
    import plotly.io as pio

    pio.defaults.mathjax = None
    try:
        return BytesIO(fig.to_image(format="png", width=1000, height=500))
    except Exception as e:
        raise ValueError(
            "Chart rendering needs local Chrome or a compatible Chromium browser. Use HTML or deselect charts."
        ) from e


def excel(title, items, data=None):
    from openpyxl import Workbook
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    from openpyxl.drawing.image import Image
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.utils.dataframe import dataframe_to_rows

    book = Workbook()
    sheet = book.active
    sheet.title = "Report"
    sheet.sheet_view.showGridLines = False

    def cell(ws, r, c, v, style=""):
        if isinstance(v, str):
            if len(v) > 32767 or ILLEGAL_CHARACTERS_RE.search(v):
                raise ValueError(
                    "Excel cannot represent a very long cell or control character. Use CSV or HTML."
                )
        elif pd.isna(v):
            v = None
        elif getattr(v, "tzinfo", None):
            v = str(v)
        obj = ws.cell(r, c, v)
        if style:
            obj.font = Font(name="Calibri", bold=True, color="FFFFFF", size=12)
            obj.fill = PatternFill("solid", fgColor=style)
        return obj

    def table(ws, r, frame):
        clean = spreadsheet(frame).astype(object)
        for i, values in enumerate(dataframe_to_rows(clean, index=False)):
            for j, value in enumerate(values, 1):
                cell(ws, r, j, value, "283751" if not i else "")
            r += 1
        return r

    r = 1
    for heading, value in [("DataScope", title), *items]:
        sheet.merge_cells(start_row=r, end_row=r, start_column=1, end_column=5)
        cell(sheet, r, 1, safe_cell(heading), "496AD0")
        sheet.row_dimensions[r].height = 24
        r += 1
        if isinstance(value, pd.DataFrame):
            r = table(sheet, r, value)
        elif isinstance(value, go.Figure):
            image = Image(png(value))
            image.width, image.height = 720, 360
            sheet.add_image(image, f"A{r}")
            r += 20
        else:
            sheet.merge_cells(start_row=r, end_row=r, start_column=1, end_column=5)
            cell(sheet, r, 1, safe_cell(str(value))).alignment = Alignment(
                wrap_text=True, vertical="center"
            )
            sheet.row_dimensions[r].height = min(400, 32 + len(str(value)) // 105 * 16)
            r += 1
        r += 1
    for i in range(1, sheet.max_column + 1):
        sheet.column_dimensions[get_column_letter(i)].width = 24
    if data is not None:
        if data.size > 500000:
            raise ValueError(
                "For more than 500,000 cells, export data separately as CSV."
            )
        ws = book.create_sheet("Working data")
        table(ws, 1, data)
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def pdf(title, items):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (
        Image,
        LongTable,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
    )

    font = "Helvetica"
    for path in [
        Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts/arial.ttf",
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ]:
        if path.exists():
            pdfmetrics.registerFont(TTFont("Scope", str(path)))
            font = "Scope"
            break

    def para(text, size=10, color="#26354D"):
        return Paragraph(
            escape(str(text)),
            ParagraphStyle(
                "Body",
                fontName=font,
                fontSize=size,
                leading=size * 1.35,
                textColor=colors.HexColor(color),
                spaceAfter=5,
                keepWithNext=size > 12,
            ),
        )

    def footer(canvas, doc):
        canvas.setFont(font, 9)
        canvas.setFillColor(colors.HexColor("#506789"))
        canvas.drawString(46, 30, "DataScope    /    Local report")
        canvas.drawRightString(548, 30, str(doc.page))

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=46,
        rightMargin=46,
        topMargin=46,
        bottomMargin=54,
        title=title,
    )
    story = [para("DATASCOPE     /     ANALYSIS", 11, "#5476ef"), para(title, 23)]
    for heading, value in items:
        story.extend([Spacer(1, 11), para(heading, 14, "#3857BC")])
        if isinstance(value, go.Figure):
            story.append(Image(png(value), width=485, height=242))
        elif isinstance(value, pd.DataFrame):
            for start in range(0, len(value.columns), 5):
                frame = value.iloc[:, start : start + 5]
                rows = [[para(c, 9, "#FFFFFF") for c in frame]]
                for row in frame.itertuples(index=False, name=None):
                    rows.append(
                        [
                            para(
                                "—"
                                if pd.isna(v)
                                else f"{v:,.5g}"
                                if isinstance(v, float)
                                else str(v),
                                9,
                            )
                            for v in row
                        ]
                    )
                story.append(
                    LongTable(
                        rows,
                        colWidths=[485 / len(frame.columns)] * len(frame.columns),
                        repeatRows=1,
                        splitInRow=1,
                        style=[
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#243452")),
                            (
                                "ROWBACKGROUNDS",
                                (0, 1),
                                (-1, -1),
                                [colors.white, colors.HexColor("#F0F4FA")],
                            ),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ],
                    )
                )
        else:
            story.append(para(value))
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buffer.getvalue()
