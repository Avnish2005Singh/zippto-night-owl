"""Build polished HTML, Excel, and PDF deliverables from pipeline outputs."""
from __future__ import annotations

from html import escape
from pathlib import Path
import base64
import json

import pandas as pd


def _money(value: float) -> str:
    return f"-₹{abs(value):,.2f}" if value < 0 else f"₹{value:,.2f}"


def build_html_report(output_dir: Path, report_dir: Path) -> Path:
    report_dir.mkdir(parents=True, exist_ok=True)
    metrics = json.loads((output_dir / "metrics.json").read_text(encoding="utf-8"))
    city_gmv = pd.read_csv(output_dir / "city_net_gmv.csv")
    city_cm = pd.read_csv(output_dir / "city_night_contribution.csv")
    answers = pd.read_csv(output_dir / "answers_table.csv")
    exp = pd.read_csv(output_dir / "experiment_summary.csv")
    unit_economics = pd.read_csv(output_dir / "unit_economics.csv")
    unit_rows = "".join(
        f"<tr><td>{escape(str(r.Metric))}</td><td>{escape(str(r.Night))}</td><td>{escape(str(r.Day))}</td></tr>"
        for r in unit_economics.itertuples()
    )

    def image_data(name: str) -> str:
        raw = (output_dir / name).read_bytes()
        return "data:image/png;base64," + base64.b64encode(raw).decode("ascii")

    gmv_rows = "".join(
        f"<tr><td>{int(r.rank)}</td><td>{escape(r.city)}</td><td>{_money(r.net_gmv)}</td></tr>"
        for r in city_gmv.itertuples()
    )
    cm_rows = "".join(
        f"<tr><td>{escape(r.city)}</td><td>{int(r.night_orders):,}</td>"
        f"<td>{_money(r.contribution_per_order)}</td></tr>"
        for r in city_cm.itertuples()
    )
    answer_rows = "".join(
        f"<tr><td>{escape(str(r.number))}</td><td>{escape(str(r.question))}</td>"
        f"<td>{escape(str(r.answer))}</td><td>{escape(str(r.query))}</td></tr>"
        for r in answers.itertuples()
    )
    free = exp.set_index("experiment_group").loc["free_delivery"]
    control = exp.set_index("experiment_group").loc["control"]
    ci_low = metrics["experiment_lift_bootstrap_95ci_low_pct"]
    ci_high = metrics["experiment_lift_bootstrap_95ci_high_pct"]

    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Zippto Night Owl | Executive Analysis</title>
<style>
:root{{--ink:#182230;--muted:#667085;--line:#e4e7ec;--paper:#f7f8fa;--accent:#3157a4;--bad:#b42318;--good:#067647}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font:15px/1.55 Inter,Segoe UI,Arial,sans-serif}}
main{{max-width:1120px;margin:36px auto;padding:0 22px}}
header{{background:#172b4d;color:white;padding:34px;border-radius:18px}}
header p{{color:#d5ddec;margin:8px 0 0}}h1{{font-size:30px;margin:0}}h2{{font-size:20px;margin:0 0 14px}}h3{{font-size:16px;margin:0 0 10px}}
section{{background:white;border:1px solid var(--line);border-radius:16px;padding:24px;margin:18px 0}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:20px}}
.kpi{{background:#f8fafc;border:1px solid var(--line);border-radius:12px;padding:15px}}
.kpi small{{display:block;color:var(--muted);font-size:12px}}.kpi strong{{display:block;font-size:24px;margin-top:4px}}
.bad{{color:var(--bad)}}.good{{color:var(--good)}}.muted{{color:var(--muted)}}
.grid2{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}
img{{max-width:100%;height:auto;border:1px solid var(--line);border-radius:10px}}
table{{width:100%;border-collapse:collapse;font-size:14px}}th,td{{text-align:left;padding:10px;border-bottom:1px solid var(--line)}}th{{background:#f8fafc}}
.note{{border-left:4px solid var(--accent);padding:12px 16px;background:#f4f7ff;border-radius:4px}}
footer{{text-align:center;color:var(--muted);font-size:12px;padding:18px}}
@media(max-width:760px){{.kpis{{grid-template-columns:repeat(2,1fr)}}.grid2{{grid-template-columns:1fr}}}}
</style>
</head>
<body><main>
<header>
  <h1>Zippto Night Owl</h1>
  <p>Late-night delivery economics, customer behaviour and free-delivery experiment</p>
  <p>Analysis window: launch cohort from 28 September 2026 · Currency: INR</p>
</header>
<section>
  <h2>Executive takeaway</h2>
  <p>Night Owl demonstrates demand, but the current night operating model is contribution-negative after fixed store-night costs. Free delivery increases night orders per assigned user; that usage lift is not equivalent to a profit lift.</p>
  <div class="kpis">
    <div class="kpi"><small>Clean delivered orders</small><strong>{metrics['delivered_orders_cleaned_all_weeks']:,}</strong></div>
    <div class="kpi"><small>Night order share</small><strong>{metrics['night_order_share_pct']:.2f}%</strong></div>
    <div class="kpi"><small>Night contribution/order</small><strong class="bad">{_money(metrics['night_contribution_per_order_inr'])}</strong></div>
    <div class="kpi"><small>Free-delivery lift</small><strong class="good">+{metrics['experiment_lift_pct']:.2f}%</strong></div>
  </div>
</section>
<section>
  <h2>Complete 12-question answer table</h2>
  <table><thead><tr><th>#</th><th>Question</th><th>Answer</th><th>Query</th></tr></thead><tbody>{answer_rows}</tbody></table>
</section>
<section>
  <h2>City performance</h2>
  <div class="grid2">
    <div><h3>Net GMV by city since launch</h3><table><thead><tr><th>Rank</th><th>City</th><th>Net GMV</th></tr></thead><tbody>{gmv_rows}</tbody></table></div>
    <div><h3>Night contribution by city</h3><table><thead><tr><th>City</th><th>Night orders</th><th>CM/order</th></tr></thead><tbody>{cm_rows}</tbody></table></div>
  </div>
</section>
<section>
  <h2>Unit economics</h2>
  <p>Night contribution is <strong class="bad">{_money(metrics['night_contribution_per_order_inr'])} per order</strong>, compared with <strong class="good">{_money(metrics['day_contribution_per_order_inr'])}</strong> during the day.</p>
  <p>Night variable contribution before fixed store costs is {_money(metrics['night_variable_contribution_per_order_inr'])} per order. Fixed night-store costs total {_money(metrics['night_fixed_store_cost_inr'])} across {metrics['night_store_nights_including_zero_order']:,} store-nights, including zero-order nights.</p>
  <p>At unchanged variable contribution and fixed cost, break-even is approximately {metrics['break_even_night_orders_at_current_variable_margin']:,.0f} night orders, or {metrics['required_night_order_volume_increase_pct']:.1f}% above current volume. This is a static scenario, not a forecast.</p>
  <h3>Contribution bridge</h3>
  <table><thead><tr><th>Metric</th><th>Night</th><th>Day</th></tr></thead><tbody>{unit_rows}</tbody></table>
  <div class="note">Primary contribution follows the supplied cost-sheet formula. If the 22% gross-margin component is also reduced by refunded GMV, night contribution sensitivity is {_money(metrics['night_contribution_refund_adjusted_sensitivity_inr'])} per order.</div>
</section>
<section>
  <h2>Free-delivery experiment</h2>
  <p>Free delivery: {free['night_orders_per_user']:.4f} night orders per assigned user ({int(free['assigned_users']):,} users). Control: {control['night_orders_per_user']:.4f} ({int(control['assigned_users']):,} users).</p>
  <p>Relative lift: <strong>+{metrics['experiment_lift_pct']:.2f}%</strong>; 95% user-level bootstrap interval: {ci_low:.2f}% to {ci_high:.2f}%. Welch test p-value: {metrics['experiment_welch_p_value']:.3g}.</p>
  <p class="muted">The experiment outcome is order frequency per assigned user. It does not measure incremental contribution or lifetime value. Evaluate discounts and fulfilment costs before calling the intervention profitable.</p>
  <img src="{image_data('experiment_lift.png')}" alt="Experiment orders per assigned user">
</section>
<section>
  <h2>City and operational visuals</h2>
  <div class="grid2">
    <div><h3>Net GMV by city</h3><img src="{image_data('city_net_gmv.png')}" alt="Net GMV by city"></div>
    <div><h3>Night contribution per order</h3><img src="{image_data('night_contribution_by_city.png')}" alt="Night contribution per order by city"></div>
  </div>
</section>
<section>
  <h2>Data quality and method</h2>
  <ul>
    <li>340,249 raw rows; 3,702 duplicate order rows removed; 316,981 clean, non-test delivered orders.</li>
    <li>102,224 timestamps explicitly stamped in UTC converted to IST; naive timestamps treated as IST.</li>
    <li>City aliases include Bangalore/BLR → Bengaluru, Bombay → Mumbai, Gurgaon → Gurugram, and Hyd → Hyderabad.</li>
    <li>Refund rows are deduplicated and linked to their original delivered order by the documented -R suffix.</li>
    <li>Night = 00:00–03:59 IST. Launch cohort = orders placed on/after 28 September 2026 00:00 IST.</li>
    <li>Fixed store cost counts 16 night-enabled stores over 57 calendar nights, including zero-order store-nights.</li>
  </ul>
</section>
<section>
  <h2>Recommendation</h2>
  <p><strong>Continue as a controlled optimization experiment; do not scale the current model unchanged.</strong> Diagnose Hyderabad and Gurugram first, improve store-night utilization, test delivery-fee and minimum-basket changes, and use incremental contribution as the primary success metric.</p>
</section>
<footer>Generated from the supplied Zippto Night Owl v1.1 dataset · Reproducible Python pipeline</footer>
</main></body></html>"""
    path = report_dir / "executive_report.html"
    path.write_text(html, encoding="utf-8")
    return path


def build_excel_workbook(output_dir: Path, report_dir: Path) -> Path:
    report_dir.mkdir(parents=True, exist_ok=True)
    metrics = json.loads((output_dir / "metrics.json").read_text(encoding="utf-8"))
    answers = pd.read_csv(output_dir / "answers_table.csv") if (output_dir / "answers_table.csv").exists() else None
    if answers is None:
        rows = [
            {"Question": "1. Clean delivered orders (all 16 weeks)", "Answer": metrics["delivered_orders_cleaned_all_weeks"]},
            {"Question": "2. Net GMV by city", "Answer": "See City Net GMV sheet"},
            {"Question": "3. Night share", "Answer": f"{metrics['night_order_share_pct']:.2f}%"},
            {"Question": "4. Night / day AOV", "Answer": f"₹{metrics['night_aov_gmv_inr']:.2f} / ₹{metrics['day_aov_gmv_inr']:.2f}"},
            {"Question": "5. Night / day on-time %", "Answer": f"{metrics['night_on_time_pct']:.2f}% / {metrics['day_on_time_pct']:.2f}%"},
            {"Question": "6. Night / day contribution per order", "Answer": f"₹{metrics['night_contribution_per_order_inr']:.2f} / ₹{metrics['day_contribution_per_order_inr']:.2f}"},
            {"Question": "7. Worst night contribution city", "Answer": metrics["worst_city_night_contribution"]},
            {"Question": "8. Night repeat rate", "Answer": f"{metrics['night_repeat_rate_pct']:.2f}%"},
            {"Question": "9. Night / day refund rate", "Answer": f"{metrics['night_refund_rate_pct']:.2f}% / {metrics['day_refund_rate_pct']:.2f}%"},
            {"Question": "10. Duplicate rows removed", "Answer": metrics["duplicate_order_rows_removed"]},
            {"Question": "11. UTC-stamped raw rows", "Answer": metrics["raw_utc_timestamp_rows"]},
            {"Question": "12. Free/control orders per user; lift", "Answer": f"{metrics['experiment_free_orders_per_user']:.4f} / {metrics['experiment_control_orders_per_user']:.4f}; +{metrics['experiment_lift_pct']:.2f}%"},
        ]
        answers = pd.DataFrame(rows)

    city_gmv = pd.read_csv(output_dir / "city_net_gmv.csv")
    city_cm = pd.read_csv(output_dir / "city_night_contribution.csv")
    experiment = pd.read_csv(output_dir / "experiment_summary.csv")
    unit_economics = pd.read_csv(output_dir / "unit_economics.csv")
    quality = json.loads((output_dir / "data_quality.json").read_text(encoding="utf-8"))
    metrics_df = pd.DataFrame([{"Metric": k, "Value": v} for k, v in metrics.items()])
    quality_df = pd.DataFrame(
        [{"Check": k, "Result": json.dumps(v) if isinstance(v, (dict, list)) else v}
         for k, v in quality.items()]
    )

    path = report_dir / "Zippto_Analysis_Workbook.xlsx"
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        answers.to_excel(writer, sheet_name="12 Answers", index=False)
        city_gmv.to_excel(writer, sheet_name="City Net GMV", index=False)
        city_cm.to_excel(writer, sheet_name="Night City CM", index=False)
        experiment.to_excel(writer, sheet_name="Experiment", index=False)
        unit_economics.to_excel(writer, sheet_name="Unit Economics", index=False)
        metrics_df.to_excel(writer, sheet_name="All Metrics", index=False)
        quality_df.to_excel(writer, sheet_name="Data Quality", index=False)

        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter
        wb = writer.book
        for ws in wb.worksheets:
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
            for cell in ws[1]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="17365D")
                cell.alignment = Alignment(vertical="center", wrap_text=True)
            ws.row_dimensions[1].height = 28
            for col in ws.columns:
                letter = get_column_letter(col[0].column)
                max_len = max(len(str(cell.value or "")) for cell in col[:200])
                ws.column_dimensions[letter].width = min(max(max_len + 3, 14), 58)
            for row in ws.iter_rows(min_row=2):
                for cell in row:
                    cell.alignment = Alignment(vertical="top", wrap_text=True)
    return path


def build_pdf_report(output_dir: Path, report_dir: Path) -> Path:
    report_dir.mkdir(parents=True, exist_ok=True)
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak
    )
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    # DejaVu Sans includes the Indian rupee glyph; Helvetica does not.
    font_regular = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    font_bold = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
    if font_regular.exists() and font_bold.exists():
        if "DejaVu" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("DejaVu", str(font_regular)))
            pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(font_bold)))
            pdfmetrics.registerFontFamily(
                "DejaVu", normal="DejaVu", bold="DejaVu-Bold",
                italic="DejaVu", boldItalic="DejaVu-Bold"
            )
        normal_font, bold_font = "DejaVu", "DejaVu-Bold"
    else:
        normal_font, bold_font = "Helvetica", "Helvetica-Bold"

    metrics = json.loads((output_dir / "metrics.json").read_text(encoding="utf-8"))
    city_gmv = pd.read_csv(output_dir / "city_net_gmv.csv")
    city_cm = pd.read_csv(output_dir / "city_night_contribution.csv")
    answers = pd.read_csv(output_dir / "answers_table.csv")
    quality = json.loads((output_dir / "data_quality.json").read_text(encoding="utf-8"))
    exp = pd.read_csv(output_dir / "experiment_summary.csv").set_index("experiment_group")
    path = report_dir / "Zippto_Executive_Report.pdf"

    doc = SimpleDocTemplate(
        str(path), pagesize=landscape(A4),
        rightMargin=14*mm, leftMargin=14*mm, topMargin=14*mm, bottomMargin=14*mm,
        title="Zippto Night Owl — Executive Analysis",
        author="Zippto Night Owl Data Analysis",
    )
    styles = getSampleStyleSheet()
    for style in styles.byName.values():
        style.fontName = normal_font
    for style_name in ["Title", "Heading1", "Heading2", "Heading3"]:
        styles[style_name].fontName = bold_font
    styles.add(ParagraphStyle(name="SmallNote", parent=styles["BodyText"], fontName=normal_font, fontSize=8, leading=10))
    styles.add(ParagraphStyle(name="Section", parent=styles["Heading2"], fontName=bold_font, textColor=colors.HexColor("#17365D"), spaceBefore=8))
    story = [
        Paragraph("Zippto Night Owl — Executive Analysis", styles["Title"]),
        Paragraph("Late-night delivery economics, customer behaviour and free-delivery experiment", styles["Heading2"]),
        Paragraph("Analysis cohort: orders placed on/after 28 September 2026 00:00 IST · Currency: INR", styles["BodyText"]),
        Spacer(1, 5*mm),
    ]
    kpi_data = [
        ["Clean delivered orders", "Night share", "Night CM / order", "Day CM / order", "Free-delivery lift"],
        [
            f"{metrics['delivered_orders_cleaned_all_weeks']:,}",
            f"{metrics['night_order_share_pct']:.2f}%",
            f"₹{metrics['night_contribution_per_order_inr']:.2f}",
            f"₹{metrics['day_contribution_per_order_inr']:.2f}",
            f"+{metrics['experiment_lift_pct']:.2f}%",
        ],
    ]
    kpi = Table(kpi_data, colWidths=[49*mm]*5)
    kpi.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#17365D")),
        ("TEXTCOLOR",(0,0),(-1,0),colors.white),
        ("BACKGROUND",(0,1),(-1,1),colors.HexColor("#F1F5F9")),
        ("FONTNAME",(0,0),(-1,0),bold_font),
        ("FONTNAME",(0,1),(-1,1),bold_font),
        ("FONTSIZE",(0,0),(-1,-1),9),
        ("ALIGN",(0,0),(-1,-1),"CENTER"),
        ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("BOX",(0,0),(-1,-1),0.5,colors.HexColor("#CBD5E1")),
        ("INNERGRID",(0,0),(-1,-1),0.5,colors.HexColor("#CBD5E1")),
        ("TOPPADDING",(0,0),(-1,-1),8),("BOTTOMPADDING",(0,0),(-1,-1),8),
    ]))
    story += [kpi, Spacer(1, 5*mm)]
    story += [
        Paragraph("Executive conclusion", styles["Section"]),
        Paragraph(
            "Night Owl generates demand but currently loses contribution after fixed night-store costs. "
            "The free-delivery group places more night orders per assigned user, but order lift is not "
            "profit lift. Continue as a controlled optimization experiment; do not scale the current "
            "operating model unchanged.",
            styles["BodyText"],
        ),
        Paragraph("City performance", styles["Section"]),
    ]
    gmv_data = [["Rank", "City", "Gross GMV", "Refunded GMV", "Net GMV"]]
    for r in city_gmv.itertuples():
        gmv_data.append([int(r.rank), r.city, f"₹{r.gross_gmv:,.2f}", f"₹{r.refunded_gmv:,.2f}", f"₹{r.net_gmv:,.2f}"])
    cm_data = [["City", "Night orders", "Enabled stores", "Fixed cost", "CM / night order"]]
    for r in city_cm.itertuples():
        cm_data.append([r.city, f"{int(r.night_orders):,}", int(r.night_enabled_stores), f"₹{r.fixed_store_cost:,.0f}", f"₹{r.contribution_per_order:,.2f}"])
    city_table = Table(
        [[Table(gmv_data, colWidths=[13*mm,30*mm,36*mm,36*mm,36*mm]),
          Table(cm_data, colWidths=[30*mm,25*mm,25*mm,32*mm,34*mm])]],
        colWidths=[151*mm,146*mm]
    )
    city_table.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP")]))
    for nested in city_table._cellvalues[0]:
        nested.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#DCE6F1")),
            ("FONTNAME",(0,0),(-1,0),bold_font),
            ("FONTNAME",(0,1),(-1,-1),normal_font),
            ("FONTSIZE",(0,0),(-1,-1),8),
            ("GRID",(0,0),(-1,-1),0.35,colors.HexColor("#CBD5E1")),
            ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),
        ]))
    story += [city_table, Spacer(1, 4*mm)]
    story += [
        Paragraph("Unit economics and break-even", styles["Section"]),
        Paragraph(
            f"Night contribution is ₹{metrics['night_contribution_per_order_inr']:.2f} per order versus "
            f"₹{metrics['day_contribution_per_order_inr']:.2f} by day. The pipeline allocates "
            f"₹{metrics['night_fixed_store_cost_inr']:,.0f} across "
            f"{metrics['night_store_nights_including_zero_order']:,} enabled store-nights, including "
            f"zero-order nights. At current variable contribution, break-even requires about "
            f"{metrics['break_even_night_orders_at_current_variable_margin']:,.0f} orders "
            f"(+{metrics['required_night_order_volume_increase_pct']:.1f}%). This is a static scenario.",
            styles["BodyText"],
        ),
        Paragraph("Experiment", styles["Section"]),
        Paragraph(
            f"Free delivery: {metrics['experiment_free_orders_per_user']:.4f} night orders/user; "
            f"control: {metrics['experiment_control_orders_per_user']:.4f}. Relative lift: "
            f"+{metrics['experiment_lift_pct']:.2f}% (95% user-level bootstrap interval "
            f"{metrics['experiment_lift_bootstrap_95ci_low_pct']:.2f}% to "
            f"{metrics['experiment_lift_bootstrap_95ci_high_pct']:.2f}%). Welch p-value "
            f"{metrics['experiment_welch_p_value']:.3g}.",
            styles["BodyText"],
        ),
        PageBreak(),
        Paragraph("Method and data-quality audit", styles["Title"]),
        Paragraph("Method and caveats", styles["Section"]),
        Table(
            [
                ["Audit check", "Result"],
                ["Raw rows", f"{quality['raw_rows']:,}"],
                ["Duplicate rows removed", f"{quality['duplicate_order_rows_removed']:,}"],
                ["UTC-stamped rows", f"{quality['raw_utc_timestamp_rows']:,}"],
                ["Unique refund rows linked to delivered orders", f"{quality['refund_rows_linked_to_delivered_orders']:,}"],
                ["Unmatched refund original IDs", f"{quality['refund_original_ids_without_delivered_order']:,}"],
                ["Unknown city values after standardization", f"{quality['unknown_city_values']:,}"],
                ["Delivered customer/store/rider dimension misses", f"{quality['delivered_customer_dimension_misses']:,} / {quality['delivered_store_dimension_misses']:,} / {quality['delivered_rider_dimension_misses']:,}"],
                ["Delivered store-city mismatches", f"{quality['delivered_store_city_mismatches']:,}"],
                ["Observation end (IST)", metrics["observation_end_timestamp_ist"]],
            ],
            colWidths=[100*mm, 65*mm],
            style=TableStyle([
                ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#DCE6F1")),
                ("FONTNAME",(0,0),(-1,0),bold_font),
                ("FONTNAME",(0,1),(-1,-1),normal_font),
                ("FONTSIZE",(0,0),(-1,-1),8),
                ("GRID",(0,0),(-1,-1),0.35,colors.HexColor("#CBD5E1")),
                ("VALIGN",(0,0),(-1,-1),"TOP"),
                ("TOPPADDING",(0,0),(-1,-1),5),
                ("BOTTOMPADDING",(0,0),(-1,-1),5),
            ]),
        ),
        Spacer(1, 3*mm),
        Paragraph(
            "Timestamps with a Z suffix are converted from UTC to IST; naive timestamps are treated as IST. "
            "Duplicate order IDs are compared after timestamp normalization and the pipeline stops on "
            "conflicting business fields. City aliases include BLR → Bengaluru and Hyd → Hyderabad. "
            "Refund rows are linked using the -R suffix. Fixed costs include all 16 night-enabled stores "
            "over 57 calendar nights, including zero-order store-nights.",
            styles["SmallNote"],
        ),
        Paragraph(
            "Primary contribution follows the explicit cost-sheet formula. A separate refund-adjusted "
            f"sensitivity is {_money(metrics['night_contribution_refund_adjusted_sensitivity_inr'])} "
            "per night order because the source does not explicitly define refund treatment in the "
            "22% gross-margin component.",
            styles["SmallNote"],
        ),
        PageBreak(),
        Paragraph("Complete answers to the 12 business questions", styles["Title"]),
        Spacer(1, 3*mm),
        Paragraph(
            "Each answer is paired with the corresponding PostgreSQL query reference in sql/answers.sql.",
            styles["BodyText"],
        ),
        Spacer(1, 3*mm),
        Table(
            [[
                Paragraph("<b>#</b>", styles["SmallNote"]),
                Paragraph("<b>Question</b>", styles["SmallNote"]),
                Paragraph("<b>Answer</b>", styles["SmallNote"]),
                Paragraph("<b>Query</b>", styles["SmallNote"]),
            ]] + [
                [
                    Paragraph(str(r.number), styles["SmallNote"]),
                    Paragraph(str(r.question), styles["SmallNote"]),
                    Paragraph(str(r.answer), styles["SmallNote"]),
                    Paragraph(str(r.query), styles["SmallNote"]),
                ] for r in answers.itertuples()
            ],
            colWidths=[10*mm, 78*mm, 135*mm, 35*mm],
            repeatRows=1,
            style=TableStyle([
                ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#17365D")),
                ("TEXTCOLOR",(0,0),(-1,0),colors.white),
                ("GRID",(0,0),(-1,-1),0.35,colors.HexColor("#CBD5E1")),
                ("VALIGN",(0,0),(-1,-1),"TOP"),
                ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white, colors.HexColor("#F8FAFC")]),
                ("LEFTPADDING",(0,0),(-1,-1),5),
                ("RIGHTPADDING",(0,0),(-1,-1),5),
                ("TOPPADDING",(0,0),(-1,-1),5),
                ("BOTTOMPADDING",(0,0),(-1,-1),5),
            ]),
        ),
        PageBreak(),
        Paragraph("Visual analysis", styles["Title"]),
        Spacer(1, 3*mm),
        Table(
            [[
                Image(str(output_dir / "city_net_gmv.png"), width=125*mm, height=70*mm),
                Image(str(output_dir / "night_contribution_by_city.png"), width=125*mm, height=70*mm),
            ], [
                Image(str(output_dir / "experiment_lift.png"), width=105*mm, height=67*mm),
                Paragraph(
                    "<b>How to read these charts</b><br/>"
                    "Net GMV ranks cities by retained merchandise value after refunds.<br/><br/>"
                    "Night contribution includes variable order economics and fixed costs for all enabled store-nights.<br/><br/>"
                    "Experiment bars show delivered night orders per assigned user, including zero-order users.",
                    styles["BodyText"],
                ),
            ]],
            colWidths=[132*mm, 132*mm],
            style=TableStyle([
                ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
                ("LEFTPADDING",(0,0),(-1,-1),2),
                ("RIGHTPADDING",(0,0),(-1,-1),2),
                ("TOPPADDING",(0,0),(-1,-1),4),
                ("BOTTOMPADDING",(0,0),(-1,-1),4),
            ]),
        ),
    ]

    def footer(canvas, document):
        canvas.saveState()
        canvas.setFont(normal_font, 8)
        canvas.setFillColor(colors.HexColor("#667085"))
        canvas.drawString(14*mm, 8*mm, "Zippto Night Owl | Data analysis case study")
        canvas.drawRightString(landscape(A4)[0]-14*mm, 8*mm, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return path


def build_all_reports(output_dir: Path, report_dir: Path) -> list[Path]:
    return [
        build_html_report(output_dir, report_dir),
        build_excel_workbook(output_dir, report_dir),
        build_pdf_report(output_dir, report_dir),
    ]
