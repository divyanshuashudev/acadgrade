"""
Generates realistic synthetic SW-12 datasets (no real student records),
trains models/risk_model_v1.skops, exports sample CSV/XLSX templates,
and optionally seeds Supabase Auth + PostgreSQL.

Usage:
  1) Local CSV/XLSX + ML Model only:
     python scripts/generate_synthetic_data.py

  2) Full Supabase Seed (set env vars SUPABASE_URL and SUPABASE_SECRET_KEY):
     python scripts/generate_synthetic_data.py --seed-supabase
"""

import argparse
from datetime import date, timedelta
import os
from pathlib import Path
import sys
import numpy as np
import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[1]))
from ml.pipeline import FEATURE_COLS, score_and_explain, train_and_persist_model, load_risk_model

FIRST_NAMES = [
    "Aarav", "Ananya", "Rohan", "Diya", "Kabir", "Meera", "Vihaan", "Ishita",
    "Arjun", "Kavya", "Aditya", "Sanya", "Reyansh", "Nisha", "Siddharth", "Tanvi",
    "Pranav", "Riya", "Dev", "Aisha", "Yash", "Neha", "Harsh", "Pooja",
]
LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Iyer", "Nair", "Kulkarni", "Gupta", "Reddy",
    "Singh", "Mehta", "Joshi", "Rao", "Das", "Bhatia", "Chauhan", "Malhotra",
]

SUBJECTS = [
    ("CS301", "Data Structures & Algorithms", "Computer Science"),
    ("CS302", "Database Management Systems", "Computer Science"),
    ("CS303", "Operating Systems", "Computer Science"),
    ("CS304", "Machine Learning Foundations", "Computer Science"),
    ("EC301", "Digital Signal Processing", "Electronics"),
    ("EC302", "Embedded Microcontrollers", "Electronics"),
]


def generate_synthetic_cohort(n_students: int = 60, seed: int = 42):
    rng = np.random.default_rng(seed)
    students, attendance_rows, marks_rows, ml_train_rows = [], [], [], []
    start_date = date(2026, 8, 3)

    for i in range(1, n_students + 1):
        roll = f"STU{i:03d}"
        name = f"{FIRST_NAMES[i % len(FIRST_NAMES)]} {LAST_NAMES[(i * 3) % len(LAST_NAMES)]}"
        dept = "Computer Science" if i <= int(n_students * 0.68) else "Electronics"
        email = f"stu{i:03d}@sw12.edu"

        # 4 Academic Archetypes
        u = rng.random()
        if u < 0.40:
            archetype = "high_performer"
            base_att, att_slope, base_mk, mk_slope = rng.uniform(86, 97), rng.uniform(-1, 2), rng.uniform(76, 94), rng.uniform(-2, 4)
        elif u < 0.70:
            archetype = "steady"
            base_att, att_slope, base_mk, mk_slope = rng.uniform(76, 86), rng.uniform(-3, 2), rng.uniform(56, 75), rng.uniform(-3, 4)
        elif u < 0.88:
            archetype = "disengaging"
            base_att, att_slope, base_mk, mk_slope = rng.uniform(80, 88), rng.uniform(-26, -14), rng.uniform(55, 68), rng.uniform(-18, -8)
        else:
            archetype = "chronic_risk"
            base_att, att_slope, base_mk, mk_slope = rng.uniform(46, 68), rng.uniform(-10, 2), rng.uniform(25, 45), rng.uniform(-8, 4)

        students.append(
            {
                "institutional_id": roll,
                "full_name": name,
                "email": email,
                "department": dept,
                "semester": 5,
                "archetype": archetype,
            }
        )

        dept_subjs = [s for s in SUBJECTS if s[2] == dept]
        if len(dept_subjs) < 4:
            dept_subjs += [s for s in SUBJECTS if s[2] != dept][:2]

        subj_att_pcts, subj_mk_pcts = [], []
        early_held = early_att = recent_held = recent_att = 0
        ia1_list, ia2_list = [], []
        missing_count = 0

        for code, _, _ in dept_subjs:
            s_held = s_att = 0
            for wk in range(1, 13):
                p_date = start_date + timedelta(days=7 * (wk - 1))
                held = int(rng.integers(3, 5))
                wk_prob = np.clip((base_att + (att_slope * (wk - 1) / 11.0) + rng.normal(0, 4)) / 100.0, 0.15, 1.0)
                attended = int(rng.binomial(held, wk_prob))
                s_held += held
                s_att += attended
                if wk <= 8:
                    early_held += held
                    early_att += attended
                else:
                    recent_held += held
                    recent_att += attended

                attendance_rows.append(
                    {
                        "institutional_id": roll,
                        "subject_code": code,
                        "academic_term": "2026-FALL",
                        "period_key": f"W{wk:02d}",
                        "period_date": p_date.isoformat(),
                        "classes_held": held,
                        "classes_attended": attended,
                    }
                )
            subj_att_pcts.append(100.0 * s_att / max(1, s_held))

            # 3 Internal Assessments (with deliberate NULL missing assessments for edge cases)
            s_mk_vals = []
            for a_type, max_m, offset in [("IA1", 50.0, 0.0), ("IA2", 50.0, mk_slope), ("Assignment", 20.0, 3.0)]:
                if archetype in ("disengaging", "chronic_risk") and rng.random() < 0.14:
                    marks_rows.append(
                        {
                            "institutional_id": roll,
                            "subject_code": code,
                            "academic_term": "2026-FALL",
                            "assessment_type": a_type,
                            "marks_obtained": None,
                            "max_marks": max_m,
                        }
                    )
                    missing_count += 1
                else:
                    pct = float(np.clip(base_mk + offset + rng.normal(0, 6), 8, 99))
                    obt = round(max_m * pct / 100.0, 1)
                    marks_rows.append(
                        {
                            "institutional_id": roll,
                            "subject_code": code,
                            "academic_term": "2026-FALL",
                            "assessment_type": a_type,
                            "marks_obtained": obt,
                            "max_marks": max_m,
                        }
                    )
                    s_mk_vals.append(pct)
                    if a_type == "IA1":
                        ia1_list.append(pct)
                    elif a_type == "IA2":
                        ia2_list.append(pct)
            if s_mk_vals:
                subj_mk_pcts.append(float(np.mean(s_mk_vals)))

        overall_att = float(np.mean(subj_att_pcts))
        min_att = float(np.min(subj_att_pcts))
        att_delta = (100.0 * recent_att / max(1, recent_held)) - (100.0 * early_att / max(1, early_held))
        overall_mk = float(np.mean(subj_mk_pcts)) if subj_mk_pcts else 35.0
        mk_delta = (float(np.mean(ia2_list)) - float(np.mean(ia1_list))) if (ia1_list and ia2_list) else 0.0
        mk_std = float(np.std(subj_mk_pcts)) if len(subj_mk_pcts) > 1 else 0.0

        # Ground-truth synthetic end-term risk outcome (with realistic noise, avoiding exact rule leakage)
        latent_risk = (
            -0.08 * (overall_att - 75.0)
            - 0.07 * (overall_mk - 50.0)
            - 0.06 * att_delta
            - 0.05 * mk_delta
            + 0.45 * missing_count
            + rng.normal(0, 0.75)
        )
        at_risk_label = int((1.0 / (1.0 + np.exp(-latent_risk))) > 0.5)

        ml_train_rows.append(
            {
                "institutional_id": roll,
                "overall_attendance_pct": round(overall_att, 2),
                "min_subject_attendance_pct": round(min_att, 2),
                "attendance_trend_delta": round(att_delta, 2),
                "overall_marks_avg_pct": round(overall_mk, 2),
                "marks_trend_delta": round(mk_delta, 2),
                "marks_std_dev": round(mk_std, 2),
                "total_missing_assessments": missing_count,
                "at_risk": at_risk_label,
            }
        )

    return (
        pd.DataFrame(students),
        pd.DataFrame(attendance_rows),
        pd.DataFrame(marks_rows),
        pd.DataFrame(ml_train_rows),
    )


def seed_supabase(students_df: pd.DataFrame, att_df: pd.DataFrame, mk_df: pd.DataFrame, ml_df: pd.DataFrame):
    from supabase import create_client
    from supabase import ClientOptions

    url = os.environ["SUPABASE_URL"]
    secret_key = os.environ["SUPABASE_SECRET_KEY"]
    sb = create_client(url, secret_key, options=ClientOptions(auto_refresh_token=False, persist_session=False))

    def ensure_user(email: str, password: str, role: str, inst_id: str, full_name: str, dept: str, sem: int = 5) -> str:
        users = sb.auth.admin.list_users()
        existing = next((u for u in users if u.email == email), None)
        if existing:
            uid = existing.id
        else:
            created = sb.auth.admin.create_user(
                {"email": email, "password": password, "email_confirm": True}
            )
            uid = created.user.id

        sb.table("profiles").upsert(
            {
                "id": uid,
                "institutional_id": inst_id,
                "full_name": full_name,
                "email": email,
                "department": dept,
                "semester": sem,
            },
            on_conflict="id",
        ).execute()
        sb.table("user_roles").upsert({"user_id": uid, "role": role}, on_conflict="user_id").execute()
        return uid

    print("Provisioning faculty account (faculty@sw12.edu / Faculty@1234)...")
    fac_id = ensure_user("faculty@sw12.edu", "Faculty@1234", "faculty", "FAC001", "Dr. Vikram Deshmukh", "Computer Science", 1)

    print("Upserting subjects...")
    sb.table("subjects").upsert(
        [
            {
                "subject_code": code,
                "subject_name": sname,
                "academic_term": "2026-FALL",
                "department": dept,
                "faculty_id": fac_id,
                "min_attendance_pct": 75.0,
                "pass_mark_pct": 40.0,
            }
            for code, sname, dept in SUBJECTS
        ],
        on_conflict="subject_code,academic_term",
    ).execute()

    print(f"Provisioning {len(students_df)} synthetic student accounts (password: Student@1234)...")
    roll_to_uid = {}
    for _, s in students_df.iterrows():
        roll_to_uid[s["institutional_id"]] = ensure_user(
            s["email"], "Student@1234", "student", s["institutional_id"], s["full_name"], s["department"], int(s["semester"])
        )

    print("Batch upserting attendance records...")
    att_records = att_df.to_dict(orient="records")
    for i in range(0, len(att_records), 300):
        sb.rpc("upsert_attendance_batch", {"p_rows": att_records[i : i + 300], "p_source_system": "seed_script"}).execute()

    print("Batch upserting assessment marks...")
    mk_records = mk_df.where(pd.notna(mk_df), None).to_dict(orient="records")
    for i in range(0, len(mk_records), 300):
        sb.rpc("upsert_marks_batch", {"p_rows": mk_records[i : i + 300], "p_source_system": "seed_script"}).execute()

    print("Computing & persisting initial ML risk predictions...")
    pipe = load_risk_model()
    ml_payload = []
    for _, r in ml_df.iterrows():
        prob, tier, drivers = score_and_explain(pipe, r.to_dict())
        ml_payload.append(
            {
                "student_id": roll_to_uid[r["institutional_id"]],
                "academic_term": "2026-FALL",
                "model_version": "logreg-v1.0",
                "risk_probability": prob,
                "risk_tier": tier,
                "top_factors": drivers,
            }
        )
    sb.table("ml_risk_predictions").upsert(ml_payload, on_conflict="student_id,academic_term,model_version").execute()
    print("Supabase seeding complete!")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--students", type=int, default=60)
    parser.add_argument("--seed-supabase", action="store_true")
    args = parser.parse_args()

    students_df, att_df, mk_df, ml_df = generate_synthetic_cohort(n_students=args.students)

    out_dir = Path("sample_data")
    out_dir.mkdir(exist_ok=True)
    att_df.to_csv(out_dir / "sample_attendance.csv", index=False)
    mk_df.to_csv(out_dir / "sample_marks.csv", index=False)
    with pd.ExcelWriter(out_dir / "google_sheets_template.xlsx", engine="openpyxl") as writer:
        att_df.head(120).to_excel(writer, sheet_name="Attendance", index=False)
        mk_df.head(120).to_excel(writer, sheet_name="Marks", index=False)

    metrics = train_and_persist_model(ml_df)
    print(f"Trained & saved models/risk_model_v1.skops | 5-Fold CV: {metrics}")
    print("Exported sample files to ./sample_data/")

    if args.seed_supabase:
        seed_supabase(students_df, att_df, mk_df, ml_df)