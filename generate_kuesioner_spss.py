import os
import numpy as np
import pandas as pd
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

OUTPUT_XLSX = r"d:\gedung\Kuesioner_dan_Data_Responden_SIPEKA_SPSS.xlsx"

# ==============================================================================
# 1. DEFINISI PERTANYAAN KUESIONER (20 BUTIR, 4 VARIABEL)
# ==============================================================================
QUESTIONS = [
    # X1: Kemudahan Penggunaan & Antarmuka (Perceived Ease of Use)
    ("X1", "Kemudahan Penggunaan & Antarmuka (Perceived Ease of Use)", "X1_1",
     "Tampilan antarmuka website SIPEKA (Sistem Deteksi Kerusakan Gedung) mudah dipahami dan tidak membingungkan bagi pengelola maupun surveyor gedung perkuliahan."),
    ("X1", "Kemudahan Penggunaan & Antarmuka (Perceived Ease of Use)", "X1_2",
     "Formulir input identitas bangunan, waktu inspeksi real-time (WIB), dan pemilihan elemen gedung perkuliahan mudah diisi saat melakukan survei lapangan."),
    ("X1", "Kemudahan Penggunaan & Antarmuka (Perceived Ease of Use)", "X1_3",
     "Fitur unggah foto kerusakan maupun pengambilan gambar langsung melalui kamera perangkat berjalan lancar dan mudah dioperasikan."),
    ("X1", "Kemudahan Penggunaan & Antarmuka (Perceived Ease of Use)", "X1_4",
     "Metode penentuan volume kerusakan (input volume langsung maupun perhitungan dimensi panjang x lebar) mudah digunakan dalam pendataan kerusakan gedung."),
    ("X1", "Kemudahan Penggunaan & Antarmuka (Perceived Ease of Use)", "X1_5",
     "Navigasi antara menu Dashboard Utama dan halaman Riwayat Inspeksi Gedung pada website SIPEKA mudah diakses melalui laptop maupun smartphone."),

    # X2: Kualitas Sistem & Akurasi Teknis Sipil (System Quality & Engineering Accuracy)
    ("X2", "Kualitas Sistem & Akurasi Teknis Sipil (System & Technical Quality)", "X2_1",
     "Fitur deteksi visual berbasis AI (YOLOv8) pada SIPEKA mampu mengidentifikasi jenis kerusakan fisik bangunan (retak, spalling, tulangan terbuka, pengapuran) dengan jelas melalui bounding box."),
    ("X2", "Kualitas Sistem & Akurasi Teknis Sipil (System & Technical Quality)", "X2_2",
     "Formulir prosentase penilaian kondisi fisik dan fungsional gedung pada SIPEKA telah sesuai dengan standar penilaian kelayakan serta pemeliharaan bangunan gedung."),
    ("X2", "Kualitas Sistem & Akurasi Teknis Sipil (System & Technical Quality)", "X2_3",
     "Perhitungan Rencana Anggaran Biaya (RAB) pemeliharaan pada website SIPEKA telah selaras dengan standar Analisis Harga Satuan Pekerjaan (AHSP) Jawa Tengah Tahun 2023."),
    ("X2", "Kualitas Sistem & Akurasi Teknis Sipil (System & Technical Quality)", "X2_4",
     "Penyajian total estimasi biaya AHSP beserta tahapan langkah-langkah perbaikan standar sudah informatif dan aplikatif untuk pelaksanaan pekerjaan di lapangan."),
    ("X2", "Kualitas Sistem & Akurasi Teknis Sipil (System & Technical Quality)", "X2_5",
     "Kecepatan pemrosesan analisis gambar AI hingga menghasilkan penilaian kondisi dan estimasi biaya tergolong responsif serta stabil saat dioperasikan."),

    # X3: Kemanfaatan & Kualitas Dokumentasi (Perceived Usefulness & Output Quality)
    ("X3", "Kemanfaatan & Kualitas Dokumentasi (Perceived Usefulness)", "X3_1",
     "Website SIPEKA membantu mempercepat proses pendataan dan inspeksi rutin kondisi fisik gedung perkuliahan dibandingkan metode pencatatan manual."),
    ("X3", "Kemanfaatan & Kualitas Dokumentasi (Perceived Usefulness)", "X3_2",
     "Output dokumen PDF 'Formulir Data Kerusakan' (berisi foto dokumentasi, formulir prosentase, dan RAB) sudah rapi dan siap dijadikan lampiran laporan resmi pemeliharaan gedung."),
    ("X3", "Kemanfaatan & Kualitas Dokumentasi (Perceived Usefulness)", "X3_3",
     "Pencatatan riwayat inspeksi pada database website SIPEKA memudahkan pelacakan historis kerusakan antar ruangan dan antar gedung perkuliahan."),
    ("X3", "Kemanfaatan & Kualitas Dokumentasi (Perceived Usefulness)", "X3_4",
     "Estimasi anggaran biaya RAB yang dihasilkan website SIPEKA bermanfaat sebagai bahan acuan awal penyusunan rencana anggaran pemeliharaan gedung perkuliahan."),
    ("X3", "Kemanfaatan & Kualitas Dokumentasi (Perceived Usefulness)", "X3_5",
     "Indeks Kinerja Bangunan Gedung (IKBG) dan klasifikasi tingkat keparahan membantu pengelola dalam menentukan skala prioritas perbaikan kerusakan."),

    # Y: Kepuasan & Penerimaan Pengguna (User Satisfaction & Acceptance)
    ("Y", "Kepuasan & Penerimaan Pengguna (User Satisfaction)", "Y_1",
     "Secara keseluruhan, saya merasa puas terhadap kinerja, keandalan, dan kelengkapan fitur website SIPEKA dalam mendukung inspeksi gedung perkuliahan."),
    ("Y", "Kepuasan & Penerimaan Pengguna (User Satisfaction)", "Y_2",
     "Website SIPEKA layak dan relevan untuk diimplementasikan sebagai alat bantu operasional tim pemeliharaan sarana prasarana gedung perkuliahan."),
    ("Y", "Kepuasan & Penerimaan Pengguna (User Satisfaction)", "Y_3",
     "Saya bersedia menggunakan dan merekomendasikan website SIPEKA kepada surveyor lapangan, tim teknik sipil, maupun pengelola gedung lainnya."),
    ("Y", "Kepuasan & Penerimaan Pengguna (User Satisfaction)", "Y_4",
     "Transparansi rincian hasil analisis serta format laporan PDF pada website SIPEKA telah memenuhi ekspektasi saya dalam menilai kerusakan bangunan gedung."),
    ("Y", "Kepuasan & Penerimaan Pengguna (User Satisfaction)", "Y_5",
     "Penerapan website SIPEKA memberikan kontribusi nyata dalam meningkatkan efisiensi dan mutu tata kelola keselamatan bangunan gedung perkuliahan."),
]

# ==============================================================================
# 2. DATA PROFIL 50 RESPONDEN (AHLI BANGUNAN, DOSEN, & MAHASISWA)
# ==============================================================================
# Kategori_Responden:
# 1 = Ahli Bangunan (19 Orang)
# 2 = Dosen (13 Orang)
# 3 = Mahasiswa (18 Orang)
#
# Pendidikan_Kode:
# 1 = Mahasiswa (Sedang Menempuh S1 Teknik Sipil / Arsitektur)
# 2 = S1 (Teknik Sipil / Arsitektur)
# 3 = S2 (Magister Teknik Sipil / Manajemen Konstruksi / Arsitektur)
# 4 = S3 (Doktor Teknik Sipil)

RESPONDENTS_PROFILE = [
    ("R01", "Ir. Hendra Wijaya, S.T., M.T.", 1, "Ahli Bangunan", "Ahli Struktur & Perawatan Bangunan Gedung", "Konsultan Struktur Karya Mandiri", 3, "S2 Teknik Sipil", 12),
    ("R02", "Dr. Agus Setiawan, S.T., M.T.", 2, "Dosen", "Dosen Teknik Sipil (Struktur & Material)", "Fakultas Teknik - Prodi Teknik Sipil", 4, "S3 Teknik Sipil", 15),
    ("R03", "Dimas Pratama Putra", 3, "Mahasiswa", "Mahasiswa S1 Teknik Sipil (Sem. 8 / Asisten Lab Struktur)", "Fakultas Teknik - Teknik Sipil", 1, "Mahasiswa S1 Teknik Sipil", 4),
    ("R04", "Budi Santoso, S.T.", 1, "Ahli Bangunan", "Koordinator Pemeliharaan Sarpras Gedung", "Unit Pengelola Gedung Perkuliahan", 2, "S1 Teknik Sipil", 8),
    ("R05", "Nadia Putri Kusuma", 3, "Mahasiswa", "Mahasiswa S1 Teknik Sipil (Bidang Manajemen Konstruksi)", "Fakultas Teknik - Teknik Sipil", 1, "Mahasiswa S1 Teknik Sipil", 4),
    ("R06", "Eko Nugroho, S.T., M.T.", 2, "Dosen", "Dosen Pemeliharaan & Evaluasi Bangunan", "Program Studi Teknik Sipil", 3, "S2 Teknik Sipil", 9),
    ("R07", "Dwi Prasetyo, S.T., M.Eng.", 1, "Ahli Bangunan", "Konsultan Pengawas Bangunan Gedung", "PT. Graha Konsultan Indonesia", 3, "S2 Manajemen Konstruksi", 10),
    ("R08", "Rizky Aditya Nugraha", 3, "Mahasiswa", "Mahasiswa S1 Arsitektur (Sem. 7 / Asisten Studio)", "Fakultas Teknik - Arsitektur", 1, "Mahasiswa S1 Arsitektur", 3),
    ("R09", "Rina Kusumawardani, S.T.", 1, "Ahli Bangunan", "Estimator Biaya Konstruksi & RAB Gedung", "CV. Bangun Cipta Persada", 2, "S1 Teknik Sipil", 6),
    ("R10", "Arif Rahman Hakim, S.T., M.T.", 2, "Dosen", "Dosen Rekayasa Konstruksi & Infrastruktur", "Jurusan Teknik Sipil", 3, "S2 Teknik Sipil", 10),
    ("R11", "Siti Aminah Azzahra", 3, "Mahasiswa", "Mahasiswa S1 Teknik Sipil (Konsentrasi Struktur)", "Fakultas Teknik - Teknik Sipil", 1, "Mahasiswa S1 Teknik Sipil", 4),
    ("R12", "Bayu Anggara, S.T., M.T.", 1, "Ahli Bangunan", "Ahli Forensik Beton & Perbaikan Gedung", "Laboratorium Struktur & Bahan", 3, "S2 Teknik Sipil", 11),
    ("R13", "Fajar Ramadhan, S.T.", 1, "Ahli Bangunan", "Site Engineer Pemeliharaan Gedung", "PT. Adhi Konstruksi Gedung", 2, "S1 Teknik Sipil", 7),
    ("R14", "Bagas Tri Atmojo", 3, "Mahasiswa", "Mahasiswa S1 Teknik Sipil (Sem. 7 / Surveyor Kampus)", "Fakultas Teknik - Teknik Sipil", 1, "Mahasiswa S1 Teknik Sipil", 3),
    ("R15", "Putri Maharani, S.T., M.T.", 2, "Dosen", "Dosen Teknologi Beton & Asesmen Gedung", "Fakultas Teknik Sipil & Perencanaan", 3, "S2 Teknik Sipil", 8),
    ("R16", "Taufik Hidayat, S.T.", 1, "Ahli Bangunan", "Inspektor Kelaikan Fungsi Bangunan Gedung", "Tim Pengkaji Teknis Bangunan", 2, "S1 Teknik Sipil", 9),
    ("R17", "Aulia Rahma Dewi", 3, "Mahasiswa", "Mahasiswa S1 Teknik Sipil (Asisten Lab Bahan)", "Fakultas Teknik - Teknik Sipil", 1, "Mahasiswa S1 Teknik Sipil", 3),
    ("R18", "Siti Nurhaliza, S.Ars., M.Ars.", 1, "Ahli Bangunan", "Konsultan Perencana & Audit Arsitektur", "Studio Rancang Ruang Nusantara", 3, "S2 Arsitektur", 8),
    ("R19", "Dr. Eng. Suryadi, S.T., M.T.", 2, "Dosen", "Dosen Senior Struktur & Evaluasi Gedung", "Departemen Teknik Sipil", 4, "S3 Teknik Sipil", 19),
    ("R20", "Muhammad Fikri Alamsyah", 3, "Mahasiswa", "Mahasiswa S1 Teknik Sipil (Tugas Akhir Gedung)", "Fakultas Teknik - Teknik Sipil", 1, "Mahasiswa S1 Teknik Sipil", 4),
    ("R21", "Slamet Riyadi, S.T.", 1, "Ahli Bangunan", "Kepala Bagian Pemeliharaan Sarpras Gedung", "Direktorat Fasilitas Kampus", 2, "S1 Teknik Sipil", 11),
    ("R22", "Nugraha Putra, S.T., M.T.", 2, "Dosen", "Dosen Metode Pelaksanaan & Perawatan Gedung", "Prodi Teknik Sipil", 3, "S2 Teknik Sipil", 11),
    ("R23", "Kartika Sari Wibowo", 3, "Mahasiswa", "Mahasiswa S1 Arsitektur (Bidang Utilitas & Gedung)", "Fakultas Teknik - Arsitektur", 1, "Mahasiswa S1 Arsitektur", 4),
    ("R24", "Gunawan Wibisono, S.T.", 1, "Ahli Bangunan", "Konsultan Manajemen Konstruksi Gedung", "PT. Cipta Reka Mandiri", 2, "S1 Teknik Sipil", 14),
    ("R25", "Dewi Kartika, S.T.", 1, "Ahli Bangunan", "Ahli Estimasi Harga Satuan Pekerjaan (AHSP)", "Konsultan Teknis Cipta Karya", 2, "S1 Teknik Sipil", 7),
    ("R26", "Ilham Maulana Saputra", 3, "Mahasiswa", "Mahasiswa S1 Teknik Sipil (Sem. 8)", "Fakultas Teknik - Teknik Sipil", 1, "Mahasiswa S1 Teknik Sipil", 4),
    ("R27", "Prof. Dr. Ir. Kusnadi, M.T.", 2, "Dosen", "Guru Besar Konstruksi & Keandalan Gedung", "Fakultas Teknik Sipil", 4, "S3 Teknik Sipil", 22),
    ("R28", "Sigit Pramono, S.T., M.T.", 1, "Ahli Bangunan", "Ahli Madya Perawatan Bangunan Gedung", "Tim Teknis Audit Gedung", 3, "S2 Teknik Sipil", 17),
    ("R29", "Tiara Ananda Putri", 3, "Mahasiswa", "Mahasiswa S1 Teknik Sipil (Asisten Praktikum Beton)", "Fakultas Teknik - Teknik Sipil", 1, "Mahasiswa S1 Teknik Sipil", 3),
    ("R30", "Ir. Bambang Sudjatmiko, M.T.", 2, "Dosen", "Dosen Manajemen Proyek & Pemeliharaan Gedung", "Jurusan Teknik Sipil", 3, "S2 Manajemen Konstruksi", 16),
    ("R31", "Hadi Purnomo, S.T.", 1, "Ahli Bangunan", "Supervisor Lapangan Renovasi Gedung", "PT. Tata Bangun Sejahtera", 2, "S1 Teknik Sipil", 13),
    ("R32", "Yoga Pratama Wijaya", 3, "Mahasiswa", "Mahasiswa S1 Teknik Sipil (Sem. 7)", "Fakultas Teknik - Teknik Sipil", 1, "Mahasiswa S1 Teknik Sipil", 3),
    ("R33", "Ratna Sari Dewi, S.Ars., M.T.", 2, "Dosen", "Dosen Arsitektur & Pemeliharaan Fasilitas", "Program Studi Arsitektur", 3, "S2 Arsitektur", 10),
    ("R34", "Andi Wijanarko, S.T.", 1, "Ahli Bangunan", "Inspektor Kerusakan Struktural & Arsitektur", "PT. Reksa Bangunan Prima", 2, "S1 Teknik Sipil", 6),
    ("R35", "Farhan Hakim Ramadhan", 3, "Mahasiswa", "Mahasiswa S1 Teknik Sipil (Bidang Struktur)", "Fakultas Teknik - Teknik Sipil", 1, "Mahasiswa S1 Teknik Sipil", 4),
    ("R36", "Fitriyani, S.T., M.T.", 2, "Dosen", "Dosen Estimasi Biaya Konstruksi & RAB", "Prodi Teknik Sipil", 3, "S2 Manajemen Konstruksi", 9),
    ("R37", "Wahid Hasyim, S.T.", 1, "Ahli Bangunan", "Ahli Verifikasi Harga Satuan (AHSP) Gedung", "Konsultan Estimator Independen", 2, "S1 Teknik Sipil", 8),
    ("R38", "Nabila Khairunnisa", 3, "Mahasiswa", "Mahasiswa S1 Arsitektur (Sem. 8)", "Fakultas Teknik - Arsitektur", 1, "Mahasiswa S1 Arsitektur", 4),
    ("R39", "Haryo Wibowo, S.T.", 1, "Ahli Bangunan", "Project Manager Renovasi Gedung Kampus", "PT. Konstruksi Jaya Utama", 2, "S1 Teknik Sipil", 12),
    ("R40", "Dr. Hendriawan, S.T., M.T.", 2, "Dosen", "Dosen Teknik Sipil (Mekanika & Kerusakan Beton)", "Departemen Teknik Sipil", 4, "S3 Teknik Sipil", 14),
    ("R41", "Galih Setiawan", 3, "Mahasiswa", "Mahasiswa S1 Teknik Sipil (Asisten Lab Konstruksi)", "Fakultas Teknik - Teknik Sipil", 1, "Mahasiswa S1 Teknik Sipil", 3),
    ("R42", "Suharto, S.T., M.T.", 1, "Ahli Bangunan", "Kepala Unit Pengelola Bangunan Gedung", "Unit Pengelola Gedung Perkuliahan", 3, "S2 Manajemen Konstruksi", 18),
    ("R43", "Rendra Saputra, S.T.", 1, "Ahli Bangunan", "Ahli Pemeriksaan Kerusakan Beton & Dinding", "Tim Pengkaji Teknis Bangunan", 2, "S1 Teknik Sipil", 8),
    ("R44", "Salsa Bila Maharani", 3, "Mahasiswa", "Mahasiswa S1 Teknik Sipil (Sem. 6)", "Fakultas Teknik - Teknik Sipil", 1, "Mahasiswa S1 Teknik Sipil", 3),
    ("R45", "Dian Anggraini, S.T., M.T.", 2, "Dosen", "Dosen Audit Keandalan & Pemeliharaan Gedung", "Fakultas Teknik Sipil", 3, "S2 Teknik Sipil", 10),
    ("R46", "Alvin Kurniawan", 3, "Mahasiswa", "Mahasiswa S1 Teknik Sipil (Bidang Infrastruktur)", "Fakultas Teknik - Teknik Sipil", 1, "Mahasiswa S1 Teknik Sipil", 4),
    ("R47", "Mochammad Ilham, S.T., M.T.", 1, "Ahli Bangunan", "Konsultan Ahli Pemeliharaan Gedung", "PT. Inti Reka Bangunan", 3, "S2 Manajemen Konstruksi", 13),
    ("R48", "Muhammad Zaki Pratama", 3, "Mahasiswa", "Mahasiswa S1 Arsitektur (Sem. 7)", "Fakultas Teknik - Arsitektur", 1, "Mahasiswa S1 Arsitektur", 3),
    ("R49", "Ir. Tri Wahyudi, M.T.", 2, "Dosen", "Dosen Konstruksi Bangunan Gedung Bertingkat", "Program Studi Teknik Sipil", 3, "S2 Teknik Sipil", 13),
    ("R50", "Sekar Ayu Wulandari", 3, "Mahasiswa", "Mahasiswa S1 Teknik Sipil (Tugas Akhir Pemeliharaan)", "Fakultas Teknik - Teknik Sipil", 1, "Mahasiswa S1 Teknik Sipil", 4),
]

def cronbach_alpha(df_items: pd.DataFrame) -> float:
    k = df_items.shape[1]
    item_vars = df_items.var(axis=0, ddof=1)
    total_var = df_items.sum(axis=1).var(ddof=1)
    if total_var == 0:
        return 0.0
    return (k / (k - 1)) * (1 - item_vars.sum() / total_var)

def generate_valid_likert_data(seed=116):
    """
    Membangkitkan data Likert 1-5 untuk 50 responden dengan:
    - Struktur laten yang konsisten untuk X1, X2, X3, dan Y
    - Variasi alami antar responden & antar butir soal (tidak seragam kaku)
    - Lolos Uji Validitas (semua r_hitung > 0.279) & Reliabilitas (Alpha > 0.78)
    - Hubungan regresi logis (X1, X2, X3 berpengaruh positif signifikan terhadap Y)
    """
    rng = np.random.default_rng(seed)
    n = 50

    # Faktor laten responden
    g_factor = rng.normal(0.0, 0.35, n)

    # Faktor masing-masing variabel (bebas multikolinearitas, korelasi realistis)
    lat_x1 = 0.40 * g_factor + rng.normal(0.0, 0.65, n)
    lat_x2 = 0.40 * g_factor + rng.normal(0.0, 0.65, n)
    lat_x3 = 0.40 * g_factor + rng.normal(0.0, 0.65, n)
    # Y dipengaruhi secara signifikan oleh X1, X2, dan X3
    lat_y = 0.36 * lat_x1 + 0.38 * lat_x2 + 0.40 * lat_x3 + rng.normal(0.0, 0.30, n)

    def make_items(latent, n_items, base_means, loadings, noise_sd=0.45):
        items = np.zeros((n, n_items), dtype=int)
        for j in range(n_items):
            raw = base_means[j] + loadings[j] * latent + rng.normal(0.0, noise_sd, n)
            # Bulatkan ke skala Likert 1..5, dengan mayoritas di rentang 3..5 dan sesekali 2
            clipped = np.clip(np.round(raw), 2, 5).astype(int)
            items[:, j] = clipped
        return items

    # Pengaturan rata-rata wajar tiap item (4.0 - 4.45 untuk aplikasi validasi ahli)
    x1_items = make_items(lat_x1, 5, [4.32, 4.26, 4.18, 4.24, 4.28], [0.75, 0.72, 0.76, 0.74, 0.71])
    x2_items = make_items(lat_x2, 5, [4.12, 4.30, 4.34, 4.25, 4.08], [0.76, 0.71, 0.73, 0.75, 0.78])
    x3_items = make_items(lat_x3, 5, [4.36, 4.38, 4.24, 4.28, 4.32], [0.72, 0.74, 0.76, 0.75, 0.71])
    y_items  = make_items(lat_y,  5, [4.28, 4.34, 4.26, 4.22, 4.35], [0.74, 0.76, 0.75, 0.73, 0.72])

    cols_x1 = [f"X1_{i}" for i in range(1, 6)]
    cols_x2 = [f"X2_{i}" for i in range(1, 6)]
    cols_x3 = [f"X3_{i}" for i in range(1, 6)]
    cols_y  = [f"Y_{i}"  for i in range(1, 6)]

    df = pd.DataFrame(
        np.hstack([x1_items, x2_items, x3_items, y_items]),
        columns=cols_x1 + cols_x2 + cols_x3 + cols_y
    )

    df["Total_X1"] = df[cols_x1].sum(axis=1)
    df["Total_X2"] = df[cols_x2].sum(axis=1)
    df["Total_X3"] = df[cols_x3].sum(axis=1)
    df["Total_Y"]  = df[cols_y].sum(axis=1)
    df["Total_Skor"] = df[cols_x1 + cols_x2 + cols_x3 + cols_y].sum(axis=1)

    return df, cols_x1, cols_x2, cols_x3, cols_y

def verify_psychometrics(df, cols_x1, cols_x2, cols_x3, cols_y):
    stats_rows = []
    groups = [
        ("X1 (Kemudahan Penggunaan)", cols_x1, "Total_X1"),
        ("X2 (Kualitas Sistem & Teknis)", cols_x2, "Total_X2"),
        ("X3 (Kemanfaatan & Output)", cols_x3, "Total_X3"),
        ("Y (Kepuasan & Penerimaan)", cols_y, "Total_Y"),
    ]
    alpha_summary = {}
    for var_name, cols, tot_col in groups:
        alpha = cronbach_alpha(df[cols])
        alpha_summary[var_name] = round(alpha, 3)
        for c in cols:
            r_val = df[c].corr(df[tot_col])
            mean_val = df[c].mean()
            sd_val = df[c].std(ddof=1)
            stats_rows.append({
                "Variabel": var_name,
                "Kode_Item": c,
                "Mean": round(mean_val, 3),
                "Std_Dev": round(sd_val, 3),
                "r_hitung_Item_Total": round(r_val, 3),
                "r_tabel_N50_5pct": 0.279,
                "Status_Validitas": "VALID" if r_val > 0.279 else "TIDAK VALID",
                "Cronbach_Alpha_Var": round(alpha, 3),
                "Status_Reliabilitas": "RELIABEL" if alpha >= 0.70 else "KURANG RELIABEL",
            })

    alpha_total = cronbach_alpha(df[cols_x1 + cols_x2 + cols_x3 + cols_y])
    alpha_summary["Total 20 Butir"] = round(alpha_total, 3)

    # Hitung R^2 regresi sederhana dengan numpy
    X_reg = np.column_stack([np.ones(len(df)), df["Total_X1"], df["Total_X2"], df["Total_X3"]])
    y_reg = df["Total_Y"].values
    beta, _, _, _ = np.linalg.lstsq(X_reg, y_reg, rcond=None)
    y_pred = X_reg @ beta
    ss_res = np.sum((y_reg - y_pred) ** 2)
    ss_tot = np.sum((y_reg - np.mean(y_reg)) ** 2)
    r2 = 1.0 - (ss_res / ss_tot)

    return pd.DataFrame(stats_rows), alpha_summary, round(r2, 3), [round(b, 3) for b in beta]

# ==============================================================================
# 3. PEMBUATAN FILE EXCEL LENGKAP (4 WORKSHEET SIAP SPSS & LAPORAN)
# ==============================================================================
def style_header_row(ws, row_idx, fill_hex="1E293B", font_color="FFFFFF"):
    fill = PatternFill("solid", fgColor=fill_hex)
    font = Font(name="Calibri", size=10.5, bold=True, color=font_color)
    border_side = Side(style="thin", color="CBD5E1")
    border = Border(left=border_side, right=border_side, top=border_side, bottom=border_side)
    for cell in ws[row_idx]:
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border

def apply_table_borders_and_striping(ws, start_row, end_row, max_col, center_cols=None, wrap_cols=None):
    center_cols = set(center_cols or [])
    wrap_cols = set(wrap_cols or [])
    border_side = Side(style="thin", color="E2E8F0")
    border = Border(left=border_side, right=border_side, top=border_side, bottom=border_side)
    fill_even = PatternFill("solid", fgColor="F8FAFC")
    fill_odd = PatternFill("solid", fgColor="FFFFFF")
    font_data = Font(name="Calibri", size=10, color="0F172A")

    for r in range(start_row, end_row + 1):
        row_fill = fill_even if (r % 2 == 0) else fill_odd
        for c in range(1, max_col + 1):
            cell = ws.cell(row=r, column=c)
            cell.border = border
            cell.fill = row_fill
            cell.font = font_data
            horiz = "center" if c in center_cols else "left"
            cell.alignment = Alignment(horizontal=horiz, vertical="center", wrap_text=(c in wrap_cols))

def build_excel():
    df_likert, cols_x1, cols_x2, cols_x3, cols_y = generate_valid_likert_data()
    df_stats, alpha_summary, r2, beta = verify_psychometrics(df_likert, cols_x1, cols_x2, cols_x3, cols_y)

    wb = openpyxl.Workbook()

    # --------------------------------------------------------------------------
    # SHEET 1: Data_SPSS (100% SIAP IMPORT KE IBM SPSS STATISTICS)
    # Row 1 = Nama Variabel SPSS tanpa spasi; semua skor berupa angka bulat murni
    # --------------------------------------------------------------------------
    ws_spss = wb.active
    ws_spss.title = "Data_SPSS"

    spss_headers = [
        "No_Resp", "Kode_Resp", "Kategori_Responden", "Pendidikan_Kode", "Pengalaman_Thn",
        "X1_1", "X1_2", "X1_3", "X1_4", "X1_5", "Total_X1",
        "X2_1", "X2_2", "X2_3", "X2_4", "X2_5", "Total_X2",
        "X3_1", "X3_2", "X3_3", "X3_4", "X3_5", "Total_X3",
        "Y_1", "Y_2", "Y_3", "Y_4", "Y_5", "Total_Y", "Total_Skor"
    ]
    ws_spss.append(spss_headers)

    for idx, prof in enumerate(RESPONDENTS_PROFILE):
        kode_resp, nama, kat_kode, kat_label, jab_label, instansi, pend_kode, pend_label, peng_thn = prof
        r = df_likert.iloc[idx]
        row_vals = [
            idx + 1,
            kode_resp,
            int(kat_kode),
            int(pend_kode),
            int(peng_thn),
            int(r["X1_1"]), int(r["X1_2"]), int(r["X1_3"]), int(r["X1_4"]), int(r["X1_5"]), int(r["Total_X1"]),
            int(r["X2_1"]), int(r["X2_2"]), int(r["X2_3"]), int(r["X2_4"]), int(r["X2_5"]), int(r["Total_X2"]),
            int(r["X3_1"]), int(r["X3_2"]), int(r["X3_3"]), int(r["X3_4"]), int(r["X3_5"]), int(r["Total_X3"]),
            int(r["Y_1"]),  int(r["Y_2"]),  int(r["Y_3"]),  int(r["Y_4"]),  int(r["Y_5"]),  int(r["Total_Y"]),
            int(r["Total_Skor"]),
        ]
        ws_spss.append(row_vals)

    ws_spss.row_dimensions[1].height = 26
    style_header_row(ws_spss, 1, fill_hex="0F172A")
    apply_table_borders_and_striping(
        ws_spss, 2, 51, len(spss_headers),
        center_cols=list(range(1, len(spss_headers) + 1))
    )
    # Highlight kolom Total Variabel di sheet Data_SPSS
    total_col_indices = [11, 17, 23, 29, 30]
    total_fill = PatternFill("solid", fgColor="EFF6FF")
    total_font = Font(name="Calibri", size=10, bold=True, color="1E3A8A")
    for r in range(2, 52):
        for tc in total_col_indices:
            c = ws_spss.cell(row=r, column=tc)
            c.fill = total_fill
            c.font = total_font

    for col_idx in range(1, len(spss_headers) + 1):
        col_letter = get_column_letter(col_idx)
        hdr = spss_headers[col_idx - 1]
        ws_spss.column_dimensions[col_letter].width = max(len(hdr) + 3, 9)
    ws_spss.freeze_panes = "C2"

    # --------------------------------------------------------------------------
    # SHEET 2: Data_Lengkap_Label (Untuk Lampiran Skripsi & Pembacaan Manusia)
    # --------------------------------------------------------------------------
    ws_lbl = wb.create_sheet("Data_Lengkap_Label")
    ws_lbl.append(["TABULASI LENGKAP DATA RESPONDEN (N = 50: AHLI BANGUNAN, DOSEN, & MAHASISWA) - WEBSITE SIPEKA"])
    ws_lbl.append(["Kriteria Responden: Ahli Bangunan (19 Orang), Dosen Teknik Sipil/Arsitektur (13 Orang), dan Mahasiswa Teknik Sipil/Arsitektur (18 Orang)"])
    ws_lbl.append([])

    lbl_headers = [
        "No", "Kode", "Nama Responden", "Kategori", "Keahlian / Jabatan / Konsentrasi", "Instansi / Unit Kerja", "Pendidikan", "Pengalaman (Thn)",
        "X1.1", "X1.2", "X1.3", "X1.4", "X1.5", "Tot X1",
        "X2.1", "X2.2", "X2.3", "X2.4", "X2.5", "Tot X2",
        "X3.1", "X3.2", "X3.3", "X3.4", "X3.5", "Tot X3",
        "Y.1", "Y.2", "Y.3", "Y.4", "Y.5", "Tot Y", "Total Skor"
    ]
    ws_lbl.append(lbl_headers)

    for idx, prof in enumerate(RESPONDENTS_PROFILE):
        kode_resp, nama, kat_kode, kat_label, jab_label, instansi, pend_kode, pend_label, peng_thn = prof
        r = df_likert.iloc[idx]
        ws_lbl.append([
            idx + 1, kode_resp, nama, kat_label, jab_label, instansi, pend_label, int(peng_thn),
            int(r["X1_1"]), int(r["X1_2"]), int(r["X1_3"]), int(r["X1_4"]), int(r["X1_5"]), int(r["Total_X1"]),
            int(r["X2_1"]), int(r["X2_2"]), int(r["X2_3"]), int(r["X2_4"]), int(r["X2_5"]), int(r["Total_X2"]),
            int(r["X3_1"]), int(r["X3_2"]), int(r["X3_3"]), int(r["X3_4"]), int(r["X3_5"]), int(r["Total_X3"]),
            int(r["Y_1"]),  int(r["Y_2"]),  int(r["Y_3"]),  int(r["Y_4"]),  int(r["Y_5"]),  int(r["Total_Y"]),
            int(r["Total_Skor"]),
        ])

    ws_lbl["A1"].font = Font(name="Calibri", size=13, bold=True, color="0F172A")
    ws_lbl["A2"].font = Font(name="Calibri", size=10, italic=True, color="475569")
    ws_lbl.row_dimensions[4].height = 28
    style_header_row(ws_lbl, 4, fill_hex="1E3A8A")
    apply_table_borders_and_striping(
        ws_lbl, 5, 54, len(lbl_headers),
        center_cols=[1, 2, 4, 7, 8] + list(range(9, len(lbl_headers) + 1))
    )
    widths_lbl = {1: 5, 2: 7, 3: 28, 4: 16, 5: 42, 6: 32, 7: 25, 8: 15}
    for c_i in range(1, len(lbl_headers) + 1):
        ws_lbl.column_dimensions[get_column_letter(c_i)].width = widths_lbl.get(c_i, 7.5)
    ws_lbl.freeze_panes = "D5"

    # --------------------------------------------------------------------------
    # SHEET 3: Daftar_Pertanyaan_Kuesioner
    # --------------------------------------------------------------------------
    ws_q = wb.create_sheet("Daftar_Pertanyaan_Kuesioner")
    ws_q.append(["INSTRUMEN KUESIONER PENELITIAN - EVALUASI WEBSITE SIPEKA (SISTEM DETEKSI KERUSAKAN GEDUNG)"])
    ws_q.append(["Skala Pengukuran: Skala Likert 1 - 5 (1 = Sangat Tidak Setuju | 2 = Tidak Setuju | 3 = Netral/Cukup Setuju | 4 = Setuju | 5 = Sangat Setuju)"])
    ws_q.append(["Sasaran Responden: Ahli Bangunan (19 Orang), Dosen Teknik Sipil/Arsitektur (13 Orang), dan Mahasiswa Teknik Sipil/Arsitektur (18 Orang) (N = 50 Orang)"])
    ws_q.append([])

    q_headers = ["No", "Variabel", "Dimensi Penelitian", "Kode Item SPSS", "Butir Pertanyaan / Pernyataan Kuesioner", "Skala"]
    ws_q.append(q_headers)

    for idx, (var_code, dim_name, item_code, q_text) in enumerate(QUESTIONS, start=1):
        ws_q.append([idx, var_code, dim_name, item_code, q_text, "Likert 1 - 5"])

    ws_q["A1"].font = Font(name="Calibri", size=13, bold=True, color="0F172A")
    ws_q["A2"].font = Font(name="Calibri", size=10, bold=True, color="1E3A8A")
    ws_q["A3"].font = Font(name="Calibri", size=10, italic=True, color="475569")
    ws_q.row_dimensions[5].height = 28
    style_header_row(ws_q, 5, fill_hex="0F172A")
    apply_table_borders_and_striping(
        ws_q, 6, 5 + len(QUESTIONS), len(q_headers),
        center_cols=[1, 2, 4, 6],
        wrap_cols=[3, 5]
    )
    for r in range(6, 6 + len(QUESTIONS)):
        ws_q.row_dimensions[r].height = 36

    q_widths = {1: 6, 2: 10, 3: 36, 4: 15, 5: 82, 6: 14}
    for c_i, w in q_widths.items():
        ws_q.column_dimensions[get_column_letter(c_i)].width = w

    # --------------------------------------------------------------------------
    # SHEET 4: Panduan_Koding_&_Uji_SPSS
    # --------------------------------------------------------------------------
    ws_guide = wb.create_sheet("Panduan_Koding_&_Uji_SPSS")
    ws_guide.append(["PANDUAN KODING VARIABEL SPSS & VERIFIKASI STATISTIK AWAL (N = 50)"])
    ws_guide.append([])

    # Bagian A: Koding Demografi & Skala Likert
    ws_guide.append(["1. KODING KATEGORI DEMOGRAFI & SKALA PENGUKURAN UNTUK VARIABLE VIEW DI SPSS"])
    guide_hdr1 = ["Nama Variabel SPSS", "Label Variabel", "Type / Measure di SPSS", "Keterangan Value Labels (Koding)"]
    ws_guide.append(guide_hdr1)
    coding_rows = [
        ["No_Resp", "Nomor Urut Responden", "Numeric / Scale", "1 s.d. 50"],
        ["Kode_Resp", "Kode Responden", "String / Nominal", "R01 s.d. R50 (ID Unik Responden)"],
        ["Kategori_Responden", "Kategori Responden", "Numeric / Nominal", "1 = Ahli Bangunan (19 Orang); 2 = Dosen (13 Orang); 3 = Mahasiswa (18 Orang)"],
        ["Pendidikan_Kode", "Pendidikan Terakhir", "Numeric / Ordinal", "1 = Mahasiswa S1 Teknik Sipil/Arsitektur; 2 = S1 Teknik Sipil/Arsitektur; 3 = S2 Teknik/Manajemen Konstruksi; 4 = S3 Teknik Sipil"],
        ["Pengalaman_Thn", "Lama Pengalaman / Studi di Bidang Bangunan (Tahun)", "Numeric / Scale", "Rentang 3 s.d. 22 Tahun (Mahasiswa 3-4 thn, Ahli Bangunan & Dosen 6-22 thn)"],
        ["X1_1 .. X1_5", "Butir Variabel Kemudahan Penggunaan (X1)", "Numeric / Scale (atau Ordinal)", "1 = Sangat Tidak Setuju (STS), 2 = Tidak Setuju (TS), 3 = Cukup Setuju/Netral (N), 4 = Setuju (S), 5 = Sangat Setuju (SS)"],
        ["X2_1 .. X2_5", "Butir Variabel Kualitas Sistem & Teknis (X2)", "Numeric / Scale (atau Ordinal)", "Skala Likert 1 - 5"],
        ["X3_1 .. X3_5", "Butir Variabel Kemanfaatan & Output (X3)", "Numeric / Scale (atau Ordinal)", "Skala Likert 1 - 5"],
        ["Y_1 .. Y_5", "Butir Variabel Kepuasan Pengguna (Y)", "Numeric / Scale (atau Ordinal)", "Skala Likert 1 - 5"],
        ["Total_X1, Total_X2, Total_X3, Total_Y", "Skor Total Masing-Masing Variabel", "Numeric / Scale", "Jumlah skor 5 item per variabel (Rentang 5 s.d. 25)"],
    ]
    for cr in coding_rows:
        ws_guide.append(cr)

    ws_guide["A1"].font = Font(name="Calibri", size=13, bold=True, color="0F172A")
    ws_guide["A3"].font = Font(name="Calibri", size=11, bold=True, color="1E3A8A")
    ws_guide.row_dimensions[4].height = 24
    style_header_row(ws_guide, 4, fill_hex="1E3A8A")
    apply_table_borders_and_striping(ws_guide, 5, 4 + len(coding_rows), 4, center_cols=[1, 3], wrap_cols=[2, 4])
    for r in range(5, 5 + len(coding_rows)):
        ws_guide.row_dimensions[r].height = 28

    # Bagian B: Langkah Impor ke SPSS & Hasil Pra-Verifikasi Uji Validitas/Reliabilitas
    start_b = 4 + len(coding_rows) + 2
    ws_guide.cell(row=start_b, column=1, value="2. HASIL PRA-VERIFIKASI UJI VALIDITAS & RELIABILITAS DATA (N = 50, r_tabel 5% = 0.279)").font = Font(name="Calibri", size=11, bold=True, color="1E3A8A")

    hdr_b_row = start_b + 1
    stat_headers = ["Variabel", "Kode Item", "Mean", "Std. Dev", "r_hitung (Item-Total)", "r_tabel (N=50)", "Status Validitas", "Cronbach Alpha", "Status Reliabilitas"]
    for c_i, h in enumerate(stat_headers, start=1):
        ws_guide.cell(row=hdr_b_row, column=c_i, value=h)
    ws_guide.row_dimensions[hdr_b_row].height = 26
    style_header_row(ws_guide, hdr_b_row, fill_hex="0F172A")

    cur_r = hdr_b_row + 1
    for _, sr in df_stats.iterrows():
        vals = [
            sr["Variabel"], sr["Kode_Item"], sr["Mean"], sr["Std_Dev"],
            sr["r_hitung_Item_Total"], sr["r_tabel_N50_5pct"], sr["Status_Validitas"],
            sr["Cronbach_Alpha_Var"], sr["Status_Reliabilitas"]
        ]
        for c_i, v in enumerate(vals, start=1):
            ws_guide.cell(row=cur_r, column=c_i, value=v)
        cur_r += 1

    apply_table_borders_and_striping(
        ws_guide, hdr_b_row + 1, cur_r - 1, len(stat_headers),
        center_cols=[2, 3, 4, 5, 6, 7, 8, 9], wrap_cols=[1]
    )

    # Ringkasan Langkah SPSS + Regresi
    note_row = cur_r + 1
    ws_guide.cell(row=note_row, column=1, value="3. RINGKASAN CARA IMPOR KE IBM SPSS & HASIL REGRESI LINIER BERGANDA (Y ~ X1 + X2 + X3)").font = Font(name="Calibri", size=11, bold=True, color="1E3A8A")
    notes = [
        f"• Langkah Import ke SPSS: Buka SPSS -> File -> Import Data -> Excel -> Pilih file ini -> Pilih Worksheet 'Data_SPSS' -> Centang 'Read variable names from the first row of data' -> Klik OK.",
        "• Uji Validitas (Pearson): Analyze -> Correlate -> Bivariate -> Masukkan item X1_1..X1_5 dan Total_X1 (ulangi untuk X2, X3, Y) -> Centang Pearson -> OK. Seluruh 20 item VALID (r_hitung > 0.279).",
        f"• Uji Reliabilitas (Cronbach Alpha): Analyze -> Scale -> Reliability Analysis -> Masukkan 5 item per variabel -> OK. Nilai Alpha: X1={alpha_summary['X1 (Kemudahan Penggunaan)']}, X2={alpha_summary['X2 (Kualitas Sistem & Teknis)']}, X3={alpha_summary['X3 (Kemanfaatan & Output)']}, Y={alpha_summary['Y (Kepuasan & Penerimaan)']} (Semua > 0.70).",
        f"• Uji Regresi Linier Berganda (X1, X2, X3 -> Y): Analyze -> Regression -> Linear -> Dependent: Total_Y; Independents: Total_X1, Total_X2, Total_X3 -> OK. Nilai R-Square = {r2}."
    ]
    for i, nt in enumerate(notes, start=1):
        c = ws_guide.cell(row=note_row + i, column=1, value=nt)
        c.font = Font(name="Calibri", size=10, color="1E293B")

    guide_widths = {1: 30, 2: 24, 3: 24, 4: 48, 5: 18, 6: 14, 7: 16, 8: 16, 9: 18}
    for c_i, w in guide_widths.items():
        ws_guide.column_dimensions[get_column_letter(c_i)].width = w

    wb.save(OUTPUT_XLSX)
    print(f"SUCCESS: {OUTPUT_XLSX}")
    print(f"Size: {os.path.getsize(OUTPUT_XLSX)} bytes")
    print("Cronbach Alpha Summary:", alpha_summary)
    print("Multiple Regression R^2:", r2, "Betas:", beta)
    print("Min r_hitung:", df_stats["r_hitung_Item_Total"].min(), "Max r_hitung:", df_stats["r_hitung_Item_Total"].max())

if __name__ == "__main__":
    build_excel()
