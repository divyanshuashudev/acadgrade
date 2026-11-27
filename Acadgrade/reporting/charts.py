import io
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def make_student_subject_chart_png(subj_df: pd.DataFrame) -> io.BytesIO:
    fig, ax = plt.subplots(figsize=(7.2, 3.2), dpi=200)
    codes = subj_df["subject_code"].astype(str).tolist()
    att = subj_df["attendance_pct"].fillna(0).astype(float).tolist()
    mks = subj_df["avg_marks_pct"].fillna(0).astype(float).tolist()

    x = np.arange(len(codes))
    w = 0.36
    ax.bar(x - w / 2, att, width=w, label="Attendance %", color="#0EA5E9")
    ax.bar(x + w / 2, mks, width=w, label="Internal Marks %", color="#7C3AED")
    ax.axhline(75, color="#E11D48", linestyle="--", linewidth=1.2, label="75% Attendance Min")

    ax.set_ylim(0, 108)
    ax.set_xticks(x)
    ax.set_xticklabels(codes, fontsize=9, fontweight="bold")
    ax.set_ylabel("Percentage (%)", fontsize=9)
    ax.set_title("Subject-Wise Attendance vs. Internal Performance", fontsize=11, fontweight="bold", pad=10)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    ax.legend(frameon=False, fontsize=8, loc="upper right", ncol=3)
    plt.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200)
    plt.close(fig)
    buf.seek(0)
    return buf


def make_class_quadrant_chart_png(overall_df: pd.DataFrame) -> io.BytesIO:
    fig, ax = plt.subplots(figsize=(7.2, 3.5), dpi=200)
    color_map = {"High": "#E11D48", "Medium": "#D97706", "Low": "#059669"}
    for tier in ["Low", "Medium", "High"]:
        sub = overall_df[overall_df["risk_tier"] == tier]
        if not sub.empty:
            ax.scatter(
                sub["overall_attendance_pct"],
                sub["overall_marks_avg_pct"],
                c=color_map[tier],
                label=f"{tier} Risk ({len(sub)})",
                alpha=0.82,
                edgecolors="white",
                linewidths=0.5,
                s=46,
            )

    ax.axvline(75, color="#E11D48", linestyle="--", linewidth=1.1)
    ax.axhline(40, color="#D97706", linestyle="--", linewidth=1.1)
    ax.set_xlim(25, 103)
    ax.set_ylim(0, 105)
    ax.set_xlabel("Overall Attendance (%)", fontsize=9)
    ax.set_ylabel("Average Internal Marks (%)", fontsize=9)
    ax.set_title("Cohort Attendance vs. Marks Risk Matrix", fontsize=11, fontweight="bold", pad=10)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(True, linestyle=":", alpha=0.45)
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    plt.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200)
    plt.close(fig)
    buf.seek(0)
    return buf