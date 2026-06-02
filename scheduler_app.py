# ============================================================
#  מערכת שעות מורים — Streamlit App  (Hebrew School Scheduler)
#  כיתות ז׳–י״ב | 70+ מורים | אילוצים קשיחים ורכים
# ============================================================
#
#  התקנה והרצה מקומית:
#    pip install streamlit pandas ortools
#    streamlit run scheduler_app.py
#
#  פריסה ב-Streamlit Cloud (חינמי):
#    1. העלה קובץ זה ל-GitHub repository
#    2. היכנס ל- https://share.streamlit.io
#    3. חבר את ה-repo ולחץ Deploy
# ============================================================

import streamlit as st
import pandas as pd
import json
import copy
from datetime import datetime

# ── OR-Tools (אופציונלי — אם לא מותקן, מוצג לוח ידני) ──────
try:
    from ortools.sat.python import cp_model
    ORTOOLS_AVAILABLE = True
except ImportError:
    ORTOOLS_AVAILABLE = False

# ════════════════════════════════════════════════════════════
#  קונפיגורציה
# ════════════════════════════════════════════════════════════

st.set_page_config(
    page_title="מערכת שעות מורים",
    page_icon="🏫",
    layout="wide",
    initial_sidebar_state="expanded",
)

# RTL + Hebrew styling
st.markdown("""
<style>
  .stApp { direction: rtl; }
  [data-testid="stSidebar"] { direction: rtl; }
  h1, h2, h3, p, label, div { direction: rtl; text-align: right; }
  .stDataFrame { direction: rtl; }
  .block-container { padding-top: 1.5rem; }
  .stAlert { direction: rtl; }
  .metric-card {
    background: #f0f4ff;
    border-radius: 10px;
    padding: 1rem;
    text-align: center;
    border: 1px solid #dde3f5;
  }
  .section-title {
    font-size: 1.1rem;
    font-weight: 600;
    color: #1a1a2e;
    border-right: 4px solid #4a6cf7;
    padding-right: 10px;
    margin: 1rem 0 0.5rem 0;
  }
  .hard-badge {
    background: #fee2e2; color: #991b1b;
    padding: 2px 10px; border-radius: 12px;
    font-size: 0.75rem; font-weight: 600;
  }
  .soft-badge {
    background: #fef3c7; color: #92400e;
    padding: 2px 10px; border-radius: 12px;
    font-size: 0.75rem; font-weight: 600;
  }
  .free-badge {
    background: #d1fae5; color: #065f46;
    padding: 2px 10px; border-radius: 12px;
    font-size: 0.75rem; font-weight: 600;
  }
</style>
""", unsafe_allow_html=True)

# ════════════════════════════════════════════════════════════
#  קבועים
# ════════════════════════════════════════════════════════════

DAYS = ["ראשון", "שני", "שלישי", "רביעי", "חמישי", "שישי"]
PERIODS = [f"שיעור {i}" for i in range(1, 9)]  # שיעור 1 – שיעור 8
SUBJECTS = [
    "מתמטיקה", "עברית", "אנגלית", "היסטוריה", "מדעים", "פיזיקה",
    "כימיה", "ביולוגיה", "גיאוגרפיה", "ספורט", "אמנות", "מוזיקה",
    "אזרחות", "תנ\"ך", "ספרות", "מחשבים", "כלכלה", "פסיכולוגיה", "אחר"
]
GRADES = ["ז׳", "ח׳", "ט׳", "י׳", "י״א", "י״ב"]

ASSEMBLY_DAY = 2      # יום שלישי (0-indexed)
ASSEMBLY_PERIODS = [3, 4]  # שיעורים 4–5 (0-indexed)

CELL_COLORS = {
    "זמין":    "#d1fae5",
    "חסום":    "#fee2e2",
    "מועדף-לא": "#fef3c7",
    "אסיפה":  "#dbeafe",
    "חופש":   "#f3f4f6",
}

# ════════════════════════════════════════════════════════════
#  Session State — אחסון נתונים
# ════════════════════════════════════════════════════════════

def default_teachers():
    return [
        {"id": 1, "name": "דניאלה כהן",  "subject": "מתמטיקה", "grades": ["ז׳","ח׳"],
         "work_days": [0,1,2,3,4], "hard_blocked": [], "soft_prefer": []},
        {"id": 2, "name": "אבי לוי",     "subject": "עברית",    "grades": ["ט׳","י׳"],
         "work_days": [0,1,2,3,4], "hard_blocked": [], "soft_prefer": [[0,0],[1,0],[2,0],[3,0],[4,0]]},
        {"id": 3, "name": "מיכל ברק",    "subject": "אנגלית",   "grades": ["י׳","י״א"],
         "work_days": [0,1,2,3],   "hard_blocked": [[1,0],[1,1]], "soft_prefer": []},
        {"id": 4, "name": "יוסי מזרחי",  "subject": "היסטוריה", "grades": ["י״א","י״ב"],
         "work_days": [1,2,3,4,5], "hard_blocked": [], "soft_prefer": [[0,0],[1,0]]},
        {"id": 5, "name": "רחל שפיר",    "subject": "מדעים",    "grades": ["ז׳","ח׳","ט׳"],
         "work_days": [0,2,4],     "hard_blocked": [], "soft_prefer": []},
    ]

if "teachers" not in st.session_state:
    st.session_state.teachers = default_teachers()
if "next_id" not in st.session_state:
    st.session_state.next_id = 6
if "solved_schedule" not in st.session_state:
    st.session_state.solved_schedule = None
if "last_solved" not in st.session_state:
    st.session_state.last_solved = None


# ════════════════════════════════════════════════════════════
#  פונקציות עזר
# ════════════════════════════════════════════════════════════

def get_teacher(tid):
    return next((t for t in st.session_state.teachers if t["id"] == tid), None)

def is_hard_blocked(t, day, period):
    return [day, period] in t.get("hard_blocked", [])

def is_soft_prefer(t, day, period):
    return [day, period] in t.get("soft_prefer", [])

def is_assembly(day, period):
    return day == ASSEMBLY_DAY and period in ASSEMBLY_PERIODS

def slot_status(t, day, period):
    if is_assembly(day, period):
        return "אסיפה"
    if day not in t.get("work_days", []):
        return "חופש"
    if is_hard_blocked(t, day, period):
        return "חסום"
    if is_soft_prefer(t, day, period):
        return "מועדף-לא"
    return "זמין"

def count_free_slots(t):
    return sum(
        1 for d in t["work_days"]
        for p in range(len(PERIODS))
        if slot_status(t, d, p) == "זמין"
    )

def build_schedule_df(teacher):
    rows = []
    for p_idx, period in enumerate(PERIODS):
        row = {"שיעור": period}
        for d_idx, day in enumerate(DAYS):
            row[day] = slot_status(teacher, d_idx, p_idx)
        rows.append(row)
    return pd.DataFrame(rows).set_index("שיעור")

def color_cell(val):
    color = CELL_COLORS.get(val, "#ffffff")
    text_color = {
        "זמין": "#065f46", "חסום": "#991b1b",
        "מועדף-לא": "#92400e", "אסיפה": "#1e40af", "חופש": "#6b7280"
    }.get(val, "#000")
    return f"background-color: {color}; color: {text_color}; font-weight: 600; text-align: center;"

# ════════════════════════════════════════════════════════════
#  סולבר CP-SAT
# ════════════════════════════════════════════════════════════

def run_solver(teachers):
    if not ORTOOLS_AVAILABLE:
        return None, "❌ OR-Tools לא מותקן. הרץ: pip install ortools"

    model = cp_model.CpModel()
    n_t = len(teachers)
    n_d = len(DAYS)
    n_p = len(PERIODS)

    works = {}
    for ti in range(n_t):
        for d in range(n_d):
            for p in range(n_p):
                works[(ti, d, p)] = model.NewBoolVar(f"w_{ti}_{d}_{p}")

    soft_penalties = []

    for ti, t in enumerate(teachers):
        # אילוץ קשיח: ימי עבודה
        for d in range(n_d):
            if d not in t["work_days"]:
                for p in range(n_p):
                    model.Add(works[(ti, d, p)] == 0)

        # אילוץ קשיח גלובלי: אסיפה
        for p in ASSEMBLY_PERIODS:
            model.Add(works[(ti, ASSEMBLY_DAY, p)] == 0)

        # אילוצים קשיחים: משבצות חסומות
        for (bd, bp) in t.get("hard_blocked", []):
            if 0 <= bd < n_d and 0 <= bp < n_p:
                model.Add(works[(ti, bd, bp)] == 0)

        # אילוצים רכים: משבצות מועדפות
        for (sd, sp) in t.get("soft_prefer", []):
            if 0 <= sd < n_d and 0 <= sp < n_p:
                soft_penalties.append(works[(ti, sd, sp)])

    model.Minimize(sum(soft_penalties))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 20.0
    status = solver.Solve(model)

    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        result = {}
        for ti, t in enumerate(teachers):
            result[t["id"]] = {}
            for d in range(n_d):
                for p in range(n_p):
                    result[t["id"]][(d, p)] = solver.Value(works[(ti, d, p)])
        penalty = int(solver.ObjectiveValue())
        return result, f"✅ פתרון נמצא! ציון עונשין: {penalty} (ככל שנמוך יותר — טוב יותר)"
    else:
        return None, "❌ לא נמצא פתרון. בדוק אם יש אילוצים סותרים."


# ════════════════════════════════════════════════════════════
#  ממשק ראשי — Sidebar
# ════════════════════════════════════════════════════════════

with st.sidebar:
    st.title("🏫 מערכת שעות")
    st.caption("כיתות ז׳–י״ב | עד 70+ מורים")
    st.divider()

    teachers = st.session_state.teachers
    n = len(teachers)
    total_free = sum(count_free_slots(t) for t in teachers)
    hard_total = sum(len(t.get("hard_blocked", [])) for t in teachers)
    soft_total = sum(len(t.get("soft_prefer", [])) for t in teachers)

    col1, col2 = st.columns(2)
    col1.metric("מורים", n)
    col2.metric("משבצות פנויות", total_free)
    col1.metric("חסימות קשיחות", hard_total)
    col2.metric("העדפות רכות", soft_total)

    st.divider()
    page = st.radio("ניווט", [
        "📋 רשימת מורים",
        "➕ הוסף מורה",
        "⚙️ ערוך אילוצים",
        "📅 לוח שעות",
        "🔧 הרץ סולבר",
    ])

    st.divider()
    st.caption("אילוץ גלובלי קבוע:")
    st.markdown("🔵 **יום שלישי שיעורים 4–5**\nחסום לכל המורים (אסיפה)")

    if st.button("🗑️ אפס לדוגמה", use_container_width=True):
        st.session_state.teachers = default_teachers()
        st.session_state.next_id = 6
        st.session_state.solved_schedule = None
        st.rerun()

# ════════════════════════════════════════════════════════════
#  עמוד: רשימת מורים
# ════════════════════════════════════════════════════════════

if page == "📋 רשימת מורים":
    st.title("📋 רשימת מורים")
    st.caption(f"סך הכל {len(teachers)} מורים רשומים במערכת")

    if not teachers:
        st.info("אין מורים. עבור ל'הוסף מורה' כדי להתחיל.")
    else:
        search = st.text_input("🔍 חיפוש לפי שם או מקצוע", "")
        filtered = [t for t in teachers if search.lower() in t["name"].lower() or search.lower() in t["subject"].lower()] if search else teachers

        for t in filtered:
            with st.expander(f"👤 {t['name']} — {t['subject']}"):
                c1, c2, c3 = st.columns(3)
                c1.markdown(f"**ימי עבודה:** {', '.join(DAYS[d] for d in t['work_days'])}")
                c2.markdown(f"**כיתות:** {', '.join(t.get('grades', []))}")
                c3.markdown(f"**משבצות פנויות:** {count_free_slots(t)}")

                badges = ""
                if t.get("hard_blocked"):
                    badges += f'<span class="hard-badge">🔴 {len(t["hard_blocked"])} חסימות קשיחות</span> '
                if t.get("soft_prefer"):
                    badges += f'<span class="soft-badge">🟡 {len(t["soft_prefer"])} העדפות רכות</span> '
                if not t.get("hard_blocked") and not t.get("soft_prefer"):
                    badges = '<span class="free-badge">✅ ללא אילוצים מיוחדים</span>'
                st.markdown(badges, unsafe_allow_html=True)

                if st.button(f"🗑️ מחק {t['name']}", key=f"del_{t['id']}"):
                    st.session_state.teachers = [x for x in st.session_state.teachers if x["id"] != t["id"]]
                    st.rerun()

# ════════════════════════════════════════════════════════════
#  עמוד: הוסף מורה
# ════════════════════════════════════════════════════════════

elif page == "➕ הוסף מורה":
    st.title("➕ הוסף מורה חדש")

    with st.form("add_teacher_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        name = c1.text_input("שם מלא *", placeholder="לדוגמה: דוד ישראלי")
        subject = c2.selectbox("מקצוע *", SUBJECTS)

        grades = st.multiselect("כיתות מלמד/ת", GRADES, default=["ז׳", "ח׳"])

        st.markdown('<div class="section-title">ימי עבודה</div>', unsafe_allow_html=True)
        day_cols = st.columns(6)
        work_days = []
        for i, (col, day) in enumerate(zip(day_cols, DAYS)):
            if col.checkbox(day, value=(i < 5), key=f"new_day_{i}"):
                work_days.append(i)

        submitted = st.form_submit_button("✅ הוסף מורה", use_container_width=True)
        if submitted:
            if not name.strip():
                st.error("נא להזין שם מורה")
            elif not work_days:
                st.error("נא לבחור לפחות יום עבודה אחד")
            else:
                new_t = {
                    "id": st.session_state.next_id,
                    "name": name.strip(),
                    "subject": subject,
                    "grades": grades,
                    "work_days": work_days,
                    "hard_blocked": [],
                    "soft_prefer": [],
                }
                st.session_state.teachers.append(new_t)
                st.session_state.next_id += 1
                st.success(f"✅ {name} נוסף/ה בהצלחה!")
                st.rerun()

    st.divider()
    st.subheader("📥 ייבוא מרובה (JSON)")
    st.caption("הדבק רשימת מורים בפורמט JSON להוספה מהירה של מורים רבים")
    sample = json.dumps([
        {"name": "שם מורה", "subject": "מקצוע", "grades": ["ז׳"], "work_days": [0,1,2,3,4]}
    ], ensure_ascii=False, indent=2)
    st.code(sample, language="json")
    json_input = st.text_area("הכנס JSON כאן:", height=120)
    if st.button("📥 ייבא מורים"):
        try:
            imported = json.loads(json_input)
            added = 0
            for item in imported:
                if "name" in item and "subject" in item:
                    st.session_state.teachers.append({
                        "id": st.session_state.next_id,
                        "name": item["name"],
                        "subject": item.get("subject", "אחר"),
                        "grades": item.get("grades", []),
                        "work_days": item.get("work_days", [0,1,2,3,4]),
                        "hard_blocked": item.get("hard_blocked", []),
                        "soft_prefer": item.get("soft_prefer", []),
                    })
                    st.session_state.next_id += 1
                    added += 1
            st.success(f"✅ יובאו {added} מורים בהצלחה!")
            st.rerun()
        except Exception as e:
            st.error(f"שגיאה בפורמט JSON: {e}")

# ════════════════════════════════════════════════════════════
#  עמוד: ערוך אילוצים
# ════════════════════════════════════════════════════════════

elif page == "⚙️ ערוך אילוצים":
    st.title("⚙️ ערוך אילוצים")

    if not teachers:
        st.info("אין מורים. עבור ל'הוסף מורה' תחילה.")
    else:
        teacher_names = {t["name"]: t["id"] for t in teachers}
        selected_name = st.selectbox("בחר/י מורה:", list(teacher_names.keys()))
        tid = teacher_names[selected_name]
        t = get_teacher(tid)
        t_idx = next(i for i, x in enumerate(st.session_state.teachers) if x["id"] == tid)

        st.divider()

        # ── ימי עבודה ──────────────────────────────────────
        st.markdown('<div class="section-title">🔴 אילוץ קשיח — ימי עבודה</div>', unsafe_allow_html=True)
        day_cols = st.columns(6)
        new_work_days = []
        for i, (col, day) in enumerate(zip(day_cols, DAYS)):
            if col.checkbox(day, value=(i in t["work_days"]), key=f"wd_{tid}_{i}"):
                new_work_days.append(i)
        st.session_state.teachers[t_idx]["work_days"] = new_work_days

        # ── אילוצים קשיחים ─────────────────────────────────
        st.markdown('<div class="section-title">🔴 אילוצים קשיחים — משבצות חסומות</div>', unsafe_allow_html=True)
        st.caption("המורה לא יכול/ה לעבוד בשום אופן בזמנים אלו")

        hard_blocked = copy.deepcopy(t.get("hard_blocked", []))
        hard_data = {}
        for p_idx in range(len(PERIODS)):
            row = {}
            for d_idx in range(len(DAYS)):
                if is_assembly(d_idx, p_idx):
                    row[DAYS[d_idx]] = "אסיפה"
                else:
                    row[DAYS[d_idx]] = [d_idx, p_idx] in hard_blocked
            hard_data[PERIODS[p_idx]] = row

        hard_df = pd.DataFrame(hard_data).T
        hard_edited = st.data_editor(
            hard_df,
            use_container_width=True,
            key=f"hard_{tid}",
            disabled=[d for d in DAYS if any(
                is_assembly(DAYS.index(d), p) for p in range(len(PERIODS))
            )] if False else [],
            column_config={d: st.column_config.CheckboxColumn(d) for d in DAYS},
        )

        new_hard = []
        for p_idx, period in enumerate(PERIODS):
            for d_idx, day in enumerate(DAYS):
                val = hard_edited.loc[period, day]
                if val is True or val == True:
                    new_hard.append([d_idx, p_idx])
        st.session_state.teachers[t_idx]["hard_blocked"] = new_hard

        # ── אילוצים רכים ────────────────────────────────────
        st.markdown('<div class="section-title">🟡 אילוצים רכים — העדפות (הסולבר ינסה לכבד)</div>', unsafe_allow_html=True)
        st.caption("המורה מעדיף/ה לא לעבוד בזמנים אלו, אך אפשרי אם אין ברירה")

        soft_prefer = copy.deepcopy(t.get("soft_prefer", []))
        soft_data = {}
        for p_idx in range(len(PERIODS)):
            row = {}
            for d_idx in range(len(DAYS)):
                row[DAYS[d_idx]] = [d_idx, p_idx] in soft_prefer
            soft_data[PERIODS[p_idx]] = row

        soft_df = pd.DataFrame(soft_data).T
        soft_edited = st.data_editor(
            soft_df,
            use_container_width=True,
            key=f"soft_{tid}",
            column_config={d: st.column_config.CheckboxColumn(d) for d in DAYS},
        )

        new_soft = []
        for p_idx, period in enumerate(PERIODS):
            for d_idx, day in enumerate(DAYS):
                val = soft_edited.loc[period, day]
                if val is True or val == True:
                    new_soft.append([d_idx, p_idx])
        st.session_state.teachers[t_idx]["soft_prefer"] = new_soft

        st.divider()
        st.info(f"✅ שינויים נשמרים אוטומטית. {selected_name} — {count_free_slots(t)} משבצות פנויות.")

# ════════════════════════════════════════════════════════════
#  עמוד: לוח שעות
# ════════════════════════════════════════════════════════════

elif page == "📅 לוח שעות":
    st.title("📅 לוח שעות שבועי")

    if not teachers:
        st.info("אין מורים. עבור ל'הוסף מורה' תחילה.")
    else:
        view = st.radio("תצוגה:", ["מורה בודד/ת", "כל המורים — סיכום"], horizontal=True)

        if view == "מורה בודד/ת":
            teacher_names = {t["name"]: t["id"] for t in teachers}
            selected_name = st.selectbox("בחר/י מורה:", list(teacher_names.keys()))
            t = get_teacher(teacher_names[selected_name])
            df = build_schedule_df(t)
            styled = df.style.applymap(color_cell)
            st.dataframe(styled, use_container_width=True, height=370)

            c1, c2, c3 = st.columns(3)
            c1.metric("ימי עבודה", len(t["work_days"]))
            c2.metric("משבצות פנויות", count_free_slots(t))
            c3.metric("חסימות קשיחות", len(t.get("hard_blocked", [])))

            st.markdown("**מקרא:**")
            st.markdown(
                '<span class="free-badge">זמין</span> &nbsp;'
                '<span class="hard-badge">חסום</span> &nbsp;'
                '<span class="soft-badge">מועדף-לא</span> &nbsp;'
                '🔵 אסיפה &nbsp; ⬜ חופש',
                unsafe_allow_html=True
            )

        else:
            st.subheader("סיכום זמינות לכל המורים")
            rows = []
            for t in teachers:
                rows.append({
                    "שם": t["name"],
                    "מקצוע": t["subject"],
                    "ימי עבודה": ", ".join(DAYS[d] for d in t["work_days"]),
                    "משבצות פנויות": count_free_slots(t),
                    "חסימות קשיחות": len(t.get("hard_blocked", [])),
                    "העדפות רכות": len(t.get("soft_prefer", [])),
                })
            summary_df = pd.DataFrame(rows)
            st.dataframe(summary_df, use_container_width=True, hide_index=True)

            st.divider()
            st.subheader("לוח שעות משולב — כל המורים")
            sel_day = st.selectbox("בחר יום:", DAYS)
            d_idx = DAYS.index(sel_day)
            day_data = {"שיעור": PERIODS}
            for t in teachers:
                col_data = []
                for p_idx in range(len(PERIODS)):
                    col_data.append(slot_status(t, d_idx, p_idx))
                day_data[t["name"]] = col_data
            day_df = pd.DataFrame(day_data).set_index("שיעור")
            styled_day = day_df.style.applymap(color_cell)
            st.dataframe(styled_day, use_container_width=True, height=370)

# ════════════════════════════════════════════════════════════
#  עמוד: הרץ סולבר
# ════════════════════════════════════════════════════════════

elif page == "🔧 הרץ סולבר":
    st.title("🔧 סולבר אוטומטי — CP-SAT")
    st.caption("הסולבר מוצא את לוח השעות האופטימלי תוך כיבוד כל האילוצים")

    if not ORTOOLS_AVAILABLE:
        st.error("❌ OR-Tools לא מותקן. הרץ בטרמינל: `pip install ortools`")
    else:
        st.success("✅ OR-Tools מותקן ומוכן לשימוש")

    st.divider()
    st.subheader("אילוצים פעילים")
    c1, c2, c3 = st.columns(3)
    c1.metric("מורים", len(teachers))
    c2.metric("חסימות קשיחות", sum(len(t.get("hard_blocked",[])) for t in teachers))
    c3.metric("העדפות רכות", sum(len(t.get("soft_prefer",[])) for t in teachers))

    st.markdown("**אילוץ גלובלי קבוע:** יום שלישי שיעורים 4–5 — חסום לכל המורים (אסיפה) 🔵")

    st.divider()

    col_run, col_info = st.columns([1,2])
    with col_run:
        if st.button("▶️ הרץ סולבר עכשיו", use_container_width=True, type="primary"):
            if not teachers:
                st.error("אין מורים לתזמון")
            else:
                with st.spinner("הסולבר רץ... (עד 20 שניות)"):
                    result, msg = run_solver(st.session_state.teachers)
                    st.session_state.solved_schedule = result
                    st.session_state.solver_msg = msg
                    st.session_state.last_solved = datetime.now().strftime("%d/%m/%Y %H:%M")
                st.rerun()

    with col_info:
        if st.session_state.last_solved:
            st.info(f"ריצה אחרונה: {st.session_state.last_solved}")
            st.markdown(st.session_state.get("solver_msg", ""))

    # תוצאות הסולבר
    if st.session_state.solved_schedule:
        st.divider()
        st.subheader("📊 תוצאות הסולבר")
        result = st.session_state.solved_schedule

        teacher_names = {t["name"]: t["id"] for t in teachers}
        selected_name = st.selectbox("בחר/י מורה לתצוגה:", list(teacher_names.keys()), key="solver_view")
        t = get_teacher(teacher_names[selected_name])

        if t and t["id"] in result:
            rows = []
            for p_idx, period in enumerate(PERIODS):
                row = {"שיעור": period}
                for d_idx, day in enumerate(DAYS):
                    if is_assembly(d_idx, p_idx):
                        row[day] = "אסיפה"
                    elif d_idx not in t["work_days"]:
                        row[day] = "חופש"
                    elif is_hard_blocked(t, d_idx, p_idx):
                        row[day] = "חסום"
                    else:
                        v = result[t["id"]].get((d_idx, p_idx), 0)
                        if v == 1:
                            row[day] = "זמין"
                        else:
                            row[day] = "מועדף-לא" if is_soft_prefer(t, d_idx, p_idx) else "חופש"
                rows.append(row)

            df = pd.DataFrame(rows).set_index("שיעור")
            styled = df.style.applymap(color_cell)
            st.dataframe(styled, use_container_width=True, height=370)

        st.divider()
        st.subheader("✅ אימות אילוצים")
        all_pass = True
        for t in teachers:
            hard_violations = [
                (DAYS[d], PERIODS[p])
                for (d, p) in [(x[0],x[1]) for x in t.get("hard_blocked",[])]
                if t["id"] in result and result[t["id"]].get((d,p),0)==1
            ]
            assembly_violations = [
                (DAYS[ASSEMBLY_DAY], PERIODS[p])
                for p in ASSEMBLY_PERIODS
                if t["id"] in result and result[t["id"]].get((ASSEMBLY_DAY,p),0)==1
            ]
            if hard_violations or assembly_violations:
                st.error(f"❌ {t['name']}: הפרות — {hard_violations + assembly_violations}")
                all_pass = False
        if all_pass:
            st.success("✅ כל האילוצים הקשיחים נכבדו בהצלחה!")

