import streamlit as st
import plotly.graph_objects as go

PALETTE = {
    "cyan": "#00F5D4",
    "violet": "#8B5CF6",
    "blue": "#38BDF8",
    "amber": "#F59E0B",
    "coral": "#F43F5E",
    "emerald": "#10B981",
    "slate": "#94A3B8",
    "bg_card": "rgba(15, 23, 42, 0.62)",
}


def inject_cinematic_css() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@500;700&display=swap');

        /* Ambient Cinematic Canvas */
        .stApp {
            background:
                radial-gradient(circle at 12% 10%, rgba(0, 245, 212, 0.11), transparent 34%),
                radial-gradient(circle at 88% 15%, rgba(139, 92, 246, 0.14), transparent 38%),
                radial-gradient(circle at 50% 95%, rgba(56, 189, 248, 0.08), transparent 40%),
                #060913 !important;
            font-family: 'Inter', sans-serif !important;
        }

        h1, h2, h3, .hero-title {
            font-family: 'Space Grotesk', sans-serif !important;
            letter-spacing: -0.02em;
        }

        /* Glassmorphic Sidebar */
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, rgba(10, 15, 30, 0.94), rgba(6, 9, 19, 0.98)) !important;
            border-right: 1px solid rgba(148, 163, 184, 0.14) !important;
            backdrop-filter: blur(18px);
        }

        /* Hero Banner */
        .cinematic-hero {
            position: relative;
            padding: 26px 30px;
            border-radius: 20px;
            background: linear-gradient(135deg, rgba(15, 23, 42, 0.85) 0%, rgba(30, 27, 75, 0.55) 100%);
            border: 1px solid rgba(0, 245, 212, 0.22);
            box-shadow: 0 20px 50px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.08);
            margin-bottom: 24px;
            overflow: hidden;
        }
        .cinematic-hero::after {
            content: "";
            position: absolute;
            top: -50%;
            right: -10%;
            width: 340px;
            height: 340px;
            background: radial-gradient(circle, rgba(0, 245, 212, 0.18), transparent 70%);
            pointer-events: none;
        }
        .hero-eyebrow {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 0.12em;
            color: #00F5D4;
            background: rgba(0, 245, 212, 0.1);
            border: 1px solid rgba(0, 245, 212, 0.28);
            padding: 4px 12px;
            border-radius: 999px;
            margin-bottom: 10px;
        }
        .pulse-dot {
            width: 7px;
            height: 7px;
            border-radius: 50%;
            background: #00F5D4;
            box-shadow: 0 0 10px #00F5D4;
            animation: pulseGlow 2s infinite;
        }
        @keyframes pulseGlow {
            0%, 100% { opacity: 1; transform: scale(1); }
            50% { opacity: 0.45; transform: scale(0.82); }
        }
        .hero-title {
            font-size: 30px;
            font-weight: 700;
            margin: 0;
            background: linear-gradient(90deg, #FFFFFF 0%, #BAE6FD 60%, #00F5D4 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        .hero-subtitle {
            color: #94A3B8;
            font-size: 14px;
            margin-top: 6px;
        }

        /* Glassmorphic KPI Cards */
        .kpi-card {
            background: rgba(15, 23, 42, 0.65);
            backdrop-filter: blur(14px);
            border: 1px solid rgba(148, 163, 184, 0.16);
            border-top: 3px solid var(--accent, #00F5D4);
            border-radius: 16px;
            padding: 18px 20px;
            transition: transform 0.22s ease, box-shadow 0.22s ease, border-color 0.22s ease;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.28);
            height: 100%;
        }
        .kpi-card:hover {
            transform: translateY(-4px);
            box-shadow: 0 18px 36px rgba(0, 0, 0, 0.45);
            border-color: var(--accent, #00F5D4);
        }
        .kpi-label {
            font-size: 12px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: #94A3B8;
        }
        .kpi-value {
            font-family: 'JetBrains Mono', monospace;
            font-size: 30px;
            font-weight: 700;
            color: #F8FAFC;
            margin: 6px 0 4px;
            line-height: 1.1;
        }
        .kpi-sub {
            font-size: 12px;
            color: var(--accent, #00F5D4);
            font-weight: 500;
        }

        /* Glass Panels */
        .glass-panel {
            background: rgba(15, 23, 42, 0.58);
            border: 1px solid rgba(148, 163, 184, 0.15);
            border-radius: 16px;
            padding: 20px;
            margin-bottom: 16px;
            backdrop-filter: blur(14px);
        }

        /* Status Pills */
        .pill {
            display: inline-block;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            font-family: 'JetBrains Mono', monospace;
        }
        .pill-high { background: rgba(244, 63, 94, 0.16); color: #FB7185; border: 1px solid rgba(244, 63, 94, 0.4); }
        .pill-medium { background: rgba(245, 158, 11, 0.16); color: #FBBF24; border: 1px solid rgba(245, 158, 11, 0.4); }
        .pill-low { background: rgba(16, 185, 129, 0.16); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.4); }

        /* Glowing Primary Buttons */
        .stButton > button[kind="primary"], .stDownloadButton > button {
            background: linear-gradient(135deg, #00F5D4 0%, #38BDF8 55%, #8B5CF6 100%) !important;
            color: #060913 !important;
            font-weight: 700 !important;
            border: none !important;
            border-radius: 12px !important;
            padding: 0.55rem 1.2rem !important;
            transition: all 0.2s ease !important;
            box-shadow: 0 6px 20px rgba(0, 245, 212, 0.25) !important;
        }
        .stButton > button[kind="primary"]:hover, .stDownloadButton > button:hover {
            transform: translateY(-2px);
            box-shadow: 0 10px 28px rgba(0, 245, 212, 0.42) !important;
        }

        /* Sleek Tabs */
        .stTabs [data-baseweb="tab-list"] {
            gap: 8px;
            background: rgba(15, 23, 42, 0.6);
            padding: 6px;
            border-radius: 14px;
            border: 1px solid rgba(148, 163, 184, 0.14);
        }
        .stTabs [data-baseweb="tab"] {
            border-radius: 10px;
            color: #94A3B8;
            font-weight: 600;
        }
        .stTabs [aria-selected="true"] {
            background: rgba(0, 245, 212, 0.14) !important;
            color: #00F5D4 !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero(eyebrow: str, title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="cinematic-hero">
            <div class="hero-eyebrow"><span class="pulse-dot"></span>{eyebrow}</div>
            <h1 class="hero-title">{title}</h1>
            <div class="hero-subtitle">{subtitle}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, subtext: str, accent: str = "#00F5D4") -> None:
    st.markdown(
        f"""
        <div class="kpi-card" style="--accent: {accent};">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            <div class="kpi-sub">{subtext}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def risk_pill_html(tier: str) -> str:
    t = (tier or "Low").lower()
    cls = "pill-high" if t == "high" else "pill-medium" if t == "medium" else "pill-low"
    return f'<span class="pill {cls}">{tier} Risk</span>'


def style_plotly_dark(fig: go.Figure, height: int = 390) -> go.Figure:
    fig.update_layout(
        template="plotly_dark",
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(15, 23, 42, 0.42)",
        font=dict(family="Inter, sans-serif", color="#E2E8F0", size=12),
        title_font=dict(family="Space Grotesk, sans-serif", size=16, color="#F8FAFC"),
        margin=dict(l=24, r=24, t=48, b=32),
        legend=dict(
            bgcolor="rgba(15,23,42,0.5)",
            bordercolor="rgba(148,163,184,0.2)",
            borderwidth=1,
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
        ),
        xaxis=dict(gridcolor="rgba(148,163,184,0.12)", zerolinecolor="rgba(148,163,184,0.2)"),
        yaxis=dict(gridcolor="rgba(148,163,184,0.12)", zerolinecolor="rgba(148,163,184,0.2)"),
    )
    return fig