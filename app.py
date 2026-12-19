"""
app.py - Aplikasi web PayNest (Flask).

Cara jalan:  python app.py   lalu buka http://127.0.0.1:5000

Isi file ini cuma "rute" (alamat halaman):
  alamat URL  ->  fungsi Python  ->  tampilkan file HTML di folder templates/
"""
import csv
import io
import re
import sqlite3
from datetime import date

from flask import Flask, Response, flash, redirect, render_template, request, session

import database as db
from kalkulasi import rupiah

app = Flask(__name__)
app.secret_key = "rahasia-tugas-kuliah"      # wajib ada supaya session/login jalan
app.jinja_env.filters["rupiah"] = rupiah      # di HTML bisa tulis {{ angka|rupiah }}

# Daftar akun. Tiap akun punya role (peran):
#   hrd     -> menyiapkan data: karyawan, kehadiran, lalu proses gaji
#   finance -> memeriksa slip, menyetujui (atau menolak), lalu export daftar transfer
AKUN = {
    "hrd":     {"password": "hrd123",     "role": "hrd"},
    "finance": {"password": "finance123", "role": "finance"},
}

# Halaman yang hanya boleh dibuka role tertentu (pakai nama fungsi rutenya).
# Halaman yang TIDAK ada di sini boleh dibuka semua role
# (dashboard, master, daftar penggajian, lihat slip).
HAK_AKSES = {
    # Tugas HRD
    "karyawan":         ["hrd"],
    "simpan_karyawan":  ["hrd"],
    "status_karyawan":  ["hrd"],
    "hapus_karyawan":   ["hrd"],
    "kehadiran":        ["hrd"],
    "simpan_kehadiran": ["hrd"],
    "proses_gaji":      ["hrd"],
    "batalkan_slip":    ["hrd"],
    # Tugas Finance
    "setujui_slip":     ["finance"],
    "tolak_slip":       ["finance"],
    "export_csv":       ["finance"],
}
DAFTAR_BANK = ["BCA", "BRI", "BNI", "Mandiri", "BSI"]


def periode_valid(teks):
    """True kalau formatnya TAHUN-BULAN, contoh '2026-12'.
    Pola: 4 angka, tanda '-', lalu bulan 01 sampai 12."""
    return re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", teks or "") is not None


def periode_dipilih():
    """Periode (bulan) dari URL, contoh ?periode=2026-12.
    Kalau kosong atau formatnya salah, pakai bulan ini."""
    periode = request.args.get("periode")
    if periode_valid(periode):
        return periode
    return date.today().strftime("%Y-%m")


# ================================================================ LOGIN
@app.before_request
def cek_login():
    """Dijalankan SEBELUM setiap halaman dibuka.
    1. Kalau belum login, paksa ke halaman login.
    2. Kalau role-nya tidak boleh membuka halaman ini, kembalikan ke dashboard."""
    halaman_bebas = ["login", "static"]
    if request.endpoint in halaman_bebas:
        return

    if session.get("user") not in AKUN:   # belum login (atau akunnya sudah dihapus)
        session.clear()
        return redirect("/login")

    role_yang_boleh = HAK_AKSES.get(request.endpoint)
    if role_yang_boleh and session["role"] not in role_yang_boleh:
        flash("Kamu tidak punya akses ke halaman itu.", "danger")
        return redirect("/")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        akun = AKUN.get(request.form["username"])
        if akun and request.form["password"] == akun["password"]:
            session["user"] = request.form["username"]
            session["role"] = akun["role"]    # dipakai nanti untuk membatasi menu
            return redirect("/")
        flash("Username atau password salah.", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# ============================================================ DASHBOARD
@app.route("/")
def dashboard():
    periode = periode_dipilih()
    slip = db.slip_periode(periode)
    total = sum(s["gaji_bersih"] for s in slip if s["status"] == "disetujui")
    jumlah_ditolak = len([s for s in slip if s["status"] == "ditolak"])
    return render_template("dashboard.html", periode=periode, slip=slip, total=total,
                           jumlah_ditolak=jumlah_ditolak,
                           jumlah_karyawan=len(db.karyawan_aktif()),
                           jumlah_kehadiran=len(db.kehadiran_periode(periode)))


# ========================================================== MASTER DATA
@app.route("/master")
def master():
    return render_template("master.html",
                           departemen=db.semua_departemen(), jabatan=db.semua_jabatan())


# ============================================================= KARYAWAN
@app.route("/karyawan")
def karyawan():
    # Kalau ada ?edit=3 di URL, form diisi data karyawan nomor 3
    yang_diedit = None
    if request.args.get("edit"):
        yang_diedit = db.cari_karyawan(request.args["edit"])

    return render_template("karyawan.html", karyawan=db.semua_karyawan(),
                           edit=yang_diedit, departemen=db.semua_departemen(),
                           jabatan=db.semua_jabatan(), daftar_bank=DAFTAR_BANK)


@app.route("/karyawan/simpan", methods=["POST"])
def simpan_karyawan():
    f = request.form

    # Cek ulang di server. Aturan di HTML (required, pattern) bisa dilewati,
    # jadi server tidak boleh percaya begitu saja pada data yang dikirim.
    if not f["nama"].strip():
        flash("Nama tidak boleh kosong.", "danger")
        return redirect("/karyawan")
    if f["bank"] not in DAFTAR_BANK:
        flash("Bank tidak dikenal.", "danger")
        return redirect("/karyawan")
    if not (f["no_rekening"].isdigit() and 6 <= len(f["no_rekening"]) <= 20):
        flash("Nomor rekening harus angka 6-20 digit.", "danger")
        return redirect("/karyawan")

    try:
        if f.get("id_karyawan"):     # ada id -> berarti edit
            db.ubah_karyawan(f["id_karyawan"], f["nama"], f["id_departemen"],
                             f["id_jabatan"], f["bank"], f["no_rekening"])
            flash("Data karyawan diperbarui.", "success")
        else:                        # tidak ada id -> karyawan baru
            db.tambah_karyawan(f["nama"], f["id_departemen"], f["id_jabatan"],
                               f["bank"], f["no_rekening"])
            flash("Karyawan baru ditambahkan.", "success")
    except sqlite3.IntegrityError as error:   # ditolak oleh aturan di database
        if "no_rekening" in str(error):         # aturan UNIQUE no_rekening
            flash("Gagal: nomor rekening sudah dipakai karyawan lain.", "danger")
        else:                                   # aturan REFERENCES (foreign key)
            flash("Gagal: departemen atau jabatan tidak ditemukan.", "danger")
    return redirect("/karyawan")


@app.route("/karyawan/<int:id_karyawan>/status", methods=["POST"])
def status_karyawan(id_karyawan):
    """Tombol Nonaktifkan/Aktifkan = SOFT DELETE (data masih ada, bisa dikembalikan)."""
    db.ganti_status_karyawan(id_karyawan)
    flash("Status karyawan diubah.", "success")
    return redirect("/karyawan")


@app.route("/karyawan/<int:id_karyawan>/hapus", methods=["POST"])
def hapus_karyawan(id_karyawan):
    """Tombol Hapus = HARD DELETE (data hilang permanen, beserta kehadiran & slipnya).
    Harus dinonaktifkan dulu, supaya karyawan aktif tidak terhapus karena salah klik."""
    karyawan = db.cari_karyawan(id_karyawan)
    if karyawan is None:
        flash("Karyawan tidak ditemukan.", "danger")
    elif karyawan["aktif"]:
        flash("Nonaktifkan karyawan dulu sebelum menghapus.", "danger")
    else:
        db.hapus_karyawan(id_karyawan)
        flash(f"Karyawan {karyawan['nama']} dihapus permanen.", "success")
    return redirect("/karyawan")


# ============================================================ KEHADIRAN
@app.route("/kehadiran")
def kehadiran():
    periode = periode_dipilih()
    return render_template("kehadiran.html", periode=periode,
                           kehadiran=db.kehadiran_periode(periode),
                           karyawan=db.karyawan_aktif())


@app.route("/kehadiran/simpan", methods=["POST"])
def simpan_kehadiran():
    f = request.form
    periode = f["periode"]
    if not periode_valid(periode):
        flash("Format periode salah, contoh yang benar: 2026-12.", "danger")
        return redirect("/kehadiran")

    # int("abc") atau int("") akan error -> tangkap, jangan sampai aplikasi crash
    try:
        hari_kerja = int(f["hari_kerja"])
        hari_alpha = int(f["hari_alpha"])
        jam_lembur = int(f["jam_lembur"])
    except ValueError:
        flash("Hari kerja, hari alpha, dan jam lembur harus diisi angka.", "danger")
        return redirect(f"/kehadiran?periode={periode}")

    if not 1 <= hari_kerja <= 31:
        flash("Hari kerja harus antara 1 dan 31.", "danger")
    elif hari_alpha < 0 or jam_lembur < 0:
        flash("Hari alpha dan jam lembur tidak boleh minus.", "danger")
    elif hari_alpha > hari_kerja:
        flash("Hari alpha tidak boleh lebih dari hari kerja.", "danger")
    elif db.sudah_digaji(f["id_karyawan"], periode):
        flash("Gaji bulan ini sudah diproses, kehadiran tidak bisa diubah. "
              "Batalkan dulu slipnya di menu Penggajian.", "danger")
    else:
        try:
            db.simpan_kehadiran(f["id_karyawan"], periode, hari_kerja, hari_alpha, jam_lembur)
            flash("Kehadiran disimpan.", "success")
        except sqlite3.IntegrityError:   # id_karyawan tidak ada di tabel karyawan
            flash("Gagal: karyawan tidak ditemukan.", "danger")
    return redirect(f"/kehadiran?periode={periode}")


# =========================================================== PENGGAJIAN
@app.route("/penggajian")
def penggajian():
    periode = periode_dipilih()
    slip = db.slip_periode(periode)
    total = sum(s["gaji_bersih"] for s in slip)
    return render_template("penggajian.html", periode=periode, slip=slip, total=total)


@app.route("/penggajian/proses", methods=["POST"])
def proses_gaji():
    periode = request.form["periode"]
    if not periode_valid(periode):
        flash("Format periode salah, contoh yang benar: 2026-12.", "danger")
        return redirect("/penggajian")

    try:
        jumlah = db.proses_gaji(periode)
        if jumlah > 0:
            flash(f"{jumlah} slip gaji berhasil dibuat.", "success")
        # Tidak ada slip baru -> beri tahu alasannya, supaya user tahu harus apa
        elif not db.kehadiran_periode(periode):
            flash(f"Tidak ada gaji yang diproses: kehadiran periode {periode} belum diisi. "
                  "Isi dulu di menu Kehadiran.", "warning")
        else:
            flash(f"Tidak ada gaji yang diproses: semua gaji periode {periode} "
                  "sudah diproses sebelumnya.", "info")
    except sqlite3.IntegrityError:
        # Misalnya tombol "Proses gaji" terklik 2x bersamaan.
        # Berkat transaksi, tidak ada slip yang tersimpan setengah-setengah.
        flash("Gagal memproses gaji, tidak ada slip yang disimpan. Silakan coba lagi.", "danger")
    return redirect(f"/penggajian?periode={periode}")


@app.route("/penggajian/<int:id_slip>/batal", methods=["POST"])
def batalkan_slip(id_slip):
    """HRD membatalkan slip (misalnya ditolak Finance karena datanya salah),
    selama belum disetujui Finance. Setelah itu kehadiran bisa diperbaiki & gaji diproses ulang."""
    slip = db.cari_slip(id_slip)
    if slip is None:
        flash("Slip tidak ditemukan.", "danger")
    elif slip["status"] == "disetujui":
        flash("Slip sudah disetujui Finance, tidak bisa dibatalkan.", "danger")
    else:
        db.batalkan_slip(id_slip)
        flash("Slip dibatalkan.", "warning")
    return redirect(f"/penggajian?periode={request.form['periode']}")


@app.route("/penggajian/<int:id_slip>/setujui", methods=["POST"])
def setujui_slip(id_slip):
    """Finance menyetujui slip yang dibuat HRD. Setelah disetujui, slip ikut di Export CSV."""
    slip = db.cari_slip(id_slip)
    if slip is None:
        flash("Slip tidak ditemukan.", "danger")
    elif slip["status"] != "menunggu":
        flash(f"Slip ini sudah {slip['status']}, tidak bisa disetujui lagi.", "info")
    else:
        db.setujui_slip(id_slip)
        flash(f"Slip {slip['nama']} disetujui.", "success")
    return redirect(f"/penggajian?periode={request.form['periode']}")


@app.route("/penggajian/<int:id_slip>/tolak", methods=["POST"])
def tolak_slip(id_slip):
    """Finance menolak slip + menulis alasannya. Slip kembali ke HRD untuk diperbaiki."""
    slip = db.cari_slip(id_slip)
    alasan = request.form.get("alasan", "").strip()
    if slip is None:
        flash("Slip tidak ditemukan.", "danger")
    elif slip["status"] != "menunggu":
        flash(f"Slip ini sudah {slip['status']}, tidak bisa ditolak lagi.", "info")
    elif not alasan:
        flash("Tulis alasan penolakan, supaya HRD tahu apa yang harus diperbaiki.", "danger")
    elif len(alasan) > 200:
        flash("Alasan penolakan maksimal 200 huruf.", "danger")
    else:
        db.tolak_slip(id_slip, alasan)
        flash(f"Slip {slip['nama']} ditolak dan dikembalikan ke HRD.", "warning")
    return redirect(f"/penggajian?periode={request.form['periode']}")


@app.route("/slip/<int:id_slip>")
def slip(id_slip):
    data = db.cari_slip(id_slip)
    if data is None:
        flash("Slip tidak ditemukan.", "danger")
        return redirect("/penggajian")
    return render_template("slip.html", s=data)


@app.route("/penggajian/export")
def export_csv():
    """Download daftar transfer gaji dalam bentuk file CSV (bisa dibuka di Excel).
    Hanya slip yang sudah disetujui Finance yang ikut ditransfer."""
    periode = periode_dipilih()
    disetujui = [s for s in db.slip_periode(periode) if s["status"] == "disetujui"]
    if not disetujui:
        flash(f"Belum ada slip periode {periode} yang disetujui, tidak ada yang di-export.", "warning")
        return redirect(f"/penggajian?periode={periode}")

    file = io.StringIO()
    tulis = csv.writer(file)
    tulis.writerow(["Nama", "Bank", "No Rekening", "Gaji Bersih"])
    for s in disetujui:
        tulis.writerow([s["nama"], s["bank"], s["no_rekening"], s["gaji_bersih"]])
    return Response(file.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=gaji_{periode}.csv"})


# ============================================================ JALANKAN
if __name__ == "__main__":
    db.buat_tabel()         # buat tabel kalau belum ada
    db.isi_data_contoh()    # isi data contoh kalau database masih kosong
    app.run(debug=True)
