#!/usr/bin/env python3
"""
Generate internship-report.pdf from report content using reportlab.
Produces a professional, max-2-page A4 PDF.
"""
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, KeepTogether
)
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
import os

OUTPUT = os.path.join(os.path.dirname(__file__), "internship-report.pdf")

# ── Page layout ──────────────────────────────────────────────────────────────
doc = SimpleDocTemplate(
    OUTPUT,
    pagesize=A4,
    leftMargin=2.0 * cm,
    rightMargin=2.0 * cm,
    topMargin=1.8 * cm,
    bottomMargin=1.8 * cm,
    title="Self-Healing Infrastructure — Internship Report",
    author="Himanshu Gohil",
    subject="ElevateLabs DevOps Internship 2026",
)

W, H = A4

# ── Colour palette ────────────────────────────────────────────────────────────
DARK_BLUE   = colors.HexColor("#1a237e")
MID_BLUE    = colors.HexColor("#283593")
ACCENT_BLUE = colors.HexColor("#1565c0")
LIGHT_GREY  = colors.HexColor("#f5f5f5")
MED_GREY    = colors.HexColor("#e0e0e0")
TEXT_DARK   = colors.HexColor("#212121")
TEXT_MED    = colors.HexColor("#424242")
WHITE       = colors.white

# ── Styles ───────────────────────────────────────────────────────────────────
base = getSampleStyleSheet()

TITLE = ParagraphStyle(
    "Title",
    fontName="Helvetica-Bold",
    fontSize=14,
    textColor=WHITE,
    alignment=TA_CENTER,
    spaceAfter=2,
    leading=18,
)
SUBTITLE = ParagraphStyle(
    "Subtitle",
    fontName="Helvetica",
    fontSize=9,
    textColor=colors.HexColor("#bbdefb"),
    alignment=TA_CENTER,
    spaceAfter=1,
    leading=12,
)
SECTION = ParagraphStyle(
    "Section",
    fontName="Helvetica-Bold",
    fontSize=10,
    textColor=DARK_BLUE,
    spaceBefore=8,
    spaceAfter=3,
    leading=14,
    borderPad=0,
)
BODY = ParagraphStyle(
    "Body",
    fontName="Helvetica",
    fontSize=8.5,
    textColor=TEXT_DARK,
    leading=12,
    spaceAfter=4,
    alignment=TA_JUSTIFY,
)
STEP_LABEL = ParagraphStyle(
    "StepLabel",
    fontName="Helvetica-Bold",
    fontSize=8.5,
    textColor=ACCENT_BLUE,
    leading=12,
    spaceAfter=1,
)
STEP_BODY = ParagraphStyle(
    "StepBody",
    fontName="Helvetica",
    fontSize=8.0,
    textColor=TEXT_MED,
    leading=11,
    spaceAfter=3,
    leftIndent=10,
    alignment=TA_JUSTIFY,
)
FOOTER = ParagraphStyle(
    "Footer",
    fontName="Helvetica",
    fontSize=7,
    textColor=colors.HexColor("#9e9e9e"),
    alignment=TA_CENTER,
)

# ── Helper ────────────────────────────────────────────────────────────────────
def hr():
    return HRFlowable(width="100%", thickness=0.5, color=MED_GREY, spaceAfter=4, spaceBefore=2)

def section_heading(text):
    return Paragraph(text, SECTION)

# ── Content ───────────────────────────────────────────────────────────────────
story = []

# ── HEADER BANNER ─────────────────────────────────────────────────────────────
header_data = [[
    Paragraph("Self-Healing Infrastructure", TITLE),
    Paragraph(
        "with Prometheus · Alertmanager · Grafana · Ansible · Python · Docker",
        SUBTITLE,
    ),
    Paragraph("Himanshu Gohil  |  ElevateLabs DevOps Internship  |  November 2026", SUBTITLE),
]]
header_table = Table(header_data, colWidths=[W - 4 * cm])
header_table.setStyle(TableStyle([
    ("BACKGROUND",  (0, 0), (-1, -1), DARK_BLUE),
    ("TOPPADDING",  (0, 0), (-1, -1), 10),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ("LEFTPADDING",  (0, 0), (-1, -1), 12),
    ("RIGHTPADDING", (0, 0), (-1, -1), 12),
    ("ROUNDEDCORNERS", (0, 0), (-1, -1), 3),
]))
story.append(header_table)
story.append(Spacer(1, 0.3 * cm))

# ── 1. INTRODUCTION ───────────────────────────────────────────────────────────
story.append(section_heading("1. Introduction"))
story.append(hr())
story.append(Paragraph(
    "Modern infrastructure demands high availability and rapid incident response. As systems scale, "
    "manual intervention during failures becomes a bottleneck — slow, error-prone, and unsustainable. "
    "Site Reliability Engineering (SRE) addresses this by encoding recovery procedures so they execute "
    "automatically when a known failure pattern is detected.",
    BODY,
))
story.append(Paragraph(
    "This project was undertaken as part of the ElevateLabs DevOps Internship to build a complete "
    "self-healing infrastructure system: Prometheus detects NGINX container failures, Alertmanager routes "
    "the alert to a Python webhook service, which triggers Ansible automation to restart the container — "
    "all running locally inside Docker Compose, with no cloud spend.",
    BODY,
))

# ── 2. ABSTRACT ───────────────────────────────────────────────────────────────
story.append(section_heading("2. Abstract"))
story.append(hr())
story.append(Paragraph(
    "The system monitors a containerised NGINX application using Prometheus and the Blackbox Exporter. "
    "When NGINX is unavailable for 30 seconds, Prometheus fires an <i>NGINXDown</i> alert. Alertmanager "
    "routes it to a FastAPI Python webhook service that authenticates the request (bearer token, HMAC "
    "constant-time comparison), checks the alert name against a fixed allowlist, enforces a 300-second "
    "cooldown, and executes an Ansible playbook via subprocess (no shell=True). The playbook runs "
    "<font face='Courier' size='8'>docker restart nginx</font>, waits for startup, and verifies HTTP "
    "health. Recovery metrics are exposed to Prometheus and visualised in a 12-panel Grafana dashboard. "
    "End-to-end detection-to-recovery latency observed in testing: <b>21.2 seconds</b> for Ansible "
    "execution; total wall time from container stop to healthy response: approximately 90 seconds.",
    BODY,
))

# ── 3. TOOLS USED ─────────────────────────────────────────────────────────────
story.append(section_heading("3. Tools Used"))
story.append(hr())

tools = [
    ["Tool", "Version", "Role"],
    ["Docker + Docker Compose", "28.1.1 / v2.35.1", "Container runtime and service orchestration"],
    ["NGINX",                   "1.25.3-alpine",    "Monitored web application with /health endpoint"],
    ["Prometheus",              "v2.48.1",           "Metrics collection and alert rule evaluation"],
    ["Blackbox Exporter",       "v0.24.0",           "External HTTP availability probing"],
    ["Node Exporter",           "v1.7.0",            "Host CPU, memory, and disk metrics"],
    ["Alertmanager",            "v0.26.0",           "Alert routing, grouping, and webhook delivery"],
    ["Grafana",                 "10.2.3",            "12-panel infrastructure health dashboard"],
    ["Python / FastAPI",        "3.11.7 / 0.104.1", "Recovery webhook with auth, allowlist, cooldown"],
    ["Ansible",                 "8.7.0",             "NGINX container restart automation playbook"],
    ["pytest",                  "8.3.5",             "31 unit and integration tests"],
    ["Ubuntu / WSL2",           "20.04",             "Host operating environment"],
]

col_w = [(W - 4 * cm) * f for f in (0.30, 0.22, 0.48)]
t = Table(tools, colWidths=col_w)
t.setStyle(TableStyle([
    ("BACKGROUND",   (0, 0), (-1, 0),  DARK_BLUE),
    ("TEXTCOLOR",    (0, 0), (-1, 0),  WHITE),
    ("FONTNAME",     (0, 0), (-1, 0),  "Helvetica-Bold"),
    ("FONTSIZE",     (0, 0), (-1, -1), 7.5),
    ("BACKGROUND",   (0, 1), (-1, -1), LIGHT_GREY),
    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT_GREY]),
    ("GRID",         (0, 0), (-1, -1), 0.3, MED_GREY),
    ("LEFTPADDING",  (0, 0), (-1, -1), 5),
    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ("TOPPADDING",   (0, 0), (-1, -1), 3),
    ("BOTTOMPADDING",(0, 0), (-1, -1), 3),
    ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
]))
story.append(t)

# ── 4. STEPS ──────────────────────────────────────────────────────────────────
story.append(section_heading("4. Steps Involved in Building the Project"))
story.append(hr())

steps = [
    ("Step 1: Architecture Design",
     "Designed the end-to-end workflow from failure detection through automated recovery. Selected "
     "Blackbox Exporter for HTTP probing (probe_success metric) over NGINX stub_status — more accurate "
     "for external availability alerting. Defined security boundaries: bearer token auth, subprocess "
     "list form (no shell injection risk), and a fixed playbook allowlist."),
    ("Step 2: NGINX Application",
     "Built a custom Docker image (nginx:1.25.3-alpine) with a /health endpoint returning HTTP 200, "
     "gzip compression, security headers (X-Frame-Options, X-Content-Type-Options), and a status page."),
    ("Step 3: Prometheus Configuration",
     "Five scrape jobs: prometheus, nginx (via Blackbox Exporter relabelling), blackbox, node-exporter, "
     "recovery-webhook. Alert rules: NGINXDown (30s duration, critical), HighCPUUsage (90%, 2m), "
     "HighMemoryUsage (90%, 2m), HighDiskUsage (85%, 5m), TargetUnavailable (1m)."),
    ("Step 4: Alertmanager Routing",
     "NGINXDown routed to recovery webhook with 5s group_wait, 5m repeat_interval, and "
     "Authorization: Bearer header. All other alerts go to a no-op default receiver. Inhibit rules "
     "suppress warning alerts when a critical is active on the same instance."),
    ("Step 5: Python Recovery Webhook",
     "FastAPI service with five modules: config.py (env-var settings), models.py (Pydantic v2 "
     "validation), security.py (HMAC constant-time auth), recovery.py (cooldown, allowlist, bounded "
     "history, Ansible subprocess), app.py (endpoints: /health, /metrics, /webhook, /recovery/history). "
     "Prometheus counters and histograms track recovery outcomes."),
    ("Step 6: Ansible Automation",
     "Playbook restart_nginx.yml runs on localhost (ansible_connection=local). Tasks: check Docker "
     "access, inspect container state, docker restart, 10s pause, verify Running==true, HTTP health "
     "check via uri module with 5 retries. Reports SUCCESSFUL/PARTIAL outcome."),
    ("Step 7: Grafana Dashboard",
     "12-panel dashboard provisioned automatically: NGINX status stat, CPU/memory/disk gauges, "
     "NGINX availability and response time timeseries, recovery actions over time, target health table. "
     "All panels query real Prometheus metrics — no synthetic data."),
    ("Step 8: Docker Compose Integration",
     "Seven services, two bridge networks (shi-monitoring, shi-app), three named volumes. All services "
     "have health checks, restart:unless-stopped, resource limits (mem_limit, cpus), and 127.0.0.1 "
     "port bindings (loopback-only for local security)."),
    ("Step 9: Automated Testing",
     "31 pytest tests across three files: model validation, auth (7 cases), allowlist, cooldown, "
     "duplicate prevention, timeout handling, subprocess list verification, and 4 live integration "
     "tests (health endpoint, 403 on missing/wrong auth, recovery history). All 31 passed."),
    ("Step 10: Scripts and Documentation",
     "Shell scripts (start.sh, stop.sh, status.sh, test-failure.sh, restore.sh) and a Makefile with "
     "15 targets. Documentation: README (468 lines), architecture.md, implementation.md, "
     "troubleshooting.md, demo-guide.md."),
]

for label, text in steps:
    story.append(KeepTogether([
        Paragraph(label, STEP_LABEL),
        Paragraph(text, STEP_BODY),
    ]))

# ── 5. CONCLUSION ─────────────────────────────────────────────────────────────
story.append(section_heading("5. Conclusion"))
story.append(hr())
story.append(Paragraph(
    "This project demonstrates the SRE principle of eliminating toil through automation. The implemented "
    "system detects NGINX failures within 45 seconds and executes recovery without human intervention. "
    "Verified end-to-end: Ansible completed recovery in 21.2 seconds; total latency from container stop "
    "to HTTP health confirmation was under 95 seconds.",
    BODY,
))
story.append(Paragraph(
    "The project provided hands-on experience with the complete observability and automation stack used "
    "by production DevOps and SRE teams. It is extensible — additional services can be monitored and "
    "their recovery automated by adding entries to the alert allowlist and writing new Ansible playbooks, "
    "with no changes required to the webhook service itself.",
    BODY,
))

# ── FOOTER ────────────────────────────────────────────────────────────────────
story.append(Spacer(1, 0.3 * cm))
story.append(HRFlowable(width="100%", thickness=0.5, color=ACCENT_BLUE, spaceAfter=4))
story.append(Paragraph(
    "Repository: ElevateLabs-Internship/self-healing-infrastructure  ·  "
    "ElevateLabs DevOps Engineering Internship, 2026",
    FOOTER,
))

# ── BUILD ─────────────────────────────────────────────────────────────────────
doc.build(story)
print(f"PDF generated: {OUTPUT}")

import os
size = os.path.getsize(OUTPUT)
print(f"File size: {size:,} bytes")
