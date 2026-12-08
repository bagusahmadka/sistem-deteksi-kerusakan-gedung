"""
====================================================================================================
SISTEM INFORMASI PEMELIHARAAN BANGUNAN GEDUNG MENYELURUH BERBASIS AI
(Deteksi Kerusakan & Estimasi AHSP Jawa Tengah)
Framework: Streamlit | AI Model: YOLOv8 Computer Vision | Database: SQLite3 | Ekspor: ReportLab PDF
====================================================================================================
"""

import os
import io
import html
import json
import base64
import sqlite3
import requests
from datetime import datetime, date, timedelta, timezone
from typing import Dict, Any, List, Optional, Tuple

import streamlit as st
import pandas as pd
import altair as alt
from PIL import Image, ImageDraw, ImageFont, ImageOps

# Library ReportLab untuk cetak dokumen laporan resmi PDF
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether, HRFlowable,
    Image as RLImage, PageBreak
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm


# ==================================================================================================
# 0. WAKTU PERANGKAT (ZONA WAKTU BROWSER PENGGUNA, FALLBACK WIB)
# ==================================================================================================
_WIB = timezone(timedelta(hours=7))


def get_device_now() -> datetime:
    """Waktu saat ini sesuai zona waktu perangkat pengakses (server cloud berjalan di UTC, bukan WIB)."""
    tz_name = None
    try:
        tz_name = getattr(st.context, "timezone", None)
    except Exception:
        tz_name = None
    if tz_name:
        try:
            from zoneinfo import ZoneInfo
            return datetime.now(ZoneInfo(tz_name))
        except Exception:
            pass
    try:
        off = getattr(st.context, "timezone_offset", None)
        if off is not None:
            # timezone_offset mengikuti JS getTimezoneOffset (menit, dibalik: WIB = -420)
            return datetime.now(timezone(timedelta(minutes=-int(off))))
    except Exception:
        pass
    return datetime.now(_WIB)


def zona_label(dt: Optional[datetime] = None) -> str:
    """Label zona waktu Indonesia (WIB/WITA/WIT) sesuai offset perangkat."""
    dt = dt or get_device_now()
    jam = (dt.utcoffset() or timedelta(hours=7)).total_seconds() / 3600
    return {7.0: "WIB", 8.0: "WITA", 9.0: "WIT"}.get(jam, f"UTC{jam:+g}")


def device_now_naive() -> datetime:
    """Waktu perangkat tanpa info zona (untuk strftime / time_input)."""
    return get_device_now().replace(tzinfo=None)



# ==================================================================================================
# 1. KONFIGURASI APLIKASI STREAMLIT & CUSTOM STYLING (TAILWIND-INSPIRED DESIGN)
# ==================================================================================================
st.set_page_config(
    page_title="SIPEKA (Sistem Deteksi Kerusakan Gedung)",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS Modern Clean Blue UI dengan Tipografi Jernih & Nyaman Dipandang
CUSTOM_CSS = """
<style>
    /* Import Google Fonts - Plus Jakarta Sans */
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

    :root {
        --blue-primary: #2563eb;
        --blue-primary-hover: #1d4ed8;
        --blue-deep: #1e3a8a;
        --blue-sky: #0284c7;
        --blue-soft: #eff6ff;
        --blue-tint: #f4f8fc;
        --border-soft: #dce7f5;
        --border-hover: #93c5fd;
        --text-primary: #0f2942;
        --text-secondary: #475569;
        --text-muted: #64748b;
        --shadow-card: 0 1px 3px rgba(15, 41, 66, 0.04), 0 8px 24px -6px rgba(37, 99, 235, 0.06);
        --shadow-hover: 0 12px 28px -8px rgba(37, 99, 235, 0.14), 0 4px 10px -2px rgba(15, 41, 66, 0.04);
    }

    /* ========================================================================== */
    /* 1. SISTEM TIPOGRAFI & LATAR BELAKANG CLEAN BLUE                            */
    /* ========================================================================== */
    html, body, [class*="css"], .stApp {
        font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
        color: var(--text-primary) !important;
        -webkit-font-smoothing: antialiased;
    }

    /* Background Aplikasi Bersih & Tenang dengan Nuansa Biru Lembut */
    .stApp {
        background-color: var(--blue-tint);
        background-image:
            radial-gradient(ellipse 80% 45% at 50% -10%, rgba(59, 130, 246, 0.08), transparent 70%),
            radial-gradient(ellipse 50% 40% at 95% 15%, rgba(14, 165, 233, 0.06), transparent 65%);
        background-attachment: fixed;
    }

    /* Header atas Streamlit menyatu rapi */
    header[data-testid="stHeader"] {
        background: rgba(244, 248, 252, 0.82) !important;
        backdrop-filter: blur(10px) !important;
        border-bottom: 1px solid rgba(220, 231, 245, 0.7) !important;
    }

    /* Padding container utama yang proporsional */
    .block-container {
        padding-top: 2rem !important;
        padding-bottom: 3rem !important;
    }

    /* Semua Judul (Headings) Utama - Deep Navy Bersih */
    h1, h2, h3, h4, h5, h6,
    [data-testid="stMarkdownContainer"] h1,
    [data-testid="stMarkdownContainer"] h2,
    [data-testid="stMarkdownContainer"] h3,
    [data-testid="stMarkdownContainer"] h4,
    [data-testid="stMarkdownContainer"] h5,
    [data-testid="stMarkdownContainer"] h6 {
        color: var(--text-primary) !important;
        font-weight: 700 !important;
        letter-spacing: -0.02em !important;
    }

    /* Paragraf & Teks Markdown Standar */
    p, li, [data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li {
        color: #334155 !important;
        font-weight: 400 !important;
        line-height: 1.65 !important;
    }

    /* Garis Pemisah Halus */
    hr {
        border: none !important;
        border-top: 1px solid var(--border-soft) !important;
        margin: 1.4rem 0 !important;
    }

    /* Pengecualian Kontras untuk Kontainer Latar Biru Gelap (Hero Banner & Kartu IKBG Global) */
    .hero-banner *,
    .hero-banner h1, .hero-banner h2, .hero-banner h3, .hero-banner h4, .hero-banner p, .hero-banner div,
    .ikbg-global-card,
    .ikbg-global-card *,
    .ikbg-global-card h1, .ikbg-global-card h2, .ikbg-global-card h3, .ikbg-global-card h4,
    .ikbg-global-card p, .ikbg-global-card div, .ikbg-global-card span, .ikbg-global-card b {
        color: #ffffff !important;
    }
    .ikbg-global-card p, .ikbg-global-card .subtext {
        color: #dbeafe !important;
    }

    /* Label Form & Input Streamlit */
    label,
    .stWidgetLabel,
    div[data-testid="stWidgetLabel"] p,
    div[data-testid="stWidgetLabel"] label,
    div[data-testid="stWidgetLabel"] span {
        color: var(--text-primary) !important;
        font-weight: 600 !important;
        font-size: 0.9rem !important;
    }

    /* Teks Keterangan & Caption */
    .stCaption,
    div[data-testid="stCaptionContainer"] p,
    div[data-testid="stCaptionContainer"] {
        color: var(--text-muted) !important;
        font-weight: 500 !important;
        font-size: 0.82rem !important;
    }

    /* Teks Input, Selectbox, & Number Input */
    div[data-baseweb="input"] input,
    div[data-baseweb="select"] span,
    div[data-baseweb="select"] div {
        color: var(--text-primary) !important;
        font-weight: 500 !important;
        font-size: 0.92rem !important;
    }

    /* Radio Button Navigasi */
    div[role="radiogroup"] label p,
    div[role="radiogroup"] label span,
    div[role="radiogroup"] label div {
        color: var(--text-primary) !important;
        font-weight: 600 !important;
        font-size: 0.9rem !important;
    }

    /* Header & Teks Accordion / Expander */
    div[data-testid="stExpander"] {
        border-radius: 16px !important;
        border: 1px solid var(--border-soft) !important;
        background: #ffffff !important;
        box-shadow: var(--shadow-card) !important;
        overflow: hidden !important;
        transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
    }
    div[data-testid="stExpander"]:hover {
        border-color: #c7dbf7 !important;
    }
    div[data-testid="stExpander"] summary {
        padding: 14px 18px !important;
        background: #ffffff !important;
    }
    div[data-testid="stExpander"] summary span,
    div[data-testid="stExpander"] summary p {
        color: var(--text-primary) !important;
        font-weight: 700 !important;
        font-size: 0.96rem !important;
    }
    div[data-testid="stExpander"] details {
        color: var(--text-primary) !important;
    }

    /* Tabel & Dataframe Teks & Header */
    .stTable,
    div[data-testid="stDataFrame"],
    table {
        color: var(--text-primary) !important;
        border-radius: 12px !important;
    }
    div[data-testid="stDataFrame"] {
        border: 1px solid var(--border-soft) !important;
        overflow: hidden !important;
        box-shadow: 0 2px 8px rgba(15, 41, 66, 0.03) !important;
    }
    table th, [data-testid="stDataFrame"] div[role="columnheader"] {
        background-color: #eff6ff !important;
        color: #1e3a8a !important;
        font-weight: 700 !important;
        font-size: 0.85rem !important;
    }
    table td, [data-testid="stDataFrame"] div[role="gridcell"] {
        color: var(--text-primary) !important;
        font-weight: 500 !important;
        font-size: 0.86rem !important;
    }

    /* Alert Boxes (Info, Warning, Success, Error) */
    div[data-testid="stAlert"] {
        border-radius: 12px !important;
        border-width: 1px !important;
    }
    div[data-testid="stAlert"] * {
        color: var(--text-primary) !important;
        font-weight: 500 !important;
        font-size: 0.9rem !important;
    }

    /* Sidebar Navigation Container - Bersih & Rapi */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #ffffff 0%, #f5f9ff 100%) !important;
        border-right: 1px solid var(--border-soft) !important;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label {
        padding: 10px 14px !important;
        border-radius: 12px !important;
        transition: all 0.2s ease !important;
        margin-bottom: 6px !important;
        background: #ffffff !important;
        border: 1px solid var(--border-soft) !important;
        box-shadow: 0 1px 2px rgba(15, 41, 66, 0.03) !important;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
        background: #eff6ff !important;
        border-color: #93c5fd !important;
        transform: translateX(3px) !important;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
        background: linear-gradient(135deg, #eff6ff 0%, #dbeafe 100%) !important;
        border-color: #60a5fa !important;
        box-shadow: 0 2px 8px rgba(37, 99, 235, 0.12) !important;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p {
        color: #1d4ed8 !important;
        font-weight: 700 !important;
    }

    /* ========================================================================== */
    /* 2. KEYFRAME ANIMASI HALUS                                                  */
    /* ========================================================================== */
    @keyframes gradientMesh {
        0% { background-position: 0% 50%; }
        50% { background-position: 100% 50%; }
        100% { background-position: 0% 50%; }
    }

    @keyframes slideFadeUp {
        0% {
            opacity: 0;
            transform: translateY(12px);
        }
        100% {
            opacity: 1;
            transform: translateY(0);
        }
    }

    @keyframes pulseGlow {
        0%, 100% {
            box-shadow: 0 0 0 0 rgba(37, 99, 235, 0.35);
        }
        50% {
            box-shadow: 0 0 0 10px rgba(37, 99, 235, 0);
        }
    }

    @keyframes radarDualPing {
        0% {
            transform: scale(0.92);
            box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.65);
        }
        60% {
            transform: scale(1.06);
            box-shadow: 0 0 0 6px rgba(16, 185, 129, 0);
        }
        100% {
            transform: scale(0.92);
            box-shadow: 0 0 0 0 rgba(16, 185, 129, 0);
        }
    }

    @keyframes floatSlow {
        0%, 100% {
            transform: translateY(0px);
        }
        50% {
            transform: translateY(-6px);
        }
    }

    /* ========================================================================== */
    /* 3. HERO BANNER - BIRU MODERN, CLEAN & NYAMAN DIPANDANG                     */
    /* ========================================================================== */
    .hero-banner {
        background: linear-gradient(125deg, #1e40af 0%, #2563eb 52%, #0284c7 100%);
        background-size: 200% 200%;
        animation: gradientMesh 18s ease infinite;
        color: #ffffff !important;
        padding: 28px 34px;
        border-radius: 20px;
        margin-bottom: 24px;
        border: 1px solid rgba(255, 255, 255, 0.22);
        box-shadow: 0 14px 32px -10px rgba(37, 99, 235, 0.32), 0 4px 12px -4px rgba(15, 41, 66, 0.12);
        position: relative;
        overflow: hidden;
    }

    .hero-banner * {
        color: #ffffff;
    }

    .hero-banner::before {
        content: '';
        position: absolute;
        bottom: 0;
        left: 0;
        width: 100%;
        height: 3px;
        background: linear-gradient(90deg, rgba(255,255,255,0.1), #7dd3fc, #bae6fd, rgba(255,255,255,0.1));
    }

    .hero-banner::after {
        content: '';
        position: absolute;
        top: -45%;
        right: -8%;
        width: 340px;
        height: 340px;
        background: radial-gradient(circle, rgba(186, 230, 253, 0.26) 0%, rgba(255, 255, 255, 0) 70%);
        pointer-events: none;
    }

    .hero-title {
        font-size: 1.75rem !important;
        font-weight: 800 !important;
        letter-spacing: -0.025em !important;
        margin-bottom: 8px !important;
        color: #ffffff !important;
        line-height: 1.25 !important;
    }

    .hero-subtitle {
        font-size: 0.96rem !important;
        color: #e0f2fe !important;
        font-weight: 400 !important;
        line-height: 1.6 !important;
        max-width: 920px !important;
    }

    /* Live Pulse Status Dot */
    .live-badge {
        display: inline-flex;
        align-items: center;
        gap: 7px;
        background: rgba(255, 255, 255, 0.16) !important;
        border: 1px solid rgba(255, 255, 255, 0.32) !important;
        color: #ffffff !important;
        padding: 4px 12px;
        border-radius: 9999px;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.4px;
        text-transform: uppercase;
        margin-bottom: 10px;
        backdrop-filter: blur(6px);
    }

    /* Live badge di dalam sidebar (latar terang) */
    section[data-testid="stSidebar"] .live-badge {
        background: #ecfdf5 !important;
        border: 1px solid #a7f3d0 !important;
        color: #047857 !important;
    }

    .live-dot {
        width: 8px;
        height: 8px;
        background-color: #34d399;
        border-radius: 50%;
        display: inline-block;
        animation: radarDualPing 2.2s ease-in-out infinite;
    }

    section[data-testid="stSidebar"] .live-dot {
        background-color: #10b981;
    }

    /* ========================================================================== */
    /* 4. CONTAINER CARD STYLING & ELEVASI HALUS                                  */
    /* ========================================================================== */
    .tw-card {
        background: #ffffff !important;
        border: 1px solid var(--border-soft) !important;
        border-radius: 16px !important;
        padding: 22px 24px !important;
        box-shadow: var(--shadow-card) !important;
        margin-bottom: 20px !important;
        transition: transform 0.25s ease, box-shadow 0.25s ease, border-color 0.25s ease !important;
        animation: slideFadeUp 0.4s ease-out !important;
        position: relative !important;
    }

    .tw-card:hover {
        transform: translateY(-2px) !important;
        box-shadow: var(--shadow-hover) !important;
        border-color: var(--border-hover) !important;
    }

    .tw-card-header {
        border-bottom: 1px solid #e8f0fa;
        padding-bottom: 12px;
        margin-bottom: 16px;
    }

    .tw-card h4, .tw-card h5 {
        color: var(--text-primary) !important;
        font-weight: 700 !important;
    }

    .tw-card p {
        color: var(--text-secondary) !important;
        font-weight: 400 !important;
    }

    /* ========================================================================== */
    /* 5. METRIC CARDS MODERN & BERSIH                                            */
    /* ========================================================================== */
    .metric-container {
        display: flex;
        align-items: center;
        background: #ffffff !important;
        border: 1px solid var(--border-soft) !important;
        border-radius: 16px !important;
        padding: 18px 20px !important;
        margin-bottom: 14px !important;
        transition: transform 0.22s ease, box-shadow 0.22s ease, border-color 0.22s ease !important;
        position: relative !important;
        overflow: hidden !important;
        box-shadow: var(--shadow-card) !important;
    }

    .metric-container::before {
        content: '';
        position: absolute;
        top: 10px;
        bottom: 10px;
        left: 0;
        width: 4px;
        background: linear-gradient(180deg, #2563eb, #38bdf8);
        border-radius: 0 4px 4px 0;
        transition: width 0.22s ease;
    }

    .metric-container:hover {
        transform: translateY(-2px) !important;
        box-shadow: var(--shadow-hover) !important;
        border-color: var(--border-hover) !important;
    }

    .metric-container:hover::before {
        width: 5px;
    }

    .metric-card-green::before { background: linear-gradient(180deg, #10b981, #059669) !important; }
    .metric-card-blue::before { background: linear-gradient(180deg, #2563eb, #1d4ed8) !important; }
    .metric-card-amber::before { background: linear-gradient(180deg, #f59e0b, #d97706) !important; }
    .metric-card-purple::before { background: linear-gradient(180deg, #6366f1, #4f46e5) !important; }
    .metric-card-cyan::before { background: linear-gradient(180deg, #0ea5e9, #0284c7) !important; }

    .metric-value {
        font-size: 1.5rem !important;
        font-weight: 800 !important;
        color: var(--text-primary) !important;
        letter-spacing: -0.025em !important;
        margin-top: 4px !important;
    }

    .metric-label {
        font-size: 0.76rem !important;
        font-weight: 700 !important;
        color: var(--text-muted) !important;
        text-transform: uppercase !important;
        letter-spacing: 0.05em !important;
    }

    /* ========================================================================== */
    /* 6. STATUS BADGES CLEAN PASTEL & MUDAH DIBACA                               */
    /* ========================================================================== */
    .badge-ringan {
        background: #ecfdf5 !important;
        color: #065f46 !important;
        padding: 5px 13px !important;
        border-radius: 9999px !important;
        font-size: 0.78rem !important;
        font-weight: 700 !important;
        border: 1px solid #a7f3d0 !important;
        display: inline-block !important;
        transition: transform 0.2s ease, box-shadow 0.2s ease !important;
    }
    .badge-ringan:hover {
        transform: translateY(-1px) !important;
        box-shadow: 0 4px 10px rgba(16, 185, 129, 0.18) !important;
    }

    .badge-sedang {
        background: #fffbeb !important;
        color: #92400e !important;
        padding: 5px 13px !important;
        border-radius: 9999px !important;
        font-size: 0.78rem !important;
        font-weight: 700 !important;
        border: 1px solid #fde68a !important;
        display: inline-block !important;
        transition: transform 0.2s ease, box-shadow 0.2s ease !important;
    }
    .badge-sedang:hover {
        transform: translateY(-1px) !important;
        box-shadow: 0 4px 10px rgba(245, 158, 11, 0.18) !important;
    }

    .badge-berat {
        background: #fef2f2 !important;
        color: #991b1b !important;
        padding: 5px 13px !important;
        border-radius: 9999px !important;
        font-size: 0.78rem !important;
        font-weight: 700 !important;
        border: 1px solid #fecaca !important;
        display: inline-block !important;
        transition: transform 0.2s ease, box-shadow 0.2s ease !important;
    }
    .badge-berat:hover {
        transform: translateY(-1px) !important;
        box-shadow: 0 4px 10px rgba(239, 68, 68, 0.18) !important;
    }

    .badge-ahsp {
        background: #eff6ff !important;
        color: #1d4ed8 !important;
        padding: 5px 13px !important;
        border-radius: 9999px !important;
        font-size: 0.76rem !important;
        font-weight: 700 !important;
        border: 1px solid #bfdbfe !important;
        display: inline-block !important;
        transition: transform 0.2s ease !important;
    }
    .hero-banner .badge-ahsp {
        background: rgba(255, 255, 255, 0.18) !important;
        color: #ffffff !important;
        border: 1px solid rgba(255, 255, 255, 0.3) !important;
        backdrop-filter: blur(6px);
    }

    /* ========================================================================== */
    /* 7. PROSEDUR METODE KERJA / STEPS                                           */
    /* ========================================================================== */
    .repair-steps-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
        gap: 14px;
        margin-top: 10px;
        margin-bottom: 14px;
    }
    .repair-step-card {
        background: #ffffff;
        border: 1px solid var(--border-soft);
        border-top: 3px solid var(--blue-primary);
        border-radius: 14px;
        padding: 16px;
        box-shadow: var(--shadow-card);
        transition: all 0.22s ease;
        display: flex;
        flex-direction: column;
        gap: 8px;
    }
    .repair-step-card:hover {
        transform: translateY(-2px);
        border-color: var(--border-hover);
        box-shadow: var(--shadow-hover);
    }
    .repair-step-badge {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background: #eff6ff;
        color: #1d4ed8;
        border: 1px solid #bfdbfe;
        border-radius: 999px;
        padding: 3px 10px;
        font-size: 0.72rem;
        font-weight: 700;
        width: fit-content;
        letter-spacing: 0.3px;
    }
    .repair-step-body {
        font-size: 0.88rem !important;
        font-weight: 500 !important;
        color: var(--text-primary) !important;
        line-height: 1.55 !important;
    }

    /* ========================================================================== */
    /* 8. INTERACTIVE STATUS GRID UNTUK PENILAIAN KONDISI IKBG                    */
    /* ========================================================================== */
    .ikbg-status-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
        gap: 10px;
        margin-top: 10px;
    }

    .ikbg-status-card {
        padding: 12px 10px;
        border-radius: 12px;
        border: 1px solid var(--border-soft);
        background: #f8fbff;
        text-align: center;
        transition: all 0.22s ease;
    }

    .ikbg-status-card.active-rutin {
        border: 1.5px solid #10b981 !important;
        background: #ecfdf5 !important;
        box-shadow: 0 4px 12px rgba(16, 185, 129, 0.16) !important;
        transform: translateY(-2px) !important;
    }

    .ikbg-status-card.active-preventif {
        border: 1.5px solid #f59e0b !important;
        background: #fffbeb !important;
        box-shadow: 0 4px 12px rgba(245, 158, 11, 0.16) !important;
        transform: translateY(-2px) !important;
    }

    .ikbg-status-card.active-korektif {
        border: 1.5px solid #f97316 !important;
        background: #fff7ed !important;
        box-shadow: 0 4px 12px rgba(249, 115, 22, 0.16) !important;
        transform: translateY(-2px) !important;
    }

    .ikbg-status-card.active-rehabilitatif {
        border: 1.5px solid #ef4444 !important;
        background: #fef2f2 !important;
        box-shadow: 0 4px 12px rgba(239, 68, 68, 0.16) !important;
        transform: translateY(-2px) !important;
    }

    /* ========================================================================== */
    /* 9. PLACEHOLDER UNGGAH FOTO CLEAN & MODERN                                  */
    /* ========================================================================== */
    .upload-placeholder {
        background: linear-gradient(180deg, #ffffff 0%, #f5f9ff 100%);
        border: 1.5px dashed #93c5fd;
        border-radius: 18px;
        padding: 46px 24px;
        text-align: center;
        color: var(--text-secondary);
        transition: all 0.25s ease;
        box-shadow: var(--shadow-card);
    }

    .upload-placeholder:hover {
        border-color: var(--blue-primary);
        background: #eff6ff;
        box-shadow: var(--shadow-hover);
    }

    .floating-icon {
        font-size: 3rem;
        display: inline-block;
        animation: floatSlow 3.5s ease-in-out infinite;
    }

    /* ========================================================================== */
    /* 10. TOMBOL STREAMLIT (CLEAN MODERN BLUE)                                   */
    /* ========================================================================== */
    div.stButton > button,
    div.stDownloadButton > button {
        border-radius: 12px !important;
        font-weight: 700 !important;
        font-size: 0.92rem !important;
        padding: 0.68rem 1.4rem !important;
        transition: all 0.22s ease !important;
        cursor: pointer !important;
        position: relative !important;
        letter-spacing: 0.01em !important;
    }

    /* 1. Tombol Primary (Analisis Deteksi AI): Biru Modern Clean */
    div.stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%) !important;
        color: #ffffff !important;
        border: 1px solid #1d4ed8 !important;
        box-shadow: 0 4px 14px rgba(37, 99, 235, 0.28) !important;
    }

    /* 2. Tombol Download Primary (PDF): Biru Ocean Clean */
    div.stDownloadButton > button[kind="primary"],
    div.stDownloadButton > button[data-testid="baseButton-primary"] {
        background: linear-gradient(135deg, #2563eb 0%, #0284c7 100%) !important;
        color: #ffffff !important;
        border: 1px solid #1d4ed8 !important;
        box-shadow: 0 4px 14px rgba(37, 99, 235, 0.26) !important;
    }

    /* 3. Tombol Download Secondary (PDF): Biru Royal Clean */
    div.stDownloadButton > button[kind="secondary"],
    div.stDownloadButton > button[data-testid="baseButton-secondary"] {
        background: linear-gradient(135deg, #1e40af 0%, #2563eb 100%) !important;
        color: #ffffff !important;
        border: 1px solid #1e40af !important;
        box-shadow: 0 4px 14px rgba(30, 64, 175, 0.24) !important;
    }

    /* 4. Tombol Download Default */
    div.stDownloadButton > button {
        background: linear-gradient(135deg, #2563eb 0%, #0284c7 100%) !important;
        color: #ffffff !important;
        border: 1px solid #2563eb !important;
        box-shadow: 0 4px 14px rgba(37, 99, 235, 0.24) !important;
    }

    /* 5. Tombol Sekunder Non-Download: Putih Bersih dengan Border Biru Lembut */
    div.stButton > button[kind="secondary"] {
        background: #ffffff !important;
        color: var(--text-primary) !important;
        border: 1px solid var(--border-soft) !important;
        box-shadow: 0 1px 3px rgba(15, 41, 66, 0.04) !important;
    }

    /* Warna Teks Kontras di Dalam Tombol */
    div.stDownloadButton > button *,
    div.stDownloadButton > button p,
    div.stDownloadButton > button span,
    div.stDownloadButton > button div,
    div.stDownloadButton > button [data-testid="stMarkdownContainer"] *,
    div.stDownloadButton > button [data-testid="stMarkdownContainer"] p,
    div.stButton > button[kind="primary"] *,
    div.stButton > button[kind="primary"] p,
    div.stButton > button[kind="primary"] span,
    div.stButton > button[kind="primary"] [data-testid="stMarkdownContainer"] *,
    div.stButton > button[kind="primary"] [data-testid="stMarkdownContainer"] p {
        color: #ffffff !important;
        font-weight: 700 !important;
    }

    div.stButton > button[kind="secondary"] *,
    div.stButton > button[kind="secondary"] p,
    div.stButton > button[kind="secondary"] span,
    div.stButton > button[kind="secondary"] [data-testid="stMarkdownContainer"] p {
        color: var(--text-primary) !important;
        font-weight: 600 !important;
    }

    /* Hover States Halus */
    div.stButton > button[kind="primary"]:hover,
    div.stDownloadButton > button:hover {
        transform: translateY(-1px) !important;
        box-shadow: 0 8px 20px rgba(37, 99, 235, 0.34) !important;
        filter: brightness(1.04) !important;
    }
    div.stButton > button[kind="secondary"]:hover {
        background: #f0f7ff !important;
        border-color: #60a5fa !important;
        color: #1d4ed8 !important;
        transform: translateY(-1px) !important;
    }
    div.stButton > button[kind="secondary"]:hover * {
        color: #1d4ed8 !important;
    }

    /* Tab Navigasi Clean Blue */
    div[data-testid="stTabs"] button[data-baseweb="tab"] {
        color: var(--text-muted) !important;
        font-weight: 600 !important;
        font-size: 0.92rem !important;
        padding-bottom: 10px !important;
    }
    div[data-testid="stTabs"] button[data-baseweb="tab"][aria-selected="true"] {
        color: var(--blue-primary) !important;
        font-weight: 700 !important;
        border-bottom-color: var(--blue-primary) !important;
    }

    /* Native Metric Cards Clean */
    div[data-testid="stMetric"] {
        background: #ffffff !important;
        border: 1px solid var(--border-soft) !important;
        border-radius: 14px !important;
        padding: 14px 18px !important;
        box-shadow: var(--shadow-card) !important;
    }
    div[data-testid="stMetricValue"] {
        color: var(--text-primary) !important;
        font-weight: 800 !important;
    }
    div[data-testid="stMetricValue"] > div {
        color: var(--text-primary) !important;
    }
    div[data-testid="stMetricLabel"] p {
        color: var(--text-muted) !important;
        font-weight: 600 !important;
    }

    /* Form Inputs & Selectbox Modern */
    div[data-baseweb="input"],
    div[data-baseweb="base-input"] {
        background-color: #ffffff !important;
        border-color: var(--border-soft) !important;
        border-radius: 10px !important;
        transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
    }
    div[data-baseweb="input"]:focus-within,
    div[data-baseweb="base-input"]:focus-within {
        border-color: var(--blue-primary) !important;
        box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.14) !important;
    }
    div[data-baseweb="input"] input {
        color: var(--text-primary) !important;
        background-color: #ffffff !important;
    }
    div[data-baseweb="select"] > div {
        background-color: #ffffff !important;
        border-color: var(--border-soft) !important;
        border-radius: 10px !important;
        color: var(--text-primary) !important;
    }
    div[data-baseweb="popover"], div[role="listbox"] {
        background-color: #ffffff !important;
        color: var(--text-primary) !important;
        border-radius: 12px !important;
    }
    div[role="option"] {
        color: var(--text-primary) !important;
    }
    textarea {
        color: var(--text-primary) !important;
        background-color: #ffffff !important;
        border-radius: 10px !important;
    }

    /* File Uploader Clean Blue */
    div[data-testid="stFileUploader"] {
        background: #ffffff;
        border: 1.5px dashed #93c5fd;
        border-radius: 16px;
        padding: 18px 18px;
        transition: all 0.25s ease;
        box-shadow: var(--shadow-card);
    }
    div[data-testid="stFileUploader"]:hover {
        border-color: var(--blue-primary);
        background: #f5f9ff;
        box-shadow: var(--shadow-hover);
    }
    div[data-testid="stFileUploaderDropzone"] {
        min-height: 155px !important;
        padding: 20px 16px !important;
        display: flex !important;
        flex-direction: column !important;
        align-items: center !important;
        justify-content: center !important;
        text-align: center !important;
        background: transparent !important;
    }
    .camera-upload-hero {
        background: linear-gradient(135deg, #f0f7ff 0%, #e0effe 100%);
        border: 1px solid #bfdbfe;
        border-radius: 16px;
        padding: 18px 16px 14px 16px;
        text-align: center;
        margin-bottom: 10px;
    }
    .camera-upload-caption {
        text-align: center;
        font-size: 0.85rem;
        font-weight: 600;
        color: #92400e;
        background: #fffbeb;
        border: 1px solid #fde68a;
        border-radius: 10px;
        padding: 8px 12px;
        margin-top: 8px;
        margin-bottom: 14px;
    }

    /* Custom Slim Scrollbars */
    ::-webkit-scrollbar {
        width: 7px;
        height: 7px;
    }
    ::-webkit-scrollbar-track {
        background: #eef4fb;
    }
    ::-webkit-scrollbar-thumb {
        background: #bfd5f2;
        border-radius: 999px;
    }
    ::-webkit-scrollbar-thumb:hover {
        background: #93b8eb;
    }

    /* ========================================================================== */
    /* 11. RESPONSIVE DESIGN (MOBILE & TABLET VIEWPORT FIXES)                     */
    /* ========================================================================== */
    @media (max-width: 768px) {
        .block-container {
            padding-top: 1.25rem !important;
            padding-bottom: 2rem !important;
            padding-left: 0.75rem !important;
            padding-right: 0.75rem !important;
            max-width: 100% !important;
        }

        .hero-banner {
            padding: 20px 18px !important;
            border-radius: 16px !important;
            margin-bottom: 16px !important;
        }
        .hero-title {
            font-size: 1.3rem !important;
            line-height: 1.3 !important;
        }
        .hero-subtitle {
            font-size: 0.86rem !important;
            line-height: 1.5 !important;
        }

        div[data-testid="stHorizontalBlock"] {
            flex-direction: column !important;
            flex-wrap: wrap !important;
            gap: 12px !important;
        }
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {
            min-width: 100% !important;
            width: 100% !important;
            flex: 1 1 100% !important;
            margin-bottom: 4px !important;
        }

        .metric-container {
            padding: 14px 16px !important;
            margin-bottom: 10px !important;
            width: 100% !important;
            box-sizing: border-box !important;
        }
        .metric-value {
            font-size: 1.3rem !important;
            word-break: break-word !important;
        }
        .metric-label {
            font-size: 0.74rem !important;
        }

        .ikbg-status-grid {
            grid-template-columns: repeat(2, 1fr) !important;
            gap: 8px !important;
        }
        .ikbg-status-card {
            padding: 10px 6px !important;
            font-size: 0.8rem !important;
        }

        .tw-card {
            padding: 16px !important;
            border-radius: 14px !important;
            margin-bottom: 16px !important;
        }

        div.stButton > button, div.stDownloadButton > button {
            width: 100% !important;
            padding: 0.7rem 1rem !important;
            font-size: 0.9rem !important;
        }

        div[data-testid="stTable"],
        div[data-testid="stDataFrame"],
        .stTable,
        table {
            width: 100% !important;
            overflow-x: auto !important;
            -webkit-overflow-scrolling: touch !important;
            display: block !important;
        }

        img {
            max-width: 100% !important;
            height: auto !important;
            border-radius: 12px !important;
        }
    }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


# ==================================================================================================
# 2. STRUKTUR & PENGELOLA DATABASE SQLITE (sqlite3)
# ==================================================================================================
DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pemeliharaan_gedung.db")

class DatabaseManager:
    """Kelas pengelola koneksi dan query SQLite untuk riwayat kerusakan bangunan gedung."""

    @staticmethod
    def get_connection() -> sqlite3.Connection:
        conn = sqlite3.connect(DB_FILE, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    @classmethod
    def init_db(cls) -> None:
        """Membuat tabel riwayat_kerusakan sesuai spesifikasi jika belum ada dan memastikan skema termutakhir."""
        with cls.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS riwayat_kerusakan (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tanggal TEXT NOT NULL,
                    nama_gedung TEXT DEFAULT 'Bangunan Gedung',
                    lokasi_lantai TEXT DEFAULT '-',
                    surveyor TEXT DEFAULT 'Surveyor Lapangan',
                    elemen_gedung TEXT NOT NULL,
                    jenis_kerusakan TEXT NOT NULL,
                    kode_ahsp TEXT NOT NULL,
                    volume REAL NOT NULL,
                    satuan TEXT NOT NULL,
                    harga_satuan INTEGER NOT NULL,
                    total_biaya INTEGER NOT NULL,
                    rekomendasi TEXT NOT NULL
                )
            """)
            # Auto-migrasi kolom metadata gedung jika belum ada
            cursor.execute("PRAGMA table_info(riwayat_kerusakan)")
            cols = [info[1] for info in cursor.fetchall()]
            if "nama_gedung" not in cols:
                cursor.execute("ALTER TABLE riwayat_kerusakan ADD COLUMN nama_gedung TEXT DEFAULT 'Bangunan Gedung'")
            if "lokasi_lantai" not in cols:
                cursor.execute("ALTER TABLE riwayat_kerusakan ADD COLUMN lokasi_lantai TEXT DEFAULT '-'")
            if "surveyor" not in cols:
                cursor.execute("ALTER TABLE riwayat_kerusakan ADD COLUMN surveyor TEXT DEFAULT 'Inspektor Lapangan'")
            if "koordinat_lokasi" not in cols:
                cursor.execute("ALTER TABLE riwayat_kerusakan ADD COLUMN koordinat_lokasi TEXT DEFAULT '-'")
            if "objek_inspeksi" not in cols:
                cursor.execute("ALTER TABLE riwayat_kerusakan ADD COLUMN objek_inspeksi TEXT DEFAULT 'Arsitektur'")
            if "luas_total" not in cols:
                cursor.execute("ALTER TABLE riwayat_kerusakan ADD COLUMN luas_total REAL DEFAULT 25.0")
            if "persentase_kerusakan" not in cols:
                cursor.execute("ALTER TABLE riwayat_kerusakan ADD COLUMN persentase_kerusakan REAL DEFAULT 10.0")
            if "tingkat_keparahan" not in cols:
                cursor.execute("ALTER TABLE riwayat_kerusakan ADD COLUMN tingkat_keparahan TEXT DEFAULT 'Sedang'")
            conn.commit()

    @classmethod
    def insert_riwayat(
        cls,
        tanggal: str,
        elemen_gedung: str,
        jenis_kerusakan: str,
        kode_ahsp: str,
        volume: float,
        satuan: str,
        harga_satuan: int,
        total_biaya: int,
        rekomendasi: str,
        nama_gedung: str = "Bangunan Gedung",
        lokasi_lantai: str = "-",
        surveyor: str = "Inspektor Lapangan",
        koordinat_lokasi: str = "-",
        objek_inspeksi: str = "Arsitektur",
        luas_total: float = 25.0,
        persentase_kerusakan: float = 10.0,
        tingkat_keparahan: str = "Sedang"
    ) -> int:
        """Menyimpan data penilaian kondisi kerusakan gedung ke SQLite."""
        with cls.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO riwayat_kerusakan (
                    tanggal, nama_gedung, lokasi_lantai, surveyor,
                    koordinat_lokasi, objek_inspeksi,
                    elemen_gedung, jenis_kerusakan, kode_ahsp,
                    volume, satuan, harga_satuan, total_biaya, rekomendasi,
                    luas_total, persentase_kerusakan, tingkat_keparahan
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                tanggal, nama_gedung, lokasi_lantai, surveyor,
                koordinat_lokasi, objek_inspeksi,
                elemen_gedung, jenis_kerusakan, kode_ahsp,
                volume, satuan, int(harga_satuan), int(total_biaya), rekomendasi,
                float(luas_total), float(persentase_kerusakan), str(tingkat_keparahan)
            ))
            conn.commit()
            return cursor.lastrowid

    @classmethod
    def get_all_riwayat(cls) -> List[Dict[str, Any]]:
        """Mengambil seluruh data riwayat penilaian dari database terurut terbaru."""
        with cls.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM riwayat_kerusakan ORDER BY id DESC")
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    @classmethod
    def delete_riwayat(cls, record_id: int) -> bool:
        """Menghapus satu catatan riwayat berdasarkan ID."""
        with cls.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM riwayat_kerusakan WHERE id = ?", (record_id,))
            conn.commit()
            return cursor.rowcount > 0

    @classmethod
    def clear_all(cls) -> None:
        """Mengosongkan seluruh riwayat kerusakan."""
        with cls.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM riwayat_kerusakan")
            conn.commit()

    @classmethod
    def seed_initial_demo_data(cls) -> None:
        """Menambahkan data sampel realistis untuk demonstrasi pengujian sistem."""
        samples = [
            (
                "2026-11-01 09:30", "Gedung Kuliah Terpadu", "Lantai 2 - Selasar Barat", "Ahmad Fajar, S.T.",
                "-7.005100, 110.438100", "Struktur - Balok Beton Bertulang",
                "Balok Beton Bertulang", "Retak Diagonal Geser/Lentur Balok", "A.4.1.1.18.JT",
                4.5, "m'", 256784, 1155528,
                "Injeksi resin epoxy bertekanan rendah pada balok lantai 2 as C-4 untuk mengembalikan monolititas beton.",
                18.0, 25.0
            ),
            (
                "2026-11-02 11:15", "Gedung Kuliah Terpadu", "Lantai 1 - Ruang 103", "Ahmad Fajar, S.T.",
                "-7.005100, 110.438100", "Arsitektur - Dinding dan Partisi",
                "Dinding dan Partisi", "Retak Rambut", "A.4.4.1.25.JT",
                3.0, "m2", 154128, 462384,
                "Pengerokan cat lama (D.1), pencucian (D.2), pendempulan dinding (C.4), dan pengecatan ulang tembok lama (D.5).",
                32.0, 9.4
            ),
            (
                "2026-11-03 14:00", "Gedung Kuliah Terpadu", "Lantai 1 - Ruang 105", "Ahmad Fajar, S.T.",
                "-7.005100, 110.438100", "Arsitektur - Lantai",
                "Lantai", "Pecah (1 Keramik 60x60)", "A.4.4.3.02.JT",
                0.36, "m2", 159617, 57462,
                "Pembongkaran 1 keping keramik pecah (E.3) secara hati-hati dengan gerinda nat, lalu pasang ulang Homogenous Tile 60x60 cm (E.1).",
                20.0, 1.8
            ),
            (
                "2026-11-04 10:45", "Gedung Kuliah Terpadu", "Lantai Dasar - Kolom K-02", "Ahmad Fajar, S.T.",
                "-7.005100, 110.438100", "Struktur - Kolom Struktur Beton",
                "Kolom Struktur Beton", "Spalling / Beton Terkelupas & Tulangan Terbuka", "A.4.1.1.20.JT",
                3.2, "m2", 381821, 1221827,
                "Chipping beton rapuh, pembersihan karat tulangan baja, pelapisan zinc-rich primer, dan patching polymer mortar.",
                8.0, 40.0
            )
        ]
        with cls.get_connection() as conn:
            cursor = conn.cursor()
            for s in samples:
                cursor.execute("""
                    INSERT INTO riwayat_kerusakan (
                        tanggal, nama_gedung, lokasi_lantai, surveyor,
                        koordinat_lokasi, objek_inspeksi,
                        elemen_gedung, jenis_kerusakan, kode_ahsp,
                        volume, satuan, harga_satuan, total_biaya, rekomendasi,
                        luas_total, persentase_kerusakan
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, s)
            conn.commit()

# Inisialisasi Database saat aplikasi dimuat
DatabaseManager.init_db()


# ==================================================================================================
# 3. BASIS DATA & PENGETAHUAN TEKNIK SIPIL: AHSP JAWA TENGAH 2025 (SE 73/SE/Dk/2023 & PERWAL SEMARANG 55/2025)
# ==================================================================================================
def _make_ahsp(
    kode: str,
    bidang: str,
    kategori: str,
    elemen_terkait: str,
    sub_kerusakan: str,
    nama: str,
    satuan: str,
    tingkat_keparahan: str,
    bobot_fisik: float,
    bobot_fungsi: float,
    is_struktural: bool,
    upah: List[Dict[str, Any]],
    bahan: List[Dict[str, Any]],
    langkah_kerja: List[str],
    rekomendasi: str,
    keterangan: str = "",
    penyebab: Optional[List[str]] = None
) -> Dict[str, Any]:
    """Menyusun item AHSP terstandar dengan kalkulasi HSP otomatis (upah + bahan/alat + Biaya Umum & Keuntungan 10%)."""
    subtotal_upah = sum(float(u["koef"]) * float(u["harga_satuan"]) for u in upah)
    subtotal_bahan = sum(float(b["koef"]) * float(b["harga_satuan"]) for b in bahan)
    dasar = subtotal_upah + subtotal_bahan
    overhead = dasar * 0.10
    hsp = int(round(dasar + overhead))
    return {
        "kode": kode,
        "bidang": bidang,
        "kategori": kategori,
        "elemen_terkait": elemen_terkait,
        "sub_kerusakan": sub_kerusakan,
        "nama": nama,
        "satuan": satuan,
        "harga_satuan": hsp,
        "subtotal_upah": int(round(subtotal_upah)),
        "subtotal_bahan": int(round(subtotal_bahan)),
        "overhead_10": int(round(overhead)),
        "overhead_15": int(round(overhead)),  # Alias kompatibilitas (Biaya Umum & Keuntungan 10% AHSP 2025)
        "jenis_kerusakan": (
            sub_kerusakan
            if (
                not is_struktural
                and (
                    elemen_terkait.lower() in sub_kerusakan.lower()
                    or " pada " in sub_kerusakan.lower()
                    or any(w in sub_kerusakan.lower() for w in ("dinding", "plafon", "lantai", "atap", "pintu", "jendela", "kusen", "keramik", "genteng", "talang", "nok", "plint", "kaca", "karet"))
                )
            )
            else f"{sub_kerusakan} pada {elemen_terkait}"
        ),
        "tingkat_keparahan": tingkat_keparahan,
        "bobot_fisik": bobot_fisik,
        "bobot_fungsi": bobot_fungsi,
        "is_struktural": is_struktural,
        "koefisien_upah": upah,
        "koefisien_bahan": bahan,
        "keterangan": keterangan,
        "penyebab": penyebab or [],
        "langkah_kerja": langkah_kerja,
        "rekomendasi": rekomendasi,
    }


# Standarisasi Harga Satuan Dasar Upah - Perwal Semarang No. 55 Tahun 2025 (TA 2026, Belum Termasuk PPN)
UPAH_JATENG = {
    "Pekerja": 145000,         # L.01.01 Pekerja (25 Hari Kerja/Bulan)
    "Tukang": 160000,          # L.02.01 - L.02.16 / L.16.01 Tukang (Batu/Kayu/Besi/Cat/Aluminium/Keramik/Pipa)
    "Tukang_Ahli": 160000,     # L.02.01 - L.02.16 Tukang Terampil / Konstruksi
    "Kepala_Tukang": 170000,   # L.03.01 Kepala Tukang
    "Mandor": 170000,          # L.04.01 Mandor
}

# Standarisasi Harga Satuan Dasar Bahan & Alat - Perwal Semarang No. 55 Tahun 2025 (TA 2026, Belum Termasuk PPN)
BAHAN_SEMARANG_2026 = {
    "Air": 200,                        # M.1 (Ltr)
    "Ampelas": 4300,                   # M.20 (Lbr)
    "Kuas": 15800,                     # M.41 (Buah)
    "Scrap_Dinding": 2900,             # A.257 (Buah)
    "Sikat_Besi": 2950,                # A.260 (Buah)
    "Masking_Tape": 7500,              # A.258 (Buah)
    "Karet_Kaca": 56400,               # A.259 (Roll)
    "Dempul": 35500,                   # M.144 (Kg)
    "Plamur_Kayu": 32000,              # M.136 (Kg)
    "Wood_Filler": 58000,              # M.343 (Kg)
    "Woodstain": 96000,                # M.344 (Kg)
    "Cat_Dasar": 47300,                # M.70 (Kg)
    "Cat_Antara": 68000,               # M.67 (Kg)
    "Cat_Penutup_Interior": 55400,     # M.74 (Kg)
    "Cat_Plafond": 45700,              # M.75 (Kg)
    "Cat_Besi": 67200,                 # M.68 (Kg)
    "Cat_Galvanis": 80000,             # M.69 (Kg)
    "Cat_Zyncromate": 41600,           # M.77 (Kg)
    "Cat_Kayu": 55000,                 # M.72 (Kg)
    "Cat_Finish_Kayu": 50800,          # M.73 (Kg)
    "Cat_Epoxy": 105500,               # M.71 (Ltr)
    "Menie_Besi": 66391,               # M.112 (Kg)
    "Menie_Kayu": 66391,               # M.113 (Kg)
    "Politur_Jadi": 61300,             # M.142 (Ltr)
    "Tinner": 25500,                   # M.123 (Ltr)
    "Cairan_Primer": 55250,            # M.191 (Kg)
    "Cairan_Perontok_Karat": 130000,   # M.380 (Kg)
    "Sabun": 18400,                    # M.368 (Kg)
    "Minyak_Pelumas": 45600,           # M.114 (Ltr)
    "Semen_Portland": 1400,            # M.53 (Kg)
    "Semen_Warna": 13100,              # M.55 (Kg)
    "Semen_Grout_NonShrink": 3900,     # M.51 (Kg)
    "Mortar_Siap_Pakai": 1850,         # M.121 (Kg)
    "Mortar_Perekat": 2543,            # M.120 (Kg)
    "Polymer_Mortar": 21400,           # M.416 (Kg)
    "Polimer_Latex": 80000,            # M.415 (Ltr)
    "Additive": 35200,                 # M.58 (Ltr)
    "Epoxy_Resin": 95000,              # M.80 (Kg)
    "Epoxy_Sealant": 134800,           # M.81 (Kg)
    "Epoxy_Resin_Grout": 3900,         # M.386 (Kg)
    "Lem_Epoxy": 235000,               # M.108 (Kg)
    "Lem_Kayu": 23000,                 # M.110 (Kg)
    "Sealant": 39600,                  # M.650 / M.652 (Tube)
    "Joint_Sealant": 27000,            # M.411 (Kg)
    "Performed_Joint_Sealant": 29000,  # M.412 (m)
    "Waterproofing_Acrylic": 90600,    # M.339 (Kg)
    "Waterproofing_Membran": 52000,    # M.341 (m2)
    "Waterproofing_Semen": 16000,      # M.342 (Kg)
    "Papan_Gipsum": 87450,             # M.539 (Lbr)
    "Hollow_Galvanis": 11100,          # M.133 / M.488 (m)
    "List_Gypsum": 13100,              # M.222 (m)
    "Paku_Sekrup": 150.24,             # M.100 (Buah)
    "Paku_Sekrup_Fixer": 162,          # M.101 (Buah)
    "Paku": 20080,                     # M.85 (Kg)
    "Paku_1_25": 20080,                # M.86 (Kg)
    "Paku_5_10": 23850,                # M.89 (Kg)
    "Kawat_Las": 42250,                # M.472 (Kg)
    "Palu": 25000,                     # A.143 (Buah)
    "Soda_Api": 19600,                 # M.139 (Kg)
    "Pengencer": 18700,                # M.124 (Ltr)
    "Pasir_Pasang": 384800,            # M.47 (m3)
    "Kayu_Meranti": 6633300,           # M.503 / M.519 (m3)
    "Papan_Kayu": 6633300,             # M.540 (m3)
    "Papan_Kayu_II": 6633300,          # M.542 (m3)
    "Balok_Kayu_6x12": 9500000,        # M.506 (m3)
    "Kaca_Polos_5mm": 125600,          # M.623 (m2)
    "Jendela_Nako_Aluminium": 252600,  # M.207 (m2)
    "Profil_Aluminium_4in": 129000,    # M.642 (m)
    "Cutting_Stiker": 10000,           # M.189 (Set)
    "Keramik_20x20": 2200,             # M.216 (Buah)
    "Keramik_40x40": 9000,             # M.218 (Buah)
    "Homogeneous_Tile_60x60": 8900,    # M.332 (Buah)
    "Plint_Homogeneous_Tile": 10321.43,# M.250 (Buah)
    "Plint_Keramik_40": 13700,         # M.254 (Buah)
    "Plint_Keramik_60": 16600,         # M.255 (Buah)
    "Genteng_Beton": 7900,             # M.195 (Buah)
    "Genteng_Kodok": 4400,             # M.197 (Buah)
    "Genteng_Bubung": 9800,            # M.196 (Buah)
    "Atap_Metal": 49300,               # M.162 (m2)
    "Nok_Genteng_Beton": 9600,         # M.230 (Buah)
    "Nok_Standar": 41000,              # M.238 (Buah)
    "Seng_Pelat": 70200,               # M.300 (m)
    "Baja_Ringan_C75": 16617,          # M.438 (m)
    "Alat_Bantu": 50000,               # A.1 (set)
}

# ==================================================================================================
# TABEL RESMI AHSP JAWA TENGAH 2025 (SE NO. 73/SE/Dk/2023 & PERWAL SEMARANG NO. 55 TAHUN 2025)
# Biaya Umum dan Keuntungan = 10% x (Tenaga Kerja + Bahan + Peralatan)
# ==================================================================================================
AHSP_JATENG_2025: Dict[str, Dict[str, Any]] = {
    # A. PEKERJAAN PENUTUP ATAP
    "A.1": {
        "uraian": "Pemasangan 1 m2 Atap Genteng Kodok Glazuur",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.1500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang Kayu (L.02.04)", "koef": 0.0750, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0075, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0030, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Genteng Kodok (M.197)", "koef": 25.0000, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Genteng_Kodok"]},
        ],
    },
    "A.2": {
        "uraian": "Pemasangan 1 m' Nok/Bubung Genteng Kodok Glazuur",
        "satuan": "m'",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.4000, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang Kayu (L.02.04)", "koef": 0.2000, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0200, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0067, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Genteng Bubung (M.196)", "koef": 5.0000, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Genteng_Bubung"]},
            {"bahan": "Semen Portland (M.53)", "koef": 8.0000, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Semen_Portland"]},
            {"bahan": "Pasir Pasang (M.47)", "koef": 0.0320, "satuan": "m3", "harga_satuan": BAHAN_SEMARANG_2026["Pasir_Pasang"]},
        ],
    },
    "A.3": {
        "uraian": "Pemasangan 1 m' Talang Datar/Jurai Seng BJLS 28 Lebar 90 cm",
        "satuan": "m'",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.2000, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang Kayu (L.02.04)", "koef": 0.2000, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0200, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0067, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Seng Pelat (M.300)", "koef": 1.0500, "satuan": "m", "harga_satuan": BAHAN_SEMARANG_2026["Seng_Pelat"]},
            {"bahan": "Paku 1 - 2.5 cm (M.86)", "koef": 0.0150, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Paku_1_25"]},
            {"bahan": "Papan Kayu Kelas II (M.542)", "koef": 0.0190, "satuan": "m3", "harga_satuan": BAHAN_SEMARANG_2026["Papan_Kayu_II"]},
        ],
    },
    "A.4": {
        "uraian": "Pencucian 1 m2 Bidang Permukaan Atap",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.1500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0075, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Sabun (M.368)", "koef": 0.0500, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Sabun"]},
        ],
    },
    # B. PEKERJAAN LANGIT-LANGIT PLAFON
    "B.1": {
        "uraian": "Pemasangan 1 m2 Langit-langit (Plafon) Papan Gypsum Tebal 9 mm",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.1000, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang Kayu (L.02.04)", "koef": 0.0500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0050, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0017, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Papan Gipsum 120x240cm (M.539)", "koef": 0.3640, "satuan": "Lbr", "harga_satuan": BAHAN_SEMARANG_2026["Papan_Gipsum"]},
            {"bahan": "Paku Sekrup (M.100)", "koef": 0.0150, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Paku_Sekrup"]},
        ],
    },
    "B.2": {
        "uraian": "Pemasangan 1 m' List Langit-langit (Plafon) Gypsum",
        "satuan": "m'",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.0250, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang Kayu (L.02.04)", "koef": 0.0250, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0025, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0008, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "List Gypsum (M.222)", "koef": 0.3640, "satuan": "m", "harga_satuan": BAHAN_SEMARANG_2026["List_Gypsum"]},
            {"bahan": "Paku (M.85)", "koef": 0.0150, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Paku"]},
        ],
    },
    "B.3": {
        "uraian": "Pemasangan 1 m2 Rangka Besi Hollow Galvanis 40.40 mm Modul 60x60 cm",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.3500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang Besi (L.02.05)", "koef": 0.3500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0350, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0117, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Rangka Metal Hollow 40.40mm (M.488)", "koef": 4.0000, "satuan": "m", "harga_satuan": BAHAN_SEMARANG_2026["Hollow_Galvanis"]},
            {"bahan": "Kawat Las (M.472)", "koef": 0.0500, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Kawat_Las"]},
        ],
    },
    "B.4": {
        "uraian": "Pembersihan Langit-langit dan List (Plafon)",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.1500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0075, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Ampelas (M.20)", "koef": 0.1000, "satuan": "Lbr", "harga_satuan": BAHAN_SEMARANG_2026["Ampelas"]},
        ],
    },
    "B.5": {
        "uraian": "Pembongkaran Langit-langit (Plafon)",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.3500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang (L.02.01)", "koef": 0.3500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0350, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0117, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Palu (A.143)", "koef": 0.1000, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Palu"]},
        ],
    },
    "B.6": {
        "uraian": "Pendempulan Langit-langit (Plafon)",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.3500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0117, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Dempul (M.144)", "koef": 0.2000, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Dempul"]},
            {"bahan": "Scrap Dinding (A.257)", "koef": 0.1000, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Scrap_Dinding"]},
        ],
    },
    # C. PEKERJAAN DINDING DAN PARTISI
    "C.1": {
        "uraian": "Pembongkaran Lapisan Dinding",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.2000, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang (L.02.01)", "koef": 0.1000, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0100, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0033, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Palu (A.143)", "koef": 0.0033, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Palu"]},
        ],
    },
    "C.2": {
        "uraian": "Pemasangan 1 m2 Plesteran 1SP : 3PP Tebal 15 mm",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.2000, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang (L.02.01)", "koef": 0.1000, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0100, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0033, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Semen Portland (M.53)", "koef": 15.5040, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Semen_Portland"]},
            {"bahan": "Pasir Pasang (M.47)", "koef": 0.0230, "satuan": "m3", "harga_satuan": BAHAN_SEMARANG_2026["Pasir_Pasang"]},
        ],
    },
    "C.3": {
        "uraian": "Pemasangan 1 m2 Acian",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.2000, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang (L.02.01)", "koef": 0.1000, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0100, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0033, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Semen Portland (M.53)", "koef": 3.2500, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Semen_Portland"]},
        ],
    },
    "C.4": {
        "uraian": "Pendempulan Dinding",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.3500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0117, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Dempul (M.144)", "koef": 0.2000, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Dempul"]},
            {"bahan": "Scrap Dinding (A.257)", "koef": 0.1000, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Scrap_Dinding"]},
        ],
    },
    # D. PEKERJAAN PENGECATAN DAN PELITURAN
    "D.1": {
        "uraian": "Pengikisan/Pengerokan 1 m2 Permukaan Cat Lama",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.1500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0075, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Soda Api (M.139)", "koef": 0.0500, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Soda_Api"]},
        ],
    },
    "D.2": {
        "uraian": "Pencucian 1 m2 Bidang Permukaan Tembok yang Pernah Dicat",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.1500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0075, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Sabun (M.368)", "koef": 0.0500, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Sabun"]},
        ],
    },
    "D.3": {
        "uraian": "Pengerokan 1 m2 Karat pada Permukaan Baja Cara Manual",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.1500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0075, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Cairan Perontok Karat (M.380)", "koef": 0.0500, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Cairan_Perontok_Karat"]},
        ],
    },
    "D.4": {
        "uraian": "Pengecatan 1 m2 Bidang Kayu Baru (1 Plamuur, 1 Cat Dasar, 2 Cat Penutup)",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.0700, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang Cat (L.02.08)", "koef": 0.0090, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0009, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0003, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Menie Kayu (M.113)", "koef": 0.2000, "satuan": "Kg", "harga_satuan": 66391.30},
            {"bahan": "Plamur Kayu (M.136)", "koef": 0.1500, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Plamur_Kayu"]},
            {"bahan": "Cat Dasar (M.70)", "koef": 0.1700, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Cat_Dasar"]},
            {"bahan": "Cat Kayu (M.72)", "koef": 0.2600, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Cat_Kayu"]},
            {"bahan": "Pengencer (M.124)", "koef": 0.0300, "satuan": "Ltr", "harga_satuan": BAHAN_SEMARANG_2026["Pengencer"]},
            {"bahan": "Kuas (M.41)", "koef": 0.0100, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Kuas"]},
            {"bahan": "Ampelas (M.20)", "koef": 0.2000, "satuan": "Lbr", "harga_satuan": BAHAN_SEMARANG_2026["Ampelas"]},
            # Penyesuaian: dokumen AHSP mencetak Jumlah D = Rp 13.468,00 (HSP Rp 14.814,80) dan konsisten di HSP & RAB.
            {"bahan": "Penyesuaian angka sesuai dokumen AHSP (D = Rp 13.468,00)", "koef": 1.0000, "satuan": "ls", "harga_satuan": -40324.26},
        ],
    },
    "D.5": {
        "uraian": "Pengecatan 1 m2 Tembok Lama (1 Lapis Cat Dasar, 2 Lapis Cat Penutup)",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.0500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang Cat (L.02.08)", "koef": 0.0500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0050, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0017, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Cat Dasar (M.70)", "koef": 0.1200, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Cat_Dasar"]},
            {"bahan": "Cat Penutup Interior (M.74)", "koef": 0.1800, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Cat_Penutup_Interior"]},
        ],
    },
    "D.6": {
        "uraian": "Pengecatan 1 m2 Permukaan Baja Galvanis 3 Lapis Cat Terakhir secara Semprot",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.2000, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang Cat (L.02.08)", "koef": 0.2000, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0200, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0067, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Cat Dasar (M.70)", "koef": 0.3000, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Cat_Dasar"]},
            {"bahan": "Pengencer (M.124)", "koef": 0.0100, "satuan": "Ltr", "harga_satuan": BAHAN_SEMARANG_2026["Pengencer"]},
        ],
    },
    "D.7": {
        "uraian": "Pengecatan 1 m2 Plafond (1 Lapis Cat Dasar dan 2 Lapis Cat Penutup)",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.0625, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang Cat (L.02.08)", "koef": 0.0625, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0063, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0021, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Cat Dasar (M.70)", "koef": 0.1200, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Cat_Dasar"]},
            {"bahan": "Cat Penutup Interior (M.74)", "koef": 0.1800, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Cat_Penutup_Interior"]},
        ],
    },
    # E. PEKERJAAN PENUTUP LANTAI
    "E.1": {
        "uraian": "Pemasangan 1 m2 Lantai Homogenous Tile Ukuran 60 x 60 cm (1SP : 2PP)",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.2500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang (L.02.01)", "koef": 0.0833, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0083, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0028, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Homogeneous Tile Uk. 60x60cm (M.332)", "koef": 2.9170, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Homogeneous_Tile_60x60"]},
            {"bahan": "Semen Portland (M.53)", "koef": 13.6320, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Semen_Portland"]},
            {"bahan": "Semen Warna (M.55)", "koef": 1.5000, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Semen_Warna"]},
            {"bahan": "Pasir Pasang (M.47)", "koef": 0.0270, "satuan": "m3", "harga_satuan": BAHAN_SEMARANG_2026["Pasir_Pasang"]},
        ],
    },
    "E.2": {
        "uraian": "Pemasangan 1 m' Plint Homogenous Tile Ukuran 10 s.d. 15 cm x 60 cm (1SP : 2PP)",
        "satuan": "m'",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.0714, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang (L.02.01)", "koef": 0.0357, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0036, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0012, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Plint Homogeneous Tile 10-15x60cm (M.250)", "koef": 1.7500, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Plint_Homogeneous_Tile"]},
            {"bahan": "Semen Portland (M.53)", "koef": 1.7040, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Semen_Portland"]},
            {"bahan": "Semen Warna (M.55)", "koef": 0.1880, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Semen_Warna"]},
            {"bahan": "Pasir Pasang (M.47)", "koef": 0.0030, "satuan": "m3", "harga_satuan": BAHAN_SEMARANG_2026["Pasir_Pasang"]},
        ],
    },
    "E.3": {
        "uraian": "Pembongkaran 1 m2 Keramik Lantai",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.0714, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang (L.02.01)", "koef": 0.0357, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0036, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0012, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Palu (A.143)", "koef": 0.0670, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Palu"]},
        ],
    },
    "E.4": {
        "uraian": "Pembersihan 1 m2 Keramik Lantai Berkerak dan Kotor",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.1500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0075, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Soda Api (M.139)", "koef": 0.0030, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Soda_Api"]},
            {"bahan": "Scrap Dinding (A.257)", "koef": 0.1000, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Scrap_Dinding"]},
            {"bahan": "Sikat Besi (A.260)", "koef": 0.1000, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Sikat_Besi"]},
        ],
    },
    "E.5": {
        "uraian": "Pengisian Nat Keramik Lantai",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.1500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0075, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Dempul (M.144)", "koef": 0.0030, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Dempul"]},
            {"bahan": "Scrap Dinding (A.257)", "koef": 0.1000, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Scrap_Dinding"]},
        ],
    },
    # F. PEKERJAAN DINDING KERAMIK
    "F.1": {
        "uraian": "Pemasangan 1 m2 Dinding Keramik 20 x 20 cm (1SP : 2PP)",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.0714, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang (L.02.01)", "koef": 0.0357, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0036, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0012, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Keramik Uk. 20x20cm (M.216)", "koef": 26.0000, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Keramik_20x20"]},
            {"bahan": "Semen Portland (M.53)", "koef": 9.3000, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Semen_Portland"]},
            {"bahan": "Pasir Pasang (M.47)", "koef": 0.0180, "satuan": "m3", "harga_satuan": BAHAN_SEMARANG_2026["Pasir_Pasang"]},
            {"bahan": "Semen Warna (M.55)", "koef": 1.9400, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Semen_Warna"]},
            {"bahan": "Scrap Dinding (A.257)", "koef": 0.1000, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Scrap_Dinding"]},
            {"bahan": "Sikat Besi (A.260)", "koef": 0.1000, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Sikat_Besi"]},
        ],
    },
    "F.2": {
        "uraian": "Pembongkaran 1 m2 Keramik Dinding",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.0714, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang (L.02.01)", "koef": 0.0357, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0036, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0012, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Palu (A.143)", "koef": 0.0670, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Palu"]},
        ],
    },
    "F.3": {
        "uraian": "Pembersihan 1 m2 Keramik Dinding Berkerak dan Kotor",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.1500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0075, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Soda Api (M.139)", "koef": 0.0030, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Soda_Api"]},
            {"bahan": "Scrap Dinding (A.257)", "koef": 0.1000, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Scrap_Dinding"]},
            {"bahan": "Sikat Besi (A.260)", "koef": 0.1000, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Sikat_Besi"]},
        ],
    },
    "F.4": {
        "uraian": "Pengisian Nat Keramik Dinding",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.1500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0075, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Dempul (M.144)", "koef": 0.0030, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Dempul"]},
            {"bahan": "Scrap Dinding (A.257)", "koef": 0.1000, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Scrap_Dinding"]},
        ],
    },
    # G. PEKERJAAN PINTU DAN JENDELA
    "G.1": {
        "uraian": "Pencucian 1 buah Pintu dan Jendela",
        "satuan": "buah",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.1500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0075, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Sabun (M.368)", "koef": 0.0500, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Sabun"]},
        ],
    },
    "G.2": {
        "uraian": "Pembuatan 1 m2 Pintu dan Jendela Jalusi Kayu Kelas I atau II",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 1.0000, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang Kayu (L.02.04)", "koef": 3.0000, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.3000, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.1000, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Papan Kayu (M.540)", "koef": 0.0640, "satuan": "m3", "harga_satuan": BAHAN_SEMARANG_2026["Papan_Kayu"]},
            {"bahan": "Lem Kayu (M.110)", "koef": 0.5000, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Lem_Kayu"]},
        ],
    },
    "G.3": {
        "uraian": "Pemasangan 1 m2 Jendela Nako Aluminium",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.2000, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang (L.02.01)", "koef": 0.2000, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0200, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0070, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Jendela Nako Rangka Aluminium (M.207)", "koef": 1.1000, "satuan": "m2", "harga_satuan": BAHAN_SEMARANG_2026["Jendela_Nako_Aluminium"]},
            {"bahan": "Paku Sekrup (M.100)", "koef": 10.0000, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Paku_Sekrup"]},
        ],
    },
    "G.4": {
        "uraian": "Pemasangan 1 m' Kusen Aluminium",
        "satuan": "m'",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.0430, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang Aluminium (L.02.02)", "koef": 0.0430, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0040, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0010, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Profil Aluminium 4 inch (M.642)", "koef": 1.1000, "satuan": "m", "harga_satuan": BAHAN_SEMARANG_2026["Profil_Aluminium_4in"]},
            {"bahan": "Paku Sekrup Fixer (M.101)", "koef": 2.0000, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Paku_Sekrup_Fixer"]},
            {"bahan": "Sealant (M.650)", "koef": 0.0600, "satuan": "Tube", "harga_satuan": BAHAN_SEMARANG_2026["Sealant"]},
        ],
    },
    "G.5": {
        "uraian": "Pembuatan dan Pemasangan 1 m' Kusen Pintu/Jendela Kayu Kelas I (6x12 cm)",
        "satuan": "m'",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.2857, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang Kayu (L.02.04)", "koef": 0.1429, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0143, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0048, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Balok Kayu 6x12 cm (M.506)", "koef": 0.0086, "satuan": "m3", "harga_satuan": BAHAN_SEMARANG_2026["Balok_Kayu_6x12"]},
            {"bahan": "Paku 5 - 10 cm (M.89)", "koef": 0.1276, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Paku_5_10"]},
            {"bahan": "Lem Kayu (M.110)", "koef": 1.0000, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Lem_Kayu"]},
        ],
    },
    "G.6": {
        "uraian": "Pengikisan/Pengerokan Sealant",
        "satuan": "m'",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.1500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0075, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Soda Api (M.139)", "koef": 0.0500, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Soda_Api"]},
        ],
    },
    "G.7": {
        "uraian": "Pemasangan Sealant",
        "satuan": "m'",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.1500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0075, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Silicone Sealant 300 ml (M.652)", "koef": 0.0500, "satuan": "Tube", "harga_satuan": BAHAN_SEMARANG_2026["Sealant"]},
            {"bahan": "Masking Tape (A.258)", "koef": 0.0500, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Masking_Tape"]},
        ],
    },
    "G.8": {
        "uraian": "Pembongkaran dan Pembersihan Karet Jendela",
        "satuan": "m'",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.1500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0075, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Cutting Stiker (M.189)", "koef": 0.1000, "satuan": "Set", "harga_satuan": BAHAN_SEMARANG_2026["Cutting_Stiker"]},
        ],
    },
    "G.9": {
        "uraian": "Pemasangan Karet Jendela",
        "satuan": "m'",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.1500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0075, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Karet Kaca (A.259)", "koef": 0.0500, "satuan": "Roll", "harga_satuan": BAHAN_SEMARANG_2026["Karet_Kaca"]},
        ],
    },
    # H. PEKERJAAN KACA
    "H.1": {
        "uraian": "Pemasangan 1 m2 Kaca Polos Tebal 5 mm",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.0150, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Tukang (L.02.01)", "koef": 0.1500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang"]},
            {"tenaga": "Kepala Tukang (L.03.01)", "koef": 0.0150, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0050, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Kaca Polos 5 mm (M.623)", "koef": 1.1000, "satuan": "m2", "harga_satuan": BAHAN_SEMARANG_2026["Kaca_Polos_5mm"]},
            {"bahan": "Silicone Sealant 300 ml (M.652)", "koef": 0.0500, "satuan": "Tube", "harga_satuan": BAHAN_SEMARANG_2026["Sealant"]},
        ],
    },
    "H.2": {
        "uraian": "Pembongkaran Kaca",
        "satuan": "m2",
        "upah": [
            {"tenaga": "Pekerja (L.01.01)", "koef": 0.1500, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
            {"tenaga": "Mandor (L.04.01)", "koef": 0.0075, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
        ],
        "bahan": [
            {"bahan": "Palu (A.143)", "koef": 0.1000, "satuan": "Buah", "harga_satuan": BAHAN_SEMARANG_2026["Palu"]},
        ],
    },
}


def _compose_ahsp_2025(codes: List[str]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Menggabungkan koefisien upah dan bahan/alat dari satu atau beberapa analisa AHSP_JATENG_2025 tanpa duplikasi baris."""
    upah_map: Dict[Tuple[str, str, float], float] = {}
    bahan_map: Dict[Tuple[str, str, float], float] = {}
    for c in codes:
        spec = AHSP_JATENG_2025[c]
        for u in spec["upah"]:
            key = (u["tenaga"], u["satuan"], float(u["harga_satuan"]))
            upah_map[key] = round(upah_map.get(key, 0.0) + float(u["koef"]), 6)
        for b in spec["bahan"]:
            key = (b["bahan"], b["satuan"], float(b["harga_satuan"]))
            bahan_map[key] = round(bahan_map.get(key, 0.0) + float(b["koef"]), 6)
    upah_list = [
        {"tenaga": k[0], "koef": v, "satuan": k[1], "harga_satuan": k[2]}
        for k, v in upah_map.items()
    ]
    bahan_list = [
        {"bahan": k[0], "koef": v, "satuan": k[1], "harga_satuan": k[2]}
        for k, v in bahan_map.items()
    ]
    return upah_list, bahan_list


# Rekapitulasi Harga Satuan Pekerjaan (HSP) Resmi - Rencana Anggaran Biaya (A.1 s.d. H.2)
HSP_RESMI_2025: Dict[str, Dict[str, Any]] = {
    "A.1": {"kategori": "Pekerjaan Penutup Atap", "uraian": "Pemasangan 1 m2 Atap Genteng Kodok Glazuur", "satuan": "m2", "hsp": 160088.50},
    "A.2": {"kategori": "Pekerjaan Penutup Atap", "uraian": "Pemasangan 1 m' Nok/Bubung Genteng Kodok Glazuur", "satuan": "m'", "hsp": 183757.86},
    "A.3": {"kategori": "Pekerjaan Penutup Atap", "uraian": "Pemasangan 1 m' Talang Datar/Jurai Seng BJLS 28 Lebar 90 cm", "satuan": "m'", "hsp": 292141.19},
    "A.4": {"kategori": "Pekerjaan Penutup Atap", "uraian": "Pencucian 1 m2 Bidang Permukaan Atap", "satuan": "m2", "hsp": 26339.50},
    "B.1": {"kategori": "Pekerjaan Langit-langit Plafon", "uraian": "Pemasangan 1 m2 Langit-langit (Plafon) Papan Gypsum, Tebal 9 mm", "satuan": "m2", "hsp": 61020.36},
    "B.2": {"kategori": "Pekerjaan Langit-langit Plafon", "uraian": "Pemasangan 1 m' List Langit-langit (Plafon) Gypsum", "satuan": "m'", "hsp": 14581.16},
    "B.3": {"kategori": "Pekerjaan Langit-langit Plafon", "uraian": "Pemasangan 1 m2 Rangka Besi Hollow Galvanis 40.40 mm, Modul 60 x 60 cm, untuk Langit-langit (Plafon)", "satuan": "m2", "hsp": 177321.65},
    "B.4": {"kategori": "Pekerjaan Langit-langit Plafon", "uraian": "Pembersihan Langit-langit dan List (Plafon)", "satuan": "m2", "hsp": 25800.50},
    "B.5": {"kategori": "Pekerjaan Langit-langit Plafon", "uraian": "Pembongkaran Langit-langit (Plafon)", "satuan": "m2", "hsp": 128907.90},
    "B.6": {"kategori": "Pekerjaan Langit-langit Plafon", "uraian": "Pendempulan Langit-langit (Plafon)", "satuan": "m2", "hsp": 66141.90},
    "C.1": {"kategori": "Pekerjaan Dinding dan Partisi", "uraian": "Pembongkaran Lapisan Dinding", "satuan": "m2", "hsp": 52077.85},
    "C.2": {"kategori": "Pekerjaan Dinding dan Partisi", "uraian": "Pemasangan 1 m2 Plesteran 1SP : 3PP Tebal 15mm", "satuan": "m2", "hsp": 85598.70},
    "C.3": {"kategori": "Pekerjaan Dinding dan Partisi", "uraian": "Pemasangan 1 m2 Acian", "satuan": "m2", "hsp": 56992.10},
    "C.4": {"kategori": "Pekerjaan Dinding dan Partisi", "uraian": "Pendempulan Dinding", "satuan": "m2", "hsp": 66141.90},
    "D.1": {"kategori": "Pekerjaan Pengecatan dan Pelituran", "uraian": "Pengikisan/Pengerokan 1 m2 Permukaan Cat Lama", "satuan": "m2", "hsp": 26405.50},
    "D.2": {"kategori": "Pekerjaan Pengecatan dan Pelituran", "uraian": "Pencucian 1 m2 Bidang Permukaan Tembok yang Pernah Dicat", "satuan": "m2", "hsp": 26339.50},
    "D.3": {"kategori": "Pekerjaan Pengecatan dan Pelituran", "uraian": "Pengerokan 1 m2 Karat pada Permukaan Baja Cara Manual", "satuan": "m2", "hsp": 32477.50},
    "D.4": {"kategori": "Pekerjaan Pengecatan dan Pelituran", "uraian": "Pengecatan 1 m2 Bidang Kayu Baru (1 Lapis Plamuur, 1 Lapis Cat Dasar, 2 Lapis Cat Penutup)", "satuan": "m2", "hsp": 14814.80},
    "D.5": {"kategori": "Pekerjaan Pengecatan dan Pelituran", "uraian": "Pengecatan 1 m2 Tembok Lama (1 Lapis Cat Dasar, 2 Lapis Cat Penutup)", "satuan": "m2", "hsp": 35240.70},
    "D.6": {"kategori": "Pekerjaan Pengecatan dan Pelituran", "uraian": "Pengecatan 1 m2 Permukaan Baja Galvanis 3 Lapis Cat Terakhir secara Semprot", "satuan": "m2", "hsp": 87907.60},
    "D.7": {"kategori": "Pekerjaan Pengecatan dan Pelituran", "uraian": "Pengecatan 1 m2 Plafond (1 Lapis Cat Dasar dan 2 Lapis Cat Penutup)", "satuan": "m2", "hsp": 39752.35},
    "E.1": {"kategori": "Pekerjaan Penutup Lantai", "uraian": "Pemasangan 1 m2 Lantai Homogenous Tile Ukuran 60 cm x 60 cm (1SP : 2PP)", "satuan": "m2", "hsp": 139205.77},
    "E.2": {"kategori": "Pekerjaan Penutup Lantai", "uraian": "Pemasangan 1 m' Plint Homogenous Tile Ukuran 10 s.d. 15 cm x 60 cm (1SP : 2PP)", "satuan": "m'", "hsp": 45040.93},
    "E.3": {"kategori": "Pekerjaan Penutup Lantai", "uraian": "Pembongkaran 1 m2 Keramik Lantai", "satuan": "m2", "hsp": 20411.60},
    "E.4": {"kategori": "Pekerjaan Penutup Lantai", "uraian": "Pembersihan 1 m2 Keramik Lantai Berkerak dan Kotor", "satuan": "m2", "hsp": 26035.68},
    "E.5": {"kategori": "Pekerjaan Penutup Lantai", "uraian": "Pengisian nat keramik lantai", "satuan": "m2", "hsp": 25763.65},
    "F.1": {"kategori": "Pekerjaan Dinding Keramik", "uraian": "Pemasangan 1 m2 Dinding Keramik 20 x 20 cm (1SP : 2PP)", "satuan": "m2", "hsp": 132029.04},
    "F.2": {"kategori": "Pekerjaan Dinding Keramik", "uraian": "Pembongkaran 1 m2 Keramik Dinding", "satuan": "m2", "hsp": 20411.60},
    "F.3": {"kategori": "Pekerjaan Dinding Keramik", "uraian": "Pembersihan 1 m2 Keramik Dinding Berkerak dan Kotor", "satuan": "m2", "hsp": 26035.68},
    "F.4": {"kategori": "Pekerjaan Dinding Keramik", "uraian": "Pengisian nat keramik dinding", "satuan": "m2", "hsp": 25763.65},
    "G.1": {"kategori": "Pekerjaan Pintu dan Jendela", "uraian": "Pencucian 1 buah Pintu dan Jendela", "satuan": "buah", "hsp": 26339.50},
    "G.2": {"kategori": "Pekerjaan Pintu dan Jendela", "uraian": "Pembuatan 1 m2 Pintu dan Jendela Jalusi Kayu Kelas I atau II", "satuan": "m2", "hsp": 1241934.32},
    "G.3": {"kategori": "Pekerjaan Pintu dan Jendela", "uraian": "Pemasangan 1 m2 Jendela Nako Aluminium", "satuan": "m2", "hsp": 379447.64},
    "G.4": {"kategori": "Pekerjaan Pintu dan Jendela", "uraian": "Pemasangan 1 m' Kusen Aluminium", "satuan": "m'", "hsp": 174421.50},
    "G.5": {"kategori": "Pekerjaan Pintu dan Jendela", "uraian": "Pembuatan dan Pemasangan 1 m' Kusen Pintu dan Kusen Jendela, Kayu Kelas I Ukuran 6 cm x 12 cm", "satuan": "m'", "hsp": 192808.84},
    "G.6": {"kategori": "Pekerjaan Pintu dan Jendela", "uraian": "Pengikisan/Pengerokan Sealant", "satuan": "m'", "hsp": 26405.50},
    "G.7": {"kategori": "Pekerjaan Pintu dan Jendela", "uraian": "Pemasangan Sealant", "satuan": "m'", "hsp": 27918.00},
    "G.8": {"kategori": "Pekerjaan Pintu dan Jendela", "uraian": "Pembongkaran dan pembersihan karet jendela", "satuan": "m'", "hsp": 26427.50},
    "G.9": {"kategori": "Pekerjaan Pintu dan Jendela", "uraian": "Pemasangan karet jendela", "satuan": "m'", "hsp": 28429.50},
    "H.1": {"kategori": "Pekerjaan Kaca", "uraian": "Pemasangan 1 m2 Kaca Polos Tebal 5 mm", "satuan": "m2", "hsp": 186686.50},
    "H.2": {"kategori": "Pekerjaan Kaca", "uraian": "Pembongkaran Kaca", "satuan": "m2", "hsp": 28077.50},
}


# Rencana Anggaran Biaya (RAB) Resmi - 37 Jenis Kerusakan Arsitektur (total = penjumlahan HSP kode pekerjaan)
RAB_RESMI_2025: Dict[str, Dict[str, Any]] = {
    "A.4.4.1.25.JT": {"kategori": "Dinding dan Partisi", "kerusakan": "Retak rambut pada dinding", "kode_hsp": ["D.1", "D.2", "C.4", "D.5"], "total_rab": 154127.60},
    "A.4.4.1.27.JT": {"kategori": "Dinding dan Partisi", "kerusakan": "Lapisan dinding rusak", "kode_hsp": ["C.1", "C.2", "C.3", "D.5"], "total_rab": 229909.35},
    "A.4.7.1.04.JT": {"kategori": "Dinding dan Partisi", "kerusakan": "Pengelupasan cat", "kode_hsp": ["D.1", "D.2", "D.5"], "total_rab": 87985.70},
    "A.4.7.1.06.JT": {"kategori": "Dinding dan Partisi", "kerusakan": "Cat menggelembung", "kode_hsp": ["D.1", "D.2", "D.5"], "total_rab": 87985.70},
    "A.4.7.1.08.JT": {"kategori": "Dinding dan Partisi", "kerusakan": "Dinding lembap dan berjamur", "kode_hsp": ["D.1", "D.2", "D.5"], "total_rab": 87985.70},
    "A.4.4.3.20.JT": {"kategori": "Dinding dan Partisi", "kerusakan": "Keramik dinding pecah atau lepas", "kode_hsp": ["F.2", "F.1"], "total_rab": 152440.64},
    "A.4.4.3.22.JT": {"kategori": "Dinding dan Partisi", "kerusakan": "Nat keramik dinding rusak", "kode_hsp": ["E.5"], "total_rab": 25763.65},
    "A.4.5.1.14.JT": {"kategori": "Plafon", "kerusakan": "Plafon kotor dan berjamur", "kode_hsp": ["B.4", "D.7"], "total_rab": 65552.85},
    "A.4.5.1.16.JT": {"kategori": "Plafon", "kerusakan": "Plafon retak", "kode_hsp": ["B.4", "B.6"], "total_rab": 91942.40},
    "A.4.5.1.07.JT": {"kategori": "Plafon", "kerusakan": "Plafon berlubang", "kode_hsp": ["B.5", "B.1"], "total_rab": 189928.26},
    "A.4.5.1.18.JT": {"kategori": "Plafon", "kerusakan": "Cat plafon mengelupas", "kode_hsp": ["B.4", "D.7"], "total_rab": 65552.85},
    "A.4.5.1.20.JT": {"kategori": "Plafon", "kerusakan": "Rangka plafon berkarat", "kode_hsp": ["D.3", "D.6"], "total_rab": 120385.10},
    "A.4.5.1.22.JT": {"kategori": "Plafon", "kerusakan": "Lis plafon lepas atau rusak", "kode_hsp": ["B.4", "B.2"], "total_rab": 40381.66},
    "A.4.6.2.10.JT": {"kategori": "Pintu dan Jendela", "kerusakan": "Pintu dan jendela kotor", "kode_hsp": ["G.1", "D.4"], "total_rab": 41154.30},
    "A.4.6.2.12.JT": {"kategori": "Pintu dan Jendela", "kerusakan": "Kusen kayu mengalami pelapukan", "kode_hsp": ["G.5"], "total_rab": 192808.84},
    "A.4.6.2.14.JT": {"kategori": "Pintu dan Jendela", "kerusakan": "Kusen atau rangka besi berkarat", "kode_hsp": ["D.3", "D.6"], "total_rab": 120385.10},
    "A.4.6.2.16.JT": {"kategori": "Pintu dan Jendela", "kerusakan": "Kaca jendela retak atau pecah", "kode_hsp": ["H.2", "H.1"], "total_rab": 214764.00},
    "A.4.6.2.04.JT": {"kategori": "Pintu dan Jendela", "kerusakan": "Sealant kaca rusak atau terlepas", "kode_hsp": ["G.6", "G.7"], "total_rab": 54323.50},
    "A.4.6.2.18.JT": {"kategori": "Pintu dan Jendela", "kerusakan": "Cat kusen mengelupas", "kode_hsp": ["D.1", "D.4"], "total_rab": 41220.30},
    "A.4.6.2.20.JT": {"kategori": "Pintu dan Jendela", "kerusakan": "Karet jendela rusak", "kode_hsp": ["G.8", "G.9"], "total_rab": 54857.00},
    "A.4.4.3.02.JT": {"kategori": "Lantai", "kerusakan": "Keramik lantai pecah", "kode_hsp": ["E.3", "E.1"], "total_rab": 159617.37},
    "A.4.4.3.05.JT": {"kategori": "Lantai", "kerusakan": "Keramik lantai retak", "kode_hsp": ["E.3", "E.1"], "total_rab": 159617.37},
    "A.4.4.3.08.JT": {"kategori": "Lantai", "kerusakan": "Lantai kotor atau berjamur", "kode_hsp": ["E.4"], "total_rab": 26035.68},
    "A.4.4.3.12.JT": {"kategori": "Lantai", "kerusakan": "Lantai mengalami popping (terangkat)", "kode_hsp": ["E.3", "E.1"], "total_rab": 159617.37},
    "A.4.4.3.15.JT": {"kategori": "Lantai", "kerusakan": "Permukaan keramik gumpil", "kode_hsp": ["E.3", "E.1"], "total_rab": 159617.37},
    "A.4.4.3.10.JT": {"kategori": "Lantai", "kerusakan": "Nat keramik rusak atau terkelupas", "kode_hsp": ["E.5"], "total_rab": 25763.65},
    "A.4.4.3.17.JT": {"kategori": "Lantai", "kerusakan": "Keramik lantai lepas", "kode_hsp": ["E.1"], "total_rab": 139205.77},
    "A.4.4.3.19.JT": {"kategori": "Lantai", "kerusakan": "Lantai mengalami rembesan atau lembap", "kode_hsp": ["E.3", "E.4", "E.1"], "total_rab": 185653.05},
    "A.4.4.3.24.JT": {"kategori": "Lantai", "kerusakan": "Plint lantai pecah atau lepas", "kode_hsp": ["E.3", "E.2"], "total_rab": 65452.53},
    "A.4.4.3.26.JT": {"kategori": "Lantai", "kerusakan": "Lapisan finishing lantai terkelupas", "kode_hsp": ["D.1", "D.2", "D.5"], "total_rab": 87985.70},
    "A.4.5.2.01.JT": {"kategori": "Atap", "kerusakan": "Atap mengalami kebocoran", "kode_hsp": ["A.1"], "total_rab": 160088.50},
    "A.4.5.2.04.JT": {"kategori": "Atap", "kerusakan": "Genteng pecah atau retak", "kode_hsp": ["A.1"], "total_rab": 160088.50},
    "A.4.5.2.07.JT": {"kategori": "Atap", "kerusakan": "Penutup atap berkarat", "kode_hsp": ["D.3", "D.6"], "total_rab": 120385.10},
    "A.4.5.2.12.JT": {"kategori": "Atap", "kerusakan": "Atap kotor dan berjamur", "kode_hsp": ["A.4"], "total_rab": 26339.50},
    "A.4.5.2.14.JT": {"kategori": "Atap", "kerusakan": "Nok atau bubungan atap rusak", "kode_hsp": ["A.2"], "total_rab": 183757.86},
    "A.4.5.2.16.JT": {"kategori": "Atap", "kerusakan": "Talang air atap bocor", "kode_hsp": ["A.3"], "total_rab": 292141.19},
    "A.4.5.2.18.JT": {"kategori": "Atap", "kerusakan": "Rangka atap mengalami korosi", "kode_hsp": ["D.3", "D.6"], "total_rab": 120385.10},
}


class AHSPKnowledgeBase:
    """Katalog Standar AHSP Jawa Tengah 2025 (SE No. 73/SE/Dk/2023) & Perwal Semarang No. 55 Tahun 2025 (TA 2026)."""

    OBJEK_INSPEKSI_MAP = {
        "Arsitektur - Dinding dan Partisi": [
            "Retak rambut pada dinding",
            "Lapisan dinding rusak",
            "Pengelupasan cat",
            "Cat menggelembung",
            "Dinding lembap dan berjamur",
            "Keramik dinding pecah atau lepas",
            "Nat keramik dinding rusak",
        ],
        "Arsitektur - Plafon": [
            "Plafon kotor dan berjamur",
            "Plafon retak",
            "Plafon berlubang",
            "Cat plafon mengelupas",
            "Rangka plafon berkarat",
            "Lis plafon lepas atau rusak",
        ],
        "Arsitektur - Pintu dan Jendela": [
            "Pintu dan jendela kotor",
            "Kusen kayu mengalami pelapukan",
            "Kusen atau rangka besi berkarat",
            "Kaca jendela retak atau pecah",
            "Sealant kaca rusak atau terlepas",
            "Cat kusen mengelupas",
            "Karet jendela rusak",
        ],
        "Arsitektur - Lantai": [
            "Keramik lantai pecah",
            "Keramik lantai retak",
            "Lantai kotor atau berjamur",
            "Lantai mengalami popping (terangkat)",
            "Permukaan keramik gumpil",
            "Nat keramik rusak atau terkelupas",
            "Keramik lantai lepas",
            "Lantai mengalami rembesan atau lembap",
            "Plint lantai pecah atau lepas",
            "Lapisan finishing lantai terkelupas",
        ],
        "Arsitektur - Atap": [
            "Atap mengalami kebocoran",
            "Genteng pecah atau retak",
            "Penutup atap berkarat",
            "Atap kotor dan berjamur",
            "Nok atau bubungan atap rusak",
            "Talang air atap bocor",
            "Rangka atap mengalami korosi",
        ],
    }

    CATALOG = {
        # ARSITEKTUR 1: DINDING DAN PARTISI (7 Item Sesuai Daftar Kerusakan Arsitektur Gedung Perkuliahan)
        "A.4.4.1.25.JT": _make_ahsp(
            kode="A.4.4.1.25.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Dinding dan Partisi",
            elemen_terkait="Dinding dan Partisi",
            sub_kerusakan="Retak rambut pada dinding",
            nama="[RAB D.1 + D.2 + C.4 + D.5] Pengerokan Cat, Pencucian, Pendempulan & Pengecatan Ulang Dinding Retak Rambut",
            satuan="m2",
            tingkat_keparahan="Ringan",
            bobot_fisik=0.70,
            bobot_fungsi=0.35,
            is_struktural=False,
            upah=_compose_ahsp_2025(["D.1", "D.2", "C.4", "D.5"])[0],
            bahan=_compose_ahsp_2025(["D.1", "D.2", "C.4", "D.5"])[1],
            keterangan="Retakan tipis menyerupai garis rambut pada permukaan dinding.",
            penyebab=[
                "Penyusutan material plesteran atau acian saat proses pengeringan.",
                "Perubahan suhu dan kelembapan lingkungan.",
                "Komposisi campuran mortar yang kurang tepat.",
                "Pelaksanaan pekerjaan acian kurang tepat."
            ],
            langkah_kerja=[
                "Bersihkan permukaan dinding di sekitar retakan dari debu dan kotoran.",
                "Kerok sedikit bagian retakan menggunakan kape agar dempul dapat melekat dengan baik.",
                "Aplikasikan dempul dinding pada bagian retakan menggunakan kape hingga terisi merata.",
                "Tunggu hingga dempul mengering.",
                "Amplas permukaan dempul hingga rata dan halus dengan permukaan dinding di sekitarnya.",
                "Bersihkan debu hasil pengamplasan.",
                "Aplikasikan cat dasar apabila diperlukan, kemudian lakukan pengecatan ulang hingga permukaan dinding tampak seragam."
            ],
            rekomendasi="Pantau area retakan secara berkala jika muncul berulang untuk memastikan bukan retak geser akibat penurunan struktur."
        ),
        "A.4.4.1.27.JT": _make_ahsp(
            kode="A.4.4.1.27.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Dinding dan Partisi",
            elemen_terkait="Dinding dan Partisi",
            sub_kerusakan="Lapisan dinding rusak",
            nama="[RAB C.1 + C.2 + C.3 + D.5] Pembongkaran, Plesteran 1SP:3PP, Acian & Pengecatan Ulang Lapisan Dinding Rusak",
            satuan="m2",
            tingkat_keparahan="Sedang",
            bobot_fisik=0.85,
            bobot_fungsi=0.55,
            is_struktural=False,
            upah=_compose_ahsp_2025(["C.1", "C.2", "C.3", "D.5"])[0],
            bahan=_compose_ahsp_2025(["C.1", "C.2", "C.3", "D.5"])[1],
            keterangan="Pengelupasan, retak, terlepas, atau kerusakan pada lapisan permukaan dinding.",
            penyebab=[
                "Kualitas campuran material acian atau plesteran kurang baik.",
                "Daya rekat antara lapisan acian, plesteran, dan pasangan bata kurang optimal.",
                "Adanya rembesan air atau kelembapan berlebih pada dinding.",
                "Permukaan dasar dinding tidak dibersihkan sebelum pekerjaan pelapisan."
            ],
            langkah_kerja=[
                "Periksa kondisi lapisan dinding untuk mengetahui tingkat dan kedalaman kerusakan.",
                "Identifikasi apakah kerusakan terjadi pada lapisan acian atau pada plesteran.",
                "Tandai bagian dinding yang mengalami kerusakan.",
                "Kupas atau bongkar lapisan yang rusak.",
                "Bersihkan permukaan dari sisa material, debu, dan kotoran.",
                "Periksa kondisi lapisan dasar serta perbaiki sumber kerusakan seperti rembesan air apabila ditemukan.",
                "Lakukan perbaikan sesuai jenis kerusakan: (a) Kerusakan lapisan acian: Aplikasikan kembali mortar acian pada bagian yang telah dikupas, kemudian ratakan hingga halus; (b) Kerusakan lapisan plesteran: Aplikasikan mortar plester pada bagian yang telah dibongkar, ratakan menggunakan jidar dan roskam, kemudian lakukan pengacian setelah plesteran cukup kering.",
                "Tunggu lapisan perbaikan hingga kering.",
                "Aplikasikan cat dasar dan pengecatan ulang hingga tampilan dinding seragam."
            ],
            rekomendasi="Pastikan permukaan dasar dibersihkan dan sumber rembesan diperbaiki sebelum pengaplikasian mortar plester atau acian baru."
        ),
        "A.4.7.1.04.JT": _make_ahsp(
            kode="A.4.7.1.04.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Dinding dan Partisi",
            elemen_terkait="Dinding dan Partisi",
            sub_kerusakan="Pengelupasan cat",
            nama="[RAB D.1 + D.2 + D.5] Pengerokan Cat Lama, Pencucian Tembok & Pengecatan Ulang (Pengelupasan Cat)",
            satuan="m2",
            tingkat_keparahan="Ringan",
            bobot_fisik=0.55,
            bobot_fungsi=0.25,
            is_struktural=False,
            upah=_compose_ahsp_2025(["D.1", "D.2", "D.5"])[0],
            bahan=_compose_ahsp_2025(["D.1", "D.2", "D.5"])[1],
            keterangan="Terlepas atau mengelupasnya lapisan cat sehingga permukaan di bawahnya terlihat.",
            penyebab=[
                "Permukaan dinding kotor atau berdebu sebelum dilakukan pengecatan.",
                "Pengecatan dilakukan pada permukaan dinding yang masih lembap.",
                "Kualitas cat yang digunakan kurang baik.",
                "Tidak menggunakan cat dasar (primer) sesuai kebutuhan.",
                "Daya rekat antara lapisan cat dan permukaan dinding kurang optimal."
            ],
            langkah_kerja=[
                "Periksa kondisi lapisan cat dan penyebab pengelupasan.",
                "Perbaiki sumber kelembapan atau rembesan apabila ditemukan, lalu tunggu hingga dinding kering.",
                "Kerok bagian cat yang mengelupas menggunakan kape.",
                "Amplas permukaan hingga rata.",
                "Bersihkan sisa cat, debu, dan kotoran.",
                "Pastikan permukaan dinding kering dan bersih.",
                "Aplikasikan cat dasar dan pengecatan ulang hingga tampilan dinding seragam."
            ],
            rekomendasi="Pastikan permukaan dinding bersih dan benar-benar kering serta gunakan cat dasar (primer) sebelum pengecatan ulang."
        ),
        "A.4.7.1.06.JT": _make_ahsp(
            kode="A.4.7.1.06.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Dinding dan Partisi",
            elemen_terkait="Dinding dan Partisi",
            sub_kerusakan="Cat menggelembung",
            nama="[RAB D.1 + D.2 + D.5] Pengerokan Cat Lama, Pencucian Tembok & Pengecatan Ulang (Cat Menggelembung)",
            satuan="m2",
            tingkat_keparahan="Ringan",
            bobot_fisik=0.65,
            bobot_fungsi=0.35,
            is_struktural=False,
            upah=_compose_ahsp_2025(["D.1", "D.2", "D.5"])[0],
            bahan=_compose_ahsp_2025(["D.1", "D.2", "D.5"])[1],
            keterangan="Lapisan cat membentuk gelembung atau tonjolan pada dinding.",
            penyebab=[
                "Adanya kelembapan atau rembesan air dari dalam dinding.",
                "Pengecatan dilakukan pada permukaan dinding yang belum kering.",
                "Terperangkapnya udara atau uap air di bawah lapisan cat.",
                "Penggunaan jenis cat yang tidak sesuai dengan kondisi permukaan."
            ],
            langkah_kerja=[
                "Periksa kondisi cat yang menggelembung dan identifikasi penyebab kerusakannya.",
                "Perbaiki sumber rembesan atau kebocoran apabila ditemukan.",
                "Tunggu hingga permukaan dinding kering.",
                "Kerok bagian cat yang menggelembung menggunakan kape.",
                "Amplas permukaan hingga rata.",
                "Bersihkan sisa cat, debu, dan kotoran.",
                "Pastikan permukaan dinding kering dan bersih.",
                "Aplikasikan cat dasar dan pengecatan ulang hingga tampilan dinding seragam."
            ],
            rekomendasi="Atasi sumber rembesan atau uap air terlebih dahulu agar cat baru tidak kembali terangkat membentuk gelembung."
        ),
        "A.4.7.1.08.JT": _make_ahsp(
            kode="A.4.7.1.08.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Dinding dan Partisi",
            elemen_terkait="Dinding dan Partisi",
            sub_kerusakan="Dinding lembap dan berjamur",
            nama="[RAB D.1 + D.2 + D.5] Pengerokan Cat Lama, Pencucian Tembok & Pengecatan Ulang (Dinding Lembap & Berjamur)",
            satuan="m2",
            tingkat_keparahan="Ringan",
            bobot_fisik=0.50,
            bobot_fungsi=0.30,
            is_struktural=False,
            upah=_compose_ahsp_2025(["D.1", "D.2", "D.5"])[0],
            bahan=_compose_ahsp_2025(["D.1", "D.2", "D.5"])[1],
            keterangan="Bercak hitam, kehijauan, atau keabu-abuan pada permukaan dinding akibat pertumbuhan jamur.",
            penyebab=[
                "Sirkulasi udara dalam ruangan kurang baik.",
                "Tingkat kelembapan ruangan tinggi.",
                "Adanya rembesan air atau kebocoran pada dinding.",
                "Kurangnya paparan sinar matahari."
            ],
            langkah_kerja=[
                "Periksa kondisi dinding dan identifikasi penyebab kelembapan serta pertumbuhan jamur.",
                "Perbaiki sumber kelembapan, seperti kebocoran atau rembesan air apabila ditemukan.",
                "Pastikan sirkulasi udara memadai dan tunggu hingga permukaan dinding benar-benar kering.",
                "Bersihkan bagian yang berjamur menggunakan cairan pembersih antijamur.",
                "Kerok cat yang rusak atau mengelupas, lalu bersihkan sisa cat, jamur, dan debu.",
                "Pastikan permukaan dinding bersih dan kering.",
                "Aplikasikan cairan pelapis antijamur.",
                "Aplikasikan cat dasar dan pengecatan ulang hingga tampilan dinding seragam."
            ],
            rekomendasi="Tingkatkan sirkulasi udara / ventilasi ruangan serta perbaiki sumber kebocoran guna mencegah pertumbuhan jamur berulang."
        ),
        "A.4.4.3.20.JT": _make_ahsp(
            kode="A.4.4.3.20.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Dinding dan Partisi",
            elemen_terkait="Dinding dan Partisi",
            sub_kerusakan="Keramik dinding pecah atau lepas",
            nama="[RAB F.2 + F.1] Pembongkaran & Pemasangan Dinding Keramik 20x20 cm (1SP:2PP)",
            satuan="m2",
            tingkat_keparahan="Sedang",
            bobot_fisik=0.80,
            bobot_fungsi=0.55,
            is_struktural=False,
            upah=_compose_ahsp_2025(["F.2", "F.1"])[0],
            bahan=_compose_ahsp_2025(["F.2", "F.1"])[1],
            keterangan="Keramik mengalami retak, pecah, atau terlepas dari permukaan dinding.",
            penyebab=[
                "Benturan benda keras terhadap permukaan keramik.",
                "Penggunaan perekat keramik yang kurang baik.",
                "Pemasangan keramik tidak sesuai prosedur.",
                "Kondisi lapisan dasar dinding yang tidak rata atau kurang kuat."
            ],
            langkah_kerja=[
                "Periksa dan tandai keramik yang mengalami kerusakan.",
                "Bongkar keramik yang retak, pecah, atau terlepas menggunakan palu.",
                "Bersihkan sisa perekat dan material yang menempel pada permukaan dinding.",
                "Periksa kondisi lapisan dasar dinding dan lakukan perbaikan apabila terdapat kerusakan.",
                "Aplikasikan perekat pada permukaan dinding menggunakan roskam bergerigi.",
                "Pasang keramik pengganti dengan ukuran dan motif yang sesuai dengan keramik sebelumnya.",
                "Gunakan spacer agar jarak antar keramik seragam.",
                "Pastikan posisi keramik rata dan sejajar dengan permukaan keramik di sekitarnya.",
                "Tunggu hingga perekat mengering.",
                "Isi celah antar keramik menggunakan nat keramik.",
                "Bersihkan sisa nat pada permukaan keramik dan periksa hasil pemasangan."
            ],
            rekomendasi="Gunakan perekat keramik berkualitas dengan roskam bergerigi serta spacer nat agar daya rekat merata dan sejajar."
        ),
        "A.4.4.3.22.JT": _make_ahsp(
            kode="A.4.4.3.22.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Dinding dan Partisi",
            elemen_terkait="Dinding dan Partisi",
            sub_kerusakan="Nat keramik dinding rusak",
            nama="[RAB E.5] Pengisian Ulang Nat Keramik",
            satuan="m2",
            tingkat_keparahan="Ringan",
            bobot_fisik=0.45,
            bobot_fungsi=0.30,
            is_struktural=False,
            upah=_compose_ahsp_2025(["E.5"])[0],
            bahan=_compose_ahsp_2025(["E.5"])[1],
            keterangan="Material pengisi celah antar keramik mengalami kerusakan, terkikis atau terlepas.",
            penyebab=[
                "Kualitas bahan pengisi nat kurang baik.",
                "Pengisian nat tidak sempurna.",
                "Pergerakan atau getaran pada dinding.",
                "Paparan air dan kelembapan secara terus-menerus.",
                "Usia pemakaian nat yang menyebabkan penurunan kualitas material."
            ],
            langkah_kerja=[
                "Periksa kondisi nat dan tandai bagian yang mengalami keretakan, pengikisan, atau terlepas.",
                "Kerok nat lama yang rusak menggunakan alat pengikis nat.",
                "Bersihkan celah nat dari sisa nat, debu dan kotoran.",
                "Siapkan bahan pengisi nat keramik.",
                "Masukkan bahan nat ke dalam celah menggunakan alat pengisi nat.",
                "Pastikan seluruh celah terisi penuh.",
                "Bersihkan sisa nat pada permukaan keramik menggunakan spons lembap.",
                "Tunggu hingga nat mengering dan mengeras.",
                "Periksa hasil pengisian untuk memastikan seluruh celah tertutup rapat dan permukaan nat rata."
            ],
            rekomendasi="Gunakan nat keramik tahan air/lembap khususnya pada dinding area basah agar celah tidak mudah terkikis."
        ),

        # ARSITEKTUR 2: PLAFON (6 Item Sesuai Daftar Kerusakan Arsitektur Gedung Perkuliahan)
        "A.4.5.1.14.JT": _make_ahsp(
            kode="A.4.5.1.14.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Plafon",
            elemen_terkait="Plafon",
            sub_kerusakan="Plafon kotor dan berjamur",
            nama="[RAB B.4 + D.7] Pembersihan Langit-langit & Pengecatan Ulang Plafond",
            satuan="m2",
            tingkat_keparahan="Ringan",
            bobot_fisik=0.55,
            bobot_fungsi=0.35,
            is_struktural=False,
            upah=_compose_ahsp_2025(["B.4", "D.7"])[0],
            bahan=_compose_ahsp_2025(["B.4", "D.7"])[1],
            keterangan="Ditandai bercak kecokelatan, noda air, atau pertumbuhan jamur pada permukaan plafon.",
            penyebab=[
                "Kebocoran pada penutup atap atau genteng.",
                "Kerusakan lapisan kedap air (waterproofing).",
                "Kebocoran instalasi pipa air di atas plafon.",
                "Sirkulasi udara yang kurang baik sehingga kelembapan meningkat."
            ],
            langkah_kerja=[
                "Periksa kondisi plafon dan identifikasi sumber kebocoran.",
                "Perbaiki sumber kebocoran pada atap atau instalasi pipa apabila ditemukan.",
                "Keringkan bagian plafon yang terkena air hingga tidak lembap.",
                "Bongkar dan ganti papan plafon yang rusak parah, lapuk, atau menggembung akibat air.",
                "Bersihkan bagian plafon yang berjamur menggunakan cairan pembersih antijamur.",
                "Kerok lapisan cat yang mengelupas atau rusak menggunakan kape.",
                "Bersihkan permukaan plafon dari sisa cat, jamur, debu, dan kotoran.",
                "Aplikasikan cat dasar dan pengecatan ulang pada plafon."
            ],
            rekomendasi="Perbaiki terlebih dahulu sumber kebocoran atap atau instalasi pipa sebelum melakukan pengecatan ulang plafon."
        ),
        "A.4.5.1.16.JT": _make_ahsp(
            kode="A.4.5.1.16.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Plafon",
            elemen_terkait="Plafon",
            sub_kerusakan="Plafon retak",
            nama="[RAB B.4 + B.6] Pembersihan & Pendempulan Langit-langit Plafon Retak",
            satuan="m2",
            tingkat_keparahan="Ringan",
            bobot_fisik=0.65,
            bobot_fungsi=0.40,
            is_struktural=False,
            upah=_compose_ahsp_2025(["B.4", "B.6"])[0],
            bahan=_compose_ahsp_2025(["B.4", "B.6"])[1],
            keterangan="Muncul garis retakan pada permukaan plafon.",
            penyebab=[
                "Penyusutan material plafon akibat perubahan suhu dan kelembapan.",
                "Pergerakan atau getaran pada rangka plafon.",
                "Sambungan antar papan plafon kurang kuat.",
                "Kesalahan dalam proses pemasangan plafon."
            ],
            langkah_kerja=[
                "Periksa kondisi plafon dan identifikasi bagian yang mengalami retakan.",
                "Bersihkan debu dan kotoran di sekitar retakan.",
                "Kerok sedikit bagian retakan agar bahan penambal dapat melekat dengan baik.",
                "Untuk retak rambut, aplikasikan dempul menggunakan kape hingga terisi merata. Untuk retak pada sambungan papan gipsum, pasang perban sambungan (joint tape), lalu tutup dengan compound.",
                "Tunggu hingga dempul atau compound mengering.",
                "Amplas bagian yang telah ditambal hingga rata dan halus dengan permukaan plafon di sekitarnya.",
                "Bersihkan debu hasil pengamplasan.",
                "Aplikasikan cat dasar dan pengecatan ulang pada plafon."
            ],
            rekomendasi="Gunakan joint tape pada retakan sambungan antar papan gipsum dan pastikan rangka penggantung terpasang kaku."
        ),
        "A.4.5.1.07.JT": _make_ahsp(
            kode="A.4.5.1.07.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Plafon",
            elemen_terkait="Plafon",
            sub_kerusakan="Plafon berlubang",
            nama="[RAB B.5 + B.1] Pembongkaran & Pemasangan Plafon Papan Gypsum Tebal 9 mm",
            satuan="m2",
            tingkat_keparahan="Sedang",
            bobot_fisik=0.95,
            bobot_fungsi=0.80,
            is_struktural=False,
            upah=_compose_ahsp_2025(["B.5", "B.1"])[0],
            bahan=_compose_ahsp_2025(["B.5", "B.1"])[1],
            keterangan="Terdapat lubang pada papan plafon akibat benturan, kerusakan material, atau kebocoran.",
            penyebab=[
                "Benturan benda keras terhadap plafon.",
                "Kerusakan akibat kebocoran air.",
                "Kerusakan material karena usia pemakaian.",
                "Aktivitas pemasangan atau perbaikan instalasi listrik dan AC."
            ],
            langkah_kerja=[
                "Periksa dan tandai bagian plafon yang berlubang atau mengalami kerusakan.",
                "Bongkar papan plafon yang rusak secara hati-hati.",
                "Periksa kondisi rangka plafon dan pastikan masih kuat untuk menopang papan pengganti.",
                "Pasang papan plafon pengganti pada rangka plafon menggunakan sekrup atau pengikat yang sesuai.",
                "Rapihkan dan tutup pada sambungan menggunakan compound.",
                "Tunggu hingga kering.",
                "Aplikasikan cat dasar dan pengecatan ulang pada plafon."
            ],
            rekomendasi="Periksa kekuatan rangka sebelum pemasangan panel pengganti dan lindungi area instalasi AC/listrik di atas plafon."
        ),
        "A.4.5.1.18.JT": _make_ahsp(
            kode="A.4.5.1.18.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Plafon",
            elemen_terkait="Plafon",
            sub_kerusakan="Cat plafon mengelupas",
            nama="[RAB B.4 + D.7] Pembersihan Langit-langit & Pengecatan Ulang Plafond",
            satuan="m2",
            tingkat_keparahan="Ringan",
            bobot_fisik=0.50,
            bobot_fungsi=0.25,
            is_struktural=False,
            upah=_compose_ahsp_2025(["B.4", "D.7"])[0],
            bahan=_compose_ahsp_2025(["B.4", "D.7"])[1],
            keterangan="Lapisan cat terlepas atau mengelupas dan permukaan dasar plafon mulai terlihat.",
            penyebab=[
                "Permukaan plafon masih lembap saat proses pengecatan.",
                "Kualitas cat yang digunakan kurang baik.",
                "Permukaan plafon kotor atau berdebu sebelum pengecatan.",
                "Tidak menggunakan cat dasar sesuai kebutuhan."
            ],
            langkah_kerja=[
                "Periksa kondisi cat plafon dan identifikasi penyebab pengelupasan.",
                "Kerok bagian cat yang mengelupas menggunakan kape.",
                "Bersihkan sisa cat, debu, dan kotoran.",
                "Pastikan permukaan plafon dalam kondisi bersih dan kering.",
                "Aplikasikan cat dasar dan pengecatan ulang pada plafon."
            ],
            rekomendasi="Pastikan permukaan plafon bersih, bebas debu, dan kering sebelum mengaplikasikan cat dasar dan pengecatan ulang."
        ),
        "A.4.5.1.20.JT": _make_ahsp(
            kode="A.4.5.1.20.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Plafon",
            elemen_terkait="Plafon",
            sub_kerusakan="Rangka plafon berkarat",
            nama="[RAB D.3 + D.6] Pengerokan Karat Manual & Pengecatan Baja Galvanis 3 Lapis (Rangka Plafon)",
            satuan="m2",
            tingkat_keparahan="Sedang",
            bobot_fisik=0.85,
            bobot_fungsi=0.70,
            is_struktural=False,
            upah=_compose_ahsp_2025(["D.3", "D.6"])[0],
            bahan=_compose_ahsp_2025(["D.3", "D.6"])[1],
            keterangan="Terlihat korosi berwarna cokelat kemerahan pada rangka logam plafon.",
            penyebab=[
                "Kelembapan tinggi pada area atas plafon.",
                "Kebocoran air dari atap atau instalasi pipa.",
                "Lapisan pelindung antikarat mengalami kerusakan.",
                "Penggunaan rangka logam yang tidak memiliki perlindungan korosi memadai."
            ],
            langkah_kerja=[
                "Periksa kondisi rangka plafon dan identifikasi bagian yang mengalami korosi.",
                "Periksa dan perbaiki sumber kelembapan atau kebocoran dari atap maupun instalasi pipa apabila ditemukan.",
                "Lepaskan papan plafon pada area yang diperlukan untuk mengakses rangka.",
                "Bersihkan permukaan rangka dari karat menggunakan sikat kawat.",
                "Periksa kondisi fisik dan kekuatan rangka setelah proses pembersihan.",
                "Ganti bagian rangka yang mengalami korosi berat, keropos, atau penurunan kekuatan dengan rangka baru yang memiliki spesifikasi sesuai.",
                "Aplikasikan cat pelindung antikarat pada rangka yang masih layak.",
                "Pasang kembali papan plafon.",
                "Rapikan sambungan dan lakukan pengecatan ulang pada bagian plafon yang terdampak apabila diperlukan."
            ],
            rekomendasi="Segera ganti batang rangka yang sudah keropos dan perbaiki sumber kelembapan di atas plafon agar korosi tidak meluas."
        ),
        "A.4.5.1.22.JT": _make_ahsp(
            kode="A.4.5.1.22.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Plafon",
            elemen_terkait="Plafon",
            sub_kerusakan="Lis plafon lepas atau rusak",
            nama="[RAB B.4 + B.2] Pembersihan & Pemasangan List Langit-langit Gypsum",
            satuan="m'",
            tingkat_keparahan="Ringan",
            bobot_fisik=0.50,
            bobot_fungsi=0.25,
            is_struktural=False,
            upah=_compose_ahsp_2025(["B.4", "B.2"])[0],
            bahan=_compose_ahsp_2025(["B.4", "B.2"])[1],
            keterangan="Lis pada pertemuan plafon dan dinding terlepas, retak, atau patah.",
            penyebab=[
                "Kualitas bahan perekat kurang baik.",
                "Pemasangan lis plafon kurang kuat.",
                "Perubahan suhu dan kelembapan.",
                "Benturan atau kerusakan akibat aktivitas pemeliharaan."
            ],
            langkah_kerja=[
                "Periksa kondisi lis plafon untuk mengetahui bagian yang terlepas, retak, atau patah.",
                "Lepaskan bagian lis yang mengalami kerusakan.",
                "Bersihkan permukaan plafon dan dinding dari sisa perekat, debu, dan kotoran.",
                "Siapkan lis plafon pengganti dengan ukuran yang sesuai.",
                "Potong lis plafon sesuai panjang yang dibutuhkan.",
                "Pasang lis plafon pada pertemuan plafon dan dinding dengan posisi yang tepat.",
                "Rapikan sambungan dan bersihkan sisa perekat.",
                "Setelah perekat mengering, lakukan pengecatan ulang apabila diperlukan."
            ],
            rekomendasi="Bersihkan sisa perekat lama dan pastikan sudut pertemuan plafon-dinding kering agar lis pengganti menempel kuat."
        ),

        # ARSITEKTUR 3: PINTU DAN JENDELA (7 Item Sesuai Daftar Kerusakan Arsitektur Gedung Perkuliahan)
        "A.4.6.2.10.JT": _make_ahsp(
            kode="A.4.6.2.10.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Pintu dan Jendela",
            elemen_terkait="Pintu dan Jendela",
            sub_kerusakan="Pintu dan jendela kotor",
            nama="[RAB G.1 + D.4] Pencucian Pintu/Jendela & Pengecatan Bidang Kayu Baru",
            satuan="buah",
            tingkat_keparahan="Ringan",
            bobot_fisik=0.35,
            bobot_fungsi=0.15,
            is_struktural=False,
            upah=_compose_ahsp_2025(["G.1", "D.4"])[0],
            bahan=_compose_ahsp_2025(["G.1", "D.4"])[1],
            keterangan="Debu, noda, dan kotoran menempel pada permukaan pintu, kaca, atau kusen.",
            penyebab=[
                "Penumpukan debu akibat kondisi lingkungan sekitar.",
                "Paparan air hujan dan polusi udara.",
                "Sisa sidik jari dan aktivitas pengguna gedung.",
                "Kurangnya pembersihan secara berkala."
            ],
            langkah_kerja=[
                "Siapkan peralatan dan bahan pembersih.",
                "Bersihkan debu dan kotoran pada permukaan pintu dan jendela.",
                "Bersihkan permukaan kaca menggunakan cairan pembersih kaca.",
                "Bersihkan bagian kusen, sudut, serta celah-celah yang sulit dijangkau.",
                "Lap kembali seluruh permukaan menggunakan kain bersih hingga kering.",
                "Periksa hasil pembersihan untuk memastikan tidak terdapat debu, noda, atau sisa cairan pembersih."
            ],
            rekomendasi="Lakukan pembersihan berkala menggunakan cairan pembersih netral agar lapisan kaca dan kusen tetap terawat."
        ),
        "A.4.6.2.12.JT": _make_ahsp(
            kode="A.4.6.2.12.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Pintu dan Jendela",
            elemen_terkait="Pintu dan Jendela",
            sub_kerusakan="Kusen kayu mengalami pelapukan",
            nama="[RAB G.5] Pembuatan & Pemasangan Kusen Kayu Kelas I 6x12 cm",
            satuan="m'",
            tingkat_keparahan="Berat",
            bobot_fisik=1.00,
            bobot_fungsi=0.85,
            is_struktural=False,
            upah=_compose_ahsp_2025(["G.5"])[0],
            bahan=_compose_ahsp_2025(["G.5"])[1],
            keterangan="Kayu kusen mengalami keropos, perubahan warna, atau kerusakan akibat kelembapan dan organisme perusak kayu.",
            penyebab=[
                "Paparan air hujan dan kelembapan tinggi.",
                "Serangan rayap atau organisme perusak kayu.",
                "Tidak adanya lapisan pelindung kayu.",
                "Kurangnya perawatan dan pengecatan ulang."
            ],
            langkah_kerja=[
                "Periksa kondisi kusen kayu dan identifikasi bagian yang mengalami pelapukan.",
                "Lakukan perbaikan sesuai tingkat kerusakan: (a) Kerusakan ringan: Bersihkan bagian kayu yang rusak, kemudian isi bagian yang berlubang menggunakan wood filler; (b) Kerusakan berat: Potong dan lepaskan bagian kusen yang lapuk, kemudian ganti dengan kayu baru yang memiliki jenis dan ukuran sesuai.",
                "Pastikan bagian hasil perbaikan terpasang kuat dan rata.",
                "Amplas permukaan hingga rata.",
                "Aplikasikan bahan pelindung kayu untuk melindungi kayu dari kelembapan dan organisme perusak.",
                "Lakukan pengecatan atau pelapisan ulang pada kusen."
            ],
            rekomendasi="Aplikasikan bahan pelindung kayu anti rayap & lembap secara berkala khususnya pada kusen yang terpapar air hujan."
        ),
        "A.4.6.2.14.JT": _make_ahsp(
            kode="A.4.6.2.14.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Pintu dan Jendela",
            elemen_terkait="Pintu dan Jendela",
            sub_kerusakan="Kusen atau rangka besi berkarat",
            nama="[RAB D.3 + D.6] Pengerokan Karat Manual & Pengecatan Baja Galvanis 3 Lapis (Kusen/Rangka Besi)",
            satuan="m2",
            tingkat_keparahan="Sedang",
            bobot_fisik=0.75,
            bobot_fungsi=0.55,
            is_struktural=False,
            upah=_compose_ahsp_2025(["D.3", "D.6"])[0],
            bahan=_compose_ahsp_2025(["D.3", "D.6"])[1],
            keterangan="Permukaan rangka besi mengalami korosi dan perubahan warna menjadi cokelat kemerahan.",
            penyebab=[
                "Terpapar air dan kelembapan secara terus-menerus.",
                "Lapisan cat pelindung atau antikarat rusak.",
                "Paparan udara dan lingkungan yang mempercepat korosi.",
                "Kurangnya pemeliharaan permukaan logam."
            ],
            langkah_kerja=[
                "Periksa kondisi kusen atau rangka besi dan identifikasi bagian yang mengalami korosi.",
                "Bersihkan karat menggunakan sikat kawat atau amplas.",
                "Bersihkan debu, kotoran, dan sisa karat.",
                "Pastikan permukaan besi dalam kondisi bersih dan kering.",
                "Aplikasikan cat dasar antikarat secara merata.",
                "Lakukan pengecatan menggunakan cat finishing khusus besi."
            ],
            rekomendasi="Pastikan seluruh karat terangkat bersih dan permukaan kering sebelum dilapisi cat dasar antikarat."
        ),
        "A.4.6.2.16.JT": _make_ahsp(
            kode="A.4.6.2.16.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Pintu dan Jendela",
            elemen_terkait="Pintu dan Jendela",
            sub_kerusakan="Kaca jendela retak atau pecah",
            nama="[RAB H.2 + H.1] Pembongkaran & Pemasangan Kaca Polos Tebal 5 mm",
            satuan="m2",
            tingkat_keparahan="Sedang",
            bobot_fisik=0.90,
            bobot_fungsi=0.80,
            is_struktural=False,
            upah=_compose_ahsp_2025(["H.2", "H.1"])[0],
            bahan=_compose_ahsp_2025(["H.2", "H.1"])[1],
            keterangan="Kaca mengalami retakan, pecah sebagian, atau kehilangan sebagian materialnya.",
            penyebab=[
                "Benturan benda keras.",
                "Tekanan berlebih pada permukaan kaca.",
                "Perubahan suhu secara ekstrem.",
                "Kesalahan pemasangan atau ukuran kaca yang tidak sesuai."
            ],
            langkah_kerja=[
                "Periksa kondisi kaca yang retak atau pecah.",
                "Lepaskan pecahan kaca secara hati-hati.",
                "Bersihkan sisa pecahan kaca, perekat, dan kotoran pada alur rangka.",
                "Siapkan kaca pengganti dengan ukuran dan ketebalan yang sesuai.",
                "Pasang kaca pengganti pada rangka jendela.",
                "Aplikasikan sealant apabila diperlukan untuk memastikan sambungan kedap air.",
                "Periksa posisi, kerapatan, dan kekuatan pemasangan kaca."
            ],
            rekomendasi="Gunakan alat pelindung diri saat pelepasan pecahan kaca dan pastikan kaca pengganti memiliki toleransi pemasangan yang tepat."
        ),
        "A.4.6.2.04.JT": _make_ahsp(
            kode="A.4.6.2.04.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Pintu dan Jendela",
            elemen_terkait="Pintu dan Jendela",
            sub_kerusakan="Sealant kaca rusak atau terlepas",
            nama="[RAB G.6 + G.7] Pengerokan & Pemasangan Sealant Kaca",
            satuan="m'",
            tingkat_keparahan="Ringan",
            bobot_fisik=0.50,
            bobot_fungsi=0.45,
            is_struktural=False,
            upah=_compose_ahsp_2025(["G.6", "G.7"])[0],
            bahan=_compose_ahsp_2025(["G.6", "G.7"])[1],
            keterangan="Retak, mengeras, mengelupas, atau terlepasnya bahan penyekat pada sambungan antara kaca dan kusen.",
            penyebab=[
                "Usia pemakaian sealant.",
                "Paparan sinar matahari dan perubahan suhu.",
                "Kualitas sealant kurang baik.",
                "Persiapan permukaan sambungan kurang tepat saat pemasangan."
            ],
            langkah_kerja=[
                "Periksa kondisi sealant dan tandai bagian yang mengalami kerusakan.",
                "Kerok dan lepaskan sealant lama menggunakan alat pengikis.",
                "Bersihkan permukaan sambungan dari sisa sealant, debu, dan kotoran.",
                "Pastikan permukaan sambungan dalam kondisi bersih dan kering.",
                "Pasang masking tape pada sisi sambungan apabila diperlukan agar hasil aplikasi rapi.",
                "Aplikasikan sealant secara merata hingga seluruh celah tertutup.",
                "Ratakan permukaan sealant sebelum mulai mengering.",
                "Lepaskan masking tape dan tunggu hingga sealant mengering.",
                "Periksa hasil pemasangan untuk memastikan sambungan tertutup rapat dan tidak terdapat celah."
            ],
            rekomendasi="Gunakan sealant netral tahan cuaca agar sambungan antara kaca dan kusen tetap elastis dan kedap air."
        ),
        "A.4.6.2.18.JT": _make_ahsp(
            kode="A.4.6.2.18.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Pintu dan Jendela",
            elemen_terkait="Pintu dan Jendela",
            sub_kerusakan="Cat kusen mengelupas",
            nama="[RAB D.1 + D.4] Pengerokan Cat Lama & Pengecatan Bidang Kayu Baru (Kusen)",
            satuan="m2",
            tingkat_keparahan="Ringan",
            bobot_fisik=0.50,
            bobot_fungsi=0.25,
            is_struktural=False,
            upah=_compose_ahsp_2025(["D.1", "D.4"])[0],
            bahan=_compose_ahsp_2025(["D.1", "D.4"])[1],
            keterangan="Terlepas atau mengelupasnya lapisan cat pada permukaan kusen.",
            penyebab=[
                "Paparan air dan kelembapan tinggi.",
                "Permukaan kayu atau logam tidak dibersihkan sebelum pengecatan.",
                "Kualitas cat kurang baik.",
                "Tidak menggunakan cat dasar atau lapisan pelindung yang sesuai."
            ],
            langkah_kerja=[
                "Periksa kondisi lapisan cat dan identifikasi bagian yang mengalami pengelupasan.",
                "Kerok lapisan cat yang terlepas.",
                "Amplas permukaan apabila masih terdapat sisa cat yang menonjol atau permukaan tidak rata.",
                "Bersihkan debu, sisa cat, dan kotoran.",
                "Pastikan permukaan kusen dalam kondisi bersih dan kering.",
                "Aplikasikan cat dasar dan cat finishing hingga diperoleh hasil yang merata."
            ],
            rekomendasi="Gunakan cat dasar yang sesuai material kusen (kayu atau logam) dan pastikan permukaan kering saat pengecatan."
        ),
        "A.4.6.2.20.JT": _make_ahsp(
            kode="A.4.6.2.20.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Pintu dan Jendela",
            elemen_terkait="Pintu dan Jendela",
            sub_kerusakan="Karet jendela rusak",
            nama="[RAB G.8 + G.9] Pembongkaran, Pembersihan & Pemasangan Karet Jendela",
            satuan="m'",
            tingkat_keparahan="Ringan",
            bobot_fisik=0.45,
            bobot_fungsi=0.40,
            is_struktural=False,
            upah=_compose_ahsp_2025(["G.8", "G.9"])[0],
            bahan=_compose_ahsp_2025(["G.8", "G.9"])[1],
            keterangan="Karet perapat mengalami getas, sobek, mengeras, atau terlepas dari tempatnya.",
            penyebab=[
                "Usia pemakaian yang menyebabkan karet mengeras.",
                "Paparan sinar matahari dan perubahan suhu.",
                "Karet mengalami gesekan saat jendela dibuka dan ditutup.",
                "Kualitas material karet kurang baik."
            ],
            langkah_kerja=[
                "Periksa kondisi karet perapat pada jendela dan identifikasi bagian yang mengalami kerusakan.",
                "Potong dan lepaskan karet yang sudah getas, sobek, mengeras, atau terlepas.",
                "Bersihkan alur pemasangan dari debu, kotoran, dan sisa material karet.",
                "Siapkan karet pengganti dengan ukuran dan jenis yang sesuai.",
                "Pasang karet baru pada alur rangka jendela secara merata.",
                "Pastikan karet terpasang rapat, tidak terlipat, dan tidak terdapat celah pada sambungannya.",
                "Periksa kembali kerapatan antara daun jendela dan rangka untuk memastikan fungsi perapat bekerja dengan baik."
            ],
            rekomendasi="Pilih profil karet EPDM tahan UV agar tidak cepat mengeras atau getas di sisi jendela luar."
        ),

        # ARSITEKTUR 4: LANTAI (10 Item Sesuai Daftar Kerusakan Arsitektur Gedung Perkuliahan)
        "A.4.4.3.02.JT": _make_ahsp(
            kode="A.4.4.3.02.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Lantai",
            elemen_terkait="Lantai",
            sub_kerusakan="Keramik lantai pecah",
            nama="[RAB E.3 + E.1] Pembongkaran & Pemasangan Lantai Homogenous Tile 60x60 cm (1SP:2PP)",
            satuan="m2",
            tingkat_keparahan="Sedang",
            bobot_fisik=0.85,
            bobot_fungsi=0.65,
            is_struktural=False,
            upah=_compose_ahsp_2025(["E.3", "E.1"])[0],
            bahan=_compose_ahsp_2025(["E.3", "E.1"])[1],
            keterangan="Keramik terbelah atau kehilangan sebagian bentuk fisiknya.",
            penyebab=[
                "Terkena benturan benda berat atau benda keras.",
                "Beban berlebih pada permukaan lantai.",
                "Kualitas material keramik kurang baik.",
                "Pemasangan keramik tidak merata sehingga terdapat rongga di bawahnya."
            ],
            langkah_kerja=[
                "Periksa dan tandai keramik yang pecah.",
                "Kerok nat di sekeliling keramik yang akan diganti.",
                "Bongkar keramik menggunakan pahat dan palu secara hati-hati agar tidak merusak keramik di sekitarnya.",
                "Bersihkan sisa perekat dan kotoran pada permukaan dasar lantai.",
                "Siapkan keramik pengganti dengan ukuran yang sesuai.",
                "Aplikasikan perekat keramik secara merata pada permukaan dasar lantai.",
                "Pasang keramik pengganti dan sesuaikan elevasinya dengan keramik di sekitarnya.",
                "Tunggu hingga perekat mengering.",
                "Isi celah menggunakan nat keramik.",
                "Bersihkan sisa nat dan periksa hasil pemasangan."
            ],
            rekomendasi="Aplikasikan perekat keramik secara merata tanpa rongga udara agar keramik baru tidak mudah pecah saat menerima beban."
        ),
        "A.4.4.3.05.JT": _make_ahsp(
            kode="A.4.4.3.05.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Lantai",
            elemen_terkait="Lantai",
            sub_kerusakan="Keramik lantai retak",
            nama="[RAB E.3 + E.1] Pembongkaran & Pemasangan Lantai Homogenous Tile 60x60 cm (1SP:2PP)",
            satuan="m2",
            tingkat_keparahan="Sedang",
            bobot_fisik=0.75,
            bobot_fungsi=0.55,
            is_struktural=False,
            upah=_compose_ahsp_2025(["E.3", "E.1"])[0],
            bahan=_compose_ahsp_2025(["E.3", "E.1"])[1],
            keterangan="Terdapat garis retakan pada permukaan keramik.",
            penyebab=[
                "Terjadi penurunan atau pergerakan pada struktur lantai.",
                "Lapisan dasar lantai tidak stabil.",
                "Pemasangan keramik kurang tepat.",
                "Tekanan beban berlebih pada permukaan lantai."
            ],
            langkah_kerja=[
                "Periksa dan tandai keramik yang mengalami retakan.",
                "Kerok nat di sekeliling keramik yang retak.",
                "Bongkar keramik menggunakan pahat dan palu secara hati-hati agar tidak merusak keramik di sekitarnya.",
                "Bersihkan sisa perekat dan kotoran pada permukaan dasar lantai.",
                "Siapkan keramik pengganti dengan ukuran yang sesuai.",
                "Aplikasikan perekat keramik secara merata pada permukaan dasar lantai.",
                "Pasang keramik pengganti dan sesuaikan elevasinya dengan keramik di sekitarnya.",
                "Tunggu hingga perekat mengering.",
                "Isi celah menggunakan nat keramik.",
                "Bersihkan sisa nat dan periksa hasil pemasangan."
            ],
            rekomendasi="Periksa stabilitas lapisan dasar lantai (screed) sebelum memasang keramik pengganti apabila retakan berpola memanjang."
        ),
        "A.4.4.3.08.JT": _make_ahsp(
            kode="A.4.4.3.08.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Lantai",
            elemen_terkait="Lantai",
            sub_kerusakan="Lantai kotor atau berjamur",
            nama="[RAB E.4] Pembersihan Keramik Lantai Berkerak dan Kotor",
            satuan="m2",
            tingkat_keparahan="Ringan",
            bobot_fisik=0.35,
            bobot_fungsi=0.20,
            is_struktural=False,
            upah=_compose_ahsp_2025(["E.4"])[0],
            bahan=_compose_ahsp_2025(["E.4"])[1],
            keterangan="Permukaan lantai mengalami penumpukan debu, noda, kotoran, atau pertumbuhan jamur yang menyebabkan perubahan warna dan penurunan kebersihan permukaan lantai.",
            penyebab=[
                "Penumpukan debu akibat aktivitas pengguna gedung.",
                "Tumpahan makanan, minuman, atau cairan lainnya.",
                "Paparan kotoran dari alas kaki pengguna.",
                "Kurangnya pembersihan secara berkala."
            ],
            langkah_kerja=[
                "Periksa kondisi permukaan lantai dan identifikasi jenis kotoran atau jamur.",
                "Siapkan cairan pembersih yang sesuai jenis lantai.",
                "Aplikasikan cairan pembersih pada area yang mengalami kotoran atau pertumbuhan jamur.",
                "Sikat permukaan menggunakan sikat yang sesuai agar tidak merusak lapisan lantai.",
                "Untuk area berjamur, gunakan cairan penghilang jamur.",
                "Bilas permukaan menggunakan air bersih.",
                "Keringkan lantai menggunakan kain pel atau alat pengering.",
                "Pastikan permukaan lantai bersih dan tidak licin sebelum digunakan kembali."
            ],
            rekomendasi="Jadwalkan pembersihan rutin lantai menggunakan cairan pembersih sesuai material lantai dan pastikan lantai dikeringkan sempurna."
        ),
        "A.4.4.3.12.JT": _make_ahsp(
            kode="A.4.4.3.12.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Lantai",
            elemen_terkait="Lantai",
            sub_kerusakan="Lantai mengalami popping (terangkat)",
            nama="[RAB E.3 + E.1] Pembongkaran & Pemasangan Lantai Homogenous Tile 60x60 cm (1SP:2PP)",
            satuan="m2",
            tingkat_keparahan="Sedang",
            bobot_fisik=0.90,
            bobot_fungsi=0.75,
            is_struktural=False,
            upah=_compose_ahsp_2025(["E.3", "E.1"])[0],
            bahan=_compose_ahsp_2025(["E.3", "E.1"])[1],
            keterangan="Keramik terangkat dan membentuk tonjolan akibat tekanan atau pemuaian.",
            penyebab=[
                "Pemuaian keramik akibat perubahan suhu.",
                "Tidak tersedia celah muai yang cukup.",
                "Daya rekat perekat keramik kurang baik.",
                "Pemasangan keramik tidak sesuai prosedur."
            ],
            langkah_kerja=[
                "Periksa dan tandai area keramik yang terangkat.",
                "Bongkar keramik menggunakan pahat dan palu secara hati-hati.",
                "Bersihkan sisa perekat dan kotoran pada permukaan dasar lantai.",
                "Siapkan keramik pengganti dengan ukuran yang sesuai.",
                "Aplikasikan perekat keramik secara merata pada permukaan dasar lantai.",
                "Pasang keramik pengganti dan sesuaikan elevasinya dengan keramik di sekitarnya.",
                "Tunggu hingga perekat mengering.",
                "Isi celah menggunakan nat keramik.",
                "Bersihkan sisa nat dan periksa hasil pemasangan."
            ],
            rekomendasi="Sediakan jarak celah nat / celah muai yang memadai dan gunakan perekat keramik fleksibel untuk mengantisipasi pemuaian suhu."
        ),
        "A.4.4.3.15.JT": _make_ahsp(
            kode="A.4.4.3.15.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Lantai",
            elemen_terkait="Lantai",
            sub_kerusakan="Permukaan keramik gumpil",
            nama="[RAB E.3 + E.1] Pembongkaran & Pemasangan Lantai Homogenous Tile 60x60 cm (1SP:2PP)",
            satuan="m2",
            tingkat_keparahan="Ringan",
            bobot_fisik=0.55,
            bobot_fungsi=0.35,
            is_struktural=False,
            upah=_compose_ahsp_2025(["E.3", "E.1"])[0],
            bahan=_compose_ahsp_2025(["E.3", "E.1"])[1],
            keterangan="Sebagian kecil permukaan atau sudut keramik terkelupas.",
            penyebab=[
                "Terkena benturan benda keras.",
                "Gesekan dengan peralatan atau furnitur.",
                "Beban berat terkonsentrasi pada satu titik.",
                "Kualitas permukaan keramik kurang baik."
            ],
            langkah_kerja=[
                "Periksa bagian permukaan keramik yang gumpil.",
                "Bersihkan area yang mengalami gumpil dari debu dan kotoran.",
                "Jika kerusakan ringan dan tidak mengganggu fungsi keramik, aplikasikan bahan penambal khusus keramik sesuai jenis materialnya.",
                "Jika kerusakan berat, bongkar keramik yang mengalami kerusakan menggunakan pahat dan palu secara hati-hati.",
                "Bersihkan sisa perekat dan kotoran pada permukaan dasar lantai.",
                "Siapkan keramik pengganti dengan ukuran yang sesuai.",
                "Aplikasikan perekat keramik secara merata pada permukaan dasar lantai.",
                "Pasang keramik pengganti dan sesuaikan elevasinya dengan keramik di sekitarnya.",
                "Tunggu hingga perekat mengering.",
                "Isi celah menggunakan nat keramik.",
                "Bersihkan sisa nat dan periksa hasil pemasangan."
            ],
            rekomendasi="Gunakan bantalan pelindung pada kaki furnitur berat agar sudut permukaan keramik tidak mudah gumpil akibat gesekan/benturan."
        ),
        "A.4.4.3.10.JT": _make_ahsp(
            kode="A.4.4.3.10.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Lantai",
            elemen_terkait="Lantai",
            sub_kerusakan="Nat keramik rusak atau terkelupas",
            nama="[RAB E.5] Pengisian Nat Keramik Lantai",
            satuan="m2",
            tingkat_keparahan="Ringan",
            bobot_fisik=0.45,
            bobot_fungsi=0.25,
            is_struktural=False,
            upah=_compose_ahsp_2025(["E.5"])[0],
            bahan=_compose_ahsp_2025(["E.5"])[1],
            keterangan="Bahan pengisi celah antarkeramik terkikis, retak, atau terlepas.",
            penyebab=[
                "Campuran bahan pengisi nat tidak sesuai.",
                "Proses pemasangan nat kurang sempurna.",
                "Pergerakan atau getaran pada lantai.",
                "Paparan air dan bahan pembersih kimia secara terus-menerus."
            ],
            langkah_kerja=[
                "Periksa kondisi nat dan tandai bagian yang mengalami keretakan, pengikisan, atau terlepas.",
                "Kerok nat lama yang rusak menggunakan alat pengikis nat.",
                "Bersihkan celah nat dari sisa nat, debu, dan kotoran.",
                "Siapkan bahan pengisi nat keramik sesuai komposisi yang tepat.",
                "Masukkan bahan nat ke dalam celah menggunakan alat pengisi nat.",
                "Pastikan seluruh celah antarkeramik terisi penuh dan padat.",
                "Bersihkan sisa nat pada permukaan keramik menggunakan spons lembap.",
                "Tunggu hingga nat mengering dan mengeras.",
                "Periksa hasil pengisian untuk memastikan seluruh celah tertutup rapat dan permukaan nat rata."
            ],
            rekomendasi="Hindari penggunaan cairan pembersih asam keras agar bahan pengisi nat lantai tidak mudah terkikis."
        ),
        "A.4.4.3.17.JT": _make_ahsp(
            kode="A.4.4.3.17.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Lantai",
            elemen_terkait="Lantai",
            sub_kerusakan="Keramik lantai lepas",
            nama="[RAB E.1] Pemasangan Lantai Homogenous Tile 60x60 cm (1SP:2PP)",
            satuan="m2",
            tingkat_keparahan="Sedang",
            bobot_fisik=0.75,
            bobot_fungsi=0.55,
            is_struktural=False,
            upah=_compose_ahsp_2025(["E.1"])[0],
            bahan=_compose_ahsp_2025(["E.1"])[1],
            keterangan="Keramik terlepas dari lapisan perekat atau dasar lantai.",
            penyebab=[
                "Daya rekat antara keramik dan lapisan dasar tidak kuat.",
                "Penggunaan perekat keramik tidak sesuai.",
                "Permukaan dasar kotor atau berdebu saat pemasangan.",
                "Campuran perekat tidak sesuai ketentuan."
            ],
            langkah_kerja=[
                "Periksa kondisi keramik yang terlepas.",
                "Angkat keramik secara hati-hati agar tidak mengalami kerusakan tambahan.",
                "Bersihkan sisa perekat dan kotoran pada permukaan dasar lantai dan pada keramik.",
                "Periksa kondisi keramik. Apabila masih utuh, gunakan kembali. Apabila rusak, siapkan keramik pengganti dengan ukuran yang sesuai.",
                "Aplikasikan perekat keramik secara merata pada permukaan dasar lantai.",
                "Pasang keramik dan sesuaikan elevasinya dengan keramik di sekitarnya.",
                "Tunggu hingga perekat mengering.",
                "Isi celah menggunakan nat keramik.",
                "Bersihkan sisa nat dan periksa hasil pemasangan."
            ],
            rekomendasi="Pastikan permukaan dasar lantai bersih dari debu dan gunakan adukan perekat sesuai ketentuan agar daya rekat optimal."
        ),
        "A.4.4.3.19.JT": _make_ahsp(
            kode="A.4.4.3.19.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Lantai",
            elemen_terkait="Lantai",
            sub_kerusakan="Lantai mengalami rembesan atau lembap",
            nama="[RAB E.3 + E.4 + E.1] Pembongkaran, Pembersihan & Pemasangan Lantai Homogenous Tile 60x60 cm",
            satuan="m2",
            tingkat_keparahan="Sedang",
            bobot_fisik=0.85,
            bobot_fungsi=0.70,
            is_struktural=False,
            upah=_compose_ahsp_2025(["E.3", "E.4", "E.1"])[0],
            bahan=_compose_ahsp_2025(["E.3", "E.4", "E.1"])[1],
            keterangan="Permukaan lantai terlihat basah, lembap, atau mengalami perubahan warna akibat rembesan air.",
            penyebab=[
                "Terjadi kebocoran pada instalasi pipa air.",
                "Lapisan kedap air (waterproofing) mengalami kerusakan.",
                "Air tanah meresap melalui lapisan lantai.",
                "Saluran pembuangan air tidak berfungsi dengan baik."
            ],
            langkah_kerja=[
                "Periksa dan identifikasi sumber rembesan air.",
                "Perbaiki sumber kebocoran atau jalur masuknya air terlebih dahulu.",
                "Bongkar lapisan lantai pada area yang terdampak jika diperlukan.",
                "Bersihkan permukaan dari debu dan kotoran.",
                "Aplikasikan waterproofing secara merata.",
                "Tunggu hingga lapisan kedap air mengering.",
                "Lakukan pemeriksaan untuk memastikan rembesan telah berhenti.",
                "Pasang kembali lapisan finishing lantai setelah lapisan kedap air dinyatakan berfungsi dengan baik."
            ],
            rekomendasi="Uji kekedapan lapisan waterproofing terlebih dahulu sebelum memasang kembali lapisan finishing lantai."
        ),
        "A.4.4.3.24.JT": _make_ahsp(
            kode="A.4.4.3.24.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Lantai",
            elemen_terkait="Lantai",
            sub_kerusakan="Plint lantai pecah atau lepas",
            nama="[RAB E.3 + E.2] Pembongkaran Keramik & Pemasangan Plint Homogenous Tile 10-15x60 cm",
            satuan="m'",
            tingkat_keparahan="Ringan",
            bobot_fisik=0.55,
            bobot_fungsi=0.35,
            is_struktural=False,
            upah=_compose_ahsp_2025(["E.3", "E.2"])[0],
            bahan=_compose_ahsp_2025(["E.3", "E.2"])[1],
            keterangan="Keramik penutup pertemuan lantai dan dinding mengalami kerusakan atau terlepas.",
            penyebab=[
                "Terkena benturan saat pemindahan barang atau furnitur.",
                "Daya rekat perekat plint kurang baik.",
                "Pemasangan plint tidak sempurna.",
                "Terjadi pergerakan pada pertemuan dinding dan lantai."
            ],
            langkah_kerja=[
                "Periksa dan tandai bagian plint yang mengalami kerusakan.",
                "Lepaskan plint yang rusak secara hati-hati.",
                "Bersihkan sisa perekat pada permukaan dinding.",
                "Siapkan plint pengganti dengan ukuran, jenis, dan warna yang sesuai.",
                "Aplikasikan perekat keramik pada bagian belakang plint.",
                "Pasang plint pada posisi semula dengan memperhatikan kelurusan dan ketinggian pemasangan.",
                "Tunggu hingga perekat mengering.",
                "Isi celah sambungan menggunakan nat keramik.",
                "Bersihkan sisa perekat dan nat."
            ],
            rekomendasi="Perhatikan kelurusan garis atas plint dan pastikan perekat merata agar plint tidak mudah lepas saat terkena benturan pel atau furnitur."
        ),
        "A.4.4.3.26.JT": _make_ahsp(
            kode="A.4.4.3.26.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Lantai",
            elemen_terkait="Lantai",
            sub_kerusakan="Lapisan finishing lantai terkelupas",
            nama="[RAB D.1 + D.2 + D.5] Pengerokan, Pencucian & Pengecatan Ulang Lapisan Finishing Lantai",
            satuan="m2",
            tingkat_keparahan="Ringan",
            bobot_fisik=0.60,
            bobot_fungsi=0.40,
            is_struktural=False,
            upah=_compose_ahsp_2025(["D.1", "D.2", "D.5"])[0],
            bahan=_compose_ahsp_2025(["D.1", "D.2", "D.5"])[1],
            keterangan="Lapisan pelindung atau finishing lantai terangkat dan terlepas dari permukaan dasarnya.",
            penyebab=[
                "Persiapan permukaan sebelum pelapisan kurang baik.",
                "Penggunaan bahan finishing tidak sesuai dengan kondisi lantai.",
                "Kelembapan dari lapisan dasar lantai.",
                "Gesekan dan beban aktivitas pengguna gedung secara terus-menerus."
            ],
            langkah_kerja=[
                "Periksa dan identifikasi area lapisan finishing yang mengalami kerusakan.",
                "Kerok lapisan finishing yang mengelupas.",
                "Bersihkan permukaan dari debu, kotoran, dan sisa lapisan yang tidak melekat.",
                "Pastikan permukaan lantai dalam kondisi kering.",
                "Lakukan pengamplasan untuk memperoleh permukaan yang rata.",
                "Bersihkan debu hasil pengamplasan.",
                "Aplikasikan bahan finishing baru sesuai jenis material dan spesifikasi lantai.",
                "Ratakan lapisan finishing secara merata.",
                "Periksa hasil akhir untuk memastikan lapisan melekat dengan baik dan permukaan terlihat merata."
            ],
            rekomendasi="Pastikan dasar lantai kering dan diamplas rata sebelum pengaplikasian bahan finishing baru agar daya rekat maksimal."
        ),

        # ARSITEKTUR 5: ATAP (7 Item Sesuai Daftar Kerusakan Arsitektur Gedung Perkuliahan)
        "A.4.5.2.01.JT": _make_ahsp(
            kode="A.4.5.2.01.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Atap",
            elemen_terkait="Atap",
            sub_kerusakan="Atap mengalami kebocoran",
            nama="[RAB A.1] Pemasangan Atap Genteng Kodok Glazuur",
            satuan="m2",
            tingkat_keparahan="Sedang",
            bobot_fisik=0.90,
            bobot_fungsi=0.85,
            is_struktural=False,
            upah=_compose_ahsp_2025(["A.1"])[0],
            bahan=_compose_ahsp_2025(["A.1"])[1],
            keterangan="Kondisi penutup atap atau sambungannya tidak mampu menahan air hujan sehingga air masuk ke bagian dalam bangunan.",
            penyebab=[
                "Penutup atap mengalami kerusakan atau retak.",
                "Sambungan antarpenutup atap tidak rapat.",
                "Lapisan pelindung atap mengalami kerusakan.",
                "Talang atau saluran pembuangan air tersumbat."
            ],
            langkah_kerja=[
                "Periksa kondisi atap dan identifikasi area yang mengalami kebocoran.",
                "Identifikasi sumber kebocoran, seperti genteng rusak atau sambungan terbuka.",
                "Periksa talang dan saluran pembuangan air, lalu bersihkan apabila tersumbat.",
                "Bersihkan area yang akan diperbaiki dari kotoran.",
                "Perbaiki atau ganti penutup atap yang mengalami kerusakan.",
                "Pastikan posisi penutup atap dan sambungan terpasang dengan benar.",
                "Lakukan pemeriksaan untuk memastikan kebocoran telah teratasi."
            ],
            rekomendasi="Periksa rutin kebersihan talang dan kerapatan sambungan penutup atap menjelang musim hujan."
        ),
        "A.4.5.2.04.JT": _make_ahsp(
            kode="A.4.5.2.04.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Atap",
            elemen_terkait="Atap",
            sub_kerusakan="Genteng pecah atau retak",
            nama="[RAB A.1] Pemasangan Atap Genteng Kodok Glazuur",
            satuan="m2",
            tingkat_keparahan="Sedang",
            bobot_fisik=0.95,
            bobot_fungsi=0.80,
            is_struktural=False,
            upah=_compose_ahsp_2025(["A.1"])[0],
            bahan=_compose_ahsp_2025(["A.1"])[1],
            keterangan="Genteng mengalami retakan atau pecah akibat benturan maupun penurunan kondisi material.",
            penyebab=[
                "Terkena benturan benda keras atau ranting pohon.",
                "Terinjak saat proses pemeriksaan atau perawatan atap.",
                "Perubahan suhu yang menyebabkan pemuaian dan penyusutan material.",
                "Kualitas genteng kurang baik atau sudah mengalami penurunan kekuatan."
            ],
            langkah_kerja=[
                "Periksa dan tandai genteng yang mengalami keretakan atau pecah.",
                "Lepaskan genteng yang rusak secara hati-hati.",
                "Bersihkan area pemasangan dari kotoran dan sisa material.",
                "Siapkan genteng pengganti dengan jenis, ukuran, dan bentuk yang sesuai.",
                "Pasang genteng pengganti pada posisi semula.",
                "Pastikan genteng terpasang dengan kuat dan tidak bergeser."
            ],
            rekomendasi="Gunakan papan pijakan saat pemeriksaan di atas atap agar genteng eksisting tidak terinjak dan retak."
        ),
        "A.4.5.2.07.JT": _make_ahsp(
            kode="A.4.5.2.07.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Atap",
            elemen_terkait="Atap",
            sub_kerusakan="Penutup atap berkarat",
            nama="[RAB D.3 + D.6] Pengerokan Karat Manual & Pengecatan Baja Galvanis 3 Lapis (Penutup Atap)",
            satuan="m2",
            tingkat_keparahan="Sedang",
            bobot_fisik=0.80,
            bobot_fungsi=0.65,
            is_struktural=False,
            upah=_compose_ahsp_2025(["D.3", "D.6"])[0],
            bahan=_compose_ahsp_2025(["D.3", "D.6"])[1],
            keterangan="Permukaan penutup atap berbahan logam mengalami korosi dan perubahan warna menjadi cokelat kemerahan.",
            penyebab=[
                "Terpapar air hujan dan kelembapan secara terus-menerus.",
                "Lapisan cat pelindung atau antikarat mengalami kerusakan.",
                "Permukaan logam tergores sehingga lapisan pelindung terbuka.",
                "Kurangnya pemeliharaan dan pengecatan ulang."
            ],
            langkah_kerja=[
                "Periksa dan identifikasi bagian penutup atap yang mengalami korosi.",
                "Bersihkan karat menggunakan sikat kawat atau amplas.",
                "Bersihkan debu, kotoran, dan sisa karat dari permukaan.",
                "Pastikan permukaan dalam kondisi bersih dan kering.",
                "Aplikasikan cat dasar antikarat.",
                "Lakukan pengecatan ulang menggunakan cat khusus atap.",
                "Periksa hasil pengecatan untuk memastikan seluruh permukaan terlindungi."
            ],
            rekomendasi="Aplikasikan cat dasar antikarat segera setelah pembersihan karat agar korosi tidak kembali menyebar."
        ),
        "A.4.5.2.12.JT": _make_ahsp(
            kode="A.4.5.2.12.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Atap",
            elemen_terkait="Atap",
            sub_kerusakan="Atap kotor dan berjamur",
            nama="[RAB A.4] Pencucian Bidang Permukaan Atap",
            satuan="m2",
            tingkat_keparahan="Ringan",
            bobot_fisik=0.45,
            bobot_fungsi=0.30,
            is_struktural=False,
            upah=_compose_ahsp_2025(["A.4"])[0],
            bahan=_compose_ahsp_2025(["A.4"])[1],
            keterangan="Permukaan penutup atap ditumbuhi lumut atau jamur akibat kondisi lembap.",
            penyebab=[
                "Kondisi permukaan atap lembap dalam waktu lama.",
                "Kurangnya paparan sinar matahari akibat terhalang bangunan atau pepohonan.",
                "Penumpukan air dan kotoran pada permukaan atap.",
                "Kurangnya pembersihan dan perawatan atap."
            ],
            langkah_kerja=[
                "Periksa kondisi permukaan atap dan identifikasi area yang ditumbuhi lumut atau jamur.",
                "Bersihkan kotoran dan material lepas pada permukaan atap.",
                "Aplikasikan cairan pembersih atau antijamur pada area yang mengalami pertumbuhan lumut dan jamur.",
                "Sikat permukaan secara hati-hati agar tidak merusak lapisan pelindung atap.",
                "Bilas menggunakan air bersih apabila diperlukan.",
                "Pastikan permukaan atap bersih dan tidak terdapat sisa bahan pembersih."
            ],
            rekomendasi="Pangkas dahan pohon yang menaungi atap dan bersihkan penutup atap secara berkala agar tidak lembap."
        ),
        "A.4.5.2.14.JT": _make_ahsp(
            kode="A.4.5.2.14.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Atap",
            elemen_terkait="Atap",
            sub_kerusakan="Nok atau bubungan atap rusak",
            nama="[RAB A.2] Pemasangan Nok/Bubung Genteng Kodok Glazuur",
            satuan="m'",
            tingkat_keparahan="Sedang",
            bobot_fisik=0.85,
            bobot_fungsi=0.75,
            is_struktural=False,
            upah=_compose_ahsp_2025(["A.2"])[0],
            bahan=_compose_ahsp_2025(["A.2"])[1],
            keterangan="Bagian penutup pertemuan dua bidang atap mengalami keretakan, pecah, atau terlepas.",
            penyebab=[
                "Terkena benturan benda keras atau ranting pohon.",
                "Adukan atau perekat pada bubungan mengalami kerusakan.",
                "Perubahan suhu menyebabkan pemuaian dan penyusutan material.",
                "Kesalahan pemasangan nok atau bubungan atap."
            ],
            langkah_kerja=[
                "Periksa dan tandai bagian nok atau bubungan yang mengalami kerusakan.",
                "Lepaskan nok yang rusak secara hati-hati.",
                "Bersihkan area pemasangan dari sisa material dan kotoran.",
                "Siapkan nok pengganti dengan jenis dan ukuran yang sesuai.",
                "Pasang nok pada posisi semula menggunakan adukan yang sesuai.",
                "Pastikan nok terpasang lurus, kuat, dan memiliki sambungan yang rapat.",
                "Rapikan sambungan dan pastikan tidak terdapat celah yang memungkinkan air masuk."
            ],
            rekomendasi="Pastikan adukan perekat nok rapat dan tidak ada celah terbuka di pertemuan dua bidang atap."
        ),
        "A.4.5.2.16.JT": _make_ahsp(
            kode="A.4.5.2.16.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Atap",
            elemen_terkait="Atap",
            sub_kerusakan="Talang air atap bocor",
            nama="[RAB A.3] Pemasangan Talang Datar/Jurai Seng BJLS 28 Lebar 90 cm",
            satuan="m'",
            tingkat_keparahan="Sedang",
            bobot_fisik=0.80,
            bobot_fungsi=0.75,
            is_struktural=False,
            upah=_compose_ahsp_2025(["A.3"])[0],
            bahan=_compose_ahsp_2025(["A.3"])[1],
            keterangan="Talang air mengalami kebocoran, keretakan, atau kerusakan pada bagian sambungannya.",
            penyebab=[
                "Talang mengalami korosi atau pelapukan.",
                "Sambungan talang tidak rapat.",
                "Penumpukan daun dan kotoran menyebabkan penyumbatan.",
                "Kerusakan akibat benturan atau beban berlebih pada talang."
            ],
            langkah_kerja=[
                "Periksa dan tandai bagian talang yang mengalami kebocoran atau kerusakan.",
                "Bersihkan talang dari daun, lumpur, dan kotoran yang menyebabkan penyumbatan.",
                "Aplikasikan bahan penambal yang sesuai dengan jenis material talang.",
                "Ganti bagian talang apabila mengalami kerusakan berat atau korosi yang menyebabkan lubang.",
                "Pastikan talang terpasang kuat dan memiliki kemiringan yang cukup.",
                "Alirkan air untuk memeriksa kelancaran pembuangan dan memastikan tidak terdapat kebocoran."
            ],
            rekomendasi="Bersihkan talang secara berkala dari tumpukan daun/lumpur dan pastikan kemiringan aliran pembuangan memadai."
        ),
        "A.4.5.2.18.JT": _make_ahsp(
            kode="A.4.5.2.18.JT",
            bidang="Arsitektur",
            kategori="Arsitektur - Atap",
            elemen_terkait="Atap",
            sub_kerusakan="Rangka atap mengalami korosi",
            nama="[RAB D.3 + D.6] Pengerokan Karat Manual & Pengecatan Baja Galvanis 3 Lapis (Rangka Atap)",
            satuan="m2",
            tingkat_keparahan="Berat",
            bobot_fisik=1.05,
            bobot_fungsi=0.95,
            is_struktural=False,
            upah=_compose_ahsp_2025(["D.3", "D.6"])[0],
            bahan=_compose_ahsp_2025(["D.3", "D.6"])[1],
            keterangan="Terlihat perubahan warna permukaan logam menjadi cokelat kemerahan. Terdapat lapisan karat atau kerak pada permukaan rangka.",
            penyebab=[
                "Lapisan cat pelindung atau antikarat mengalami kerusakan.",
                "Permukaan logam tergores sehingga lapisan pelindung terbuka.",
                "Kebocoran penutup atap menyebabkan rangka sering terkena air."
            ],
            langkah_kerja=[
                "Periksa dan identifikasi bagian rangka atap yang mengalami korosi.",
                "Periksa tingkat kerusakan dan kekuatan rangka. Libatkan tenaga ahli struktur apabila korosi tergolong berat.",
                "Perbaiki sumber kebocoran penutup atap apabila ditemukan.",
                "Bersihkan permukaan yang berkarat menggunakan sikat kawat atau amplas.",
                "Hilangkan sisa karat, debu, dan kotoran dari permukaan rangka.",
                "Ganti bagian rangka yang keropos atau mengalami penurunan kekuatan dengan rangka baru yang memiliki spesifikasi sesuai.",
                "Pastikan permukaan dalam kondisi bersih dan kering.",
                "Aplikasikan cat dasar antikarat (primer) secara merata.",
                "Aplikasikan cat pelindung khusus logam pada permukaan rangka.",
                "Periksa hasil pelapisan untuk memastikan seluruh bagian yang mengalami korosi telah terlindungi."
            ],
            rekomendasi="Libatkan tenaga ahli struktur apabila korosi tergolong berat/keropos dan segera perbaiki sumber kebocoran atap."
        ),

        # STRUKTUR BETON BERTULANG
        "A.4.1.1.18.JT": _make_ahsp(
            kode="A.4.1.1.18.JT",
            bidang="Struktur",
            kategori="Struktur - Balok Beton Bertulang",
            elemen_terkait="Balok Beton Bertulang",
            sub_kerusakan="Retak Struktur (Crack)",
            nama="Perbaikan Retak Balok/Kolom dengan Injeksi Epoxy Resin Bertekanan",
            satuan="m'",
            tingkat_keparahan="Berat",
            bobot_fisik=1.15,
            bobot_fungsi=1.00,
            is_struktural=True,
            upah=[
                {"tenaga": "Pekerja", "koef": 0.200, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
                {"tenaga": "Tukang Khusus Injeksi", "koef": 0.250, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang_Ahli"]},
                {"tenaga": "Kepala Tukang", "koef": 0.025, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
                {"tenaga": "Mandor", "koef": 0.012, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
            ],
            bahan=[
                {"bahan": "Epoxy Resin (M.80)", "koef": 0.850, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Epoxy_Resin"]},
                {"bahan": "Epoxy Sealant (M.81)", "koef": 0.500, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Epoxy_Sealant"]},
                {"bahan": "Alat Bantu Injeksi (A.1)", "koef": 0.200, "satuan": "set", "harga_satuan": BAHAN_SEMARANG_2026["Alat_Bantu"]},
            ],
            langkah_kerja=[
                "Pemetaan celah retak dan pengukuran lebar celah menggunakan crack width gauge microscope.",
                "Pembersihan permukaan beton dan penutupan celah luar dengan pasta epoxy surface sealer.",
                "Pemasangan injection ports (nipple) pada jarak interval 15 - 20 cm sepanjang alur retak.",
                "Injeksi epoxy resin viskositas rendah menggunakan pompa tekanan konstan hingga keluar di port sebelahnya.",
                "Pelepasan nipple dan perataan permukaan beton setelah waktu pengerasan (curing) 24 jam."
            ],
            rekomendasi="Lakukan evaluasi pembebanan struktur balok dan batasi muatan hidup sementara di atas lantai yang terdampak."
        ),
        "A.4.1.1.20.JT": _make_ahsp(
            kode="A.4.1.1.20.JT",
            bidang="Struktur",
            kategori="Struktur - Kolom Struktur Beton",
            elemen_terkait="Kolom Struktur Beton",
            sub_kerusakan="Spalling / Keropos",
            nama="Perbaikan Beton Keropos/Spalling & Exposed Rebar dengan Patching Mortar Polimer",
            satuan="m2",
            tingkat_keparahan="Berat",
            bobot_fisik=1.15,
            bobot_fungsi=1.00,
            is_struktural=True,
            upah=[
                {"tenaga": "Pekerja", "koef": 0.280, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
                {"tenaga": "Tukang Batu Ahli", "koef": 0.200, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang_Ahli"]},
                {"tenaga": "Kepala Tukang", "koef": 0.020, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
                {"tenaga": "Mandor", "koef": 0.015, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
            ],
            bahan=[
                {"bahan": "Polymer Mortar (M.416)", "koef": 10.000, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Polymer_Mortar"]},
                {"bahan": "Cat Zyncromate Antikarat (M.77)", "koef": 0.350, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Cat_Zyncromate"]},
                {"bahan": "Polimer Latex Bonding Agent (M.415)", "koef": 0.500, "satuan": "Ltr", "harga_satuan": BAHAN_SEMARANG_2026["Polimer_Latex"]},
            ],
            langkah_kerja=[
                "Pembongkaran (chipping) beton keropos dan berongga hingga mencapai batas beton padat (sound concrete).",
                "Pembersihan kerak karat pada besi tulangan menggunakan sikat kawat baja wire brush.",
                "Pelapisan pelindung anti korosi berbahan dasar zinc-rich primer pada seluruh tulangan baja yang terekspos.",
                "Penyapuan bonding agent sintetis pada bidang kontak beton lama.",
                "Aplikasi mortar polimer non-shrink bertahap (layer by layer) dan pemadatan manual hingga rata rapi."
            ],
            rekomendasi="Pastikan tebal selimut beton minimal 30 mm terpenuhi kembali guna melindungi baja tulangan dari karbonasi atmosfer."
        ),
        "A.4.4.3.35.JT": _make_ahsp(
            kode="A.4.4.3.35.JT",
            bidang="Struktur",
            kategori="Struktur - Pelat Lantai / Dak Beton",
            elemen_terkait="Pelat Lantai / Dak Beton",
            sub_kerusakan="Rembesan / Bocor & Efflorescence",
            nama="Pelapisan Waterproofing Membrane / Polyurethane Pelat Dak Beton",
            satuan="m2",
            tingkat_keparahan="Sedang",
            bobot_fisik=0.90,
            bobot_fungsi=0.75,
            is_struktural=True,
            upah=[
                {"tenaga": "Pekerja", "koef": 0.150, "satuan": "OH", "harga_satuan": UPAH_JATENG["Pekerja"]},
                {"tenaga": "Tukang Khusus Pelapis", "koef": 0.120, "satuan": "OH", "harga_satuan": UPAH_JATENG["Tukang_Ahli"]},
                {"tenaga": "Kepala Tukang", "koef": 0.012, "satuan": "OH", "harga_satuan": UPAH_JATENG["Kepala_Tukang"]},
                {"tenaga": "Mandor", "koef": 0.008, "satuan": "OH", "harga_satuan": UPAH_JATENG["Mandor"]},
            ],
            bahan=[
                {"bahan": "Waterproofing Acrylic Base (M.339)", "koef": 1.500, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Waterproofing_Acrylic"]},
                {"bahan": "Cairan Primer (M.191)", "koef": 0.250, "satuan": "Kg", "harga_satuan": BAHAN_SEMARANG_2026["Cairan_Primer"]},
                {"bahan": "Waterproofing Membran Bakar (M.341)", "koef": 1.050, "satuan": "m2", "harga_satuan": BAHAN_SEMARANG_2026["Waterproofing_Membran"]},
            ],
            langkah_kerja=[
                "Pembersihan lumut, efloresensi garam, debu, dan residu kotoran pada permukaan dak beton.",
                "Pembuatan fillet lengkung (chamfer) 5x5 cm pada pertemuan antara pelat lantai dengan parapet dinding.",
                "Pelapisan primer perekat dan pemasangan serat mesh pada area sudut dan retakan.",
                "Aplikasi waterproofing polyurethane lapis pertama dan kedua secara menyilang.",
                "Uji genang air (ponding test) selama minimal 24 jam untuk menjamin integritas kekedapan air."
            ],
            rekomendasi="Cek kemiringan slope dak beton menuju roof drain minimal 1.5% untuk mencegah genangan air terakumulasi."
        ),
    }

    @classmethod
    def get_all(cls) -> List[Dict[str, Any]]:
        return list(cls.CATALOG.values())

    @classmethod
    def get_by_code(cls, kode: str) -> Optional[Dict[str, Any]]:
        """Mencari data AHSP berdasarkan kode analisis."""
        return cls.CATALOG.get(kode)

    @classmethod
    def find_by_element_and_defect(cls, elemen: str, sub_kerusakan: str = "") -> Dict[str, Any]:
        """Mencari data AHSP paling akurat berdasarkan elemen/objek inspeksi & sub-jenis kerusakan."""
        el_clean = elemen.replace("Arsitektur - ", "").replace("Struktur - ", "").strip().lower()
        sub_clean = sub_kerusakan.strip().lower()

        # Penanganan khusus elemen struktur beton agar Spalling/Exposed Rebar dan Retak bekerja pada Balok, Kolom, & Dak
        if any(k in el_clean for k in ("balok", "kolom", "dak", "pelat")):
            el_label = (
                "Balok Beton Bertulang" if "balok" in el_clean else
                "Kolom Struktur Beton" if "kolom" in el_clean else
                "Pelat Lantai / Dak Beton"
            )
            if any(k in sub_clean for k in ("rebar", "tulangan", "spalling", "keropos")):
                base = dict(cls.CATALOG["A.4.1.1.20.JT"])
                base["elemen_terkait"] = el_label
                if "rebar" in sub_clean or "tulangan" in sub_clean:
                    base["sub_kerusakan"] = "Tulangan Terbuka (Exposed Rebar)"
                    base["jenis_kerusakan"] = f"Besi Tulangan Terbuka (Exposed Rebar) pada {el_label}"
                else:
                    base["sub_kerusakan"] = "Spalling / Keropos Beton"
                    base["jenis_kerusakan"] = f"Spalling / Keropos Beton pada {el_label}"
                return base
            if any(k in sub_clean for k in ("rembes", "bocor", "efflorescence", "jamur")):
                base = dict(cls.CATALOG["A.4.4.3.35.JT"])
                base["elemen_terkait"] = el_label
                base["jenis_kerusakan"] = f"Rembesan Air & Efloresensi Garam pada {el_label}"
                return base
            if any(k in sub_clean for k in ("retak", "crack")):
                if "dak" in el_clean or "pelat" in el_clean:
                    return cls.CATALOG["A.4.4.3.35.JT"]
                base = dict(cls.CATALOG["A.4.1.1.18.JT"])
                base["elemen_terkait"] = el_label
                base["jenis_kerusakan"] = f"Retak Struktur (Crack) pada {el_label}"
                return base

        if sub_clean and "otomatis" not in sub_clean:
            if "otomatis" in el_clean:
                if any(k in sub_clean for k in ("tulangan", "rebar", "spalling", "keropos")):
                    return cls.CATALOG["A.4.1.1.20.JT"]
                # Prioritaskan kecocokan persis terlebih dahulu
                for item in cls.CATALOG.values():
                    if sub_clean == item["sub_kerusakan"].lower():
                        return item
                for item in cls.CATALOG.values():
                    item_sub = item["sub_kerusakan"].lower()
                    if sub_clean in item_sub or item_sub in sub_clean:
                        return item
            # Prioritaskan kecocokan persis elemen + sub_kerusakan
            for item in cls.CATALOG.values():
                item_el = item["elemen_terkait"].lower()
                item_sub = item["sub_kerusakan"].lower()
                if (item_el in el_clean or el_clean in item_el) and sub_clean == item_sub:
                    return item
            for item in cls.CATALOG.values():
                item_el = item["elemen_terkait"].lower()
                item_sub = item["sub_kerusakan"].lower()
                if (item_el in el_clean or el_clean in item_el) and (
                    sub_clean in item_sub or item_sub in sub_clean
                ):
                    return item

        return cls.find_by_element(elemen)

    @classmethod
    def find_by_element(cls, elemen: str) -> Dict[str, Any]:
        """Mencari data AHSP yang paling cocok berdasarkan elemen gedung."""
        el_clean = elemen.replace("Arsitektur - ", "").replace("Struktur - ", "").strip().lower()
        for item in cls.CATALOG.values():
            if item["elemen_terkait"].lower() in el_clean or el_clean in item["elemen_terkait"].lower():
                return item
        return cls.CATALOG["A.4.4.1.25.JT"]

    @classmethod
    def compute_material_breakdown(cls, kode: str, volume: float) -> Dict[str, Any]:
        """Menghitung rincian biaya terperinci per tenaga kerja dan per masing-masing bahan sesuai volume."""
        item = cls.get_by_code(kode) or cls.CATALOG["A.4.4.1.25.JT"]
        upah_rows = []
        bahan_rows = []
        tot_upah_satuan = 0.0
        tot_bahan_satuan = 0.0

        for u in item.get("koefisien_upah", []):
            k = float(u.get("koef", 0))
            h = float(u.get("harga_satuan", 0))
            keb_riil = round(k * volume, 3)
            tot_upah_satuan += k * h
            upah_rows.append({
                "Unsur Tenaga Kerja": u.get("tenaga", "-"),
                "Koefisien": f"{k:.3f}",
                "Satuan": u.get("satuan", "OH"),
                "Harga Satuan": int(h),
                "Kebutuhan Riil": f"{keb_riil:.3f} {u.get('satuan', 'OH')}",
                "Jumlah Biaya": int(round(keb_riil * h))
            })

        for b in item.get("koefisien_bahan", []):
            k = float(b.get("koef", 0))
            h = float(b.get("harga_satuan", 0))
            keb_riil = round(k * volume, 3)
            tot_bahan_satuan += k * h
            bahan_rows.append({
                "Nama Bahan / Material": b.get("bahan", "-"),
                "Koefisien": f"{k:.3f}",
                "Satuan": b.get("satuan", "-"),
                "Harga Satuan": int(h),
                "Kebutuhan Riil": f"{keb_riil:.2f} {b.get('satuan', '')}",
                "Jumlah Biaya": int(round(keb_riil * h))
            })

        subtotal_langsung = int(round((tot_upah_satuan + tot_bahan_satuan) * volume))
        overhead_total = int(round(subtotal_langsung * 0.10))
        grand_total = int(round(volume * item["harga_satuan"]))
        return {
            "upah_rows": upah_rows,
            "bahan_rows": bahan_rows,
            "subtotal_upah": sum(r["Jumlah Biaya"] for r in upah_rows),
            "subtotal_bahan": sum(r["Jumlah Biaya"] for r in bahan_rows),
            "subtotal_langsung": subtotal_langsung,
            "overhead_10": overhead_total,
            "overhead_15": overhead_total,
            "harga_satuan": item["harga_satuan"],
            "grand_total": grand_total
        }


# ==================================================================================================
# 4. INTEGRASI MESIN DETEKSI AI YOLOV8 & COMPUTER VISION (VIA requests / lokal)
# ==================================================================================================
@st.cache_resource(show_spinner=False)
def _load_yolo_model(model_path: str):
    """Singleton Pattern: memuat dan men-cache model bobot YOLOv8 (best.pt) sekali di awal agar hemat RAM & cepat."""
    from ultralytics import YOLO
    return YOLO(model_path)


def preprocess_image_for_yolo(image_bytes: bytes, max_side: int = 1280) -> Tuple[Image.Image, bytes]:
    """
    Auto-orientasi EXIF (ImageOps.exif_transpose) dan resize sisi terpanjang maksimal 1280 px
    sebelum inferensi YOLO agar ringan namun retakan halus tetap terlihat jelas.
    """
    img = Image.open(io.BytesIO(image_bytes))
    img = ImageOps.exif_transpose(img).convert("RGB")
    if max(img.width, img.height) > max_side:
        img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92)
    return img, buf.getvalue()


class AIAgentClient:
    """Kelas integrasi untuk inferensi model YOLOv8 dan modul penilaian AHSP Jawa Tengah."""

    DEFAULT_ENDPOINT = "http://localhost:8000/api/analyze-damage"
    # Threshold confidence per kelas sesuai karakteristik evaluasi model YOLOv8:
    # - Crack & Peeling Paint: >= 0.45 (akurat & minim false alarm)
    # - Mold & Dampness: >= 0.55 (mencegah bayangan lampu/gradasi cat terdeteksi palsu)
    CLASS_CONF_THRESHOLDS = {
        "crack": 0.45,
        "peeling paint": 0.45,
        "mold & dampness": 0.55,
        "mold": 0.55,
        "dampness": 0.55,
    }
    DEFAULT_CONF_THRESHOLD = 0.45

    @classmethod
    def get_class_threshold(cls, class_name: str) -> float:
        """Mengembalikan ambang batas confidence (0.0-1.0) spesifik per kelas."""
        c_low = str(class_name).strip().lower()
        if c_low in cls.CLASS_CONF_THRESHOLDS:
            return cls.CLASS_CONF_THRESHOLDS[c_low]
        if "mold" in c_low or "damp" in c_low or "jamur" in c_low or "lembap" in c_low:
            return 0.55
        if "peeling" in c_low or "paint" in c_low or "crack" in c_low:
            return 0.45
        return cls.DEFAULT_CONF_THRESHOLD

    @classmethod
    def call_agent(
        cls,
        image_bytes: bytes,
        filename: str,
        volume: float,
        elemen_gedung: str,
        endpoint_url: str = "",
        api_key: str = "",
        force_simulation: bool = False,
        luas_total: float = 25.0,
        jenis_kerusakan_pilihan: str = "Deteksi Otomatis AI"
    ) -> Dict[str, Any]:
        """
        Mengubah foto ke format Base64 dan memproses citra melalui inferensi YOLOv8
        atau endpoint API eksternal via protokol HTTP POST JSON.
        """
        base64_encoded_img = base64.b64encode(image_bytes).decode("utf-8")
        current_time = device_now_naive().strftime("%Y-%m-%d %H:%M:%S")

        payload = {
            "image_base64": base64_encoded_img,
            "filename": filename,
            "volume": float(volume),
            "luas_total": float(luas_total),
            "elemen_gedung": elemen_gedung,
            "jenis_kerusakan_pilihan": jenis_kerusakan_pilihan,
            "acuan_standar": "AHSP Jateng 2025 (SE 73/SE/Dk/2023) & Perwal Semarang No. 55/2025",
            "timestamp": current_time
        }

        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        target_url = endpoint_url.strip() if endpoint_url.strip() else cls.DEFAULT_ENDPOINT

        # 1. Jika pengguna memilih mode simulasi offline
        if force_simulation:
            return cls._deterministic_civil_ai_engine(
                elemen_gedung, volume, filename, "Simulasi Mandiri (Offline Safe)",
                luas_total=luas_total, jenis_kerusakan_pilihan=jenis_kerusakan_pilihan,
                image_bytes=image_bytes
            )

        # 2. Jalankan inferensi model YOLOv8 kustom (weights/best.pt)
        local_yolo_result = cls.detect_with_local_yolo(
            image_bytes, elemen_gedung, volume, filename,
            luas_total=luas_total, jenis_kerusakan_pilihan=jenis_kerusakan_pilihan
        )
        if local_yolo_result is not None:
            return local_yolo_result

        model_path = cls.get_yolo_model_path()
        if model_path:
            fallback = cls._deterministic_civil_ai_engine(
                elemen_gedung, volume, filename, "Standalone Civil AI Engine",
                luas_total=luas_total, jenis_kerusakan_pilihan=jenis_kerusakan_pilihan,
                image_bytes=image_bytes
            )
            try:
                import ultralytics  # noqa: F401
            except ImportError:
                fallback["warning"] = (
                    f"Model bobot '{os.path.basename(model_path)}' ditemukan, namun pustaka 'ultralytics' "
                    "belum terpasang. Dialihkan ke Standalone Civil Engine."
                )
                return fallback

        # 3. Eksekusi HTTP POST Call (jika custom endpoint disiapkan)
        if target_url and target_url != cls.DEFAULT_ENDPOINT:
            try:
                response = requests.post(target_url, json=payload, headers=headers, timeout=8)
                if response.status_code == 200:
                    result = response.json()
                    result["is_live_api"] = True
                    result["api_endpoint_used"] = target_url
                    return result
                fallback = cls._deterministic_civil_ai_engine(
                    elemen_gedung, volume, filename, f"HTTP Error {response.status_code}",
                    luas_total=luas_total, jenis_kerusakan_pilihan=jenis_kerusakan_pilihan,
                    image_bytes=image_bytes
                )
                fallback["warning"] = f"Endpoint merespons status {response.status_code}. Beralih ke Standalone Engine."
                return fallback
            except Exception as exc:
                fallback = cls._deterministic_civil_ai_engine(
                    elemen_gedung, volume, filename, "Standalone Engine (Auto-Fallback)",
                    luas_total=luas_total, jenis_kerusakan_pilihan=jenis_kerusakan_pilihan,
                    image_bytes=image_bytes
                )
                fallback["warning"] = f"Koneksi endpoint '{target_url}' tidak merespons ({type(exc).__name__}). Dialihkan ke Standalone Civil AI Engine."
                return fallback

        return cls._deterministic_civil_ai_engine(
            elemen_gedung, volume, filename, "Standalone Civil AI Engine",
            luas_total=luas_total, jenis_kerusakan_pilihan=jenis_kerusakan_pilihan,
            image_bytes=image_bytes
        )

    @classmethod
    def get_yolo_model_path(cls) -> Optional[str]:
        """Mencari file model bobot YOLOv8 (best.pt) pada direktori sistem."""
        candidates = [
            os.path.join("weights", "best.pt"),
            "best.pt",
            os.path.join("..", "weights", "best.pt"),
            r"d:\gedung\weights\best.pt"
        ]
        for p in candidates:
            if os.path.exists(p):
                return p
        return None

    @classmethod
    def _analyze_visual_features(cls, image_bytes: bytes) -> Optional[Dict[str, Any]]:
        """Mengekstrak fitur statistik warna, kecerahan, tekstur tepi, dan kekontrasan blok citra."""
        try:
            import numpy as np
            arr = np.array(Image.open(io.BytesIO(image_bytes)).convert("RGB").resize((160, 160)), dtype=np.float32)
            r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
            gray = 0.299 * r + 0.587 * g + 0.114 * b
            gx = np.abs(np.diff(gray, axis=1)).mean()
            gy = np.abs(np.diff(gray, axis=0)).mean()
            edge_score = float(gx + gy)
            dark_ratio = float((gray < 78).mean())
            # Pisahkan karat besi tua / tulangan terekspos (gelap & kecokelatan) dari cat pink/krem/kulit terang
            oxide_rust_ratio = float(((r > g + 16) & (r > b + 26) & (gray < 140) & (b < 95)).mean())
            warm_stain_ratio = float(((r > b + 15) & (g > b + 8) & (gray < 190)).mean())
            green_mold_ratio = float(((g >= r) & (g > b + 8) & (gray < 165)).mean())
            bright_ratio = float((gray > 205).mean())
            std_lum = float(gray.std())

            maxc = np.maximum(np.maximum(r, g), b)
            minc = np.minimum(np.minimum(r, g), b)
            sat = (maxc - minc) / (maxc + 1e-5)
            p10, p90 = np.percentile(gray, [10, 90])
            s10, s90 = np.percentile(sat, [10, 90])
            blk_g = np.array([gray[i * 40:(i + 1) * 40, j * 40:(j + 1) * 40].mean() for i in range(4) for j in range(4)])
            blk_rb = np.array([(r[i * 40:(i + 1) * 40, j * 40:(j + 1) * 40] - b[i * 40:(i + 1) * 40, j * 40:(j + 1) * 40]).mean() for i in range(4) for j in range(4)])
            blk_g_std = float(blk_g.std())
            blk_rb_std = float(blk_rb.std())
            p90_10 = float(p90 - p10)
            sat_spread = float(s90 - s10)
            tinted_ratio = float((sat >= 0.12).mean())
            neutral_ratio = float((sat < 0.12).mean())

            # Deteksi khas cat terkelupas: dua lapisan berbeda (cat berwarna/putih vs acian/plester) dengan sebaran blok kontras
            is_peeling_paint = (
                oxide_rust_ratio <= 0.09
                and green_mold_ratio <= 0.10
                and (
                    (blk_g_std >= 16.0 and p90_10 >= 45.0 and (sat_spread >= 0.14 or blk_rb_std >= 11.0 or (tinted_ratio >= 0.25 and neutral_ratio >= 0.20)))
                    or (blk_g_std >= 15.0 and p90_10 >= 45.0 and bright_ratio >= 0.20 and std_lum >= 24.0)
                    or (blk_g_std >= 10.0 and ((bright_ratio > 0.35 and std_lum >= 20.0) or warm_stain_ratio > 0.25))
                )
            )
            return {
                "edge_score": edge_score,
                "dark_ratio": dark_ratio,
                "rust_ratio": oxide_rust_ratio,
                "warm_stain_ratio": warm_stain_ratio,
                "green_mold_ratio": green_mold_ratio,
                "bright_ratio": bright_ratio,
                "std_lum": std_lum,
                "blk_g_std": blk_g_std,
                "blk_rb_std": blk_rb_std,
                "p90_10": p90_10,
                "sat_spread": sat_spread,
                "is_peeling_paint": bool(is_peeling_paint),
            }
        except Exception:
            return None

    @classmethod
    def _extract_visual_anomaly_box(cls, image_bytes: bytes) -> List[int]:
        """Menentukan region bounding box anomali visual terkuat jika YOLO tidak menghasilkan deteksi."""
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        w, h = img.size
        fallback_box = [int(w * 0.18), int(h * 0.22), int(w * 0.82), int(h * 0.78)]
        try:
            import numpy as np
            arr = np.array(img.resize((160, 160)), dtype=np.float32)
            # Gunakan tepi gambar sebagai referensi warna dinding/permukaan normal
            border = np.concatenate([arr[0, :, :], arr[-1, :, :], arr[:, 0, :], arr[:, -1, :]], axis=0)
            ref_rgb = np.median(border, axis=0)
            color_dev = np.linalg.norm(arr - ref_rgb, axis=2)

            gray = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
            gx = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
            gy = np.abs(np.diff(gray, axis=0, prepend=gray[:1, :]))
            score_map = color_dev + 0.8 * (gx + gy)

            grid_rows, grid_cols = 8, 8
            cell_h, cell_w = 160 // grid_rows, 160 // grid_cols
            grid_scores = np.array([
                [score_map[r_i * cell_h:(r_i + 1) * cell_h, c_i * cell_w:(c_i + 1) * cell_w].mean()
                 for c_i in range(grid_cols)]
                for r_i in range(grid_rows)
            ])
            thresh = max(float(np.percentile(grid_scores, 65)), float(grid_scores.mean() + 0.25 * grid_scores.std()))
            active = np.argwhere(grid_scores >= thresh)
            if len(active) == 0:
                return fallback_box
            r_min, c_min = active.min(axis=0)
            r_max, c_max = active.max(axis=0)
            x1 = max(int(w * 0.04), int((c_min / grid_cols) * w))
            y1 = max(int(h * 0.04), int((r_min / grid_rows) * h))
            x2 = min(int(w * 0.96), int(((c_max + 1) / grid_cols) * w))
            y2 = min(int(h * 0.96), int(((r_max + 1) / grid_rows) * h))
            if (x2 - x1) < int(w * 0.20) or (y2 - y1) < int(h * 0.20):
                return fallback_box
            return [x1, y1, x2, y2]
        except Exception:
            return fallback_box

    @classmethod
    def _infer_visual_subdefect_fallback(cls, image_bytes: bytes, elemen_gedung: str) -> str:
        """Heuristik fitur visual citra (warna karat/jamur/pengelupasan cat/noda air/kontras tepi) bila YOLO tidak mengeluarkan box."""
        feats = cls._analyze_visual_features(image_bytes)
        if not feats:
            return ""
        edge_score = feats["edge_score"]
        dark_ratio = feats["dark_ratio"]
        rust_ratio = feats["rust_ratio"]
        warm_stain_ratio = feats["warm_stain_ratio"]
        green_mold_ratio = feats["green_mold_ratio"]
        bright_ratio = feats["bright_ratio"]
        std_lum = feats["std_lum"]
        p90_10 = feats["p90_10"]
        is_peeling_paint = feats["is_peeling_paint"]

        el = elemen_gedung.lower()
        if "otomatis" in el:
            if rust_ratio > 0.09 or (dark_ratio > 0.28 and edge_score > 22):
                return "Tulangan Terbuka (Exposed Rebar)"
            if green_mold_ratio > 0.10 or dark_ratio > 0.24:
                return "Dinding lembap dan berjamur"
            if is_peeling_paint:
                return "Pengelupasan cat"
            return "Retak rambut pada dinding"
        if "dinding" in el or "partisi" in el:
            if green_mold_ratio > 0.10 or dark_ratio > 0.22:
                return "Dinding lembap dan berjamur"
            if is_peeling_paint or rust_ratio > 0.15 or (std_lum > 48 and bright_ratio > 0.25):
                return "Pengelupasan cat"
            return "Retak rambut pada dinding" if edge_score > 16 else "Cat menggelembung"
        if "plafon" in el:
            if green_mold_ratio > 0.10 or dark_ratio > 0.20 or warm_stain_ratio > 0.16 or rust_ratio > 0.10:
                return "Plafon kotor dan berjamur"
            return "Plafon retak" if edge_score > 18 else "Plafon berlubang"
        if "pintu" in el or "jendela" in el:
            if rust_ratio > 0.12:
                return "Kusen atau rangka besi berkarat"
            if edge_score > 25:
                return "Kaca jendela retak atau pecah"
            if dark_ratio > 0.22 or green_mold_ratio > 0.08:
                return "Kusen kayu mengalami pelapukan"
            return "Pintu dan jendela kotor" if std_lum < 38 else "Sealant kaca rusak atau terlepas"
        if "lantai" in el and "dak" not in el:
            if green_mold_ratio > 0.10 or dark_ratio > 0.22 or warm_stain_ratio > 0.12:
                return "Lantai kotor atau berjamur"
            if edge_score > 24:
                return "Keramik lantai pecah"
            if edge_score > 16:
                return "Keramik lantai retak"
            if std_lum > 52:
                return "Permukaan keramik gumpil"
            return "Lantai mengalami popping (terangkat)"
        if "atap" in el and "dak" not in el:
            if rust_ratio > 0.12:
                return "Penutup atap berkarat"
            if green_mold_ratio > 0.10 or dark_ratio > 0.22:
                return "Atap kotor dan berjamur"
            if edge_score > 20:
                return "Genteng pecah atau retak"
            return "Atap mengalami kebocoran"
        if "balok" in el or "kolom" in el:
            if rust_ratio > 0.09 or dark_ratio > 0.25:
                return "Tulangan Terbuka (Exposed Rebar)"
            return "Spalling / Keropos" if (p90_10 > 35.0 or dark_ratio > 0.18) else "Retak Struktur (Crack)"
        if "dak" in el or "pelat" in el:
            if rust_ratio > 0.12 or dark_ratio > 0.26:
                return "Spalling Bawah Pelat"
            return "Retak Pelat Beton" if edge_score > 20 else "Rembesan / Bocor & Efflorescence"
        return ""

    @classmethod
    def _map_yolo_defect_to_ahsp(
        cls, class_name: str, elemen_gedung: str, jenis_kerusakan_pilihan: str = "Deteksi Otomatis AI"
    ) -> Dict[str, Any]:
        """
        Memetakan hasil deteksi 4 kelas YOLOv8 (Crack, Efflorescence, Exposed Rebar, Spalling)
        agar konsisten dengan perilaku model awal sekaligus mendukung 5 objek Arsitektur & 3 Struktur.
        """
        if jenis_kerusakan_pilihan and "otomatis" not in jenis_kerusakan_pilihan.lower():
            item = AHSPKnowledgeBase.find_by_element_and_defect(elemen_gedung, jenis_kerusakan_pilihan)
            return {
                "kode_ahsp": item["kode"],
                "elemen_terkait": item["elemen_terkait"],
                "jenis_kerusakan": item["jenis_kerusakan"],
                "tingkat_keparahan": item["tingkat_keparahan"],
            }

        c_lower = str(class_name).lower()
        el_lower = elemen_gedung.lower()

        # Mode Otomatis Penuh: pemetaan 3 kelas model YOLOv8 Arsitektur (Crack, Peeling Paint, Mold & Dampness)
        if "otomatis" in el_lower:
            if "peeling" in c_lower or "paint" in c_lower:
                item = AHSPKnowledgeBase.find_by_element_and_defect("Dinding dan Partisi", "Pengelupasan cat")
                return {
                    "kode_ahsp": item["kode"],
                    "elemen_terkait": item["elemen_terkait"],
                    "jenis_kerusakan": item["jenis_kerusakan"],
                    "tingkat_keparahan": item["tingkat_keparahan"],
                }
            if "mold" in c_lower or "damp" in c_lower or "efflorescence" in c_lower:
                item = AHSPKnowledgeBase.find_by_element_and_defect("Dinding dan Partisi", "Dinding lembap dan berjamur")
                return {
                    "kode_ahsp": item["kode"],
                    "elemen_terkait": item["elemen_terkait"],
                    "jenis_kerusakan": item["jenis_kerusakan"],
                    "tingkat_keparahan": item["tingkat_keparahan"],
                }
            if "rebar" in c_lower:
                base = dict(AHSPKnowledgeBase.CATALOG["A.4.1.1.20.JT"])
                return {
                    "kode_ahsp": base["kode"],
                    "elemen_terkait": "Kolom Struktur Beton",
                    "jenis_kerusakan": "Besi Tulangan Terbuka & Keropos Beton (Exposed Rebar)",
                    "tingkat_keparahan": "Berat",
                }
            if "spalling" in c_lower:
                base = dict(AHSPKnowledgeBase.CATALOG["A.4.1.1.20.JT"])
                return {
                    "kode_ahsp": base["kode"],
                    "elemen_terkait": "Kolom Struktur Beton",
                    "jenis_kerusakan": "Spalling / Keropos Beton & Selimut Terkelupas",
                    "tingkat_keparahan": "Berat",
                }
            item = AHSPKnowledgeBase.find_by_element_and_defect("Dinding dan Partisi", "Retak rambut pada dinding")
            return {
                "kode_ahsp": item["kode"],
                "elemen_terkait": item["elemen_terkait"],
                "jenis_kerusakan": item["jenis_kerusakan"],
                "tingkat_keparahan": item["tingkat_keparahan"],
            }

        if "lantai" in el_lower and "dak" not in el_lower:
            if "rebar" in c_lower:
                return {
                    "kode_ahsp": "A.4.1.1.20.JT",
                    "elemen_terkait": "Pelat Lantai / Struktur Beton",
                    "jenis_kerusakan": "Besi Tulangan Terbuka & Keropos Beton (Exposed Rebar)",
                    "tingkat_keparahan": "Berat",
                }
            if "mold" in c_lower or "damp" in c_lower or "efflorescence" in c_lower:
                sub = "Lantai mengalami rembesan atau lembap"
            elif "peeling" in c_lower or "paint" in c_lower:
                sub = "Lapisan finishing lantai terkelupas"
            elif "spalling" in c_lower:
                sub = "Keramik lantai pecah"
            else:
                sub = "Keramik lantai retak"
            item = AHSPKnowledgeBase.find_by_element_and_defect("Lantai", sub)
        elif "plafon" in el_lower:
            if "rebar" in c_lower:
                return {
                    "kode_ahsp": "A.4.1.1.20.JT",
                    "elemen_terkait": "Pelat Lantai / Dak Beton",
                    "jenis_kerusakan": "Besi Tulangan Terbuka & Keropos Beton (Exposed Rebar)",
                    "tingkat_keparahan": "Berat",
                }
            if "mold" in c_lower or "damp" in c_lower or "efflorescence" in c_lower:
                sub = "Plafon kotor dan berjamur"
            elif "peeling" in c_lower or "paint" in c_lower:
                sub = "Cat plafon mengelupas"
            elif "spalling" in c_lower:
                sub = "Plafon berlubang"
            else:
                sub = "Plafon retak"
            item = AHSPKnowledgeBase.find_by_element_and_defect("Plafon", sub)
        elif "pintu" in el_lower or "jendela" in el_lower:
            if "rebar" in c_lower:
                return {
                    "kode_ahsp": "A.4.1.1.20.JT",
                    "elemen_terkait": "Kolom Struktur Beton",
                    "jenis_kerusakan": "Besi Tulangan Terbuka & Keropos Beton (Exposed Rebar)",
                    "tingkat_keparahan": "Berat",
                }
            if "peeling" in c_lower or "paint" in c_lower:
                sub = "Cat kusen mengelupas"
            elif "mold" in c_lower or "damp" in c_lower:
                sub = "Kusen kayu mengalami pelapukan"
            elif "crack" in c_lower:
                sub = "Kaca jendela retak atau pecah"
            elif "spalling" in c_lower:
                sub = "Kusen kayu mengalami pelapukan"
            else:
                sub = "Kusen atau rangka besi berkarat"
            item = AHSPKnowledgeBase.find_by_element_and_defect("Pintu dan Jendela", sub)
        elif "atap" in el_lower and "dak" not in el_lower:
            if "rebar" in c_lower:
                return {
                    "kode_ahsp": "A.4.1.1.20.JT",
                    "elemen_terkait": "Pelat Atap / Dak Beton",
                    "jenis_kerusakan": "Besi Tulangan Terbuka & Keropos Beton (Exposed Rebar)",
                    "tingkat_keparahan": "Berat",
                }
            if "spalling" in c_lower:
                return {
                    "kode_ahsp": "A.4.1.1.20.JT",
                    "elemen_terkait": "Pelat Atap / Dak Beton",
                    "jenis_kerusakan": "Spalling / Keropos Beton & Selimut Terkelupas",
                    "tingkat_keparahan": "Berat",
                }
            if "mold" in c_lower or "damp" in c_lower or "efflorescence" in c_lower:
                sub = "Atap kotor dan berjamur"
            elif "peeling" in c_lower or "paint" in c_lower:
                sub = "Penutup atap berkarat"
            elif "crack" in c_lower:
                sub = "Genteng pecah atau retak"
            else:
                sub = "Penutup atap berkarat"
            item = AHSPKnowledgeBase.find_by_element_and_defect("Atap", sub)
        elif "dinding" in el_lower or "partisi" in el_lower:
            if "rebar" in c_lower:
                return {
                    "kode_ahsp": "A.4.1.1.20.JT",
                    "elemen_terkait": "Kolom Struktur Beton",
                    "jenis_kerusakan": "Besi Tulangan Terbuka & Keropos Beton (Exposed Rebar)",
                    "tingkat_keparahan": "Berat",
                }
            if "spalling" in c_lower:
                return {
                    "kode_ahsp": "A.4.1.1.20.JT",
                    "elemen_terkait": "Kolom Struktur Beton",
                    "jenis_kerusakan": "Spalling / Keropos Beton & Selimut Terkelupas",
                    "tingkat_keparahan": "Berat",
                }
            if "peeling" in c_lower or "paint" in c_lower:
                sub = "Pengelupasan cat"
            elif "mold" in c_lower or "damp" in c_lower or "efflorescence" in c_lower:
                sub = "Dinding lembap dan berjamur"
            else:
                sub = "Retak rambut pada dinding"
            item = AHSPKnowledgeBase.find_by_element_and_defect("Dinding dan Partisi", sub)
        elif "balok" in el_lower or "kolom" in el_lower:
            el_label = "Balok Beton Bertulang" if "balok" in el_lower else "Kolom Struktur Beton"
            if "rebar" in c_lower:
                item = AHSPKnowledgeBase.find_by_element_and_defect(el_label, "Tulangan Terbuka (Exposed Rebar)")
            elif "spalling" in c_lower:
                item = AHSPKnowledgeBase.find_by_element_and_defect(el_label, "Spalling / Keropos")
            elif "efflorescence" in c_lower:
                item = AHSPKnowledgeBase.find_by_element_and_defect(el_label, "Efflorescence")
            else:
                item = AHSPKnowledgeBase.find_by_element_and_defect(el_label, "Retak Struktur (Crack)")
        elif "dak" in el_lower or "pelat" in el_lower:
            if "spalling" in c_lower or "rebar" in c_lower:
                item = AHSPKnowledgeBase.find_by_element_and_defect("Pelat Lantai / Dak Beton", "Spalling")
            else:
                item = AHSPKnowledgeBase.find_by_element_and_defect("Pelat Lantai / Dak Beton", "Rembesan / Bocor & Efflorescence")
        else:
            item = AHSPKnowledgeBase.find_by_element(elemen_gedung)

        return {
            "kode_ahsp": item["kode"],
            "elemen_terkait": item["elemen_terkait"],
            "jenis_kerusakan": item["jenis_kerusakan"],
            "tingkat_keparahan": item["tingkat_keparahan"],
        }

    @classmethod
    def _build_analysis_result(
        cls,
        ahsp_item: Dict[str, Any],
        volume: float,
        luas_total: float,
        filename: str,
        mode_label: str,
        agent_id: str,
        is_yolo_active: bool,
        confidence_score: float,
        detected_boxes: Optional[List[Dict[str, Any]]] = None,
        warning: str = "",
        elemen_override: str = "",
        kerusakan_override: str = ""
    ) -> Dict[str, Any]:
        """Menyusun paket hasil analisis standar dengan skala prosentase dan tingkat keparahan yang logis."""
        elemen_final = elemen_override or ahsp_item["elemen_terkait"]
        kerusakan_final = kerusakan_override or ahsp_item["jenis_kerusakan"]
        harga_satuan = ahsp_item["harga_satuan"]
        total_biaya = int(round(volume * harga_satuan))
        temp_item = {
            "elemen_gedung": elemen_final,
            "jenis_kerusakan": kerusakan_final,
            "kode_ahsp": ahsp_item["kode"],
            "volume": float(volume),
            "luas_total": float(luas_total),
        }
        eval_res = compute_condition_assessment(temp_item)
        res = {
            "status": "success",
            "agent_id": agent_id,
            "mode": mode_label,
            "is_live_api": False,
            "is_yolo_active": is_yolo_active,
            "timestamp": device_now_naive().strftime("%Y-%m-%d %H:%M:%S"),
            "filename": filename,
            "elemen_gedung": elemen_final,
            "jenis_kerusakan": kerusakan_final,
            "tingkat_keparahan": eval_res["keparahan"],
            "persentase_kerusakan": eval_res["persentase_kerusakan"],
            "luas_total": eval_res["luas_total"],
            "confidence_score": round(confidence_score, 1),
            "kode_ahsp": ahsp_item["kode"],
            "deskripsi_ahsp": ahsp_item["nama"],
            "volume": float(volume),
            "satuan": ahsp_item["satuan"],
            "harga_satuan": harga_satuan,
            "total_biaya": total_biaya,
            "keterangan": ahsp_item.get("keterangan", ""),
            "penyebab": ahsp_item.get("penyebab", []),
            "langkah_kerja": ahsp_item.get("langkah_kerja", []),
            "rekomendasi": ahsp_item["rekomendasi"],
            "acuan_regulasi": "AHSP Jateng 2025 (SE 73/SE/Dk/2023) & Perwal Semarang No. 55/2025",
            "detected_boxes": detected_boxes or [],
            "total_detected_defects": len(detected_boxes) if detected_boxes else 0,
        }
        if warning:
            res["warning"] = warning
        return res

    @classmethod
    def detect_with_local_yolo(
        cls,
        image_bytes: bytes,
        elemen_gedung: str,
        volume: float,
        filename: str,
        luas_total: float = 25.0,
        jenis_kerusakan_pilihan: str = "Deteksi Otomatis AI"
    ) -> Optional[Dict[str, Any]]:
        """Menjalankan inferensi lokal YOLOv8 jika file weights/best.pt terdeteksi."""
        model_path = cls.get_yolo_model_path()
        if not model_path:
            return None

        try:
            model = _load_yolo_model(model_path)
            img, processed_bytes = preprocess_image_for_yolo(image_bytes, max_side=1280)
            use_half = False
            try:
                import torch
                use_half = bool(torch.cuda.is_available())
            except Exception:
                use_half = False

            # Inferensi dengan imgsz=640, half=True (jika GPU tersedia), dan threshold minimum 0.45
            results = model.predict(
                img,
                imgsz=640,
                conf=cls.DEFAULT_CONF_THRESHOLD,
                half=use_half,
                verbose=False
            )
            if not results or len(results) == 0:
                return None

            first_res = results[0]
            boxes_data = []
            model_names = first_res.names if hasattr(first_res, "names") else {
                0: "Crack", 1: "Peeling Paint", 2: "Mold & Dampness"
            }

            if hasattr(first_res, "boxes") and len(first_res.boxes) > 0:
                for b in first_res.boxes:
                    conf_raw = float(b.conf[0].item())
                    cls_id = int(b.cls[0].item())
                    cls_name = model_names.get(cls_id, "Crack")
                    # Terapkan threshold confidence spesifik per kelas (Crack/Peeling >= 0.45, Mold & Dampness >= 0.55)
                    min_cls_conf = cls.get_class_threshold(cls_name)
                    if conf_raw < min_cls_conf:
                        continue

                    coords = [int(v) for v in b.xyxy[0].tolist()]
                    conf = conf_raw * 100.0
                    ahsp_map = cls._map_yolo_defect_to_ahsp(cls_name, elemen_gedung, jenis_kerusakan_pilihan)
                    sev_eval = compute_condition_assessment({
                        "elemen_gedung": ahsp_map["elemen_terkait"],
                        "jenis_kerusakan": ahsp_map["jenis_kerusakan"],
                        "kode_ahsp": ahsp_map["kode_ahsp"],
                        "volume": volume,
                        "luas_total": luas_total,
                    })

                    boxes_data.append({
                        "box": coords,
                        "class_name": cls_name,
                        "label": ahsp_map["jenis_kerusakan"],
                        "elemen_terkait": ahsp_map["elemen_terkait"],
                        "confidence": round(conf, 1),
                        "keparahan": sev_eval["keparahan"],
                        "kode_ahsp": ahsp_map["kode_ahsp"]
                    })

            if not boxes_data:
                vis_feats = cls._analyze_visual_features(processed_bytes) or {}
                sub_fallback = jenis_kerusakan_pilihan
                if not sub_fallback or "otomatis" in sub_fallback.lower():
                    sub_fallback = cls._infer_visual_subdefect_fallback(processed_bytes, elemen_gedung)
                el_lookup = cls._resolve_fallback_element(elemen_gedung, sub_fallback)
                ahsp_item = AHSPKnowledgeBase.find_by_element_and_defect(el_lookup, sub_fallback)
                vis_box = cls._extract_visual_anomaly_box(processed_bytes)
                vis_eval = compute_condition_assessment({
                    "elemen_gedung": ahsp_item["elemen_terkait"],
                    "jenis_kerusakan": ahsp_item["jenis_kerusakan"],
                    "kode_ahsp": ahsp_item["kode"],
                    "volume": volume,
                    "luas_total": luas_total,
                })
                vis_conf = 74.5 if vis_feats.get("is_peeling_paint") else 68.0
                heuristic_boxes = [{
                    "box": vis_box,
                    "class_name": "VisualFeature",
                    "label": f"{ahsp_item['jenis_kerusakan']} [Analisis Visual]",
                    "elemen_terkait": ahsp_item["elemen_terkait"],
                    "confidence": vis_conf,
                    "keparahan": vis_eval["keparahan"],
                    "kode_ahsp": ahsp_item["kode"],
                }]
                warn_reason = (
                    f"Tidak ada objek yang melewati ambang batas akurasi YOLOv8 (Crack/Peeling Paint ≥ 45%, "
                    f"Mold & Dampness ≥ 55%). Sistem menggunakan Analisis Fitur Visual sebagai referensi awal "
                    f"('{ahsp_item['jenis_kerusakan']}'). Gunakan fitur '✏️ Tandai Manual' bila ada bercak lembap/jamur "
                    f"yang samar agar estimasi volume dan RAB lebih presisi."
                )
                return cls._build_analysis_result(
                    ahsp_item=ahsp_item,
                    volume=volume,
                    luas_total=luas_total,
                    filename=filename,
                    mode_label=f"YOLOv8 + Visual Feature Fallback ({os.path.basename(model_path)})",
                    agent_id="yolov8-visual-fallback-engine",
                    is_yolo_active=True,
                    confidence_score=vis_conf,
                    detected_boxes=heuristic_boxes,
                    warning=warn_reason,
                )

            critical_boxes = [
                b for b in boxes_data
                if (not jenis_kerusakan_pilihan or "otomatis" in jenis_kerusakan_pilihan.lower())
                and b["kode_ahsp"] == "A.4.1.1.20.JT"
                and b["confidence"] >= 25.0
            ]
            if critical_boxes:
                # Selaraskan status kotak pendukung hanya pada elemen beton struktural yang mengalami Exposed Rebar
                for b in boxes_data:
                    if b["keparahan"] == "Ringan" and ("kolom" in str(b.get("elemen_terkait", "")).lower() or "balok" in str(b.get("elemen_terkait", "")).lower()):
                        b["keparahan"] = "Berat" if "rebar" in str(b.get("class_name", "")).lower() else "Sedang"
                main_box = max(critical_boxes, key=lambda x: x["confidence"])
            else:
                main_box = max(boxes_data, key=lambda x: x["confidence"])
            ahsp_item = AHSPKnowledgeBase.get_by_code(main_box["kode_ahsp"]) or AHSPKnowledgeBase.find_by_element_and_defect(elemen_gedung, jenis_kerusakan_pilihan)
            return cls._build_analysis_result(
                ahsp_item=ahsp_item,
                volume=volume,
                luas_total=luas_total,
                filename=filename,
                mode_label=f"YOLOv8 Local Model ({os.path.basename(model_path)})",
                agent_id="yolov8-custom-model-engine",
                is_yolo_active=True,
                confidence_score=main_box["confidence"],
                detected_boxes=boxes_data,
                elemen_override=main_box.get("elemen_terkait", ""),
                kerusakan_override=main_box.get("label", "")
            )
        except Exception:
            return None

    @classmethod
    def _resolve_fallback_element(cls, elemen_gedung: str, sub_defect: str) -> str:
        """Memetakan elemen target hanya ke Kolom Beton saat mode Otomatis mendeteksi cacat beton kritis."""
        el_l = str(elemen_gedung).lower()
        sub_l = str(sub_defect).lower()
        if "otomatis" in el_l:
            if "tulangan" in sub_l or "spalling" in sub_l:
                return "Struktur - Kolom Struktur Beton"
            if any(w in sub_l for w in ("cat", "jamur", "retak rambut")):
                return "Arsitektur - Dinding dan Partisi"
        return elemen_gedung

    @classmethod
    def _deterministic_civil_ai_engine(
        cls,
        elemen_gedung: str,
        volume: float,
        filename: str,
        mode_label: str,
        luas_total: float = 25.0,
        jenis_kerusakan_pilihan: str = "Deteksi Otomatis AI",
        image_bytes: bytes = b""
    ) -> Dict[str, Any]:
        """Mesin analisis teknik sipil berbasis katalog AHSP Jateng 2025 (SE 73/SE/Dk/2023) dan rasio prosentase kerusakan."""
        sub_target = jenis_kerusakan_pilihan
        if (not sub_target or "otomatis" in sub_target.lower()) and image_bytes:
            sub_target = cls._infer_visual_subdefect_fallback(image_bytes, elemen_gedung) or sub_target
        el_lookup = cls._resolve_fallback_element(elemen_gedung, sub_target)
        ahsp_item = AHSPKnowledgeBase.find_by_element_and_defect(el_lookup, sub_target)
        return cls._build_analysis_result(
            ahsp_item=ahsp_item,
            volume=volume,
            luas_total=luas_total,
            filename=filename,
            mode_label=mode_label,
            agent_id="yolov8-civil-vision-engine",
            is_yolo_active=False,
            confidence_score=97.2,
            detected_boxes=[]
        )


# ==================================================================================================
# 5. GENERATOR LAPORAN PENILAIAN KONDISI (IKBG) & ESTIMASI RAB (PDF)
# ==================================================================================================
def format_rupiah(val: float) -> str:
    """Format angka ke format mata uang Rupiah."""
    return f"Rp {int(val):,d}".replace(",", ".")

def angka_ke_terbilang(n: int) -> str:
    """Konversi bilangan ke kalimat terbilang bahasa Indonesia."""
    satuan = ["", "Satu", "Dua", "Tiga", "Empat", "Lima", "Enam", "Tujuh", "Delapan", "Sembilan", "Sepuluh", "Sebelas"]
    n = int(n)
    if n < 12:
        return satuan[n]
    elif n < 20:
        return angka_ke_terbilang(n - 10) + " Belas"
    elif n < 100:
        return angka_ke_terbilang(n // 10) + " Puluh " + satuan[n % 10]
    elif n < 200:
        return "Seratus " + angka_ke_terbilang(n - 100)
    elif n < 1000:
        return satuan[n // 100] + " Ratus " + angka_ke_terbilang(n % 100)
    elif n < 2000:
        return "Seribu " + angka_ke_terbilang(n - 1000)
    elif n < 1000000:
        return angka_ke_terbilang(n // 1000) + " Ribu " + angka_ke_terbilang(n % 1000)
    elif n < 1000000000:
        return angka_ke_terbilang(n // 1000000) + " Juta " + angka_ke_terbilang(n % 1000000)
    elif n < 1000000000000:
        return angka_ke_terbilang(n // 1000000000) + " Miliar " + angka_ke_terbilang(n % 1000000000)
    return str(n)


def compute_condition_assessment(item: Dict[str, Any]) -> Dict[str, Any]:
    """
    Menghitung matriks penilaian kondisi fisik dan fungsi komponen bangunan gedung (IKBG)
    berbasis rasio luasan/volume kerusakan terhadap total komponen di ruangan
    (Mengacu Permen PUPR No. 24/PRT/M/2008 & Permen PUPR No. 22/PRT/M/2018).
    """
    elemen = item.get("elemen_gedung", "Komponen Bangunan")
    kerusakan = item.get("jenis_kerusakan", "Kerusakan Permukaan")
    kode = item.get("kode_ahsp", "")
    ahsp_meta = AHSPKnowledgeBase.CATALOG.get(kode, {})

    vol = float(item.get("volume") or 0.0)
    luas_total = float(item.get("luas_total") or 0.0)
    if luas_total <= 0:
        luas_total = max(20.0, vol * 2.5 if vol > 0 else 20.0)

    # Rasio Prosentase Kerusakan (0 - 100%)
    if item.get("persentase_kerusakan") is not None and float(item.get("persentase_kerusakan") or 0) > 0 and vol <= 0:
        persentase_kerusakan = min(100.0, max(0.1, float(item.get("persentase_kerusakan"))))
    else:
        persentase_kerusakan = min(100.0, max(0.1, round((vol / luas_total) * 100.0, 2)))

    bobot_fisik = float(ahsp_meta.get("bobot_fisik", 0.75))
    bobot_fungsi = float(ahsp_meta.get("bobot_fungsi", 0.55))
    is_struktural = bool(ahsp_meta.get("is_struktural", False))

    nilai_awal = 100

    # Skor Fisik & Fungsi berkurang proporsional terhadap prosentase kerusakan dan bobot jenis cacat
    skor_fisik = round(max(5.0, min(99.9, 100.0 - (persentase_kerusakan * bobot_fisik))), 1)
    skor_fungsi = round(max(10.0, min(100.0, 100.0 - (persentase_kerusakan * bobot_fungsi))), 1)

    kinerja_f = round(0.5 * skor_fisik, 1)
    kinerja_fn = round(0.5 * skor_fungsi, 1)
    total_kinerja = round(kinerja_f + kinerja_fn, 1)

    # Penentuan Tingkat Keparahan:
    # - Elemen Struktur Primer (Balok/Kolom spalling/exposed rebar/retak) bersifat kritis terhadap keamanan struktur
    # - Elemen Arsitektur (Lantai, Dinding, Plafon, Pintu/Jendela, Atap) & Waterproofing mengikuti rasio prosentase kerusakan
    k_lower = str(kerusakan).lower()
    if is_struktural and kode in ("A.4.1.1.20.JT", "A.4.1.1.18.JT"):
        if kode == "A.4.1.1.20.JT" or any(w in k_lower for w in ("rebar", "tulangan", "spalling", "keropos")):
            is_exposed_rebar = any(w in k_lower for w in ("rebar", "tulangan"))
            keparahan = "Berat" if (is_exposed_rebar or persentase_kerusakan > 1.0) else "Sedang"
            if keparahan == "Berat":
                skor_fisik = min(skor_fisik, 48.0)
                skor_fungsi = min(skor_fungsi, 48.0)
            else:
                skor_fisik = min(skor_fisik, 68.0)
                skor_fungsi = min(skor_fungsi, 70.0)
        else:
            keparahan = "Berat" if persentase_kerusakan > 3.0 else "Sedang"
            if keparahan == "Berat":
                skor_fisik = min(skor_fisik, 48.0)
                skor_fungsi = min(skor_fungsi, 50.0)
            else:
                skor_fisik = min(skor_fisik, 68.0)
                skor_fungsi = min(skor_fungsi, 72.0)
        kinerja_f = round(0.5 * skor_fisik, 1)
        kinerja_fn = round(0.5 * skor_fungsi, 1)
        total_kinerja = round(kinerja_f + kinerja_fn, 1)
    elif is_struktural and persentase_kerusakan > 25.0:
        keparahan = "Berat"
        skor_fisik = min(skor_fisik, 48.0)
        skor_fungsi = min(skor_fungsi, 50.0)
        kinerja_f = round(0.5 * skor_fisik, 1)
        kinerja_fn = round(0.5 * skor_fungsi, 1)
        total_kinerja = round(kinerja_f + kinerja_fn, 1)
    elif not is_struktural and persentase_kerusakan <= 15.0:
        # Elemen Arsitektur (Lantai, Dinding, Plafon) dengan kerusakan <= 15% mutlak berstatus Ringan (Permen PUPR 24/2008)
        keparahan = "Ringan"
        skor_fisik = max(skor_fisik, 80.0)
        skor_fungsi = max(skor_fungsi, 85.0)
        kinerja_f = round(0.5 * skor_fisik, 1)
        kinerja_fn = round(0.5 * skor_fungsi, 1)
        total_kinerja = round(kinerja_f + kinerja_fn, 1)
    elif persentase_kerusakan <= 15.0 and total_kinerja >= 79.5:
        keparahan = "Ringan"
    elif persentase_kerusakan <= 45.0:
        keparahan = "Sedang"
        # Pastikan rating IKBG selaras dengan status Sedang (tidak bertuliskan Baik / >79.5 saat kerusakan 15-45%)
        skor_fisik = min(skor_fisik, 78.5)
        skor_fungsi = min(skor_fungsi, 84.0)
        kinerja_f = round(0.5 * skor_fisik, 1)
        kinerja_fn = round(0.5 * skor_fungsi, 1)
        total_kinerja = round(kinerja_f + kinerja_fn, 1)
    else:
        keparahan = "Berat"
        # Pastikan rating IKBG & kategori pemeliharaan selaras saat kerusakan > 45%
        skor_fisik = min(skor_fisik, 48.0)
        skor_fungsi = min(skor_fungsi, 50.0)
        kinerja_f = round(0.5 * skor_fisik, 1)
        kinerja_fn = round(0.5 * skor_fungsi, 1)
        total_kinerja = round(kinerja_f + kinerja_fn, 1)

    if keparahan == "Ringan":
        desc_fisik = (
            f"Secara visual kondisi {elemen} masih tergolong Baik (prosentase kerusakan {persentase_kerusakan:.1f}% "
            f"dari total {luas_total:.1f} {ahsp_meta.get('satuan', 'm2')}; temuan: {kerusakan})."
        )
        desc_fungsi = f"Fungsi layanan {elemen} tetap berjalan normal dan tidak mengganggu aktivitas operasional ruangan."
    elif keparahan == "Sedang":
        desc_fisik = (
            f"Secara visual {elemen} berstatus Cukup (prosentase kerusakan {persentase_kerusakan:.1f}% "
            f"dari total {luas_total:.1f} {ahsp_meta.get('satuan', 'm2')}; temuan: {kerusakan})."
        )
        desc_fungsi = f"Fungsi layanan {elemen} mulai tereduksi pada area terdampak dan membutuhkan pemeliharaan korektif terencana."
    else:
        desc_fisik = (
            f"Secara visual {elemen} mengalami kerusakan Berat (prosentase kerusakan {persentase_kerusakan:.1f}% "
            f"dari total {luas_total:.1f} {ahsp_meta.get('satuan', 'm2')}; temuan: {kerusakan})."
        )
        desc_fungsi = f"Fungsi layanan {elemen} mengalami penurunan signifikan dan berisiko terhadap kenyamanan maupun keselamatan."

    baik_f = skor_fisik if skor_fisik >= 79.5 else ""
    cukup_f = skor_fisik if 49.5 <= skor_fisik < 79.5 else ""
    rusak_f = skor_fisik if skor_fisik < 49.5 else ""

    baik_fn = skor_fungsi if skor_fungsi >= 79.5 else ""
    cukup_fn = skor_fungsi if 49.5 <= skor_fungsi < 79.5 else ""
    rusak_fn = skor_fungsi if skor_fungsi < 49.5 else ""

    subtotal = int(round(skor_fisik + skor_fungsi))

    if total_kinerja > 90:
        kategori_pemeliharaan = "RUTIN"
    elif 70 <= total_kinerja <= 90:
        kategori_pemeliharaan = "PREVENTIF"
    elif 50 <= total_kinerja < 70:
        kategori_pemeliharaan = "KOREKTIF"
    else:
        kategori_pemeliharaan = "REHABILITATIF"

    return {
        "elemen": elemen,
        "kerusakan": kerusakan,
        "keparahan": keparahan,
        "luas_total": round(luas_total, 2),
        "persentase_kerusakan": persentase_kerusakan,
        "nilai_awal": nilai_awal,
        "desc_fisik": desc_fisik,
        "desc_fungsi": desc_fungsi,
        "skor_fisik": skor_fisik,
        "skor_fungsi": skor_fungsi,
        "baik_f": baik_f,
        "cukup_f": cukup_f,
        "rusak_f": rusak_f,
        "nilai_kondisi_f": skor_fisik,
        "baik_fn": baik_fn,
        "cukup_fn": cukup_fn,
        "rusak_fn": rusak_fn,
        "nilai_kondisi_fn": skor_fungsi,
        "subtotal": subtotal,
        "kinerja_f": kinerja_f,
        "kinerja_fn": kinerja_fn,
        "total_kinerja": total_kinerja,
        "kategori_pemeliharaan": kategori_pemeliharaan,
        "is_rutin": (kategori_pemeliharaan == "RUTIN"),
        "is_preventif": (kategori_pemeliharaan == "PREVENTIF"),
        "is_korektif": (kategori_pemeliharaan == "KOREKTIF"),
        "is_rehabilitatif": (kategori_pemeliharaan == "REHABILITATIF"),
    }


class AIVisualAnnotator:
    """
    Modul Visualisasi Bounding Box Anotasi Deteksi Kerusakan Berbasis AI Vision.
    Menghasilkan citra dengan bounding box berwarna, reticle corner brackets,
    badge confidence score, dan label standar AHSP Dinas PU Cipta Karya Jateng.
    Mendukung koordinat multi-box hasil inferensi model kustom YOLOv8 maupun mode simulasi.
    """

    @staticmethod
    def annotate(
        image_bytes: bytes,
        jenis_kerusakan: str,
        tingkat_keparahan: str,
        confidence_score: float,
        kode_ahsp: str,
        detected_boxes: Optional[List[Dict[str, Any]]] = None
    ) -> bytes:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        w, h = img.size
        draw = ImageDraw.Draw(img, "RGBA")

        # 3. Tipografi Label
        font_size = max(12, int(min(w, h) * 0.035))
        font_small_size = max(10, font_size - 3)
        try:
            font = ImageFont.truetype("arial.ttf", font_size)
            font_small = ImageFont.truetype("arial.ttf", font_small_size)
        except Exception:
            font = ImageFont.load_default()
            font_small = ImageFont.load_default()

        # Siapkan daftar box yang akan digambar
        boxes_to_draw = []
        if detected_boxes and len(detected_boxes) > 0:
            for b in detected_boxes:
                boxes_to_draw.append({
                    "coords": b.get("box", [int(w * 0.18), int(h * 0.22), int(w * 0.82), int(h * 0.78)]),
                    "label": b.get("label", jenis_kerusakan),
                    "conf": b.get("confidence", confidence_score),
                    "keparahan": b.get("keparahan", tingkat_keparahan),
                    "kode_ahsp": b.get("kode_ahsp", kode_ahsp)
                })
        else:
            boxes_to_draw.append({
                "coords": [int(w * 0.18), int(h * 0.22), int(w * 0.82), int(h * 0.78)],
                "label": jenis_kerusakan,
                "conf": confidence_score,
                "keparahan": tingkat_keparahan,
                "kode_ahsp": kode_ahsp
            })

        for box_item in boxes_to_draw:
            raw_c = box_item["coords"]
            x1 = max(0, min(w, int(raw_c[0])))
            y1 = max(0, min(h, int(raw_c[1])))
            x2 = max(0, min(w, int(raw_c[2])))
            y2 = max(0, min(h, int(raw_c[3])))
            if x2 <= x1:
                x2 = min(w, x1 + 50)
            if y2 <= y1:
                y2 = min(h, y1 + 50)

            b_label = box_item["label"]
            b_conf = box_item["conf"]
            b_keparahan = box_item["keparahan"]
            b_ahsp = box_item["kode_ahsp"]

            # Palet warna berdasarkan tingkat keparahan standar teknik sipil
            keparahan_lower = str(b_keparahan).lower()
            if "berat" in keparahan_lower:
                color_rgb = (239, 68, 68)       # #EF4444 Merah (Red)
                bg_badge = (220, 38, 38, 235)
            elif "sedang" in keparahan_lower:
                color_rgb = (245, 158, 11)      # #F59E0B Oranye/Amber
                bg_badge = (217, 119, 6, 235)
            else:
                color_rgb = (16, 185, 129)      # #10B981 Hijau Emerald
                bg_badge = (5, 150, 105, 235)

            # 1. Shading semi-transparan pada region kerusakan
            fill_box = (*color_rgb, 35)
            draw.rectangle([x1, y1, x2, y2], fill=fill_box, outline=(*color_rgb, 200), width=2)

            # 2. Reticle corner brackets (L-shaped bracket khas YOLO/Computer Vision)
            bw = x2 - x1
            bh = y2 - y1
            corner_len = max(14, min(bw, bh) // 8)
            corner_w = max(2, min(w, h) // 150)

            # Pojok Kiri-Atas
            draw.line([(x1, y1), (x1 + corner_len, y1)], fill=(*color_rgb, 255), width=corner_w)
            draw.line([(x1, y1), (x1, y1 + corner_len)], fill=(*color_rgb, 255), width=corner_w)
            # Pojok Kanan-Atas
            draw.line([(x2, y1), (x2 - corner_len, y1)], fill=(*color_rgb, 255), width=corner_w)
            draw.line([(x2, y1), (x2, y1 + corner_len)], fill=(*color_rgb, 255), width=corner_w)
            # Pojok Kiri-Bawah
            draw.line([(x1, y2), (x1 + corner_len, y2)], fill=(*color_rgb, 255), width=corner_w)
            draw.line([(x1, y2), (x1, y2 - corner_len)], fill=(*color_rgb, 255), width=corner_w)
            # Pojok Kanan-Bawah
            draw.line([(x2, y2), (x2 - corner_len, y2)], fill=(*color_rgb, 255), width=corner_w)
            draw.line([(x2, y2), (x2, y2 - corner_len)], fill=(*color_rgb, 255), width=corner_w)

            top_text = f"🎯 {b_label} ({b_conf:.1f}%)"
            bottom_text = f"AHSP: {b_ahsp} | Status: {b_keparahan.upper()}"

            # Top Badge Box
            bbox_top = draw.textbbox((x1, y1), top_text, font=font)
            text_w = bbox_top[2] - bbox_top[0]
            text_h = bbox_top[3] - bbox_top[1]
            badge_y1 = max(0, y1 - text_h - 10)
            badge_y2 = badge_y1 + text_h + 8
            badge_x2 = min(w, x1 + text_w + 14)
            draw.rectangle([x1, badge_y1, badge_x2, badge_y2], fill=bg_badge)
            draw.text((x1 + 6, badge_y1 + 4), top_text, fill=(255, 255, 255, 255), font=font)

            # Bottom Badge Box
            bbox_bot = draw.textbbox((x1, y2), bottom_text, font=font_small)
            text_bot_w = bbox_bot[2] - bbox_bot[0]
            text_bot_h = bbox_bot[3] - bbox_bot[1]
            bot_y1 = min(h - text_bot_h - 8, y2 + 2)
            bot_y2 = bot_y1 + text_bot_h + 6
            bot_x2 = min(w, x1 + text_bot_w + 12)
            draw.rectangle([x1, bot_y1, bot_x2, bot_y2], fill=(15, 23, 42, 230))
            draw.text((x1 + 5, bot_y1 + 3), bottom_text, fill=(255, 255, 255, 255), font=font_small)

        out_buf = io.BytesIO()
        img.save(out_buf, format="JPEG", quality=95)
        return out_buf.getvalue()


class PDFReportGenerator:
    """Generator dokumen PDF laporan resmi pemeliharaan gedung menggunakan ReportLab."""

    @classmethod
    def generate_pdf_report(
        cls,
        data_list: List[Dict[str, Any]],
        title_doc: str = "Formulir Data Kerusakan",
        annotated_image_bytes: Optional[bytes] = None,
        signer_info: Optional[Dict[str, str]] = None
    ) -> bytes:
        buffer = io.BytesIO()
        pdf_title = title_doc.strip() if title_doc and title_doc.strip() else "Formulir Data Kerusakan"
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=36,
            rightMargin=36,
            topMargin=32,
            bottomMargin=32,
            title=pdf_title,
            author="SIPEKA (Sistem Deteksi Kerusakan Gedung)",
            subject="Formulir Data Kerusakan Bangunan Gedung"
        )

        styles = getSampleStyleSheet()

        kop_title_style = ParagraphStyle(
            'KopTitle',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=12,
            leading=15,
            alignment=1,
            textColor=colors.HexColor('#0F172A')
        )
        kop_sub_style = ParagraphStyle(
            'KopSubtitle',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=9,
            leading=12,
            alignment=1,
            textColor=colors.HexColor('#475569')
        )
        doc_header_style = ParagraphStyle(
            'DocHeader',
            parent=styles['Heading2'],
            fontName='Helvetica-Bold',
            fontSize=10,
            leading=13,
            textColor=colors.HexColor('#1E293B'),
            spaceBefore=8,
            spaceAfter=4
        )
        body_small = ParagraphStyle(
            'BodySmall',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=7,
            leading=9,
            alignment=1,
            textColor=colors.HexColor('#1E293B')
        )
        body_small_left = ParagraphStyle(
            'BodySmallLeft',
            parent=styles['Normal'],
            fontName='Helvetica',
            fontSize=7,
            leading=9,
            alignment=0,
            textColor=colors.HexColor('#1E293B')
        )
        body_small_bold = ParagraphStyle(
            'BodySmallBold',
            parent=styles['Normal'],
            fontName='Helvetica-Bold',
            fontSize=7.2,
            leading=9.2,
            alignment=1,
            textColor=colors.HexColor('#1E293B')
        )

        story = []

        # 1. KOP SURAT RESMI (Sesuai Revisi: FORMULIR DATA KERUSAKAN BANGUNAN GEDUNG & SIPEKA (SISTEM DETEKSI KERUSAKAN GEDUNG))
        story.append(Paragraph("FORMULIR DATA KERUSAKAN BANGUNAN GEDUNG", kop_title_style))
        story.append(Paragraph("SIPEKA (SISTEM DETEKSI KERUSAKAN GEDUNG)", kop_sub_style))
        story.append(Spacer(1, 4))
        story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor('#0F172A'), spaceBefore=2, spaceAfter=6))

        # 2. METADATA DOKUMEN INSPEKSI
        doc_no = f"BA-PBG/JATENG/{device_now_naive().strftime('%Y%m%d')}/{len(data_list):03d}"

        target_item = data_list[0] if data_list else {}
        nama_gedung = target_item.get("nama_gedung") or "Bangunan Gedung"
        lokasi_lantai = target_item.get("lokasi_lantai") or "-"
        koordinat_lokasi = target_item.get("koordinat_lokasi") or "-"
        objek_inspeksi = target_item.get("objek_inspeksi") or target_item.get("elemen_gedung") or "-"

        raw_tgl = str(target_item.get("tanggal") or "").strip()
        if raw_tgl and any(z in raw_tgl for z in ("WIB", "WITA", "WIT")):
            tanggal_inspeksi = raw_tgl
        elif raw_tgl:
            tanggal_inspeksi = f"{raw_tgl} - {device_now_naive().strftime('%H:%M')} {zona_label()}"
        else:
            now_dt = device_now_naive()
            bulan_id = ["", "Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"]
            tanggal_inspeksi = f"{now_dt.day:02d} {bulan_id[now_dt.month]} {now_dt.year} - {now_dt.strftime('%H:%M')} {zona_label()}"

        meta_data = [
            [
                Paragraph("<b>Nomor Dokumen:</b>", body_small_left), Paragraph(doc_no, body_small_left),
                Paragraph("<b>Tanggal & Waktu:</b>", body_small_left), Paragraph(tanggal_inspeksi, body_small_left)
            ],
            [
                Paragraph("<b>Nama Bangunan:</b>", body_small_left), Paragraph(nama_gedung, body_small_left),
                Paragraph("<b>Nama Ruangan:</b>", body_small_left), Paragraph(lokasi_lantai, body_small_left)
            ],
            [
                Paragraph("<b>Objek Inspeksi:</b>", body_small_left), Paragraph(objek_inspeksi, body_small_left),
                Paragraph("<b>Koordinat Lokasi:</b>", body_small_left), Paragraph(koordinat_lokasi, body_small_left)
            ],
            [
                Paragraph("<b>Acuan Regulasi:</b>", body_small_left), Paragraph("AHSP Jateng 2025 (SE 73/SE/Dk/2023) & Perwal Semarang No. 55/2025", body_small_left),
                "", ""
            ]
        ]
        meta_table = Table(meta_data, colWidths=[90, 170, 90, 170])
        meta_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F8FAFC')),
            ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
            ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
            ('SPAN', (1, 3), (3, 3)),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))
        story.append(meta_table)
        story.append(Spacer(1, 8))

        target_item = data_list[0] if data_list else {
            "elemen_gedung": "Komponen Gedung", "jenis_kerusakan": "Kerusakan Permukaan", "tingkat_keparahan": "Ringan"
        }
        eval_m = compute_condition_assessment(target_item)

        # -----------------------------------------------------------------------------------------
        # 3. FOTO DOKUMENTASI KERUSAKAN (URUTAN 1: FOTO DULU)
        # -----------------------------------------------------------------------------------------
        sec_offset = 1
        story.append(Paragraph("1. DOKUMENTASI", doc_header_style))
        if annotated_image_bytes:
            try:
                img_io = io.BytesIO(annotated_image_bytes)
                pil_temp = Image.open(img_io)
                orig_w, orig_h = pil_temp.size

                target_w = 380.0
                target_h = target_w * (orig_h / orig_w)
                if target_h > 250.0:
                    target_h = 250.0
                    target_w = target_h * (orig_w / orig_h)

                img_io.seek(0)
                rl_img = RLImage(img_io, width=target_w, height=target_h)

                meta_lampiran = [
                    [
                        Paragraph(f"<b>Elemen Bangunan:</b> {target_item.get('elemen_gedung', '-')}", body_small_left),
                        Paragraph(f"<b>Jenis Kerusakan:</b> {target_item.get('jenis_kerusakan', '-')}", body_small_left)
                    ],
                    [
                        Paragraph(f"<b>Kode AHSP:</b> {target_item.get('kode_ahsp', '-')}", body_small_left),
                        Paragraph(f"<b>Prosentase & Keparahan:</b> {eval_m['persentase_kerusakan']:.1f}% ({str(eval_m['keparahan']).upper()})", body_small_left)
                    ]
                ]
                tbl_lampiran = Table(meta_lampiran, colWidths=[260, 260])
                tbl_lampiran.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F8FAFC')),
                    ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
                    ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
                    ('TOPPADDING', (0, 0), (-1, -1), 3),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
                ]))

                story.append(KeepTogether([
                    Table([[rl_img]], colWidths=[520], style=[
                        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                        ('BOX', (0, 0), (-1, -1), 0.8, colors.HexColor('#CBD5E1')),
                        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F8FAFC')),
                        ('TOPPADDING', (0, 0), (-1, -1), 5),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
                    ]),
                    Spacer(1, 4),
                    tbl_lampiran
                ]))
                story.append(Spacer(1, 8))
            except Exception:
                pass
        else:
            meta_lampiran = [
                [
                    Paragraph(f"<b>Elemen Bangunan:</b> {target_item.get('elemen_gedung', '-')}", body_small_left),
                    Paragraph(f"<b>Jenis Kerusakan:</b> {target_item.get('jenis_kerusakan', '-')}", body_small_left)
                ],
                [
                    Paragraph(f"<b>Kode AHSP:</b> {target_item.get('kode_ahsp', '-')}", body_small_left),
                    Paragraph(f"<b>Prosentase & Keparahan:</b> {eval_m['persentase_kerusakan']:.1f}% ({str(eval_m['keparahan']).upper()})", body_small_left)
                ]
            ]
            tbl_lampiran = Table(meta_lampiran, colWidths=[260, 260])
            tbl_lampiran.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#F8FAFC')),
                ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
                ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#E2E8F0')),
                ('TOPPADDING', (0, 0), (-1, -1), 3),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
            ]))
            story.append(Paragraph("<i>(Dokumentasi foto visual disimpan dalam sistem basis data inspeksi)</i>", body_small_left))
            story.append(Spacer(1, 3))
            story.append(tbl_lampiran)
            story.append(Spacer(1, 8))

        # -----------------------------------------------------------------------------------------
        # 4. FORMULIR PROSENTASE PENILAIAN KONDISI FISIK DAN FUNGSI (IKBG) (URUTAN 2)
        # -----------------------------------------------------------------------------------------
        story.append(Paragraph("2. FORMULIR PROSENTASE PENILAIAN KONDISI FISIK DAN FUNGSI (IKBG)", doc_header_style))

        col_w_assessment = [45, 230, 48, 50, 50, 50, 50]
        data_assessment_table = [
            # Header Fisik
            [
                Paragraph("<b>No. Kode<br/>Komponen</b>", body_small_bold),
                Paragraph("<b>Kondisi Fisik<br/>Komponen Bangunan Pengambilan</b>", body_small_bold),
                Paragraph("<b>Nilai Kondisi<br/>Awal (%)</b>", body_small_bold),
                Paragraph("<b>Kondisi Penilaian</b>", body_small_bold), "", "",
                Paragraph("<b>Nilai Kondisi</b>", body_small_bold)
            ],
            [
                "", "", "",
                Paragraph("<b>Baik (%)</b><br/>79.5-100%", body_small),
                Paragraph("<b>Cukup (%)</b><br/>49.5-79.49%", body_small),
                Paragraph("<b>Rusak (%)</b><br/>0-49.49%", body_small),
                Paragraph("(3) x (4) /100", body_small)
            ],
            ["(1)", "(2)", "(3)", "(4)", "(5)", "(6)", "(7)"],
            [
                Paragraph("(1)", body_small),
                Paragraph(eval_m["desc_fisik"], body_small_left),
                Paragraph("100", body_small),
                Paragraph(str(eval_m["baik_f"]), body_small),
                Paragraph(str(eval_m["cukup_f"]), body_small),
                Paragraph(str(eval_m["rusak_f"]), body_small),
                Paragraph(str(eval_m["nilai_kondisi_f"]), body_small)
            ],
            # Header Fungsi
            [
                Paragraph("<b>No. Kode<br/>Komponen</b>", body_small_bold),
                Paragraph("<b>Kondisi Fungsi<br/>Komponen Bangunan Pengambilan</b>", body_small_bold),
                Paragraph("<b>Nilai Kondisi<br/>Awal (%)</b>", body_small_bold),
                Paragraph("<b>Kondisi Penilaian</b>", body_small_bold), "", "",
                Paragraph("<b>Nilai Kondisi</b>", body_small_bold)
            ],
            [
                "", "", "",
                Paragraph("<b>Baik (%)</b><br/>79.5-100%", body_small),
                Paragraph("<b>Cukup (%)</b><br/>49.5-79.49%", body_small),
                Paragraph("<b>Rusak (%)</b><br/>0-49.49%", body_small),
                Paragraph("(3) x (4) /100", body_small)
            ],
            ["(1)", "(2)", "(3)", "(4)", "(5)", "(6)", "(7)"],
            [
                Paragraph("(1)", body_small),
                Paragraph(eval_m["desc_fungsi"], body_small_left),
                Paragraph("100", body_small),
                Paragraph(str(eval_m["baik_fn"]), body_small),
                Paragraph(str(eval_m["cukup_fn"]), body_small),
                Paragraph(str(eval_m["rusak_fn"]), body_small),
                Paragraph(str(eval_m["nilai_kondisi_fn"]), body_small)
            ],
            # Subtotal
            [
                Paragraph("<b>SUB TOTAL</b>", body_small_bold), "", "", "", "", "",
                Paragraph(f"<b>{eval_m['subtotal']}</b>", body_small_bold)
            ]
        ]

        t_ikbg = Table(data_assessment_table, colWidths=col_w_assessment)
        t_ikbg.setStyle(TableStyle([
            ('SPAN', (0, 0), (0, 1)),
            ('SPAN', (1, 0), (1, 1)),
            ('SPAN', (2, 0), (2, 1)),
            ('SPAN', (3, 0), (5, 0)),
            ('SPAN', (6, 0), (6, 1)),
            ('BACKGROUND', (3, 1), (5, 1), colors.HexColor('#FDE68A')),

            ('SPAN', (0, 4), (0, 5)),
            ('SPAN', (1, 4), (1, 5)),
            ('SPAN', (2, 4), (2, 5)),
            ('SPAN', (3, 4), (5, 4)),
            ('SPAN', (6, 4), (6, 5)),
            ('BACKGROUND', (3, 5), (5, 5), colors.HexColor('#FDE68A')),

            ('SPAN', (0, 8), (5, 8)),
            ('ALIGN', (0, 8), (5, 8), 'LEFT'),
            ('BACKGROUND', (0, 8), (-1, 8), colors.HexColor('#F1F5F9')),

            ('GRID', (0, 0), (-1, -1), 0.5, colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 2),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ]))
        story.append(t_ikbg)
        story.append(Spacer(1, 4))

        # Keterangan Formula
        story.append(Paragraph(
            "<b>Keterangan :</b><br/>Rutin: µku = >90;  Preventif: µku = 70 - 90;  Korektif: µku = 50 - 70;  Rehabilitatif: µku = <50",
            body_small_left
        ))
        story.append(Spacer(1, 4))

        # Tabel Bobot & Kinerja (Kiri) dan NILAI KONDISI (Kanan) Side-by-Side
        data_t_bobot = [
            [Paragraph("<b>Penilaian</b>", body_small_bold), Paragraph("<b>Bobot</b>", body_small_bold), Paragraph("<b>Penilaian</b>", body_small_bold), Paragraph("<b>Kinerja</b>", body_small_bold)],
            [Paragraph("Fisik", body_small), Paragraph("50%", body_small), Paragraph(str(eval_m["nilai_kondisi_f"]), body_small), Paragraph(str(eval_m["kinerja_f"]), body_small)],
            [Paragraph("Fungsi", body_small), Paragraph("50%", body_small), Paragraph(str(eval_m["nilai_kondisi_fn"]), body_small), Paragraph(str(eval_m["kinerja_fn"]), body_small)],
            ["", "", "", Paragraph(f"<b>{eval_m['total_kinerja']}</b>", body_small_bold)]
        ]
        t_bobot = Table(data_t_bobot, colWidths=[65, 50, 65, 55])
        t_bobot.setStyle(TableStyle([
            ('GRID', (0, 0), (-1, 2), 0.5, colors.black),
            ('BOX', (3, 3), (3, 3), 0.5, colors.black),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 2),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ]))

        data_t_nk = [
            [Paragraph("<b>NILAI KONDISI</b>", body_small_bold), ""],
            [Paragraph("<b>X</b>" if eval_m["is_rutin"] else "-", body_small_bold), Paragraph("<b>RUTIN</b>" if eval_m["is_rutin"] else "RUTIN", body_small_left)],
            [Paragraph("<b>X</b>" if eval_m["is_preventif"] else "-", body_small_bold), Paragraph("<b>PREVENTIF</b>" if eval_m["is_preventif"] else "PREVENTIF", body_small_left)],
            [Paragraph("<b>X</b>" if eval_m["is_korektif"] else "-", body_small_bold), Paragraph("<b>KOREKTIF</b>" if eval_m["is_korektif"] else "KOREKTIF", body_small_left)],
            [Paragraph("<b>X</b>" if eval_m["is_rehabilitatif"] else "-", body_small_bold), Paragraph("<b>REHABILITATIF</b>" if eval_m["is_rehabilitatif"] else "REHABILITATIF", body_small_left)],
        ]
        t_nk = Table(data_t_nk, colWidths=[35, 130])
        t_nk.setStyle(TableStyle([
            ('SPAN', (0, 0), (1, 0)),
            ('GRID', (0, 0), (-1, 0), 0.5, colors.black),
            ('BOX', (0, 1), (0, 1), 0.5, colors.black),
            ('BOX', (0, 2), (0, 2), 0.5, colors.black),
            ('BOX', (0, 3), (0, 3), 0.5, colors.black),
            ('BOX', (0, 4), (0, 4), 0.5, colors.black),
            ('ALIGN', (0, 0), (0, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 2),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ]))

        t_container = Table([[t_bobot, t_nk]], colWidths=[260, 263], style=[
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 0),
            ('RIGHTPADDING', (0, 0), (-1, -1), 0),
        ])
        story.append(t_container)
        story.append(Spacer(1, 10))

        # -----------------------------------------------------------------------------------------
        # 5. TABEL RENCANA ANGGARAN BIAYA (RAB) & TOTAL ESTIMASI ANGGARAN (URUTAN 3)
        # -----------------------------------------------------------------------------------------
        story.append(Paragraph("3. RENCANA ANGGARAN BIAYA (RAB) PEMELIHARAAN BANGUNAN GEDUNG", doc_header_style))

        headers_rab = [
            Paragraph("<b>No</b>", body_small_bold),
            Paragraph("<b>Tgl Inspeksi</b>", body_small_bold),
            Paragraph("<b>Elemen Gedung</b>", body_small_bold),
            Paragraph("<b>Jenis Kerusakan</b>", body_small_bold),
            Paragraph("<b>Kode AHSP</b>", body_small_bold),
            Paragraph("<b>Vol</b>", body_small_bold),
            Paragraph("<b>Sat</b>", body_small_bold),
            Paragraph("<b>Harga Satuan</b>", body_small_bold),
            Paragraph("<b>Total Biaya</b>", body_small_bold),
        ]
        table_rows_rab = [headers_rab]

        grand_total = 0
        for idx_r, row_item in enumerate(data_list, start=1):
            tot = row_item.get("total_biaya", 0)
            grand_total += tot
            table_rows_rab.append([
                Paragraph(str(idx_r), body_small),
                Paragraph(str(row_item.get("tanggal", ""))[:16], body_small),
                Paragraph(str(row_item.get("elemen_gedung", "")), body_small_left),
                Paragraph(str(row_item.get("jenis_kerusakan", "")), body_small_left),
                Paragraph(str(row_item.get("kode_ahsp", "")), body_small),
                Paragraph(f"{row_item.get('volume', 0):.1f}", body_small),
                Paragraph(str(row_item.get("satuan", "")), body_small),
                Paragraph(format_rupiah(row_item.get("harga_satuan", 0)), body_small),
                Paragraph(format_rupiah(tot), body_small_bold),
            ])

        table_rows_rab.append([
            Paragraph("<b>TOTAL ESTIMASI ANGGARAN PEMELIHARAAN (RAB)</b>", body_small_bold),
            "", "", "", "", "", "", "",
            Paragraph(f"<b>{format_rupiah(grand_total)}</b>", body_small_bold)
        ])

        col_w_rab = [20, 60, 85, 95, 65, 30, 25, 65, 78]
        summary_table = Table(table_rows_rab, colWidths=col_w_rab, repeatRows=1)
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1E293B')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (0, -1), 'CENTER'),
            ('ALIGN', (5, 0), (6, -1), 'CENTER'),
            ('ALIGN', (7, 0), (-1, -1), 'RIGHT'),
            ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#64748B')),
            ('INNERGRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#CBD5E1')),
            ('ROWBACKGROUNDS', (0, 1), (-1, -2), [colors.white, colors.HexColor('#F8FAFC')]),
            ('SPAN', (0, -1), (7, -1)),
            ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#E2E8F0')),
            ('TOPPADDING', (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ]))
        story.append(summary_table)
        story.append(Spacer(1, 6))

        terbilang_teks = angka_ke_terbilang(grand_total).strip() + " Rupiah"
        story.append(Paragraph(f"<b>Total Estimasi Anggaran: {format_rupiah(grand_total)}</b> (<i>Terbilang: {terbilang_teks}</i>)", body_small_left))
        story.append(Spacer(1, 8))

        # Jika inspeksi tunggal, tampilkan rincian AHSP detail per bahan dan tenaga kerja
        if len(data_list) == 1:
            bd_pdf = AHSPKnowledgeBase.compute_material_breakdown(
                target_item.get("kode_ahsp", "A.4.4.1.25.JT"),
                float(target_item.get("volume", 1.0))
            )
            detail_rows = [
                [
                    Paragraph("<b>Komponen Bahan / Tenaga Kerja</b>", body_small_bold),
                    Paragraph("<b>Koef</b>", body_small_bold),
                    Paragraph("<b>Kebutuhan</b>", body_small_bold),
                    Paragraph("<b>Harga Satuan</b>", body_small_bold),
                    Paragraph("<b>Jumlah Biaya</b>", body_small_bold),
                ]
            ]
            for u_r in bd_pdf["upah_rows"]:
                detail_rows.append([
                    Paragraph(f"[Upah] {u_r['Unsur Tenaga Kerja']}", body_small_left),
                    Paragraph(u_r["Koefisien"], body_small),
                    Paragraph(u_r["Kebutuhan Riil"], body_small),
                    Paragraph(format_rupiah(u_r["Harga Satuan"]), body_small),
                    Paragraph(format_rupiah(u_r["Jumlah Biaya"]), body_small),
                ])
            for b_r in bd_pdf["bahan_rows"]:
                detail_rows.append([
                    Paragraph(f"[Bahan] {b_r['Nama Bahan / Material']}", body_small_left),
                    Paragraph(b_r["Koefisien"], body_small),
                    Paragraph(b_r["Kebutuhan Riil"], body_small),
                    Paragraph(format_rupiah(b_r["Harga Satuan"]), body_small),
                    Paragraph(format_rupiah(b_r["Jumlah Biaya"]), body_small),
                ])
            detail_rows.append([
                Paragraph("<b>Biaya Umum & Keuntungan (10%)</b>", body_small_left),
                Paragraph("-", body_small),
                Paragraph("-", body_small),
                Paragraph("-", body_small),
                Paragraph(format_rupiah(bd_pdf["overhead_15"]), body_small_bold),
            ])
            t_detail_ahsp = Table(detail_rows, colWidths=[215, 50, 75, 85, 98])
            t_detail_ahsp.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#334155')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('BOX', (0, 0), (-1, -1), 0.5, colors.HexColor('#94A3B8')),
                ('INNERGRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#CBD5E1')),
                ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#F1F5F9')),
                ('TOPPADDING', (0, 0), (-1, -1), 2.5),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 2.5),
            ]))
            story.append(Paragraph("<b>Rincian Kebutuhan Bahan & Tenaga Kerja per Item (AHSP):</b>", body_small_left))
            story.append(Spacer(1, 3))
            story.append(t_detail_ahsp)
            story.append(Spacer(1, 8))

        # -----------------------------------------------------------------------------------------
        # 6. LANGKAH-LANGKAH PERBAIKAN & REKOMENDASI TEKNIS (URUTAN 4)
        # -----------------------------------------------------------------------------------------
        story.append(Paragraph("4. LANGKAH-LANGKAH PERBAIKAN & REKOMENDASI TEKNIS", doc_header_style))
        if len(data_list) == 1:
            if target_item.get("keterangan"):
                story.append(Paragraph(f"<b>Keterangan Kerusakan:</b> {target_item.get('keterangan')}", body_small_left))
                story.append(Spacer(1, 2))
            if target_item.get("penyebab"):
                penyebab_joined = "; ".join(f"{p_idx}. {p_txt}" for p_idx, p_txt in enumerate(target_item.get("penyebab", []), start=1))
                story.append(Paragraph(f"<b>Penyebab Umum:</b> {penyebab_joined}", body_small_left))
                story.append(Spacer(1, 3))
        if len(data_list) == 1 and target_item.get("langkah_kerja"):
            for s_idx, step_txt in enumerate(target_item.get("langkah_kerja", []), start=1):
                story.append(Paragraph(f"<b>Tahap {s_idx}:</b> {step_txt}", body_small_left))
                story.append(Spacer(1, 1.5))
            story.append(Spacer(1, 3))
        for idx_rc, r_row in enumerate(data_list[:2], start=1):
            recom_text = f"<b>Catatan Teknis ({r_row.get('elemen_gedung')}):</b> {r_row.get('rekomendasi', '-')}"
            story.append(Paragraph(recom_text, body_small_left))
            story.append(Spacer(1, 2))

        story.append(Spacer(1, 14))

        # Penandatangan PDF: Dibuat Oleh & Disetujui Oleh (Nama dikosongi & Tanpa NIP sesuai revisi)
        sig_s_box = "Dibuat Oleh,<br/><b>Surveyor / Penguji Lapangan</b><br/><br/><br/><br/>( .................................................. )"
        sig_p_box = "Disetujui Oleh,<br/><b>Pengelola Gedung / PPK</b><br/><br/><br/><br/>( .................................................. )"

        story.append(KeepTogether([
            Table([
                [
                    Paragraph(sig_s_box, body_small),
                    Paragraph(sig_p_box, body_small)
                ]
            ], colWidths=[260, 260], style=[
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ])
        ]))

        doc.build(story)
        pdf_bytes = buffer.getvalue()
        buffer.close()
        return pdf_bytes


# ==================================================================================================
# 6. KOMPONEN KONTROLER UTAMA & NAVIGASI HALAMAN STREAMLIT
# ==================================================================================================

# Inisialisasi session state untuk menyimpan riwayat hasil analisis terkini
if "latest_analysis" not in st.session_state:
    st.session_state.latest_analysis = None
if "annotated_img_bytes" not in st.session_state:
    st.session_state.annotated_img_bytes = None
if "uploaded_img_bytes" not in st.session_state:
    st.session_state.uploaded_img_bytes = None

@st.cache_data(ttl=3600, show_spinner=False)
def get_auto_coordinates() -> str:
    """Mendapatkan koordinat lokasi perkiraan otomatis via geolokasi jaringan dengan fallback Semarang."""
    endpoints = [
        ("http://ip-api.com/json/?fields=status,lat,lon,city,regionName", "lat", "lon"),
        ("https://ipapi.co/json/", "latitude", "longitude"),
    ]
    for url, lat_k, lon_k in endpoints:
        try:
            resp = requests.get(url, timeout=2.0)
            if resp.status_code == 200:
                d = resp.json()
                lat = d.get(lat_k)
                lon = d.get(lon_k)
                if lat is not None and lon is not None:
                    return f"{float(lat):.6f}, {float(lon):.6f}"
        except Exception:
            continue
    return "-7.005100, 110.438100"


# Sidebar Navigasi
st.sidebar.markdown("""
<div style="text-align: center; padding: 14px 0 18px 0;">
    <div style="display: inline-block; padding: 14px 16px; background: linear-gradient(135deg, #2563eb 0%, #0284c7 100%); border-radius: 18px; box-shadow: 0 8px 20px rgba(37, 99, 235, 0.25); border: 1px solid rgba(255,255,255,0.25); margin-bottom: 10px;">
        <span style="font-size: 2.1rem;">🏢</span>
    </div>
    <h3 style="margin: 4px 0 0 0; color: #0f2942; font-weight: 800; letter-spacing: -0.02em; font-size: 1.08rem; line-height: 1.35;">SIPEKA (Sistem Deteksi Kerusakan Gedung)</h3>
    <div class="live-badge" style="margin-top: 8px; padding: 3px 11px; font-size: 0.7rem;">
        <span class="live-dot"></span> SISTEM ONLINE
    </div>
    <p style="font-size: 0.78rem; color: #475569; font-weight: 500; margin: 6px 0 0 0; line-height: 1.45;">Pemeliharaan Bangunan Gedung<br><b style="color: #1e3a8a;">Perwal Semarang No. 55 Tahun 2025 (TA 2026)</b></p>
</div>
""", unsafe_allow_html=True)

menu = st.sidebar.radio(
    "Navigasi Modul:",
    [
        "📊 Dashboard Utama & Input Data",
        "📜 Riwayat Inspeksi Gedung"
    ],
    index=0
)

st.sidebar.markdown("---")

# Pengaturan Integrasi AI Agent (Disembunyikan secara rapi di bawah toggle Pengembang)
dev_mode = st.sidebar.checkbox("🛠️ Mode Pengembang (API Dev)", value=False, help="Aktifkan jika ingin menghubungkan aplikasi ke server HTTP POST API eksternal.")
if dev_mode:
    with st.sidebar.expander("⚙️ Konfigurasi Server AI (Opsional)", expanded=True):
        st.markdown("<p style='font-size:0.84rem; color:#1e293b; font-weight:600;'>Konfigurasi HTTP POST API Call library <code>requests</code> ke server deteksi eksternal.</p>", unsafe_allow_html=True)
        api_endpoint_input = st.text_input(
            "Server Endpoint URL:",
            value="http://localhost:8000/api/analyze-damage",
            help="Alamat HTTP POST server deteksi AI"
        )
        api_token_input = st.text_input(
            "Bearer API Key (Opsional):",
            value="",
            type="password"
        )
        offline_toggle = st.checkbox(
            "Mode Simulasi Offline (Offline Safe)",
            value=False,
            help="Aktifkan opsi ini jika tidak menjalankan server lokal terpisah atau jaringan internet terkendala."
        )
else:
    api_endpoint_input = "http://localhost:8000/api/analyze-damage"
    api_token_input = ""
    offline_toggle = False

st.sidebar.markdown("""
<div style="background: #ffffff; border-radius: 14px; padding: 14px 15px; border: 1px solid #dce7f5; font-size: 0.79rem; color: #334155; font-weight: 500; box-shadow: 0 2px 8px rgba(37, 99, 235, 0.05); line-height: 1.55;">
    <div style="display:flex; align-items:center; gap:7px; margin-bottom:8px;">
        <span class="live-dot" style="width:7px; height:7px;"></span>
        <span style="font-weight:700; color:#1e3a8a; letter-spacing:0.03em; font-size:0.74rem;">STATUS SISTEM AKTIF</span>
    </div>
    <b style="color:#0f2942;">Database:</b> SQLite3 (<code>pemeliharaan_gedung.db</code>)<br>
    <b style="color:#0f2942;">Engine:</b> Deep Learning YOLOv8<br>
    <b style="color:#0f2942;">Standar Acuan:</b> AHSP Jateng 2025 (SE 73/SE/Dk/2023) & Perwal Semarang 55/2025
</div>
""", unsafe_allow_html=True)

# Status Model YOLOv8 Kustom di Sidebar
_detected_yolo_weight = AIAgentClient.get_yolo_model_path()
if _detected_yolo_weight:
    st.sidebar.markdown(f"""
    <div style="background: #f0fdf4; border-radius: 12px; padding: 12px 14px; border: 1px solid #bbf7d0; font-size: 0.78rem; color: #065f46; margin-top: 10px; box-shadow: 0 2px 6px rgba(16,185,129,0.06);">
        <div style="display:flex; align-items:center; gap:6px;">
            <span style="font-size: 0.95rem;">🟢</span>
            <b style="color:#065f46;">Model YOLOv8 Terdeteksi</b>
        </div>
        <div style="margin-top: 5px; font-size: 0.74rem; color: #047857; line-height: 1.45;">
            File: <code>{os.path.basename(_detected_yolo_weight)}</code><br>
            Cakupan: Arsitektur Gedung
        </div>
    </div>
    """, unsafe_allow_html=True)
else:
    st.sidebar.markdown("""
    <div style="background: #eff6ff; border-radius: 12px; padding: 12px 14px; border: 1px solid #bfdbfe; font-size: 0.78rem; color: #1e40af; margin-top: 10px; box-shadow: 0 2px 6px rgba(37,99,235,0.06);">
        <div style="display:flex; align-items:center; gap:6px;">
            <span style="font-size: 0.95rem;">🔵</span>
            <b style="color:#1e40af;">Civil AI Engine Siap</b>
        </div>
        <div style="margin-top: 5px; font-size: 0.73rem; color: #1d4ed8; line-height: 1.45;">
            Letakkan file <code>best.pt</code> hasil training di folder <code>weights/</code> untuk mengaktifkan inferensi YOLOv8.
        </div>
    </div>
    """, unsafe_allow_html=True)


# ==================================================================================================
# HALAMAN 1: 📊 DASHBOARD UTAMA & INPUT DATA INSPEKSI
# ==================================================================================================
if menu == "📊 Dashboard Utama & Input Data":
    # Hero Banner
    st.markdown("""
    <div class="hero-banner">
        <div style="display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 12px;">
            <div>
                <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 10px;">
                    <span class="badge-ahsp" style="padding:4px 12px;">MANAJEMEN PEMELIHARAAN GEDUNG</span>
                    <div class="live-badge" style="margin-bottom:0;">
                        <span class="live-dot"></span> YOLOV8 ENGINE SIAP
                    </div>
                </div>
                <div class="hero-title" style="margin-bottom:0 !important;">SIPEKA (Sistem Deteksi Kerusakan Gedung)</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    col_left, col_right = st.columns([1, 1], gap="large")

    with col_left:
        with st.expander("🏢 Lembar Identitas Bangunan & Waktu Inspeksi", expanded=True):
            col_id1, col_id2 = st.columns(2)
            with col_id1:
                nama_gedung_input = st.text_input(
                    "Nama Bangunan:",
                    value=st.session_state.get("inp_gedung", ""),
                    placeholder="Contoh: Gedung Kuliah Terpadu / Kantor Utama",
                    help="Masukkan nama bangunan gedung yang sedang diinspeksi."
                )
            with col_id2:
                lokasi_lantai_input = st.text_input(
                    "Nama Ruangan:",
                    value=st.session_state.get("inp_lokasi", ""),
                    placeholder="Contoh: Lantai 2 - Ruang 204 / Lobby Utama",
                    help="Masukkan nama ruangan atau zona lokasi inspeksi."
                )

            col_id3, col_id4 = st.columns(2)
            with col_id3:
                objek_options = ["Otomatis (Deteksi AI YOLOv8)"] + list(AHSPKnowledgeBase.OBJEK_INSPEKSI_MAP.keys())
                default_obj_idx = objek_options.index(st.session_state.get("inp_objek", objek_options[0])) if st.session_state.get("inp_objek") in objek_options else 0
                objek_inspeksi_pilihan = st.selectbox(
                    "Objek Inspeksi (Dapat Dipilih):",
                    objek_options,
                    index=default_obj_idx,
                    help="Biarkan 'Otomatis (Deteksi AI YOLOv8)' agar model YOLOv8 mendeteksi jenis kerusakan secara langsung seperti semula, atau pilih elemen spesifik Arsitektur."
                )
            with col_id4:
                tanggal_inspeksi_obj = st.date_input(
                    "Tanggal Inspeksi:",
                    value=st.session_state.get("inp_tanggal_obj", device_now_naive().date()),
                    format="DD/MM/YYYY",
                    help="Pilih tanggal pelaksanaan inspeksi lapangan."
                )

            now_curr = device_now_naive()
            zona_curr = zona_label()
            jam_val = st.session_state.get("inp_jam_obj", now_curr.time())
            jam_inspeksi_obj = st.time_input(
                f"Jam / Waktu Inspeksi ({zona_curr}):",
                value=jam_val,
                help="Jam inspeksi real-time sesuai zona waktu perangkat Anda. Otomatis akurat dan dapat disesuaikan."
            )
            st.caption(f"🕒 Waktu perangkat saat ini: **{now_curr.strftime('%H:%M:%S')} {zona_curr}**")
            koordinat_input = st.session_state.get("inp_koordinat") or get_auto_coordinates()

            st.components.v1.html("""
                <div style="font-family: 'Plus Jakarta Sans', sans-serif; font-size: 12px; color: #334155; display: flex; align-items: center; gap: 8px; padding: 4px 8px; background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 8px;">
                    <span id="gps_status">📍 Sensor GPS Perangkat: Mencari sinyal...</span>
                </div>
                <script>
                if (navigator.geolocation) {
                    navigator.geolocation.getCurrentPosition(
                        function(pos) {
                            const lat = pos.coords.latitude.toFixed(6);
                            const lon = pos.coords.longitude.toFixed(6);
                            document.getElementById("gps_status").innerHTML =
                                "📍 <b>GPS Perangkat Terbaca:</b> <code>" + lat + ", " + lon + "</code>";
                        },
                        function() {
                            document.getElementById("gps_status").innerHTML =
                                "📍 Koordinat otomatis berbasis lokasi jaringan aktif.";
                        },
                        {enableHighAccuracy: true, timeout: 4000}
                    );
                } else {
                    document.getElementById("gps_status").innerHTML = "📍 Koordinat otomatis aktif.";
                }
                </script>
            """, height=36)

            surveyor_input = ""
            surveyor_nip_input = ""
            ppk_input = ""
            ppk_nip_input = ""

            bulan_id = [
                "", "Januari", "Februari", "Maret", "April", "Mei", "Juni",
                "Juli", "Agustus", "September", "Oktober", "November", "Desember"
            ]
            jam_str = jam_inspeksi_obj.strftime("%H:%M")
            tanggal_formatted = f"{tanggal_inspeksi_obj.day:02d} {bulan_id[tanggal_inspeksi_obj.month]} {tanggal_inspeksi_obj.year} - {jam_str} {zona_label()}"

            st.session_state["inp_gedung"] = nama_gedung_input
            st.session_state["inp_lokasi"] = lokasi_lantai_input
            st.session_state["inp_objek"] = objek_inspeksi_pilihan
            st.session_state["inp_surveyor"] = ""
            st.session_state["inp_surveyor_nip"] = ""
            st.session_state["inp_tanggal_obj"] = tanggal_inspeksi_obj
            st.session_state["inp_jam_obj"] = jam_inspeksi_obj
            st.session_state["inp_tanggal_formatted"] = tanggal_formatted
            st.session_state["inp_koordinat"] = koordinat_input
            st.session_state["inp_ppk"] = ""
            st.session_state["inp_ppk_nip"] = ""

            st.session_state["signer_info"] = {
                "surveyor_name": "",
                "surveyor_nip": "",
                "ppk_name": "",
                "ppk_nip": "",
            }

        # Area Unggah Foto Diperbesar dengan Visual Kamera
        st.markdown("""
        <div class="camera-upload-hero">
            <div style="font-size: 2.8rem; line-height: 1; margin-bottom: 8px;">📷</div>
            <div style="font-size: 0.98rem; font-weight: 700; color: #0f2942;">1. Unggah Foto Kerusakan Bangunan</div>
            <div style="font-size: 0.82rem; font-weight: 500; color: #475569; margin-top: 2px;">Ambil foto langsung dari kamera atau pilih berkas JPG / PNG</div>
        </div>
        """, unsafe_allow_html=True)

        uploaded_file = st.file_uploader(
            "Pilih atau seret foto kerusakan ke kotak ini (JPG / PNG):",
            type=["jpg", "jpeg", "png"],
            label_visibility="collapsed",
            help="Pilih foto dokumentasi visual kerusakan elemen bangunan gedung."
        )
        st.markdown('<div class="camera-upload-caption">⚠️ Harap unggah foto kerusakan secara jelas</div>', unsafe_allow_html=True)

        sub_kerusakan_opts = ["Deteksi Otomatis AI"] + AHSPKnowledgeBase.OBJEK_INSPEKSI_MAP.get(objek_inspeksi_pilihan, [])
        jenis_kerusakan_pilihan = st.selectbox(
            f"2. Jenis Kerusakan ({objek_inspeksi_pilihan}):",
            sub_kerusakan_opts,
            index=0,
            key=f"jenis_kerusakan_sel_{objek_inspeksi_pilihan}",
            help="Biarkan 'Deteksi Otomatis AI' agar model YOLOv8 mengklasifikasikan kerusakan dari foto secara otomatis, atau pilih sub-jenis kerusakan spesifik jika ingin menentukan manual."
        )

        # Deteksi satuan otomatis berdasarkan item AHSP terkait
        matched_preview = AHSPKnowledgeBase.find_by_element_and_defect(objek_inspeksi_pilihan, jenis_kerusakan_pilihan)
        satuan_default = matched_preview.get("satuan", "m2")
        is_linier = (satuan_default == "m'")
        is_lantai = ("lantai" in objek_inspeksi_pilihan.lower() and "dak" not in objek_inspeksi_pilihan.lower())

        metode_opts = ["Input Volume Langsung (Opname)", "📐 Hitung dari Dimensi (Panjang × Lebar / Linier)"]
        if is_lantai or "keramik" in jenis_kerusakan_pilihan.lower():
            metode_opts.append("🧱 Hitung per Keping Keramik (1 buah, dst.)")

        metode_vol = st.radio(
            "3. Metode Penentuan Volume & Skala Prosentase:",
            metode_opts,
            horizontal=True
        )

        if metode_vol == "🧱 Hitung per Keping Keramik (1 buah, dst.)":
            c_kr1, c_kr2 = st.columns(2)
            with c_kr1:
                jml_keramik = st.number_input("Jumlah Keping Rusak (buah):", min_value=1, value=1, step=1)
            with c_kr2:
                uk_keramik = st.selectbox(
                    "Ukuran 1 Keping Keramik:",
                    ["60 × 60 cm (0.36 m²)", "40 × 40 cm (0.16 m²)", "50 × 50 cm (0.25 m²)", "30 × 30 cm (0.09 m²)"],
                    index=0
                )
            area_per_keping = {"60 × 60 cm (0.36 m²)": 0.36, "40 × 40 cm (0.16 m²)": 0.16, "50 × 50 cm (0.25 m²)": 0.25, "30 × 30 cm (0.09 m²)": 0.09}[uk_keramik]
            volume_input = float(round(jml_keramik * area_per_keping, 2))
            st.success(f"Volume Terhitung: **{jml_keramik} keping × {area_per_keping:.2f} m² = {volume_input:.2f} m²**")
        elif metode_vol == "📐 Hitung dari Dimensi (Panjang × Lebar / Linier)":
            if is_linier:
                panjang_m = st.number_input("Panjang Kerusakan (meter):", min_value=0.1, value=2.0, step=0.5)
                volume_input = float(round(panjang_m, 2))
                st.success(f"Volume Terhitung: **{volume_input:.2f} m'**")
            else:
                c_p, c_l = st.columns(2)
                with c_p:
                    panjang_m = st.number_input("Panjang Area Rusak (m):", min_value=0.1, value=1.5, step=0.5)
                with c_l:
                    lebar_m = st.number_input("Lebar / Tinggi Area Rusak (m):", min_value=0.1, value=1.0, step=0.5)
                volume_input = float(round(panjang_m * lebar_m, 2))
                st.success(f"Volume Terhitung: **{panjang_m:.2f} m × {lebar_m:.2f} m = {volume_input:.2f} m²**")
        else:
            volume_input = st.number_input(
                f"Masukkan Volume Kerusakan ({satuan_default}):",
                min_value=0.05,
                max_value=10000.0,
                value=1.0 if not is_lantai else 0.36,
                step=0.1,
                help=f"Masukkan besaran volume kerusakan ({satuan_default})."
            )

        luas_total_input = st.number_input(
            f"4. Total Luas / Panjang Komponen pada Ruangan ({satuan_default}) [Skala Prosentase]:",
            min_value=0.5,
            max_value=100000.0,
            value=20.0 if not is_linier else 10.0,
            step=1.0,
            help="Digunakan untuk menghitung prosentase kerusakan secara logis: (Volume Rusak ÷ Total Luas Komponen) × 100%."
        )
        est_pct = min(100.0, round((volume_input / max(0.1, luas_total_input)) * 100.0, 2))
        st.caption(f"📊 *Prosentase Kerusakan Terhitung: **{est_pct:.2f}%** ({volume_input:.2f} {satuan_default} dari total {luas_total_input:.1f} {satuan_default}).*")

        start_btn = st.button("🚀 Mulai Analisis Sistem", type="primary", use_container_width=True)

    with col_right:
        if st.session_state.get("annotated_img_bytes") is not None and st.session_state.latest_analysis is not None:
            tab_ai, tab_raw = st.tabs(["🎯 Citra Anotasi Deteksi AI (Bounding Box)", "📷 Foto Lapangan Asli"])
            with tab_ai:
                st.image(
                    st.session_state.annotated_img_bytes,
                    caption=f"Hasil Deteksi AI: {st.session_state.latest_analysis.get('jenis_kerusakan')} (Confidence: {st.session_state.latest_analysis.get('confidence_score', 96.5)}%)",
                    use_container_width=True
                )
                st.success(f"🎯 Bounding box deteksi visual AI aktif | Kode AHSP: {st.session_state.latest_analysis.get('kode_ahsp')}")

                elemen_tag = str(st.session_state.latest_analysis.get('elemen_gedung', 'Elemen')).replace(' ', '_').replace('/', '_')
                st.download_button(
                    label="📸 Unduh Citra Deteksi AI (.jpg)",
                    data=st.session_state.annotated_img_bytes,
                    file_name=f"Deteksi_AI_{elemen_tag}_{device_now_naive().strftime('%Y%m%d_%H%M')}.jpg",
                    mime="image/jpeg",
                    use_container_width=True
                )
            with tab_raw:
                if st.session_state.get("uploaded_img_bytes"):
                    st.image(
                        st.session_state.uploaded_img_bytes,
                        caption=f"Dokumentasi Asli: {st.session_state.latest_analysis.get('filename')}",
                        use_container_width=True
                    )
        elif uploaded_file is not None:
            image = Image.open(uploaded_file)
            st.image(image, caption=f"Dokumentasi Foto: {uploaded_file.name}", use_container_width=True)
            st.success(f"✅ Citra berhasil dimuat: {image.width}x{image.height} px | Ukuran file: {uploaded_file.size / 1024:.1f} KB")
        else:
            st.markdown("""
            <div class="upload-placeholder">
                <span class="floating-icon">📸</span>
                <p style="margin-top: 14px; font-weight: 700; color: #0f2942; font-size: 1.02rem; margin-bottom: 6px;">Belum ada foto yang dipilih</p>
                <p style="font-size: 0.86rem; color: #64748b; font-weight: 500; margin: 0; max-width: 330px; margin-inline: auto;">Pilih foto kerusakan pada kotak unggah di sebelah kiri untuk pratinjau citra dan memulai analisis.</p>
            </div>
            """, unsafe_allow_html=True)

    # ==============================================================================================
    # PROSES EKSEKUSI API CALL & PENYIMPANAN KE SQLITE
    # ==============================================================================================
    if start_btn:
        if uploaded_file is None:
            st.warning("⚠️ Harap unggah foto kerusakan secara jelas sebelum memulai analisis!")
        else:
            with st.spinner("loading"):
                img_bytes = uploaded_file.getvalue()
                fname = uploaded_file.name

                result_ai = AIAgentClient.call_agent(
                    image_bytes=img_bytes,
                    filename=fname,
                    volume=volume_input,
                    elemen_gedung=objek_inspeksi_pilihan,
                    endpoint_url=api_endpoint_input,
                    api_key=api_token_input,
                    force_simulation=offline_toggle,
                    luas_total=luas_total_input,
                    jenis_kerusakan_pilihan=jenis_kerusakan_pilihan
                )

                nama_gedung_clean = nama_gedung_input.strip() if nama_gedung_input and nama_gedung_input.strip() else "Bangunan Gedung"
                lokasi_clean = lokasi_lantai_input.strip() if lokasi_lantai_input and lokasi_lantai_input.strip() else "-"
                surveyor_clean = surveyor_input.strip() if surveyor_input and surveyor_input.strip() else "-"
                koordinat_clean = koordinat_input.strip() if koordinat_input and koordinat_input.strip() else get_auto_coordinates()

                result_ai["nama_gedung"] = nama_gedung_clean
                result_ai["lokasi_lantai"] = lokasi_clean
                result_ai["surveyor"] = surveyor_clean
                result_ai["koordinat_lokasi"] = koordinat_clean
                result_ai["objek_inspeksi"] = objek_inspeksi_pilihan
                result_ai["tanggal"] = tanggal_formatted

                annotated_img = AIVisualAnnotator.annotate(
                    image_bytes=img_bytes,
                    jenis_kerusakan=result_ai.get("jenis_kerusakan", "Kerusakan Permukaan"),
                    tingkat_keparahan=result_ai.get("tingkat_keparahan", "Ringan"),
                    confidence_score=result_ai.get("confidence_score", 96.5),
                    kode_ahsp=result_ai.get("kode_ahsp", "A.4.4.1.25.JT"),
                    detected_boxes=result_ai.get("detected_boxes")
                )
                st.session_state.annotated_img_bytes = annotated_img
                st.session_state.uploaded_img_bytes = img_bytes

                record_id = DatabaseManager.insert_riwayat(
                    tanggal=tanggal_formatted,
                    elemen_gedung=result_ai.get("elemen_gedung", objek_inspeksi_pilihan),
                    jenis_kerusakan=result_ai.get("jenis_kerusakan", "Kerusakan Permukaan"),
                    kode_ahsp=result_ai.get("kode_ahsp", "A.4.4.1.25.JT"),
                    volume=float(result_ai.get("volume", volume_input)),
                    satuan=result_ai.get("satuan", satuan_default),
                    harga_satuan=int(result_ai.get("harga_satuan", 0)),
                    total_biaya=int(result_ai.get("total_biaya", 0)),
                    rekomendasi=result_ai.get("rekomendasi", "Perbaikan standar sesuai metode kerja."),
                    nama_gedung=nama_gedung_clean,
                    lokasi_lantai=lokasi_clean,
                    surveyor=surveyor_clean,
                    koordinat_lokasi=koordinat_clean,
                    objek_inspeksi=objek_inspeksi_pilihan,
                    luas_total=float(result_ai.get("luas_total", luas_total_input)),
                    persentase_kerusakan=float(result_ai.get("persentase_kerusakan", est_pct)),
                    tingkat_keparahan=str(result_ai.get("tingkat_keparahan", "Sedang"))
                )

                result_ai["db_id"] = record_id
                st.session_state.latest_analysis = result_ai
                st.rerun()

    # ==============================================================================================
    # TAMPILAN HASIL ANALISIS VISUAL & ESTIMASI AHSP
    # ==============================================================================================
    if st.session_state.latest_analysis is not None:
        res = st.session_state.latest_analysis
        st.markdown("---")

        # Notifikasi Status Mesin AI yang Bersih & Terverifikasi
        if res.get("is_yolo_active"):
            st.success(f"🟢 **Status Engine:** YOLOv8 Computer Vision Engine (`{res.get('mode', 'weights/best.pt')}`) Aktif & Optimal | ID Riwayat DB: #{res.get('db_id')}")
        elif res.get("is_live_api"):
            st.success(f"🟢 **Koneksi Live HTTP POST Berhasil:** Respon diterima dari endpoint `{res.get('api_endpoint_used')}` | ID Riwayat DB: #{res.get('db_id')}")
        else:
            engine_label = res.get("mode", "YOLOv8 & Civil Vision Engine")
            st.success(f"🟢 **Status Engine:** {engine_label} (Mode Analisis Mandiri Aktif) | ID Riwayat DB: #{res.get('db_id')}")

        if res.get("warning"):
            st.warning(f"ℹ️ **Catatan Akurasi Model AI:** {res.get('warning')}")

        st.markdown("### 📊 Hasil Penilaian Kondisi & Estimasi Biaya Pemeliharaan")

        # Baris Kartu Status Visual
        keparahan = res.get("tingkat_keparahan", "Sedang")
        if keparahan == "Berat":
            badge_html = '<span class="badge-berat">KERUSAKAN BERAT</span>'
        elif keparahan == "Sedang":
            badge_html = '<span class="badge-sedang">KERUSAKAN SEDANG</span>'
        else:
            badge_html = '<span class="badge-ringan">KERUSAKAN RINGAN</span>'

        col_m1, col_m2, col_m3, col_m4 = st.columns(4)
        with col_m1:
            st.markdown(f"""
            <div class="metric-container metric-card-amber">
                <div>
                    <div class="metric-label">Tingkat Keparahan</div>
                    <div style="margin-top: 6px;">{badge_html}</div>
                </div>
            </div>
            """, unsafe_allow_html=True)
        with col_m2:
            st.markdown(f"""
            <div class="metric-container metric-card-blue">
                <div>
                    <div class="metric-label">Confidence Score AI</div>
                    <div class="metric-value">{res.get('confidence_score', 96.5)}%</div>
                </div>
            </div>
            """, unsafe_allow_html=True)
        with col_m3:
            st.markdown(f"""
            <div class="metric-container metric-card-cyan">
                <div>
                    <div class="metric-label">Kode AHSP Terpilih</div>
                    <div class="metric-value" style="font-size:1.15rem; color:#0369a1;">{res.get('kode_ahsp')}</div>
                </div>
            </div>
            """, unsafe_allow_html=True)
        with col_m4:
            st.markdown(f"""
            <div class="metric-container metric-card-green">
                <div>
                    <div class="metric-label">Total Estimasi RAB</div>
                    <div class="metric-value" style="color:#16a34a;">{format_rupiah(res.get('total_biaya', 0))}</div>
                </div>
            </div>
            """, unsafe_allow_html=True)

        # -----------------------------------------------------------------------------------------
        # FITUR 3: SLIDER SIMULASI VOLUME CEPAT (LIVE RECALCULATE / WHAT-IF SCENARIO)
        # -----------------------------------------------------------------------------------------
        curr_vol = float(res.get("volume", 10.0))
        satuan_kerja = res.get("satuan", "m2")
        hsp_satuan = int(res.get("harga_satuan", 0))

        with st.expander("🎛️ Simulasi Cepat Penyesuaian Volume (What-If Scenario Lapangan)", expanded=False):
            st.markdown(f"""
            <div style="font-size:0.88rem; color:#1e293b; font-weight:600; margin-bottom:8px;">
                Uji skenario perubahan besaran volume kerusakan di lapangan secara dinamis. Estimasi total biaya RAB akan dikalkulasi ulang secara <i>real-time</i> berdasarkan rumus: <code style="color:#2563eb;">Total Biaya = Volume × HSP</code>.
            </div>
            """, unsafe_allow_html=True)

            c_sim1, c_sim2 = st.columns([2, 1])
            with c_sim1:
                max_slider = max(50.0, float(round(curr_vol * 3.0, 1)))
                sim_step = 0.05 if curr_vol < 1.0 else 0.5
                sim_volume = st.slider(
                    f"Penyesuaian Besaran Volume ({satuan_kerja}):",
                    min_value=0.05,
                    max_value=float(max_slider),
                    value=float(curr_vol),
                    step=sim_step,
                    key=f"sim_slider_{res.get('db_id', 0)}"
                )

            sim_total_biaya = int(round(sim_volume * hsp_satuan))
            selisih_biaya = sim_total_biaya - int(res.get("total_biaya", 0))

            with c_sim2:
                st.metric(
                    label=f"Simulasi RAB ({sim_volume:.1f} {satuan_kerja})",
                    value=format_rupiah(sim_total_biaya),
                    delta=f"{'+' if selisih_biaya >= 0 else ''}{format_rupiah(selisih_biaya)} vs Riil"
                )

            if sim_volume != curr_vol:
                col_btn_apply, _ = st.columns([1, 1])
                with col_btn_apply:
                    if st.button("🔄 Terapkan Volume Baru Ini ke Laporan & Database", type="primary", use_container_width=True):
                        # Hitung ulang persentase kerusakan & tingkat keparahan secara proporsional
                        updated_item = dict(st.session_state.latest_analysis)
                        updated_item["volume"] = sim_volume
                        updated_item["total_biaya"] = sim_total_biaya
                        recalc_eval = compute_condition_assessment(updated_item)
                        new_pct = float(recalc_eval.get("persentase_kerusakan", 0.0))
                        new_sev = recalc_eval.get("keparahan", updated_item.get("tingkat_keparahan", "Sedang"))

                        st.session_state.latest_analysis["volume"] = sim_volume
                        st.session_state.latest_analysis["total_biaya"] = sim_total_biaya
                        st.session_state.latest_analysis["persentase_kerusakan"] = new_pct
                        st.session_state.latest_analysis["tingkat_keparahan"] = new_sev

                        with DatabaseManager.get_connection() as conn:
                            cur = conn.cursor()
                            cur.execute(
                                "UPDATE riwayat_kerusakan SET volume = ?, total_biaya = ?, persentase_kerusakan = ?, tingkat_keparahan = ? WHERE id = ?",
                                (sim_volume, sim_total_biaya, new_pct, new_sev, res.get("db_id"))
                            )
                            conn.commit()
                        st.success(f"✅ Volume diperbarui ke {sim_volume:.2f} {satuan_kerja} (Prosentase: {new_pct:.2f}% | {new_sev}) dengan RAB {format_rupiah(sim_total_biaya)}!")
                        st.rerun()

        # Rincian Tabel Kalkulasi RAB
        st.markdown("#### 📑 Rincian Anggaran Biaya (RAB) Standar AHSP Jateng 2025 & Perwal Semarang No. 55/2025")
        rab_data = {
            "Komponen Analisis": [
                "Elemen Bangunan",
                "Identifikasi Kerusakan",
                "Kode Analisa Satuan",
                "Uraian Pekerjaan Pemeliharaan",
                "Volume Kerusakan",
                "Satuan Pengukuran",
                "Harga Satuan AHSP Jateng 2025 (Perwal Semarang 55/2025)",
                "Total Estimasi Anggaran (RAB)"
            ],
            "Nilai Parameter": [
                res.get("elemen_gedung"),
                res.get("jenis_kerusakan"),
                res.get("kode_ahsp"),
                res.get("deskripsi_ahsp"),
                f"{res.get('volume', 0):.2f}",
                res.get("satuan"),
                format_rupiah(res.get("harga_satuan", 0)),
                format_rupiah(res.get("total_biaya", 0))
            ]
        }
        df_rab = pd.DataFrame(rab_data)
        st.table(df_rab)

        # -----------------------------------------------------------------------------------------
        # TOTAL ESTIMASI ANGGARAN PERBAIKAN (RAB)
        # -----------------------------------------------------------------------------------------
        vol_calc = float(res.get("volume", 0.0))
        sat_calc = res.get("satuan", "m2")

        st.markdown(f"""
        <div style="background: linear-gradient(135deg, #eff6ff 0%, #f0f9ff 100%); border: 1px solid #bfdbfe; border-radius: 16px; padding: 18px 24px; margin: 14px 0 18px 0; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; box-shadow: 0 4px 14px rgba(37, 99, 235, 0.08);">
            <div>
                <div style="font-size: 0.76rem; font-weight: 700; color: #1d4ed8; text-transform: uppercase; letter-spacing: 0.06em;">Total Estimasi Anggaran Perbaikan (RAB)</div>
                <div style="font-size: 0.92rem; color: #334155; font-weight: 500; margin-top: 4px;">
                    {res.get('deskripsi_ahsp')} ({vol_calc:.2f} {sat_calc})
                </div>
            </div>
            <div style="font-size: 1.7rem; font-weight: 800; color: #1e40af; letter-spacing: -0.02em;">
                {format_rupiah(res.get('total_biaya', 0))}
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Tampilan Tabel Matriks Penilaian Kondisi Fisik & Fungsi (IKBG) Sesuai Standar
        eval_ui = compute_condition_assessment(res)
        with st.expander("📋 Formulir Penilaian Kondisi Fisik, Fungsi & Prosentase Kerusakan (Format IKBG)", expanded=True):
            st.markdown(f"""
            <div style="font-size:0.88rem; color:#1e293b; font-weight:600; margin-bottom:10px;">
                Matriks evaluasi kondisi fisik &amp; fungsi (Permen PUPR No. 24/PRT/M/2008) | <b>Prosentase Kerusakan: {eval_ui['persentase_kerusakan']:.2f}%</b> ({vol_calc:.2f} dari {eval_ui['luas_total']:.2f} {sat_calc}).
            </div>
            """, unsafe_allow_html=True)

            col_ikbg1, col_ikbg2 = st.columns([3, 2])
            with col_ikbg1:
                df_ikbg_view = pd.DataFrame({
                    "Komponen Penilaian": [
                        "1. Kondisi Fisik Komponen",
                        "2. Kondisi Fungsi Komponen",
                        "SUB TOTAL NILAI KONDISI"
                    ],
                    "Deskripsi Lapangan": [
                        eval_ui["desc_fisik"],
                        eval_ui["desc_fungsi"],
                        "-"
                    ],
                    "Nilai Awal": ["100%", "100%", "-"],
                    "Rating Penilaian": [
                        f"{eval_ui['nilai_kondisi_f']}% ({'Baik' if eval_ui['nilai_kondisi_f']>=79.5 else 'Cukup' if eval_ui['nilai_kondisi_f']>=49.5 else 'Rusak'})",
                        f"{eval_ui['nilai_kondisi_fn']}% ({'Baik' if eval_ui['nilai_kondisi_fn']>=79.5 else 'Cukup' if eval_ui['nilai_kondisi_fn']>=49.5 else 'Rusak'})",
                        "-"
                    ],
                    "Nilai Kondisi": [
                        eval_ui["nilai_kondisi_f"],
                        eval_ui["nilai_kondisi_fn"],
                        eval_ui["subtotal"]
                    ]
                })
                st.dataframe(df_ikbg_view, use_container_width=True, hide_index=True)

            with col_ikbg2:
                df_bobot_view = pd.DataFrame({
                    "Penilaian": ["Fisik", "Fungsi", "TOTAL KINERJA (µku)"],
                    "Bobot": ["50%", "50%", "100%"],
                    "Nilai": [eval_ui["nilai_kondisi_f"], eval_ui["nilai_kondisi_fn"], "-"],
                    "Kinerja": [eval_ui["kinerja_f"], eval_ui["kinerja_fn"], f"{eval_ui['total_kinerja']}"]
                })
                st.dataframe(df_bobot_view, use_container_width=True, hide_index=True)

                rutin_cls = "active-rutin" if eval_ui['is_rutin'] else ""
                prev_cls = "active-preventif" if eval_ui['is_preventif'] else ""
                korek_cls = "active-korektif" if eval_ui['is_korektif'] else ""
                rehab_cls = "active-rehabilitatif" if eval_ui['is_rehabilitatif'] else ""

                st.markdown(f"""
                <div style="margin-top:10px;">
                    <div style="font-size:0.78rem; color:#0f172a; font-weight:800; text-transform:uppercase; letter-spacing:0.5px;">Status Klasifikasi Tindakan Pemeliharaan (IKBG):</div>
                    <div class="ikbg-status-grid">
                        <div class="ikbg-status-card {rutin_cls}">
                            <div style="font-size:0.8rem; font-weight:800; color:{'#15803d' if eval_ui['is_rutin'] else '#0f172a'};">[{'X' if eval_ui['is_rutin'] else '-'}] RUTIN</div>
                            <div style="font-size:0.72rem; font-weight:700; color:{'#166534' if eval_ui['is_rutin'] else '#475569'}; margin-top:3px;">µku &gt; 90</div>
                        </div>
                        <div class="ikbg-status-card {prev_cls}">
                            <div style="font-size:0.8rem; font-weight:800; color:{'#b45309' if eval_ui['is_preventif'] else '#0f172a'};">[{'X' if eval_ui['is_preventif'] else '-'}] PREVENTIF</div>
                            <div style="font-size:0.72rem; font-weight:700; color:{'#92400e' if eval_ui['is_preventif'] else '#475569'}; margin-top:3px;">70 &le; µku &le; 90</div>
                        </div>
                        <div class="ikbg-status-card {korek_cls}">
                            <div style="font-size:0.8rem; font-weight:800; color:{'#c2410c' if eval_ui['is_korektif'] else '#0f172a'};">[{'X' if eval_ui['is_korektif'] else '-'}] KOREKTIF</div>
                            <div style="font-size:0.72rem; font-weight:700; color:{'#9a3412' if eval_ui['is_korektif'] else '#475569'}; margin-top:3px;">50 &le; µku &lt; 70</div>
                        </div>
                        <div class="ikbg-status-card {rehab_cls}">
                            <div style="font-size:0.8rem; font-weight:800; color:{'#b91c1c' if eval_ui['is_rehabilitatif'] else '#0f172a'};">[{'X' if eval_ui['is_rehabilitatif'] else '-'}] REHABILITATIF</div>
                            <div style="font-size:0.72rem; font-weight:700; color:{'#991b1b' if eval_ui['is_rehabilitatif'] else '#475569'}; margin-top:3px;">µku &lt; 50</div>
                        </div>
                    </div>
                </div>
                """, unsafe_allow_html=True)

        # Langkah-Langkah Perbaikan & Metode Kerja Standar (Format Tabel Standar seperti Formulir IKBG)
        with st.expander("🛠️ Langkah-Langkah Perbaikan & Metode Kerja Standar", expanded=True):
            ket_txt = res.get("keterangan", "")
            penyebab_list = res.get("penyebab", [])
            if ket_txt or penyebab_list:
                c_ket, c_pen = st.columns(2)
                with c_ket:
                    if ket_txt:
                        st.markdown(f"""
                        <div style="background:#f8fbff; border:1px solid #dce7f5; border-radius:12px; padding:12px 16px; height:100%;">
                            <div style="font-size:0.76rem; font-weight:700; color:#1e3a8a; text-transform:uppercase; letter-spacing:0.04em; margin-bottom:5px;">📌 Keterangan Kerusakan</div>
                            <div style="font-size:0.86rem; color:#334155; line-height:1.5;">{ket_txt}</div>
                        </div>
                        """, unsafe_allow_html=True)
                with c_pen:
                    if penyebab_list:
                        pen_html = "".join(f"<li style='margin-bottom:2px;'>{p}</li>" for p in penyebab_list)
                        st.markdown(f"""
                        <div style="background:#fffbeb; border:1px solid #fde68a; border-radius:10px; padding:10px 14px; height:100%;">
                            <div style="font-size:0.78rem; font-weight:800; color:#92400e; text-transform:uppercase; margin-bottom:4px;">🔍 Kemungkinan Penyebab</div>
                            <ol style="font-size:0.84rem; color:#451a03; margin:0 0 0 18px; padding:0; line-height:1.4;">{pen_html}</ol>
                        </div>
                        """, unsafe_allow_html=True)
                st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

            steps_list = res.get("langkah_kerja", [])
            if steps_list:
                df_steps = pd.DataFrame([
                    {
                        "Tahapan": f"Tahap {idx}",
                        "Uraian Prosedur & Metode Kerja Standar": step
                    }
                    for idx, step in enumerate(steps_list, start=1)
                ])
                st.dataframe(df_steps, use_container_width=True, hide_index=True)
            else:
                st.write("Metode kerja mengikuti petunjuk teknis AHSP pekerjaan terkait.")

            st.info(f"💡 **Rekomendasi Pemeliharaan Teknis:** {res.get('rekomendasi')}")

        # Tombol Unduh Formulir Data Kerusakan PDF (Tanpa Excel sesuai Revisi)
        single_record_pdf = PDFReportGenerator.generate_pdf_report(
            [res],
            title_doc="Formulir Data Kerusakan",
            annotated_image_bytes=st.session_state.get("annotated_img_bytes"),
            signer_info=st.session_state.get("signer_info")
        )
        st.download_button(
            label="📄 Unduh Formulir Data Kerusakan & RAB (PDF)",
            data=single_record_pdf,
            file_name=f"Formulir_Data_Kerusakan_ID_{res.get('db_id')}_{res.get('kode_ahsp')}.pdf",
            mime="application/pdf",
            type="primary",
            use_container_width=True
        )

        # Pratinjau PDF Langsung di Layar (In-App PDF Viewer)
        with st.expander("📑 Pratinjau Dokumen PDF Langsung di Layar (In-App PDF Viewer)", expanded=False):
            b64_single_pdf = base64.b64encode(single_record_pdf).decode('utf-8')
            pdf_embed_html = (
                f'<iframe src="data:application/pdf;base64,{b64_single_pdf}#toolbar=1&navpanes=0" '
                f'width="100%" height="600" type="application/pdf" '
                f'style="border: 1px solid #cbd5e1; border-radius: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.05);">'
                f'</iframe>'
            )
            st.markdown(pdf_embed_html, unsafe_allow_html=True)
            st.caption("ℹ️ *Jendela pratinjau PDF resmi standar A4 (Urutan: Dokumentasi Foto -> Formulir Prosentase -> RAB -> Langkah Perbaikan -> TTD 2 Pihak).*")


# ==================================================================================================
# HALAMAN 2: 📜 RIWAYAT INSPEKSI GEDUNG
# ==================================================================================================
elif menu == "📜 Riwayat Inspeksi Gedung":
    st.markdown("""
    <div class="hero-banner">
        <div style="display: flex; align-items: center; gap: 8px; margin-bottom: 10px;">
            <span class="badge-ahsp" style="padding:4px 12px;">MODUL AUDIT & HISTORI</span>
            <div class="live-badge" style="margin-bottom:0;">
                <span class="live-dot"></span> DATABASE TERHUBUNG
            </div>
        </div>
        <div class="hero-title" style="margin-bottom:0 !important;">Log Riwayat Penilaian Kondisi Bangunan Gedung</div>
    </div>
    """, unsafe_allow_html=True)

    records = DatabaseManager.get_all_riwayat()

    if not records:
        st.info("ℹ️ Database riwayat saat ini masih kosong.")
        if st.button("🧪 Muat Data Sampel Inspeksi Gedung", type="primary"):
            DatabaseManager.seed_initial_demo_data()
            st.rerun()
    else:
        # Kalkulasi Indeks Kesehatan Gedung Kumulatif (IKBG Global) & Data Statistik
        kinerja_list = []
        severity_counts = {"Ringan": 0, "Sedang": 0, "Berat": 0}
        elemen_budgets = {}

        for r in records:
            eval_r = compute_condition_assessment(r)
            kinerja_list.append(eval_r["total_kinerja"])
            sev = eval_r["keparahan"]
            if sev in severity_counts:
                severity_counts[sev] += 1
            else:
                severity_counts["Sedang"] += 1

            elem = r.get("elemen_gedung", "Lainnya")
            elemen_budgets[elem] = elemen_budgets.get(elem, 0) + r.get("total_biaya", 0)

        avg_mu_ku = round(sum(kinerja_list) / len(kinerja_list), 1) if kinerja_list else 100.0

        if avg_mu_ku > 90:
            status_gedung_label = "KONDISI BAIK (PEMELIHARAAN RUTIN)"
            status_gedung_badge = "RUTIN"
            card_color = "#16a34a"
            rekomendasi_manajerial = (
                "Komponen struktur dan arsitektur gedung secara umum berfungsi optimal (µ̄ku > 90). "
                "Cukup laksanakan program inspeksi visual berkala dan pembersihan rutin terjadwal sesuai SOP pemeliharaan gedung."
            )
        elif 70 <= avg_mu_ku <= 90:
            status_gedung_label = "KONDISI SEDANG (PEMELIHARAAN PREVENTIF)"
            status_gedung_badge = "PREVENTIF"
            card_color = "#d97706"
            rekomendasi_manajerial = (
                "Ditemukan beberapa indikasi deteriorasi pada komponen non-struktural atau selimut pelindung (70 ≤ µ̄ku ≤ 90). "
                "Direkomendasikan tindakan pemeliharaan pencegahan (preventive maintenance) dan pelapisan protektif segera guna mencegah degradasi struktural."
            )
        elif 50 <= avg_mu_ku < 70:
            status_gedung_label = "KONDISI KURANG BAIK (PEMELIHARAAN KOREKTIF)"
            status_gedung_badge = "KOREKTIF"
            card_color = "#ea580c"
            rekomendasi_manajerial = (
                "Sebagian elemen bangunan mengalami penurunan performa fungsional yang signifikan (50 ≤ µ̄ku < 70). "
                "Diperlukan tindakan perbaikan kuratif terencana dengan prioritas penganggaran pemeliharaan sesuai standar Perwal Semarang No. 55 Tahun 2025 (TA 2026)."
            )
        else:
            status_gedung_label = "KONDISI KRITIS (PEMELIHARAAN REHABILITATIF)"
            status_gedung_badge = "REHABILITATIF"
            card_color = "#dc2626"
            rekomendasi_manajerial = (
                "Terdapat komponen struktural utama yang mengalami kerusakan substansial (µ̄ku < 50). "
                "Memerlukan audit forensik struktur lanjutan dan perbaikan rehabilitatif/perkuatan (retrofitting) segera guna menjamin keselamatan penghuni."
            )

        # -----------------------------------------------------------------------------------------
        # PILIHAN C: KARTU EKSEKUTIF INDEKS KESEHATAN GEDUNG KUMULATIF (IKBG GLOBAL)
        # -----------------------------------------------------------------------------------------
        st.markdown(f"""
        <div class="ikbg-global-card" style="background: linear-gradient(135deg, #1e3a8a 0%, #2563eb 58%, #0284c7 100%); border-radius: 18px; padding: 24px 26px; color: #ffffff !important; box-shadow: 0 14px 32px -10px rgba(37, 99, 235, 0.32); border: 1px solid rgba(255,255,255,0.2); margin-bottom: 24px;">
            <div style="display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 16px;">
                <div style="flex: 1; min-width: 280px;">
                    <div style="display: flex; align-items: center; gap: 8px; margin-bottom: 8px;">
                        <span style="background: rgba(255,255,255,0.15); color: #ffffff !important; padding: 4px 10px; border-radius: 6px; font-size: 0.75rem; font-weight: 700; letter-spacing: 0.5px;">EVALUASI KEANDALAN GLOBAL</span>
                        <span style="background: {card_color}; color: #ffffff !important; padding: 4px 12px; border-radius: 20px; font-size: 0.75rem; font-weight: 800;">{status_gedung_badge}</span>
                    </div>
                    <div style="margin: 0; font-size: 1.35rem; font-weight: 900; color: #ffffff !important; letter-spacing: -0.3px;">Indeks Kesehatan Gedung Kumulatif (IKBG Global)</div>
                    <div style="margin: 6px 0 14px 0; font-size: 0.92rem; color: #e2e8f0 !important; line-height: 1.5;">
                        Status: <b style="color: #ffffff !important; font-weight: 800;">{status_gedung_label}</b> (Berdasarkan evaluasi menyeluruh {len(records)} titik inspeksi sesuai Permen PUPR No. 24/PRT/M/2008).
                    </div>
                    <div style="background: rgba(255,255,255,0.07); border-left: 4px solid {card_color}; border-radius: 6px; padding: 10px 14px; font-size: 0.85rem; color: #f1f5f9 !important; line-height: 1.5;">
                        <b style="color: #ffffff !important;">Rekomendasi Manajerial:</b> {rekomendasi_manajerial}
                    </div>
                </div>
                <div style="text-align: center; background: rgba(255,255,255,0.06); border-radius: 14px; padding: 16px 24px; border: 1px solid rgba(255,255,255,0.1); min-width: 170px;">
                    <div style="font-size: 0.78rem; text-transform: uppercase; color: #cbd5e1 !important; font-weight: 700; letter-spacing: 0.5px;">Rata-rata Skor (µ̄ku)</div>
                    <div style="font-size: 2.6rem; font-weight: 900; color: #ffffff !important; line-height: 1.1; margin: 4px 0;">{avg_mu_ku}</div>
                    <div style="font-size: 0.8rem; color: #cbd5e1 !important; font-weight: 600;">Skala 0 - 100</div>
                    <div style="margin-top: 8px; width: 100%; background: rgba(255,255,255,0.2); height: 6px; border-radius: 3px; overflow: hidden;">
                        <div style="width: {min(100.0, avg_mu_ku)}%; background: {card_color}; height: 100%; border-radius: 3px;"></div>
                    </div>
                </div>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Ringkasan KPI Atas
        total_anggaran = sum(r["total_biaya"] for r in records)
        total_titik = len(records)
        avg_anggaran = total_anggaran / total_titik if total_titik > 0 else 0

        # Cari elemen paling dominan
        df_all = pd.DataFrame(records)
        elemen_dominan = df_all["elemen_gedung"].mode()[0] if not df_all.empty else "-"

        col_kpi1, col_kpi2, col_kpi3, col_kpi4 = st.columns(4)
        with col_kpi1:
            st.markdown(f"""
            <div class="metric-container metric-card-green">
                <div>
                    <div class="metric-label">Total RAB Pemeliharaan</div>
                    <div class="metric-value" style="color:#16a34a;">{format_rupiah(total_anggaran)}</div>
                </div>
            </div>
            """, unsafe_allow_html=True)
        with col_kpi2:
            st.markdown(f"""
            <div class="metric-container metric-card-blue">
                <div>
                    <div class="metric-label">Total Titik Kerusakan</div>
                    <div class="metric-value">{total_titik} Titik</div>
                </div>
            </div>
            """, unsafe_allow_html=True)
        with col_kpi3:
            st.markdown(f"""
            <div class="metric-container metric-card-cyan">
                <div>
                    <div class="metric-label">Rata-rata Biaya / Titik</div>
                    <div class="metric-value">{format_rupiah(avg_anggaran)}</div>
                </div>
            </div>
            """, unsafe_allow_html=True)
        with col_kpi4:
            st.markdown(f"""
            <div class="metric-container metric-card-purple">
                <div>
                    <div class="metric-label">Elemen Dominan Rusak</div>
                    <div class="metric-value" style="font-size:1.05rem; color:#7c3aed;">{elemen_dominan}</div>
                </div>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("---")

        # Fitur Filter Data
        col_f1, col_f2 = st.columns([1, 2])
        with col_f1:
            _struktur_elemen_excluded = {
                "Balok Beton Bertulang",
                "Kolom Struktur Beton",
                "Pelat Lantai / Dak Beton",
                "Pelat Atap / Dak Beton",
            }
            daftar_elemen = ["Semua Elemen"] + sorted(list(set(
                r["elemen_gedung"] for r in records
                if r.get("elemen_gedung") not in _struktur_elemen_excluded
                and "struktur" not in str(r.get("elemen_gedung", "")).lower()
            )))
            selected_filter = st.selectbox("Filter Elemen Gedung:", daftar_elemen)
        with col_f2:
            search_query = st.text_input("Cari kata kunci (gedung, lokasi, surveyor, jenis kerusakan, kode AHSP):", "")

        # Terapkan filter
        filtered_records = records
        if selected_filter != "Semua Elemen":
            filtered_records = [r for r in filtered_records if r["elemen_gedung"] == selected_filter]
        if search_query.strip():
            sq = search_query.lower()
            filtered_records = [
                r for r in filtered_records
                if sq in str(r.get("jenis_kerusakan", "")).lower()
                or sq in str(r.get("kode_ahsp", "")).lower()
                or sq in str(r.get("rekomendasi", "")).lower()
                or sq in str(r.get("elemen_gedung", "")).lower()
                or sq in str(r.get("nama_gedung", "")).lower()
                or sq in str(r.get("lokasi_lantai", "")).lower()
                or sq in str(r.get("surveyor", "")).lower()
            ]

        # Tampilkan Tabel DataFrame
        st.markdown(f"##### Menampilkan {len(filtered_records)} dari {len(records)} Catatan Inspeksi")

        # Format tampilan tabel untuk Streamlit dengan Metadata Lengkap
        table_display = []
        for r in filtered_records:
            eval_row = compute_condition_assessment(r)
            pct_r = float(eval_row["persentase_kerusakan"])
            table_display.append({
                "ID": r["id"],
                "Tanggal & Waktu": str(r["tanggal"]) if r.get("tanggal") else "-",
                "Gedung": r.get("nama_gedung", "Gedung Kuliah Terpadu"),
                "Ruangan": r.get("lokasi_lantai", "Lantai 2 - Ruang 204"),
                "Objek Inspeksi": r.get("objek_inspeksi", r["elemen_gedung"]),
                "Koordinat": r.get("koordinat_lokasi", "-"),
                "Jenis Kerusakan": r["jenis_kerusakan"],
                "Kode AHSP": r["kode_ahsp"],
                "Volume": f"{r['volume']:.2f} {r['satuan']}",
                "Prosentase": f"{pct_r:.2f}%",
                "Keparahan": eval_row["keparahan"],
                "Harga Satuan": format_rupiah(r["harga_satuan"]),
                "Total Biaya": format_rupiah(r["total_biaya"]),
                "Rekomendasi Teknis": r["rekomendasi"]
            })

        df_display = pd.DataFrame(table_display)
        st.dataframe(df_display, use_container_width=True, hide_index=True)

        # Baris Tombol Aksi Ekspor (Hanya PDF sesuai Revisi)
        st.markdown("""
        <div style="background: #ffffff; border: 1px solid #dce7f5; border-radius: 14px; padding: 15px 20px; margin-top: 20px; margin-bottom: 12px; box-shadow: 0 2px 8px rgba(37, 99, 235, 0.04);">
            <div style="font-size: 0.94rem; font-weight: 700; color: #0f2942; display: flex; align-items: center; gap: 8px;">
                <span>📥</span> <span>Opsi Ekspor Laporan Resmi Pemeriksaan:</span>
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Ekspor PDF Resmi ReportLab (Tanpa Excel/CSV)
        pdf_data = PDFReportGenerator.generate_pdf_report(
            filtered_records,
            title_doc="Formulir Data Kerusakan",
            signer_info=st.session_state.get("signer_info")
        )
        st.download_button(
            label="📄 Ekspor Formulir Data Kerusakan (PDF)",
            data=pdf_data,
            file_name=f"Formulir_Data_Kerusakan_{device_now_naive().strftime('%Y%m%d_%H%M')}.pdf",
            mime="application/pdf",
            type="primary",
            use_container_width=True
        )

        st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)
        col_mgt1, col_mgt2 = st.columns([2.2, 1.0])

        with col_mgt1:
            col_id_del, col_btn_del = st.columns([2, 1])
            with col_id_del:
                delete_id = st.number_input("Hapus ID:", min_value=1, step=1, label_visibility="collapsed", placeholder="Ketik ID...")
            with col_btn_del:
                if st.button("🗑️ Hapus ID", use_container_width=True):
                    if DatabaseManager.delete_riwayat(delete_id):
                        st.success(f"Catatan ID #{delete_id} berhasil dihapus.")
                        st.rerun()
                    else:
                        st.error(f"ID #{delete_id} tidak ditemukan.")

        with col_mgt2:
            # Kosongkan Database dengan Pengamanan Dua Langkah (Two-Step Safety Popover)
            with st.popover("⚠️ Reset Database", use_container_width=True):
                st.markdown("<b style='color:#dc2626; font-size:0.9rem;'>⚠️ Peringatan Keamanan Data</b>", unsafe_allow_html=True)
                st.markdown("<p style='font-size:0.82rem; color:#1e293b; line-height:1.4;'>Tindakan ini akan mengosongkan <b>seluruh riwayat inspeksi gedung & RAB</b> secara permanen dari database SQLite.</p>", unsafe_allow_html=True)
                confirm_txt = st.text_input("Ketik kata **HAPUS** untuk verifikasi:", value="", placeholder="HAPUS", key="input_confirm_reset")
                if st.button("🔴 Konfirmasi Hapus Seluruh Data", type="primary", use_container_width=True, key="btn_confirm_reset"):
                    if confirm_txt.strip().upper() == "HAPUS":
                        DatabaseManager.clear_all()
                        st.success("Seluruh riwayat berhasil dikosongkan.")
                        st.rerun()
                    else:
                        st.error("Kata kunci verifikasi salah. Penghapusan dibatalkan demi keamanan data.")


# ==================================================================================================
# 7. FOOTER APLIKASI WEB
# ==================================================================================================
st.markdown("""
<div style="text-align: center; margin-top: 48px; padding: 22px 0; border-top: 1px solid #dce7f5; font-size: 0.84rem; color: #64748b; font-weight: 500;">
    <b style="color: #0f2942; font-weight: 700;">SIPEKA (Sistem Deteksi Kerusakan Gedung)</b><br>
    Manajemen Pemeliharaan &amp; Perawatan Bangunan Gedung | Standar Acuan: <span style="color: #1e3a8a; font-weight: 600;">AHSP Jateng 2025 (SE 73/SE/Dk/2023) &amp; Perwal Semarang No. 55/2025 (TA 2026)</span>
</div>
""", unsafe_allow_html=True)
