#!/usr/bin/env python3
"""
Full-quality internship report PDF generator.
Produces a professional, richly-formatted multi-page A4 PDF.
"""
import os
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm, mm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, KeepTogether, PageBreak
)
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY, TA_RIGHT
from reportlab.pdfgen import canvas as pdfcanvas

OUTPUT = os.path.join(os.path.dirname(__file__), "internship-report.pdf")

W, H = A4

# ── Colour palette ─────────────────────────────────────────────────────────────
DARK_BLUE   = colors.HexColor("#1a237e")
MID_BLUE    = colors.HexColor("#283593")
ACCENT_BLUE = colors.HexColor("#1565c0")
LIGHT_BLUE  = colors.HexColor("#e8eaf6")
LIGHT_GREY  = colors.HexColor("#f5f5f5")
MED_GREY    = colors.HexColor("#e0e0e0")
DARK_GREY   = colors.HexColor("#616161")
TEXT_DARK   = colors.HexColor("#212121")
TEXT_MED    = colors.HexColor("#424242")
WHITE       = colors.white
GREEN       = colors.HexColor("#2e7d32")
ORANGE      = colors.HexColor("#e65100")

# ── Page template with header/footer ──────────────────────────────────────────
class ReportCanvas(pdfcanvas.Canvas):
    def __init__(self, *args, **kwargs):
        pdfcanvas.Canvas.__init__(self, *args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_page_decorations(num_pages)
            pdfcanvas.Canvas.showPage(self)
        pdfcanvas.Canvas.save(self)

    def _draw_page_decorations(self, page_count):
        self.saveState()
        # Top accent bar
        self.setFillColor(DARK_BLUE)
        self.rect(0, H - 8*mm, W, 8*mm, fill=1, stroke=0)

        # Bottom footer bar
        self.setFillColor(colors.HexColor("#f5f5f5"))
        self.rect(0, 0, W, 12*mm, fill=1, stroke=0)
        self.setStrokeColor(MED_GREY)
        self.setLineWidth(0.5)
        self.line(0, 12*mm, W, 12*mm)

        # Footer text left
        self.setFont("Helvetica", 7)
        self.setFillColor(DARK_GREY)
        self.drawString(2*cm, 4.5*mm,
            "Self-Healing Infrastructure  ·  ElevateLabs DevOps Internship 2026  ·  Himanshu Gohil")

        # Footer page number right
        page_num = self._pageNumber
        self.drawRightString(W - 2*cm, 4.5*mm, f"Page {page_num} of {page_count}")

        self.restoreState()


def build_pdf():
    doc = SimpleDocTemplate(
        OUTPUT,
        pagesize=A4,
        leftMargin=2.0*cm,
        rightMargin=2.0*cm,
        topMargin=2.2*cm,
        bottomMargin=2.0*cm,
        title="Self-Healing Infrastructure — Internship Report",
        author="Himanshu Gohil",
        subject="ElevateLabs DevOps Internship 2026",
    )

    # ── Styles ────────────────────────────────────────────────────────────────
    TITLE = ParagraphStyle("Title", fontName="Helvetica-Bold", fontSize=18,
        textColor=WHITE, alignment=TA_CENTER, spaceAfter=4, leading=22)
    SUBTITLE = ParagraphStyle("Subtitle", fontName="Helvetica", fontSize=9.5,
        textColor=colors.HexColor("#bbdefb"), alignment=TA_CENTER, spaceAfter=2, leading=13)
    META = ParagraphStyle("Meta", fontName="Helvetica-Oblique", fontSize=8.5,
        textColor=colors.HexColor("#90caf9"), alignment=TA_CENTER, spaceAfter=0, leading=12)
    SECTION = ParagraphStyle("Section", fontName="Helvetica-Bold", fontSize=11,
        textColor=DARK_BLUE, spaceBefore=10, spaceAfter=4, leading=15)
    BODY = ParagraphStyle("Body", fontName="Helvetica", fontSize=9,
        textColor=TEXT_DARK, leading=13, spaceAfter=5, alignment=TA_JUSTIFY)
    STEP_LABEL = ParagraphStyle("StepLabel", fontName="Helvetica-Bold", fontSize=9,
        textColor=ACCENT_BLUE, leading=12, spaceAfter=2)
    STEP_BODY = ParagraphStyle("StepBody", fontName="Helvetica", fontSize=8.5,
        textColor=TEXT_MED, leading=12, spaceAfter=5, leftIndent=12, alignment=TA_JUSTIFY)
    CALLOUT = ParagraphStyle("Callout", fontName="Helvetica-Bold", fontSize=9,
        textColor=GREEN, leading=12, spaceAfter=3, alignment=TA_CENTER)
    TH = ParagraphStyle("TH", fontName="Helvetica-Bold", fontSize=8,
        textColor=WHITE, leading=11)
    TD = ParagraphStyle("TD", fontName="Helvetica", fontSize=8,
        textColor=TEXT_DARK, leading=11)
    FOOTER_S = ParagraphStyle("FooterS", fontName="Helvetica", fontSize=7.5,
        textColor=DARK_GREY, alignment=TA_CENTER)

    def hr(color=MED_GREY, thickness=0.5):
        return HRFlowable(width="100%", thickness=thickness, color=color,
                          spaceAfter=5, spaceBefore=2)

    def section(text):
        return [
            Paragraph(text, SECTION),
            hr(ACCENT_BLUE, 0.8),
        ]

    story = []

    # ── COVER BANNER ──────────────────────────────────────────────────────────
    banner_data = [[
        Paragraph("Self-Healing Infrastructure", TITLE),
        Paragraph("with Prometheus · Alertmanager · Grafana · Ansible · Python · Docker", SUBTITLE),
        Paragraph("Himanshu Gohil  |  ElevateLabs DevOps Internship  |  November 2026", META),
    ]]
    bw = W - 4*cm
    banner = Table(banner_data, colWidths=[bw])
    banner.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,-1), DARK_BLUE),
        ("TOPPADDING",    (0,0), (-1,-1), 16),
        ("BOTTOMPADDING", (0,0), (-1,-1), 16),
        ("LEFTPADDING",   (0,0), (-1,-1), 16),
        ("RIGHTPADDING",  (0,0), (-1,-1), 16),
    ]))
    story.append(banner)
    story.append(Spacer(1, 0.4*cm))

    # ── KEY METRICS ROW ───────────────────────────────────────────────────────
    metrics = [
        [Paragraph("7 Services", ParagraphStyle("m",fontName="Helvetica-Bold",fontSize=12,
                   textColor=DARK_BLUE,alignment=TA_CENTER)),
         Paragraph("43 Files", ParagraphStyle("m",fontName="Helvetica-Bold",fontSize=12,
                   textColor=DARK_BLUE,alignment=TA_CENTER)),
         Paragraph("31 Tests", ParagraphStyle("m",fontName="Helvetica-Bold",fontSize=12,
                   textColor=DARK_BLUE,alignment=TA_CENTER)),
         Paragraph("~90s Recovery", ParagraphStyle("m",fontName="Helvetica-Bold",fontSize=12,
                   textColor=GREEN,alignment=TA_CENTER))],
        [Paragraph("Docker services", ParagraphStyle("ms",fontName="Helvetica",fontSize=7.5,
                   textColor=DARK_GREY,alignment=TA_CENTER)),
         Paragraph("committed to GitHub", ParagraphStyle("ms",fontName="Helvetica",fontSize=7.5,
                   textColor=DARK_GREY,alignment=TA_CENTER)),
         Paragraph("all passing", ParagraphStyle("ms",fontName="Helvetica",fontSize=7.5,
                   textColor=DARK_GREY,alignment=TA_CENTER)),
         Paragraph("end-to-end latency", ParagraphStyle("ms",fontName="Helvetica",fontSize=7.5,
                   textColor=DARK_GREY,alignment=TA_CENTER))],
    ]
    mw = (W - 4*cm) / 4
    mt = Table(metrics, colWidths=[mw]*4)
    mt.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,-1), LIGHT_BLUE),
        ("GRID",          (0,0), (-1,-1), 0.4, colors.HexColor("#c5cae9")),
        ("TOPPADDING",    (0,0), (-1,-1), 7),
        ("BOTTOMPADDING", (0,0), (-1,-1), 7),
        ("VALIGN",        (0,0), (-1,-1), "MIDDLE"),
    ]))
    story.append(mt)
    story.append(Spacer(1, 0.3*cm))

    # ── 1. INTRODUCTION ───────────────────────────────────────────────────────
    story.extend(section("1. Introduction"))
    story.append(Paragraph(
        "Modern infrastructure demands high availability and rapid incident response. As systems scale, "
        "manual intervention during failures becomes a bottleneck — slow, error-prone, and unsustainable "
        "at scale. Site Reliability Engineering (SRE) addresses this through automation: encoding known "
        "recovery procedures so they execute without human action.",
        BODY))
    story.append(Paragraph(
        "This project was undertaken as part of the <b>ElevateLabs DevOps Internship</b> to build a "
        "complete self-healing infrastructure system from scratch. Prometheus detects NGINX container "
        "failures, Alertmanager routes the alert to a custom Python webhook service, which triggers an "
        "Ansible playbook to restart the container — all running locally in Docker Compose with zero "
        "cloud spend.",
        BODY))

    # ── 2. ABSTRACT ───────────────────────────────────────────────────────────
    story.extend(section("2. Abstract"))
    story.append(Paragraph(
        "The system monitors a containerised NGINX application using Prometheus and the Blackbox "
        "Exporter (<i>probe_success</i> metric). When NGINX is unavailable for 30 seconds, Prometheus "
        "fires an <i>NGINXDown</i> alert. Alertmanager routes it to a FastAPI webhook service that "
        "authenticates the request via HMAC constant-time bearer token comparison, validates the alert "
        "name against a fixed allowlist, enforces a 300-second cooldown, and executes an Ansible "
        "playbook via <font face='Courier' size='8'>subprocess</font> in list form (no "
        "<font face='Courier' size='8'>shell=True</font>). The playbook restarts the NGINX Docker "
        "container, waits for startup, and verifies HTTP health with retries. Recovery metrics are "
        "exposed to Prometheus and visualised in a 12-panel Grafana dashboard.",
        BODY))
    story.append(Paragraph(
        "<b>Measured performance:</b> Ansible playbook execution time: <b>21.2 seconds</b>. "
        "Total wall time from container stop to HTTP health confirmation: <b>~90 seconds</b>.",
        CALLOUT))

    # ── 3. TOOLS USED ─────────────────────────────────────────────────────────
    story.extend(section("3. Tools and Technologies"))

    tools_data = [
        [Paragraph("Tool", TH), Paragraph("Version", TH), Paragraph("Purpose", TH)],
        ["Docker + Docker Compose", "28.1.1 / v2.35.1", "Container runtime and service orchestration"],
        ["NGINX",                   "1.25.3-alpine",    "Monitored web app with /health endpoint"],
        ["Prometheus",              "v2.48.1",           "Metrics collection and alert evaluation"],
        ["Blackbox Exporter",       "v0.24.0",           "External HTTP availability probing"],
        ["Node Exporter",           "v1.7.0",            "Host CPU, memory, disk metrics"],
        ["Alertmanager",            "v0.26.0",           "Alert routing, grouping, webhook delivery"],
        ["Grafana",                 "10.2.3",            "12-panel infrastructure health dashboard"],
        ["Python / FastAPI",        "3.11.7 / 0.104.1", "Recovery webhook: auth, allowlist, cooldown"],
        ["Pydantic",                "v2.5.0",            "Alertmanager payload schema validation"],
        ["Ansible",                 "8.7.0",             "NGINX container restart automation"],
        ["pytest",                  "8.3.5",             "31 unit and integration tests (all passing)"],
        ["Ubuntu / WSL2",           "20.04",             "Host operating environment"],
    ]

    # Convert plain string rows to Paragraph
    formatted = []
    for i, row in enumerate(tools_data):
        if i == 0:
            formatted.append(row)
        else:
            formatted.append([
                Paragraph(row[0], TD),
                Paragraph(row[1], TD),
                Paragraph(row[2], TD),
            ])

    cw = [(W-4*cm)*f for f in (0.28, 0.20, 0.52)]
    tt = Table(formatted, colWidths=cw)
    tt.setStyle(TableStyle([
        ("BACKGROUND",     (0,0), (-1,0),  DARK_BLUE),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [WHITE, LIGHT_GREY]),
        ("GRID",           (0,0), (-1,-1), 0.3, MED_GREY),
        ("LEFTPADDING",    (0,0), (-1,-1), 6),
        ("RIGHTPADDING",   (0,0), (-1,-1), 6),
        ("TOPPADDING",     (0,0), (-1,-1), 4),
        ("BOTTOMPADDING",  (0,0), (-1,-1), 4),
        ("VALIGN",         (0,0), (-1,-1), "MIDDLE"),
        ("FONTSIZE",       (0,0), (-1,-1), 8),
    ]))
    story.append(tt)

    # ── PAGE BREAK ────────────────────────────────────────────────────────────
    story.append(PageBreak())

    # ── 4. STEPS ──────────────────────────────────────────────────────────────
    story.extend(section("4. Steps Involved in Building the Project"))

    steps = [
        ("Step 1 — Architecture Design",
         "Designed the end-to-end pipeline from failure detection to automated recovery. Selected "
         "Blackbox Exporter for HTTP probing over NGINX stub_status — more accurate for external "
         "availability alerting. Defined security model: bearer token auth, subprocess list form "
         "(prevents shell injection), fixed playbook allowlist (prevents path traversal)."),
        ("Step 2 — NGINX Application",
         "Built a custom Docker image (nginx:1.25.3-alpine) with a /health endpoint returning HTTP 200, "
         "gzip compression, security headers (X-Frame-Options, X-Content-Type-Options, CSP), and an "
         "infrastructure status page with auto-refresh."),
        ("Step 3 — Prometheus Configuration",
         "Five scrape jobs: prometheus, nginx (Blackbox Exporter relabelling with target rewriting), "
         "blackbox, node-exporter, recovery-webhook. Alert rules: NGINXDown (30s critical), "
         "HighCPUUsage (90%, 2m), HighMemoryUsage (90%, 2m), HighDiskUsage (85%, 5m), "
         "TargetUnavailable (1m). Scrape intervals: 15s global / 5s for NGINX."),
        ("Step 4 — Alertmanager Routing",
         "NGINXDown routed to the Python recovery webhook with 5s group_wait, 5m repeat_interval, "
         "and Authorization: Bearer header injection. All other alerts go to a no-op default receiver. "
         "Inhibit rules suppress warning alerts when a critical alert is active on the same instance."),
        ("Step 5 — Python Recovery Webhook",
         "FastAPI service with five modules: config.py (env-var settings via Pydantic BaseSettings), "
         "models.py (Pydantic v2 schema for Alertmanager payload), security.py (HMAC constant-time "
         "bearer token auth), recovery.py (cooldown enforcement, allowlist checking, bounded deque "
         "history, Ansible subprocess execution), app.py (/health, /metrics, /webhook, "
         "/recovery/history endpoints). Prometheus counters and histograms track outcomes."),
        ("Step 6 — Ansible Automation",
         "Playbook restart_nginx.yml runs on localhost (ansible_connection=local). Tasks: verify Docker "
         "access → inspect container state → docker restart → 10s pause → verify Running==true → HTTP "
         "health check via uri module with 5 retries. Reports SUCCESSFUL or PARTIAL outcome."),
        ("Step 7 — Grafana Dashboard",
         "12-panel dashboard provisioned automatically via JSON model: NGINX availability stat (green/"
         "red), CPU/memory/disk gauges, NGINX response time timeseries, recovery actions bar chart, "
         "Prometheus target health table, alert state panel. All panels query real metrics."),
        ("Step 8 — Docker Compose Integration",
         "Seven services: nginx, prometheus, alertmanager, grafana, node-exporter, blackbox-exporter, "
         "recovery-webhook. Two bridge networks (shi-monitoring, shi-app). Three named volumes. All "
         "services have health checks, restart:unless-stopped, resource limits (mem_limit, cpus), "
         "and 127.0.0.1 port bindings (loopback-only)."),
        ("Step 9 — Automated Testing",
         "31 pytest tests across three files. test_webhook.py: model validation, Ansible subprocess "
         "triggering, failure handling. test_security.py: 7 auth cases (missing header, wrong scheme, "
         "wrong token, valid token, constant-time comparison). test_recovery.py: cooldown, duplicate "
         "prevention, allowlist rejection, subprocess list verification, 4 live integration tests. "
         "All 31 passed."),
        ("Step 10 — Operational Scripts and Docs",
         "Shell scripts: start.sh (stack startup with health-check polling), stop.sh, status.sh "
         "(service and URL health display), test-failure.sh (simulates container kill), restore.sh. "
         "Makefile with 15 targets. Documentation: README.md (468 lines), architecture.md, "
         "implementation.md, troubleshooting.md, demo-guide.md, submission-checklist.md."),
    ]

    for label, text in steps:
        # Step header with left accent bar
        label_data = [[Paragraph(label, STEP_LABEL)]]
        lt = Table(label_data, colWidths=[W-4*cm])
        lt.setStyle(TableStyle([
            ("BACKGROUND",   (0,0), (-1,-1), LIGHT_BLUE),
            ("LEFTPADDING",  (0,0), (-1,-1), 8),
            ("RIGHTPADDING", (0,0), (-1,-1), 8),
            ("TOPPADDING",   (0,0), (-1,-1), 4),
            ("BOTTOMPADDING",(0,0), (-1,-1), 4),
            ("LINEAFTER",    (0,0), (0,-1),  3, ACCENT_BLUE),
        ]))
        story.append(KeepTogether([
            lt,
            Paragraph(text, STEP_BODY),
            Spacer(1, 2),
        ]))

    # ── 5. TESTING RESULTS ────────────────────────────────────────────────────
    story.extend(section("5. Testing Results"))

    test_data = [
        [Paragraph("Test File", TH), Paragraph("Test Cases", TH),
         Paragraph("Coverage", TH), Paragraph("Result", TH)],
        ["test_webhook.py",  "12 tests", "Model validation, Ansible trigger, error handling",
         "✓ All passed"],
        ["test_security.py", "7 tests",  "Bearer auth, wrong scheme, missing header, timing",
         "✓ All passed"],
        ["test_recovery.py", "12 tests", "Cooldown, allowlist, subprocess form, 4 live integration",
         "✓ All passed"],
    ]
    formatted_test = []
    for i, row in enumerate(test_data):
        if i == 0:
            formatted_test.append(row)
        else:
            formatted_test.append([
                Paragraph(row[0], ParagraphStyle("tc", fontName="Courier", fontSize=7.5,
                          textColor=TEXT_DARK, leading=11)),
                Paragraph(row[1], TD),
                Paragraph(row[2], TD),
                Paragraph(row[3], ParagraphStyle("tr", fontName="Helvetica-Bold", fontSize=8,
                          textColor=GREEN, leading=11)),
            ])

    tw = [(W-4*cm)*f for f in (0.22, 0.12, 0.47, 0.19)]
    test_table = Table(formatted_test, colWidths=tw)
    test_table.setStyle(TableStyle([
        ("BACKGROUND",     (0,0), (-1,0),  DARK_BLUE),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [WHITE, LIGHT_GREY]),
        ("GRID",           (0,0), (-1,-1), 0.3, MED_GREY),
        ("LEFTPADDING",    (0,0), (-1,-1), 6),
        ("RIGHTPADDING",   (0,0), (-1,-1), 6),
        ("TOPPADDING",     (0,0), (-1,-1), 4),
        ("BOTTOMPADDING",  (0,0), (-1,-1), 4),
        ("VALIGN",         (0,0), (-1,-1), "MIDDLE"),
    ]))
    story.append(test_table)
    story.append(Spacer(1, 0.2*cm))
    story.append(Paragraph(
        "Total: <b>31 / 31 tests passing</b>. Security-critical behaviors explicitly verified: "
        "no shell=True in subprocess calls, no arbitrary playbook path acceptance, "
        "constant-time token comparison, 300s cooldown enforcement.",
        BODY))

    # ── 6. CONCLUSION ─────────────────────────────────────────────────────────
    story.extend(section("6. Conclusion"))
    story.append(Paragraph(
        "This project successfully demonstrates the core SRE principle of reducing toil through "
        "automation. The implemented system detects NGINX failures within 45 seconds and executes "
        "recovery without human intervention. Verified end-to-end: Ansible completed playbook "
        "execution in <b>21.2 seconds</b>; total latency from container stop to HTTP health "
        "confirmation was under <b>95 seconds</b>.",
        BODY))
    story.append(Paragraph(
        "The project provided hands-on experience with the complete observability and automation stack "
        "used by production DevOps and SRE teams: Prometheus for metrics and alerting, Alertmanager "
        "for intelligent routing, Grafana for visualisation, Python/FastAPI for custom automation "
        "services, and Ansible for infrastructure management. The architecture is extensible — adding "
        "new services requires only an alert rule entry and a corresponding Ansible playbook, with no "
        "changes to the webhook service itself.",
        BODY))
    story.append(Paragraph(
        "The internship deepened practical understanding of how monitoring, alerting, containerisation, "
        "and infrastructure automation work together to build reliable, self-maintaining systems — the "
        "foundation of modern DevOps and SRE practice.",
        BODY))

    # ── GITHUB & SIGN-OFF ─────────────────────────────────────────────────────
    story.append(Spacer(1, 0.4*cm))
    story.append(hr(ACCENT_BLUE, 1.0))

    signoff_data = [[
        Paragraph(
            "<b>GitHub Repository</b><br/>"
            "<font color='#1565c0'>https://github.com/himanshugohil18/self-healing-infrastructure</font>",
            ParagraphStyle("gh", fontName="Helvetica", fontSize=8.5, textColor=TEXT_DARK,
                          leading=13, alignment=TA_LEFT)),
        Paragraph(
            "<b>Himanshu Gohil</b><br/>"
            "ElevateLabs DevOps Internship<br/>"
            "November 2026",
            ParagraphStyle("so", fontName="Helvetica", fontSize=8.5, textColor=TEXT_DARK,
                          leading=13, alignment=TA_RIGHT)),
    ]]
    so_table = Table(signoff_data, colWidths=[(W-4*cm)*0.6, (W-4*cm)*0.4])
    so_table.setStyle(TableStyle([
        ("LEFTPADDING",   (0,0), (-1,-1), 0),
        ("RIGHTPADDING",  (0,0), (-1,-1), 0),
        ("TOPPADDING",    (0,0), (-1,-1), 6),
        ("BOTTOMPADDING", (0,0), (-1,-1), 6),
        ("VALIGN",        (0,0), (-1,-1), "TOP"),
    ]))
    story.append(so_table)

    doc.build(story, canvasmaker=ReportCanvas)
    print(f"✓ PDF generated: {OUTPUT}")
    size = os.path.getsize(OUTPUT)
    print(f"✓ File size: {size:,} bytes ({size/1024:.1f} KB)")


if __name__ == "__main__":
    build_pdf()
