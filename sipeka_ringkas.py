"""
SIPEKA (Sistem Deteksi Kerusakan Gedung) - Kode Program Ringkas
Streamlit + YOLOv8 + SQLite + ReportLab | Harga: AHSP Jateng 2025 & Perwal Semarang No. 55/2025
Jalankan: streamlit run sipeka_ringkas.py
"""
import io, os, sqlite3
from datetime import datetime
import pandas as pd
import streamlit as st
from PIL import Image, ImageDraw
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

st.set_page_config(page_title="SIPEKA (Sistem Deteksi Kerusakan Gedung)", page_icon="🏢", layout="wide")

# ============================== 1. BASIS DATA HARGA ==============================
# Upah resmi (Rp/OH): Perwal Semarang No. 55 Tahun 2025
UPAH = {"Pekerja": 145000, "Tukang": 160000, "Kepala Tukang": 170000, "Mandor": 170000}
OVERHEAD = 0.10   # Biaya Umum & Keuntungan 10% (AHSP 2025)

# Harga Satuan Pekerjaan (HSP) per kode analisa, Rp (sudah termasuk overhead 10%)
HSP = {
    "A.1": 160088.50,
    "A.2": 183757.86,
    "A.3": 292141.19,
    "A.4": 26339.50,
    "B.1": 61020.36,
    "B.2": 14581.16,
    "B.3": 177321.65,
    "B.4": 25800.50,
    "B.5": 128907.90,
    "B.6": 66141.90,
    "C.1": 52077.85,
    "C.2": 85598.70,
    "C.3": 56992.10,
    "C.4": 66141.90,
    "D.1": 26405.50,
    "D.2": 26339.50,
    "D.3": 32477.50,
    "D.4": 14814.80,
    "D.5": 35240.70,
    "D.6": 87907.60,
    "D.7": 39752.35,
    "E.1": 139205.77,
    "E.2": 45040.93,
    "E.3": 20411.60,
    "E.4": 26035.68,
    "E.5": 25763.65,
    "F.1": 132029.04,
    "F.2": 20411.60,
    "F.3": 26035.68,
    "F.4": 25763.65,
    "G.1": 26339.50,
    "G.2": 1241934.32,
    "G.3": 379447.64,
    "G.4": 174421.50,
    "G.5": 192808.84,
    "G.6": 26405.50,
    "G.7": 27918.00,
    "G.8": 26427.50,
    "G.9": 28429.50,
    "H.1": 186686.50,
    "H.2": 28077.50,
}

# RAB: (elemen, jenis kerusakan, satuan, kode HSP penyusun). Harga satuan = jumlah HSP kode penyusun
RAB = [
    ("Dinding dan Partisi", "Retak rambut pada dinding", "m2", ["D.1", "D.2", "C.4", "D.5"]),
    ("Dinding dan Partisi", "Lapisan dinding rusak", "m2", ["C.1", "C.2", "C.3", "D.5"]),
    ("Dinding dan Partisi", "Pengelupasan cat", "m2", ["D.1", "D.2", "D.5"]),
    ("Dinding dan Partisi", "Cat menggelembung", "m2", ["D.1", "D.2", "D.5"]),
    ("Dinding dan Partisi", "Dinding lembap dan berjamur", "m2", ["D.1", "D.2", "D.5"]),
    ("Dinding dan Partisi", "Keramik dinding pecah atau lepas", "m2", ["F.2", "F.1"]),
    ("Dinding dan Partisi", "Nat keramik dinding rusak", "m2", ["E.5"]),
    ("Plafon", "Plafon kotor dan berjamur", "m2", ["B.4", "D.7"]),
    ("Plafon", "Plafon retak", "m2", ["B.4", "B.6"]),
    ("Plafon", "Plafon berlubang", "m2", ["B.5", "B.1"]),
    ("Plafon", "Cat plafon mengelupas", "m2", ["B.4", "D.7"]),
    ("Plafon", "Rangka plafon berkarat", "m2", ["D.3", "D.6"]),
    ("Plafon", "Lis plafon lepas atau rusak", "m'", ["B.4", "B.2"]),
    ("Pintu dan Jendela", "Pintu dan jendela kotor", "buah", ["G.1", "D.4"]),
    ("Pintu dan Jendela", "Kusen kayu mengalami pelapukan", "m'", ["G.5"]),
    ("Pintu dan Jendela", "Kusen atau rangka besi berkarat", "m2", ["D.3", "D.6"]),
    ("Pintu dan Jendela", "Kaca jendela retak atau pecah", "m2", ["H.2", "H.1"]),
    ("Pintu dan Jendela", "Sealant kaca rusak atau terlepas", "m'", ["G.6", "G.7"]),
    ("Pintu dan Jendela", "Cat kusen mengelupas", "m2", ["D.1", "D.4"]),
    ("Pintu dan Jendela", "Karet jendela rusak", "m'", ["G.8", "G.9"]),
    ("Lantai", "Keramik lantai pecah", "m2", ["E.3", "E.1"]),
    ("Lantai", "Keramik lantai retak", "m2", ["E.3", "E.1"]),
    ("Lantai", "Lantai kotor atau berjamur", "m2", ["E.4"]),
    ("Lantai", "Lantai mengalami popping (terangkat)", "m2", ["E.3", "E.1"]),
    ("Lantai", "Permukaan keramik gumpil", "m2", ["E.3", "E.1"]),
    ("Lantai", "Nat keramik rusak atau terkelupas", "m2", ["E.5"]),
    ("Lantai", "Keramik lantai lepas", "m2", ["E.1"]),
    ("Lantai", "Lantai mengalami rembesan atau lembap", "m2", ["E.3", "E.4", "E.1"]),
    ("Lantai", "Plint lantai pecah atau lepas", "m'", ["E.3", "E.2"]),
    ("Lantai", "Lapisan finishing lantai terkelupas", "m2", ["D.1", "D.2", "D.5"]),
    ("Atap", "Atap mengalami kebocoran", "m2", ["A.1"]),
    ("Atap", "Genteng pecah atau retak", "m2", ["A.1"]),
    ("Atap", "Penutup atap berkarat", "m2", ["D.3", "D.6"]),
    ("Atap", "Atap kotor dan berjamur", "m2", ["A.4"]),
    ("Atap", "Nok atau bubungan atap rusak", "m'", ["A.2"]),
    ("Atap", "Talang air atap bocor", "m'", ["A.3"]),
    ("Atap", "Rangka atap mengalami korosi", "m2", ["D.3", "D.6"]),
]
HARGA = {r[1]: round(sum(HSP[c] for c in r[3]), 2) for r in RAB}
DATA = {r[1]: r for r in RAB}

# ============================== 2. DATABASE RIWAYAT (SQLITE) ==============================
def db():
    conn = sqlite3.connect("riwayat_sipeka.db")
    conn.execute("""CREATE TABLE IF NOT EXISTS riwayat (
        id INTEGER PRIMARY KEY AUTOINCREMENT, tanggal TEXT, gedung TEXT, lantai TEXT,
        elemen TEXT, kerusakan TEXT, volume REAL, satuan TEXT, harga_satuan REAL,
        total_biaya REAL, persen REAL, keparahan TEXT)""")
    return conn

# ============================== 3. DETEKSI AI (YOLOv8) ==============================
@st.cache_resource
def load_model(path="weights/best.pt"):
    from ultralytics import YOLO
    return YOLO(path)

def deteksi(img):
    """Mengembalikan (label, confidence %, kotak) dari YOLOv8; None jika model/objek tidak ada."""
    if not os.path.exists("weights/best.pt"):
        return None
    hasil = load_model()(img, conf=0.15, verbose=False)[0]
    if len(hasil.boxes) == 0:
        return None
    b = max(hasil.boxes, key=lambda x: float(x.conf[0]))
    return hasil.names[int(b.cls[0])], float(b.conf[0]) * 100, b.xyxy[0].tolist()

def anotasi(img, kotak):
    img = img.copy()
    if kotak:
        ImageDraw.Draw(img).rectangle(kotak, outline="red", width=4)
    return img

# ============================== 4. PERHITUNGAN ==============================
def prosentase_kerusakan(volume, luas_total):
    return min(100.0, round(volume / luas_total * 100, 2))          # kerusakan / total komponen

def keparahan(persen):
    return "Ringan" if persen <= 15 else "Sedang" if persen <= 45 else "Berat"

def penilaian_kondisi(persen, bobot_fisik=0.75, bobot_fungsi=0.55):
    fisik = max(5, 100 - persen * bobot_fisik)
    fungsi = max(10, 100 - persen * bobot_fungsi)
    nilai = 0.5 * fisik + 0.5 * fungsi                              # bobot fisik 50% + fungsi 50%
    status = "Baik" if nilai >= 79.5 else "Cukup" if nilai >= 49.5 else "Rusak"
    return round(fisik, 1), round(fungsi, 1), round(nilai, 1), status

def rab(kerusakan, volume):
    return round(volume * HARGA[kerusakan])                         # RAB = volume x HSP

# ============================== 5. LAPORAN PDF ==============================
def buat_pdf(d):
    buf = io.BytesIO()
    st_ = getSampleStyleSheet()
    isi = [Paragraph("LAPORAN INSPEKSI KERUSAKAN GEDUNG - SIPEKA", st_["Title"]),
           Paragraph(f"Gedung: {d['gedung']} | Lokasi: {d['lantai']} | Tanggal: {d['tanggal']}", st_["Normal"]),
           Spacer(1, 10)]
    tabel = [["Komponen", "Hasil"],
             ["Elemen / Kerusakan", f"{d['elemen']} - {d['kerusakan']}"],
             ["Volume", f"{d['volume']} {d['satuan']} dari {d['luas']} (kerusakan {d['persen']}%)"],
             ["Tingkat Keparahan", d["keparahan"]],
             ["Penilaian Kondisi (IKBG)", f"{d['nilai']} - {d['status']}"],
             ["Kode HSP Penyusun", " + ".join(DATA[d["kerusakan"]][3])],
             ["Harga Satuan", f"Rp {d['harga']:,.2f}"],
             ["Total Estimasi RAB", f"Rp {d['total']:,.0f}"]]
    t = Table(tabel, colWidths=[160, 330])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.lightblue)]))
    isi.append(t)
    SimpleDocTemplate(buf, pagesize=A4).build(isi)
    return buf.getvalue()

# ============================== 6. ANTARMUKA STREAMLIT ==============================
menu = st.sidebar.radio("Navigasi Modul:", ["📊 Dashboard Utama & Input Data", "📜 Riwayat Inspeksi Gedung"])

if menu.startswith("📊"):
    st.title("🏢 SIPEKA (Sistem Deteksi Kerusakan Gedung)")
    c1, c2 = st.columns(2)
    gedung = c1.text_input("Nama Gedung", "Gedung Kuliah Terpadu")
    lantai = c2.text_input("Lokasi / Lantai", "Lantai 1 - Ruang 103")
    elemen = c1.selectbox("Elemen Gedung", sorted({r[0] for r in RAB}))
    kerusakan = c2.selectbox("Jenis Kerusakan", [r[1] for r in RAB if r[0] == elemen])
    foto = st.file_uploader("Unggah Foto Kerusakan", type=["jpg", "jpeg", "png"])
    satuan = DATA[kerusakan][2]
    v1, v2 = st.columns(2)
    volume = v1.number_input(f"Volume Kerusakan ({satuan})", min_value=0.01, value=1.0)
    luas = v2.number_input(f"Total Komponen di Ruangan ({satuan})", min_value=0.1, value=20.0)

    if st.button("🔍 Analisis Kerusakan"):
        kotak, conf = None, None
        if foto:
            img = Image.open(foto).convert("RGB")
            hasil = deteksi(img)
            if hasil:
                label, conf, kotak = hasil
            st.image(anotasi(img, kotak), caption="Hasil Deteksi AI" + (f" ({conf:.1f}%)" if conf else ""))
        persen = prosentase_kerusakan(volume, luas)
        pk = keparahan(persen)
        fisik, fungsi, nilai, status = penilaian_kondisi(persen)
        harga, total = HARGA[kerusakan], rab(kerusakan, volume)

        m = st.columns(4)
        m[0].metric("Prosentase Kerusakan", f"{persen:.2f}%")
        m[1].metric("Tingkat Keparahan", pk)
        m[2].metric("Kondisi (IKBG)", f"{nilai} ({status})")
        m[3].metric("Estimasi RAB", f"Rp {total:,.0f}")
        st.table(pd.DataFrame({"Kode HSP": DATA[kerusakan][3],
                                "HSP (Rp)": [f"{HSP[c]:,.2f}" for c in DATA[kerusakan][3]]}))

        d = dict(tanggal=datetime.now().strftime("%Y-%m-%d %H:%M"), gedung=gedung, lantai=lantai,
                 elemen=elemen, kerusakan=kerusakan, volume=volume, satuan=satuan, luas=luas,
                 harga=harga, total=total, persen=persen, keparahan=pk, nilai=nilai, status=status)
        with db() as conn:
            conn.execute("INSERT INTO riwayat (tanggal,gedung,lantai,elemen,kerusakan,volume,satuan,"
                         "harga_satuan,total_biaya,persen,keparahan) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                         (d["tanggal"], gedung, lantai, elemen, kerusakan, volume, satuan,
                          harga, total, persen, pk))
        st.download_button("📄 Unduh Laporan PDF", buat_pdf(d), "Laporan_SIPEKA.pdf", "application/pdf")
else:
    st.title("📜 Riwayat Inspeksi Gedung")
    df = pd.read_sql("SELECT * FROM riwayat ORDER BY id DESC", db())
    st.dataframe(df, width="stretch", hide_index=True)
    st.metric("Total Estimasi Anggaran", f"Rp {df['total_biaya'].sum():,.0f}")

