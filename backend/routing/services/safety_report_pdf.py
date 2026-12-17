from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

NAVY = colors.HexColor('#0b162c')
DARK_NAVY = colors.HexColor('#060d1b')
TEAL = colors.HexColor('#0d9488')
LIGHT_BG = colors.HexColor('#f1f5f9')
BORDER_GRAY = colors.HexColor('#cbd5e1')
TEXT_DARK = colors.HexColor('#0f172a')
TEXT_MUTED = colors.HexColor('#475569')

RISK_COLORS = {
    'LOW': colors.HexColor('#0f766e'),
    'MEDIUM': colors.HexColor('#b45309'),
    'HIGH': colors.HexColor('#be123c'),
    'UNKNOWN': colors.HexColor('#475569'),
}

DRIVER_SAFETY_CHECKLIST = [
    'Check weather forecasts and DOT road advisories before departure.',
    'Reduce speed during poor visibility, crosswinds, or heavy precipitation.',
    'Maintain a safe following distance and allow extra braking margin.',
    'Inspect tyres, brakes, lights, and windshield wipers prior to dispatch.',
    'Take scheduled rest breaks during long journeys to prevent fatigue.',
    'Recheck updated weather conditions at planned corridor checkpoints.',
]


class _NumberedCanvas(canvas.Canvas):
    """Canvas that renders Page X of Y in the footer of every A4 page."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_header_footer(total_pages)
            super().showPage()
        super().save()

    def _draw_header_footer(self, total_pages: int):
        page_w, page_h = A4
        self.saveState()

        # Header bar
        self.setStrokeColor(TEAL)
        self.setLineWidth(1)
        self.line(15 * mm, page_h - 14 * mm, page_w - 15 * mm, page_h - 14 * mm)
        self.setFont('Helvetica-Bold', 8)
        self.setFillColor(NAVY)
        self.drawString(15 * mm, page_h - 12 * mm, 'Spotter AI · Weather-Aware Truck Routing')
        self.setFont('Helvetica', 8)
        self.setFillColor(TEXT_MUTED)
        self.drawRightString(page_w - 15 * mm, page_h - 12 * mm, 'Driver Safety & Route Assessment')

        # Footer bar
        self.setStrokeColor(BORDER_GRAY)
        self.setLineWidth(0.6)
        self.line(15 * mm, 13 * mm, page_w - 15 * mm, 13 * mm)
        self.setFont('Helvetica', 7.5)
        self.setFillColor(TEXT_MUTED)
        self.drawString(
            15 * mm,
            8.5 * mm,
            'Forecast data is advisory only. A LOW risk score is not a guarantee of safe driving.',
        )
        self.drawRightString(
            page_w - 15 * mm,
            8.5 * mm,
            f'Page {self._pageNumber} of {total_pages}',
        )
        self.restoreState()


def _format_duration(minutes: float | None) -> str:
    if minutes is None:
        return '—'
    hrs = int(minutes // 60)
    mins = int(round(minutes % 60))
    if hrs == 0:
        return f'{mins} min'
    return f'{hrs}h {mins}m ({round(minutes, 1)} min)'


def _format_utc(iso_str: str | None) -> str:
    if not iso_str:
        return '—'
    return iso_str.replace('T', ' ')[:16] + ' UTC'


def build_safety_report_pdf(
    origin: str,
    destination: str,
    route: dict,
    weather_analysis: dict | None = None,
    comparison: dict | None = None,
) -> bytes:
    """Build a multi-page A4 Driver Safety & Route Assessment PDF from actual API data."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=20 * mm,
        bottomMargin=18 * mm,
        title='Driver Safety & Route Assessment Report',
        author='Spotter AI Weather-Aware Truck Routing',
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'ReportTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=16,
        textColor=NAVY,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        'ReportSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        textColor=TEXT_MUTED,
        spaceAfter=10,
    )
    section_style = ParagraphStyle(
        'SectionHeading',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=11,
        textColor=NAVY,
        spaceBefore=10,
        spaceAfter=5,
    )
    body_style = ParagraphStyle(
        'BodyTextCustom',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=12,
        textColor=TEXT_DARK,
        spaceAfter=4,
    )
    cell_style = ParagraphStyle(
        'TableCell',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=7.2,
        leading=9.2,
        textColor=TEXT_DARK,
    )
    cell_bold = ParagraphStyle(
        'TableCellBold',
        parent=cell_style,
        fontName='Helvetica-Bold',
    )
    table_header_style = ParagraphStyle(
        'TableHeaderCell',
        parent=cell_style,
        fontName='Helvetica-Bold',
        textColor=colors.white,
    )

    generated_utc = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
    weather_analysis = weather_analysis or {}
    comparison = comparison or {}

    route_id = route.get('route_id', 'route-1')
    route_name = route.get('route_name', route_id)
    distance_miles = route.get('distance_miles')
    duration_minutes = route.get('duration_minutes')

    overall_risk = weather_analysis.get('overall_risk') or 'UNKNOWN'
    checkpoints = weather_analysis.get('checkpoints') or []
    live_cp = weather_analysis.get('live_checkpoints', 0)
    total_cp = weather_analysis.get('checkpoint_count', len(checkpoints))
    unavail_cp = weather_analysis.get('unavailable_checkpoints', max(total_cp - live_cp, 0))
    risky_sections = weather_analysis.get('risky_sections') or []
    warnings = weather_analysis.get('warnings') or []
    recommendations = weather_analysis.get('recommendations') or []

    rankings = comparison.get('rankings') or []
    route_ranking = next((r for r in rankings if r.get('route_id') == route_id), None)
    weather_rec_available = comparison.get('weather_recommendation_available')
    comparison_available = comparison.get('comparison_available', False)

    story: list = []

    # A. Report Header
    story.append(Paragraph('Driver Safety &amp; Route Assessment Report', title_style))
    story.append(Paragraph(f'Generated: {generated_utc}', subtitle_style))

    header_rows = [
        [Paragraph('<b>Origin</b>', cell_bold), Paragraph(origin or '—', cell_style),
         Paragraph('<b>Destination</b>', cell_bold), Paragraph(destination or '—', cell_style)],
        [Paragraph('<b>Distance</b>', cell_bold), Paragraph(f'{distance_miles} miles' if distance_miles is not None else '—', cell_style),
         Paragraph('<b>Estimated Duration</b>', cell_bold), Paragraph(_format_duration(duration_minutes), cell_style)],
    ]
    header_table = Table(header_rows, colWidths=[28 * mm, 62 * mm, 34 * mm, 56 * mm])
    header_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), LIGHT_BG),
        ('BOX', (0, 0), (-1, -1), 0.7, BORDER_GRAY),
        ('INNERGRID', (0, 0), (-1, -1), 0.4, BORDER_GRAY),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('PADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(header_table)

    # B. Route Summary
    story.append(Paragraph('B. Route Summary', section_style))
    rec_avail_text = (
        'Yes'
        if weather_rec_available is True
        else 'No (weather data unavailable)'
        if weather_rec_available is False
        else 'Not evaluated'
    )
    score_text = (
        f"{route_ranking['total_score']} / 100"
        if route_ranking and route_ranking.get('total_score') is not None
        else 'N/A'
    )
    summary_rows = [
        [Paragraph('<b>Selected Route</b>', cell_bold), Paragraph(f'{route_name} ({route_id})', cell_style),
         Paragraph('<b>Overall Weather Risk</b>', cell_bold), Paragraph(f'<b>{overall_risk}</b>', cell_bold)],
        [Paragraph('<b>Weather Recommendation Available</b>', cell_bold), Paragraph(rec_avail_text, cell_style),
         Paragraph('<b>Route Comparison Score</b>', cell_bold), Paragraph(score_text, cell_style)],
    ]
    summary_table = Table(summary_rows, colWidths=[45 * mm, 45 * mm, 45 * mm, 45 * mm])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.white),
        ('BOX', (0, 0), (-1, -1), 0.7, BORDER_GRAY),
        ('INNERGRID', (0, 0), (-1, -1), 0.4, BORDER_GRAY),
        ('TEXTCOLOR', (3, 0), (3, 0), RISK_COLORS.get(overall_risk, TEXT_DARK)),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('PADDING', (0, 0), (-1, -1), 5),
    ]))
    story.append(summary_table)

    # C. Weather Checkpoint Analysis
    story.append(Paragraph('C. Weather Checkpoint Analysis (Forecasts at Estimated Arrival)', section_style))
    story.append(
        Paragraph(
            f'Checkpoint Coverage: {live_cp}/{total_cp} live forecast checkpoints, '
            f'{unavail_cp} unavailable. Note: Checkpoint metrics represent Open-Meteo hourly forecasts '
            'matched to estimated arrival times, not current surface observations.',
            body_style,
        )
    )

    if checkpoints:
        cp_header = [
            Paragraph('Checkpoint', table_header_style),
            Paragraph('Mile', table_header_style),
            Paragraph('Est. Arrival', table_header_style),
            Paragraph('Temp', table_header_style),
            Paragraph('Wind', table_header_style),
            Paragraph('Gusts', table_header_style),
            Paragraph('Precip', table_header_style),
            Paragraph('Vis', table_header_style),
            Paragraph('Condition', table_header_style),
            Paragraph('Risk', table_header_style),
            Paragraph('Status', table_header_style),
        ]
        cp_rows = [cp_header]
        for cp in checkpoints:
            w = cp.get('weather') or {}
            is_live = w.get('data_status') == 'live'
            cp_rows.append([
                Paragraph(str(cp.get('label', '—')), cell_style),
                Paragraph(str(cp.get('mile_marker', '—')), cell_style),
                Paragraph(_format_utc(cp.get('estimated_arrival_utc')), cell_style),
                Paragraph(f"{w['temperature_f']} °F" if w.get('temperature_f') is not None else '—', cell_style),
                Paragraph(f"{w['wind_speed_mph']} mph" if w.get('wind_speed_mph') is not None else '—', cell_style),
                Paragraph(f"{w['wind_gusts_mph']} mph" if w.get('wind_gusts_mph') is not None else '—', cell_style),
                Paragraph(f"{w['precipitation_in']} in" if w.get('precipitation_in') is not None else '—', cell_style),
                Paragraph(f"{w['visibility_miles']} mi" if w.get('visibility_miles') is not None else '—', cell_style),
                Paragraph(str(w.get('condition') or 'Unavailable'), cell_style),
                Paragraph(f"<b>{cp.get('risk_level', 'UNKNOWN')}</b>", cell_bold),
                Paragraph('Live Forecast' if is_live else 'Unavailable', cell_style),
            ])

        cp_table = Table(
            cp_rows,
            colWidths=[19 * mm, 12 * mm, 24 * mm, 13 * mm, 15 * mm, 12 * mm, 13 * mm, 13 * mm, 25 * mm, 16 * mm, 18 * mm],
            repeatRows=1,
        )
        cp_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), NAVY),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
            ('BOX', (0, 0), (-1, -1), 0.6, BORDER_GRAY),
            ('INNERGRID', (0, 0), (-1, -1), 0.35, BORDER_GRAY),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('PADDING', (0, 0), (-1, -1), 3.5),
        ]))
        story.append(cp_table)
    else:
        story.append(
            Paragraph(
                'No weather checkpoint data is available for this route (Risk: UNKNOWN).',
                body_style,
            )
        )

    # D. Risk Assessment
    story.append(Paragraph('D. Risk Assessment', section_style))
    story.append(
        Paragraph(
            f'<b>Overall Route Weather Risk:</b> {overall_risk}. '
            'Note: A LOW risk score reflects available forecast thresholds only and is not a guarantee of safe driving.',
            body_style,
        )
    )
    if overall_risk == 'UNKNOWN' or unavail_cp > 0:
        story.append(
            Paragraph(
                '<b>Unavailable / UNKNOWN Data Notice:</b> One or more checkpoints lacked live forecast data. '
                'UNKNOWN weather is never classified as LOW risk; verify local DOT road conditions manually.',
                body_style,
            )
        )

    high_med = [s for s in risky_sections if s.get('risk_level') in ('HIGH', 'MEDIUM')]
    if high_med:
        story.append(Paragraph('<b>High &amp; Medium Risk Sections:</b>', body_style))
        for sec in high_med:
            reasons = '; '.join(sec.get('reasons') or [])
            story.append(
                Paragraph(
                    f"• {sec.get('label')} (Mile {sec.get('mile_marker')}) [{sec.get('risk_level')}]: {reasons}",
                    body_style,
                )
            )
    else:
        story.append(Paragraph('<b>High &amp; Medium Risk Sections:</b> None identified from available live checkpoints.', body_style))

    if warnings:
        story.append(Paragraph('<b>Weather Warnings:</b>', body_style))
        for w_msg in warnings:
            story.append(Paragraph(f'• {w_msg}', body_style))

    if recommendations:
        story.append(Paragraph('<b>Safety Recommendations:</b>', body_style))
        for rec in recommendations:
            story.append(Paragraph(f'• {rec}', body_style))

    # E. Route Recommendation
    story.append(Paragraph('E. Route Recommendation &amp; Scoring', section_style))
    if not comparison:
        story.append(
            Paragraph('Route comparison data was not provided for this report.', body_style)
        )
    else:
        if not comparison_available:
            story.append(
                Paragraph(
                    f"<b>Comparison Status:</b> {comparison.get('comparison_note', 'Only one route was returned; multi-route comparison is unavailable.')}",
                    body_style,
                )
            )
        story.append(
            Paragraph(
                f"<b>Summary:</b> {comparison.get('recommendation_summary', '—')}",
                body_style,
            )
        )
        if route_ranking:
            story.append(
                Paragraph(
                    f"<b>Scores for {route_name}:</b> Composite {route_ranking.get('total_score')}/100 · "
                    f"Weather Safety {route_ranking.get('weather_safety_score')}/100 · "
                    f"Travel Efficiency {route_ranking.get('efficiency_score')}/100",
                    body_style,
                )
            )
            story.append(
                Paragraph(
                    f"<b>Explanation:</b> {route_ranking.get('explanation', '—')}",
                    body_style,
                )
            )

    # F. Driver Safety Checklist
    story.append(Paragraph('F. Driver Safety Checklist', section_style))
    for item in DRIVER_SAFETY_CHECKLIST:
        story.append(Paragraph(f'[ ] {item}', body_style))

    doc.build(story, canvasmaker=_NumberedCanvas)
    return buffer.getvalue()
