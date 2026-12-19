"""
database.py - Semua urusan simpan & ambil data (SQLite).

app.py tidak menulis SQL sendiri, cukup panggil fungsi-fungsi di sini.
"""
import os
import sqlite3
from datetime import date

from kalkulasi import hitung_gaji

# Lokasi file database & schema = folder yang sama dengan file ini
FOLDER = os.path.dirname(os.path.abspath(__file__))
NAMA_DATABASE = os.path.join(FOLDER, "gaji.db")
FILE_SCHEMA = os.path.join(FOLDER, "schema.sql")


def koneksi():
    """Buka koneksi ke file database."""
    conn = sqlite3.connect(NAMA_DATABASE)
    conn.row_factory = sqlite3.Row   # supaya bisa akses kolom pakai nama: row["nama"]
    # Aktifkan pengecekan REFERENCES di schema.sql (di SQLite defaultnya mati).
    # Contoh: karyawan tidak bisa disimpan dengan id_departemen yang tidak ada.
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def ambil(sql, data=()):
    """Jalankan SELECT, kembalikan semua baris hasilnya."""
    conn = koneksi()
    hasil = conn.execute(sql, data).fetchall()
    conn.close()
    return hasil


def simpan(sql, data=()):
    """Jalankan INSERT / UPDATE / DELETE lalu simpan perubahannya."""
    conn = koneksi()
    try:
        conn.execute(sql, data)
        conn.commit()
    finally:
        conn.close()   # tetap ditutup walaupun terjadi error


def buat_tabel():
    """Buat tabel dari schema.sql (kalau belum ada)."""
    conn = koneksi()
    with open(FILE_SCHEMA, encoding="utf-8") as f:
        conn.executescript(f.read())

    # Database lama (dibuat sebelum ada fitur persetujuan) belum punya kolom
    # status & alasan_tolak. Tambahkan, supaya gaji.db yang sudah ada tidak perlu dihapus.
    kolom = [k["name"] for k in conn.execute("PRAGMA table_info(penggajian)")]
    if "status" not in kolom:
        conn.execute("ALTER TABLE penggajian ADD COLUMN status TEXT NOT NULL DEFAULT 'menunggu'")
    if "alasan_tolak" not in kolom:
        conn.execute("ALTER TABLE penggajian ADD COLUMN alasan_tolak TEXT")
    conn.close()


def isi_data_contoh():
    """Isi 3 karyawan + kehadiran bulan ini, supaya aplikasi tidak kosong
    saat pertama kali dibuka. Kalau sudah ada karyawan, tidak melakukan apa-apa."""
    if semua_karyawan():
        return

    #               nama            dept  jabatan  bank      no rekening
    tambah_karyawan("Budi Santoso",   1,     1,    "BCA",     "1234567890")
    tambah_karyawan("Siti Aminah",    2,     2,    "BRI",     "2233445566")
    tambah_karyawan("Andi Wijaya",    3,     3,    "Mandiri", "9988776655")

    bulan_ini = date.today().strftime("%Y-%m")
    #                id  periode    kerja  alpha  lembur (jam)
    simpan_kehadiran(1, bulan_ini,   22,     1,     4)
    simpan_kehadiran(2, bulan_ini,   22,     0,     0)
    simpan_kehadiran(3, bulan_ini,   22,     0,    10)
    print("Data contoh diisi untuk periode", bulan_ini)


# ------------------------------------------------------------ master data
def semua_departemen():
    return ambil("SELECT * FROM departemen ORDER BY nama_departemen")


def semua_jabatan():
    return ambil("SELECT * FROM jabatan ORDER BY gaji_pokok")


# ---------------------------------------------------------------- karyawan
def semua_karyawan():
    return ambil("""
        SELECT karyawan.*, departemen.nama_departemen, jabatan.nama_jabatan,
               -- 1 kalau karyawan ini sudah punya data kehadiran
               -- (dipakai untuk pesan konfirmasi tombol Hapus)
               EXISTS (SELECT 1 FROM kehadiran
                       WHERE kehadiran.id_karyawan = karyawan.id_karyawan) AS punya_riwayat
        FROM karyawan
        JOIN departemen ON departemen.id_departemen = karyawan.id_departemen
        JOIN jabatan    ON jabatan.id_jabatan       = karyawan.id_jabatan
        ORDER BY karyawan.id_karyawan
    """)


def karyawan_aktif():
    return ambil("SELECT * FROM karyawan WHERE aktif = 1 ORDER BY nama")


def cari_karyawan(id_karyawan):
    hasil = ambil("SELECT * FROM karyawan WHERE id_karyawan = ?", (id_karyawan,))
    return hasil[0] if hasil else None


def tambah_karyawan(nama, id_departemen, id_jabatan, bank, no_rekening):
    simpan("""
        INSERT INTO karyawan (nama, id_departemen, id_jabatan, bank, no_rekening)
        VALUES (?, ?, ?, ?, ?)
    """, (nama, id_departemen, id_jabatan, bank, no_rekening))


def ubah_karyawan(id_karyawan, nama, id_departemen, id_jabatan, bank, no_rekening):
    simpan("""
        UPDATE karyawan
        SET nama = ?, id_departemen = ?, id_jabatan = ?, bank = ?, no_rekening = ?
        WHERE id_karyawan = ?
    """, (nama, id_departemen, id_jabatan, bank, no_rekening, id_karyawan))


def ganti_status_karyawan(id_karyawan):
    """SOFT DELETE: aktif -> nonaktif, nonaktif -> aktif.
    Datanya masih ada dan bisa diaktifkan lagi, riwayat gajinya juga tetap ada."""
    simpan("UPDATE karyawan SET aktif = 1 - aktif WHERE id_karyawan = ?", (id_karyawan,))


def hapus_karyawan(id_karyawan):
    """HARD DELETE: hapus permanen karyawan BESERTA kehadiran & slip gajinya.

    Kenapa riwayatnya ikut dihapus? Tabel kehadiran & penggajian terhubung ke
    karyawan (REFERENCES / foreign key). Database menolak menghapus karyawan
    selama masih ada data yang menunjuk ke dia, jadi "anak"-nya dihapus dulu.

    Semua dijalankan dalam 1 TRANSAKSI: kalau satu langkah gagal, semua batal."""
    conn = koneksi()
    try:
        with conn:   # transaksi: selesai tanpa error -> commit, ada error -> rollback semua
            conn.execute("DELETE FROM penggajian WHERE id_karyawan = ?", (id_karyawan,))
            conn.execute("DELETE FROM kehadiran  WHERE id_karyawan = ?", (id_karyawan,))
            conn.execute("DELETE FROM karyawan   WHERE id_karyawan = ?", (id_karyawan,))
    finally:
        conn.close()


# --------------------------------------------------------------- kehadiran
def kehadiran_periode(periode):
    return ambil("""
        SELECT kehadiran.*, karyawan.nama
        FROM kehadiran
        JOIN karyawan ON karyawan.id_karyawan = kehadiran.id_karyawan
        WHERE periode = ?
        ORDER BY karyawan.nama
    """, (periode,))


def simpan_kehadiran(id_karyawan, periode, hari_kerja, hari_alpha, jam_lembur):
    # "UPSERT": kalau data bulan itu belum ada -> INSERT,
    # kalau sudah ada (bentrok dengan UNIQUE) -> UPDATE angkanya.
    # Cukup 1 perintah, jadi tidak ada kemungkinan data lama terhapus tapi yang baru gagal masuk.
    simpan("""
        INSERT INTO kehadiran (id_karyawan, periode, hari_kerja, hari_alpha, jam_lembur)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT (id_karyawan, periode) DO UPDATE SET
            hari_kerja = excluded.hari_kerja,
            hari_alpha = excluded.hari_alpha,
            jam_lembur = excluded.jam_lembur
    """, (id_karyawan, periode, hari_kerja, hari_alpha, jam_lembur))


def sudah_digaji(id_karyawan, periode):
    hasil = ambil("SELECT 1 FROM penggajian WHERE id_karyawan = ? AND periode = ?",
                  (id_karyawan, periode))
    return len(hasil) > 0


# -------------------------------------------------------------- penggajian
def slip_periode(periode):
    return ambil("""
        SELECT penggajian.*, karyawan.nama, karyawan.bank, karyawan.no_rekening
        FROM penggajian
        JOIN karyawan ON karyawan.id_karyawan = penggajian.id_karyawan
        WHERE periode = ?
        ORDER BY karyawan.nama
    """, (periode,))


def cari_slip(id_slip):
    hasil = ambil("""
        SELECT penggajian.*, karyawan.nama, karyawan.bank, karyawan.no_rekening,
               jabatan.nama_jabatan, departemen.nama_departemen,
               kehadiran.hari_kerja, kehadiran.hari_alpha, kehadiran.jam_lembur
        FROM penggajian
        JOIN karyawan   ON karyawan.id_karyawan     = penggajian.id_karyawan
        JOIN jabatan    ON jabatan.id_jabatan       = karyawan.id_jabatan
        JOIN departemen ON departemen.id_departemen = karyawan.id_departemen
        JOIN kehadiran  ON kehadiran.id_karyawan    = penggajian.id_karyawan
                       AND kehadiran.periode        = penggajian.periode
        WHERE id_slip = ?
    """, (id_slip,))
    return hasil[0] if hasil else None


def proses_gaji(periode):
    """Buat slip gaji untuk semua karyawan aktif yang sudah isi kehadiran
    dan belum digaji di periode ini. Hasilnya: jumlah slip yang dibuat.

    Semua slip disimpan dalam 1 TRANSAKSI: kalau satu saja gagal,
    semuanya dibatalkan. Jadi tidak ada bulan yang "setengah digaji"."""
    conn = koneksi()
    try:
        with conn:   # transaksi: selesai tanpa error -> commit, ada error -> rollback semua
            daftar = conn.execute("""
                SELECT karyawan.id_karyawan, jabatan.gaji_pokok, jabatan.tunjangan,
                       kehadiran.hari_kerja, kehadiran.hari_alpha, kehadiran.jam_lembur
                FROM karyawan
                JOIN jabatan   ON jabatan.id_jabatan    = karyawan.id_jabatan
                JOIN kehadiran ON kehadiran.id_karyawan = karyawan.id_karyawan
                WHERE karyawan.aktif = 1 AND kehadiran.periode = ?
                  AND NOT EXISTS (SELECT 1 FROM penggajian       -- lewati yang sudah digaji
                                  WHERE penggajian.id_karyawan = karyawan.id_karyawan
                                    AND penggajian.periode = kehadiran.periode)
            """, (periode,)).fetchall()

            for k in daftar:
                gaji = hitung_gaji(k["gaji_pokok"], k["tunjangan"],
                                   k["hari_kerja"], k["hari_alpha"], k["jam_lembur"])
                conn.execute("""
                    INSERT INTO penggajian (id_karyawan, periode, gaji_pokok, tunjangan,
                        uang_lembur, potongan_alpha, bpjs, pph21, gaji_bersih)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (k["id_karyawan"], periode, gaji["gaji_pokok"], gaji["tunjangan"],
                      gaji["uang_lembur"], gaji["potongan_alpha"], gaji["bpjs"],
                      gaji["pph21"], gaji["gaji_bersih"]))
    finally:
        conn.close()
    return len(daftar)


def batalkan_slip(id_slip):
    simpan("DELETE FROM penggajian WHERE id_slip = ?", (id_slip,))


def setujui_slip(id_slip):
    simpan("UPDATE penggajian SET status = 'disetujui' WHERE id_slip = ?", (id_slip,))


def tolak_slip(id_slip, alasan):
    simpan("UPDATE penggajian SET status = 'ditolak', alasan_tolak = ? WHERE id_slip = ?",
           (alasan, id_slip))
