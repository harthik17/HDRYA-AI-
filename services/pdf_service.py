import os
from datetime import datetime
from io import BytesIO
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ACCENT = colors.HexColor("#5B21B6")
ACCENT_LIGHT = colors.HexColor("#EDE9FE")
TEXT_DARK = colors.HexColor("#111827")
TEXT_MUTED = colors.HexColor("#4B5563")
BORDER = colors.HexColor("#D1D5DB")
ROW_ALT = colors.HexColor("#F9FAFB")


def _init_unicode_font():
    candidates = [
        ("SBUnicode", r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf"),
        ("SBUnicode", r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
    ]
    for fam, reg_path, bold_path in candidates:
        if os.path.isfile(reg_path):
            try:
                if fam not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont(fam, reg_path))
                    if os.path.isfile(bold_path):
                        pdfmetrics.registerFont(TTFont(f"{fam}-Bold", bold_path))
                        registerFontFamily(fam, normal=fam, bold=f"{fam}-Bold")
                    else:
                        registerFontFamily(fam, normal=fam, bold=fam)
                return fam
            except Exception:
                continue
    return "Helvetica"


PDF_FONT = _init_unicode_font()


def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "SBTitle",
            parent=base["Heading1"],
            fontName=PDF_FONT,
            fontSize=18,
            leading=22,
            textColor=ACCENT,
            spaceAfter=4,
        ),
        "meta": ParagraphStyle(
            "SBMeta",
            parent=base["Normal"],
            fontName=PDF_FONT,
            fontSize=9,
            leading=12,
            textColor=TEXT_MUTED,
            spaceAfter=10,
        ),
        "h2": ParagraphStyle(
            "SBH2",
            parent=base["Heading2"],
            fontName=PDF_FONT,
            fontSize=13,
            leading=17,
            textColor=TEXT_DARK,
            spaceBefore=12,
            spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "SBBody",
            parent=base["Normal"],
            fontName=PDF_FONT,
            fontSize=10,
            leading=14,
            textColor=TEXT_DARK,
            spaceAfter=6,
        ),
        "label": ParagraphStyle(
            "SBLabel",
            parent=base["Normal"],
            fontName=PDF_FONT,
            fontSize=9.5,
            leading=13,
            textColor=ACCENT,
            spaceBefore=6,
            spaceAfter=2,
        ),
        "cell": ParagraphStyle(
            "SBCell",
            parent=base["Normal"],
            fontName=PDF_FONT,
            fontSize=8.5,
            leading=11,
            textColor=TEXT_DARK,
        ),
        "cell_head": ParagraphStyle(
            "SBCellHead",
            parent=base["Normal"],
            fontName=PDF_FONT,
            fontSize=9,
            leading=12,
            textColor=colors.white,
        ),
    }


def _safe_para(text, style):
    cleaned = xml_escape(str(text or "")).replace("\r\n", "\n").replace("\n", "<br/>")
    return Paragraph(cleaned or "—", style)


def _add_multiline(story, text, style):
    lines = str(text or "").replace("\r\n", "\n").split("\n")
    for line in lines:
        stripped = line.strip()
        if not stripped:
            story.append(Spacer(1, 4))
            continue
        if stripped.startswith(("- ", "* ")):
            story.append(_safe_para("• " + stripped[2:].strip(), style))
        else:
            story.append(_safe_para(stripped, style))


def _render_doc(title, subtitle, builder_fn):
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=title,
    )
    st = _styles()
    story = [
        _safe_para("HṚDAYA AI", st["label"]),
        _safe_para(title, st["title"]),
        _safe_para(
            f"{subtitle} | Generated on {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}",
            st["meta"],
        ),
        HRFlowable(width="100%", thickness=1, color=ACCENT_LIGHT, spaceAfter=10),
    ]
    builder_fn(story, st)
    doc.build(story)
    buf.seek(0)
    return buf.getvalue()


def _styled_table(headers, rows, col_widths, st):
    data = [[_safe_para(f"<b>{xml_escape(h)}</b>", st["cell_head"]) for h in headers]]
    for row in rows:
        data.append([_safe_para(cell, st["cell"]) for cell in row])
    tbl = Table(data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), ACCENT),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return tbl


def build_assistant_pdf(user, session, messages, subject_name=""):
    subtitle = f"Student: {user.name}"
    if subject_name:
        subtitle += f" | Subject: {subject_name}"

    def build(story, st):
        if not messages:
            story.append(_safe_para("No messages recorded in this study chat yet.", st["body"]))
            return
        for msg in messages:
            speaker = "Student Question" if msg.role == "user" else "AI Tutor Explanation"
            stamp = msg.created_at.strftime("%Y-%m-%d %H:%M") if msg.created_at else ""
            story.append(_safe_para(f"<b>{speaker}</b> {f'({stamp})' if stamp else ''}", st["label"]))
            _add_multiline(story, msg.content, st["body"])
            story.append(Spacer(1, 6))

    return _render_doc(f"AI Study Assistant: {session.title}", subtitle, build)


def build_planner_pdf(user, view, target_date_str, tasks, timetable, subject_map):
    title = f"Smart Study Planner ({view.title()} Schedule)"
    subtitle = f"Student: {user.name} | Date: {target_date_str}"

    def build(story, st):
        if timetable and timetable.get("slots"):
            story.append(_safe_para(f"AI Timetable: {timetable.get('title', 'Study Schedule')}", st["h2"]))
            rows = []
            for slot in timetable["slots"]:
                rows.append(
                    [
                        slot.get("day") or slot.get("date") or "—",
                        slot.get("time") or "—",
                        slot.get("subject") or "—",
                        slot.get("topic") or slot.get("activity") or "—",
                        slot.get("priority") or "Medium",
                    ]
                )
            story.append(
                _styled_table(
                    ["Day", "Time", "Subject", "Study Focus", "Priority"],
                    rows,
                    [26 * mm, 28 * mm, 34 * mm, 64 * mm, 22 * mm],
                    st,
                )
            )
            story.append(Spacer(1, 10))

        story.append(_safe_para("Scheduled Tasks & Deadlines", st["h2"]))
        if not tasks:
            story.append(_safe_para("No tasks scheduled for this period.", st["body"]))
        else:
            rows = []
            for t in tasks:
                subj = subject_map.get(t.subject_id, "General")
                when = (t.scheduled_date or t.due_date)
                when_str = when.isoformat() if when else "Unscheduled"
                if t.start_time:
                    when_str += f" {t.start_time}"
                rows.append(
                    [
                        t.title,
                        subj,
                        (t.task_type or "study").title(),
                        t.priority or "Medium",
                        when_str,
                        "Done" if t.completed else "Pending",
                    ]
                )
            story.append(
                _styled_table(
                    ["Task", "Subject", "Type", "Priority", "Date / Time", "Status"],
                    rows,
                    [50 * mm, 28 * mm, 22 * mm, 20 * mm, 34 * mm, 20 * mm],
                    st,
                )
            )

    return _render_doc(title, subtitle, build)


def build_note_pdf(user, note, subject_name="", section="all"):
    subtitle = f"Student: {user.name} | Subject: {subject_name or 'General'}"

    def build(story, st):
        if section in ("all", "original"):
            story.append(_safe_para("Study Notes", st["h2"]))
            _add_multiline(story, note.content or "No content written yet.", st["body"])

        if section in ("all", "summary") and note.ai_summary:
            story.append(_safe_para("AI Summary", st["h2"]))
            _add_multiline(story, note.ai_summary, st["body"])

        if section in ("all", "summary") and note.ai_explanation:
            story.append(_safe_para("Simplified Explanation", st["h2"]))
            _add_multiline(story, note.ai_explanation, st["body"])

        if section in ("all", "summary", "revision") and note.key_points:
            story.append(_safe_para("Important Points & Definitions", st["h2"]))
            _add_multiline(story, note.key_points, st["body"])

        if section in ("all", "revision") and note.revision_points:
            story.append(_safe_para("Revision Material", st["h2"]))
            _add_multiline(story, note.revision_points, st["body"])

        if section in ("all", "flashcards"):
            import json

            try:
                cards = json.loads(note.flashcards_json or "[]")
            except (ValueError, TypeError):
                cards = []
            if cards:
                story.append(_safe_para("Revision Flashcards", st["h2"]))
                rows = [
                    [str(i), c.get("question", ""), c.get("answer", "")]
                    for i, c in enumerate(cards, 1)
                    if isinstance(c, dict)
                ]
                if rows:
                    story.append(
                        _styled_table(
                            ["#", "Question", "Answer"],
                            rows,
                            [12 * mm, 80 * mm, 82 * mm],
                            st,
                        )
                    )

    return _render_doc(f"Smart Notes: {note.title}", subtitle, build)


def build_focus_pdf(user, profile, sessions, weekly_focus, range_label, subject_map, task_map):
    subtitle = f"Student: {user.name} | Range: {range_label.title()}"

    def build(story, st):
        focus_only = [s for s in sessions if (s.session_type or "focus") == "focus"]
        total_mins = sum(int(s.minutes or 0) for s in focus_only)
        daily_goal = profile.daily_study_goal_mins if profile else 120
        story.append(_safe_para("Focus Summary", st["h2"]))
        story.append(
            _safe_para(
                f"Completed Focus Sessions: <b>{len(focus_only)}</b> | "
                f"Total Focus Time: <b>{total_mins} mins ({total_mins / 60:.1f} hrs)</b> | "
                f"Daily Goal: <b>{daily_goal} mins</b>",
                st["body"],
            )
        )

        if weekly_focus:
            story.append(_safe_para("Weekly Focus Breakdown", st["h2"]))
            rows = [[w["day"], w["date"], f"{w['minutes']} mins"] for w in weekly_focus]
            story.append(_styled_table(["Day", "Date", "Focus Time"], rows, [45 * mm, 65 * mm, 64 * mm], st))

        story.append(_safe_para("Session History", st["h2"]))
        if not sessions:
            story.append(_safe_para("No focus sessions recorded in this range.", st["body"]))
        else:
            rows = []
            for s in sessions:
                dt = s.created_at.strftime("%Y-%m-%d %H:%M") if s.created_at else "—"
                subj = subject_map.get(s.subject_id, "—")
                task = task_map.get(s.task_id, "—")
                rows.append(
                    [
                        dt,
                        (s.session_type or "focus").replace("_", " ").title(),
                        f"{s.minutes} mins",
                        subj,
                        task,
                    ]
                )
            story.append(
                _styled_table(
                    ["Timestamp", "Type", "Duration", "Subject", "Task"],
                    rows,
                    [38 * mm, 28 * mm, 24 * mm, 40 * mm, 44 * mm],
                    st,
                )
            )

    return _render_doc("Focus Timer Study Session Report", subtitle, build)


def build_resource_summary_pdf(user, resource, subject_name=""):
    subtitle = f"Student: {user.name} | Subject: {subject_name or resource.category or 'General'}"

    def build(story, st):
        story.append(_safe_para(f"Resource Type: {resource.kind} | Source: {resource.file_name or resource.url or 'Uploaded Material'}", st["body"]))
        story.append(_safe_para("AI Document Summary", st["h2"]))
        _add_multiline(story, resource.ai_summary or "No summary generated yet.", st["body"])

    return _render_doc(f"Resource Summary: {resource.title}", subtitle, build)


def build_career_pdf(user, plan):
    import json

    subtitle = f"Student: {user.name} | Target Role: {plan.target_role or 'General Tech & Analytical Roles'}"

    def _loads(raw):
        try:
            v = json.loads(raw or "[]")
            return v if isinstance(v, list) else []
        except (ValueError, TypeError):
            return []

    def build(story, st):
        paths = _loads(plan.career_paths_json)
        if paths:
            story.append(_safe_para("Recommended Career Paths", st["h2"]))
            rows = [[p.get("role", ""), p.get("fit", ""), p.get("reason", "")] for p in paths if isinstance(p, dict)]
            if rows:
                story.append(_styled_table(["Role", "Fit", "Rationale"], rows, [48 * mm, 24 * mm, 102 * mm], st))

        gaps = _loads(plan.skill_gaps_json)
        if gaps:
            story.append(_safe_para("Skill Assessment & Readiness", st["h2"]))
            rows = [[g.get("skill", ""), f"{g.get('readiness', 0)}%", g.get("action", "")] for g in gaps if isinstance(g, dict)]
            if rows:
                story.append(_styled_table(["Skill", "Readiness", "Improvement Plan"], rows, [48 * mm, 24 * mm, 102 * mm], st))

        roadmap = _loads(plan.roadmap_json)
        if roadmap:
            story.append(_safe_para("Step-by-Step Learning Roadmap", st["h2"]))
            for idx, step in enumerate(roadmap, 1):
                if isinstance(step, dict):
                    story.append(_safe_para(f"<b>Step {idx}: {xml_escape(str(step.get('title', '')))}</b>", st["label"]))
                    _add_multiline(story, step.get("detail", ""), st["body"])

        projects = _loads(plan.projects_json)
        if projects:
            story.append(_safe_para("Recommended Practical Projects", st["h2"]))
            for p in projects:
                if isinstance(p, dict):
                    story.append(_safe_para(f"• <b>{xml_escape(str(p.get('title', '')))}</b>: {xml_escape(str(p.get('description', '')))}", st["body"]))
                else:
                    story.append(_safe_para(f"• {xml_escape(str(p))}", st["body"]))

        certs = _loads(plan.certifications_json)
        if certs:
            story.append(_safe_para("Recommended Certifications", st["h2"]))
            for c in certs:
                if isinstance(c, dict):
                    story.append(_safe_para(f"• <b>{xml_escape(str(c.get('name', '')))}</b> ({xml_escape(str(c.get('provider', '')))})", st["body"]))
                else:
                    story.append(_safe_para(f"• {xml_escape(str(c))}", st["body"]))

        if plan.recommendations:
            story.append(_safe_para("Actionable Recommendations", st["h2"]))
            _add_multiline(story, plan.recommendations, st["body"])

        if plan.resume_feedback:
            story.append(_safe_para("Resume Guidance", st["h2"]))
            _add_multiline(story, plan.resume_feedback, st["body"])

        iqas = _loads(plan.interview_qa_json)
        if iqas:
            story.append(_safe_para("Interview Preparation (Technical & HR)", st["h2"]))
            rows = [
                [q.get("category", "General"), q.get("question", ""), q.get("tip", "")]
                for q in iqas
                if isinstance(q, dict)
            ]
            if rows:
                story.append(_styled_table(["Type", "Question", "Answer Guidance"], rows, [24 * mm, 68 * mm, 82 * mm], st))

    return _render_doc("Career Guidance & Preparation Plan", subtitle, build)
