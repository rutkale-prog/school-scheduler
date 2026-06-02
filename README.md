# 🏫 מערכת שעות מורים — כיתות ז׳–י״ב

מערכת ניהול לוח שעות מורים בעברית עם סולבר אוטומטי.

---

## 🚀 פריסה ב-Streamlit Cloud (חינמי — ללא קידוד)

### שלב 1 — צור חשבון GitHub
1. היכנס ל- https://github.com/signup
2. צור חשבון חינמי

### שלב 2 — העלה את הקבצים ל-GitHub
1. לחץ **New repository** (ריפוזיטורי חדש)
2. תן לו שם: `school-scheduler`
3. לחץ **Create repository**
4. לחץ **uploading an existing file**
5. העלה את שני הקבצים:
   - `scheduler_app.py`
   - `requirements.txt`
6. לחץ **Commit changes**

### שלב 3 — פרוס ב-Streamlit Cloud
1. היכנס ל- https://share.streamlit.io
2. התחבר עם חשבון GitHub שלך
3. לחץ **New app**
4. בחר את ה-repository: `school-scheduler`
5. בשדה **Main file path** כתוב: `scheduler_app.py`
6. לחץ **Deploy**

### שלב 4 — סיום!
תקבל קישור אינטרנטי כמו:
`https://yourname-school-scheduler.streamlit.app`

שתף את הקישור עם כל מי שצריך גישה למערכת.

---

## 💻 הרצה מקומית (על המחשב שלך)

```bash
pip install streamlit pandas ortools
streamlit run scheduler_app.py
```

---

## ✨ פיצ'רים

- ➕ הוספת עד 70+ מורים
- 🔴 אילוצים קשיחים: ימי עבודה, שיעורים חסומים
- 🟡 אילוצים רכים: העדפות אישיות
- 🔵 אסיפה גלובלית: יום שלישי שיעורים 4–5 חסום לכולם
- 📅 לוח שעות ויזואלי לכל מורה
- 🔧 סולבר OR-Tools אוטומטי (CP-SAT)
- 📥 ייבוא מרובה של מורים דרך JSON
- ✅ אימות אוטומטי של כל האילוצים
