"""
database.py — Lapisan akses data (SQLite).

Semua query ada di sini; GUI tidak boleh menulis SQL langsung.
Keunikan ID karyawan & no. rekening dijaga DUA lapis:
  1. Cek di Python sebelum INSERT -> pesan error yang ramah.
  2. Constraint PRIMARY KEY / UNIQUE di database -> jaminan terakhir
     (tetap aman walau ada bug di kode atau input dari jalur lain).
"""
import re
import sqlite3
from datetime import datetime
from pathlib import Path

from kalkulasi import hitung_gaji

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "gaji.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"

RE_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
RE_PERIODE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
RE_REKENING = re.compile(r"^\d{6,20}$")


class ValidasiError(Exception):
    """Error yang pesannya aman ditampilkan ke user."""


class Database:
    def __init__(self, path=DB_PATH):
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.conn.commit()

    def close(self):
        self.conn.close()

    # ------------------------------------------------------------- master
    def list_departemen(self):
        return self.conn.execute(
            "SELECT * FROM departemen ORDER BY nama_departemen").fetchall()

    def list_jabatan(self):
        return self.conn.execute(
            "SELECT * FROM jabatan ORDER BY gaji_pokok").fetchall()

    def list_bank(self):
        return self.conn.execute(
            "SELECT * FROM bank ORDER BY kode_bank").fetchall()

    # ----------------------------------------------------------- karyawan
    def _id_karyawan_baru(self) -> str:
        row = self.conn.execute(
            "SELECT MAX(CAST(substr(id_karyawan, 5) AS INTEGER)) FROM karyawan "
            "WHERE id_karyawan LIKE 'EMP-%'").fetchone()
        nomor = (row[0] or 0) + 1
        return f"EMP-{nomor:04d}"

    @staticmethod
    def _bersihkan_rekening(no_rek: str) -> str:
        # user sering ngetik pakai spasi / strip: "123-456 789" -> "123456789"
        return re.sub(r"[\s\-.]", "", no_rek or "")

    def _validasi_karyawan(self, d: dict, id_lama: str | None = None) -> dict:
        d = {k: (v.strip() if isinstance(v, str) else v) for k, v in d.items()}
        d["no_rekening"] = self._bersihkan_rekening(d.get("no_rekening", ""))
        d["email"] = (d.get("email") or "").lower()

        wajib = ["nama", "email", "id_departemen", "id_jabatan", "kode_bank",
                 "no_rekening", "nama_pemilik_rekening", "status_ptkp", "tanggal_masuk"]
        kosong = [f for f in wajib if not d.get(f)]
        if kosong:
            raise ValidasiError("Field wajib belum diisi: " + ", ".join(kosong))
        if not RE_EMAIL.match(d["email"]):
            raise ValidasiError("Format email tidak valid.")
        if not RE_REKENING.match(d["no_rekening"]):
            raise ValidasiError("No. rekening harus angka 6–20 digit.")
        try:
            datetime.strptime(d["tanggal_masuk"], "%Y-%m-%d")
        except ValueError:
            raise ValidasiError("Tanggal masuk harus format YYYY-MM-DD.")

        # --- cek keunikan (pesan ramah); id_lama dikecualikan saat edit
        dup = self.conn.execute(
            "SELECT id_karyawan, nama FROM karyawan "
            "WHERE kode_bank = ? AND no_rekening = ? AND id_karyawan IS NOT ?",
            (d["kode_bank"], d["no_rekening"], id_lama)).fetchone()
        if dup:
            raise ValidasiError(
                f"No. rekening {d['kode_bank']} {d['no_rekening']} sudah dipakai "
                f"oleh {dup['id_karyawan']} ({dup['nama']}).")
        dup = self.conn.execute(
            "SELECT id_karyawan FROM karyawan WHERE email = ? AND id_karyawan IS NOT ?",
            (d["email"], id_lama)).fetchone()
        if dup:
            raise ValidasiError(f"Email sudah dipakai oleh {dup['id_karyawan']}.")
        return d

    def tambah_karyawan(self, data: dict) -> str:
        d = self._validasi_karyawan(data)
        try:
            with self.conn:                       # transaksi: commit / rollback otomatis
                id_baru = self._id_karyawan_baru()
                self.conn.execute(
                    """INSERT INTO karyawan (id_karyawan, nama, email, id_departemen,
                           id_jabatan, kode_bank, no_rekening, nama_pemilik_rekening,
                           status_ptkp, tanggal_masuk)
                       VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (id_baru, d["nama"], d["email"], d["id_departemen"], d["id_jabatan"],
                     d["kode_bank"], d["no_rekening"], d["nama_pemilik_rekening"],
                     d["status_ptkp"], d["tanggal_masuk"]))
            return id_baru
        except sqlite3.IntegrityError as e:
            raise ValidasiError(f"Data ditolak database (duplikat/tidak valid): {e}")

    def update_karyawan(self, id_karyawan: str, data: dict):
        d = self._validasi_karyawan(data, id_lama=id_karyawan)
        try:
            with self.conn:
                self.conn.execute(
                    """UPDATE karyawan SET nama=?, email=?, id_departemen=?, id_jabatan=?,
                           kode_bank=?, no_rekening=?, nama_pemilik_rekening=?,
                           status_ptkp=?, tanggal_masuk=?
                       WHERE id_karyawan=?""",
                    (d["nama"], d["email"], d["id_departemen"], d["id_jabatan"],
                     d["kode_bank"], d["no_rekening"], d["nama_pemilik_rekening"],
                     d["status_ptkp"], d["tanggal_masuk"], id_karyawan))
        except sqlite3.IntegrityError as e:
            raise ValidasiError(f"Data ditolak database (duplikat/tidak valid): {e}")

    def set_status_aktif(self, id_karyawan: str, aktif: bool):
        # Karyawan TIDAK dihapus fisik: riwayat slip gajinya harus tetap ada.
        with self.conn:
            self.conn.execute("UPDATE karyawan SET status_aktif=? WHERE id_karyawan=?",
                              (1 if aktif else 0, id_karyawan))

    def list_karyawan(self, cari: str = "", hanya_aktif: bool = False):
        sql = """SELECT k.*, d.nama_departemen, j.nama_jabatan
                 FROM karyawan k
                 JOIN departemen d ON d.id_departemen = k.id_departemen
                 JOIN jabatan j    ON j.id_jabatan    = k.id_jabatan
                 WHERE (k.id_karyawan LIKE ? OR k.nama LIKE ? OR k.no_rekening LIKE ?)"""
        if hanya_aktif:
            sql += " AND k.status_aktif = 1"
        pola = f"%{cari.strip()}%"
        return self.conn.execute(sql + " ORDER BY k.id_karyawan",
                                 (pola, pola, pola)).fetchall()

    def get_karyawan(self, id_karyawan: str):
        return self.conn.execute(
            """SELECT k.*, j.gaji_pokok, j.tunjangan_jabatan, j.nama_jabatan,
                      d.nama_departemen
               FROM karyawan k
               JOIN jabatan j ON j.id_jabatan = k.id_jabatan
               JOIN departemen d ON d.id_departemen = k.id_departemen
               WHERE k.id_karyawan = ?""", (id_karyawan,)).fetchone()

    # ---------------------------------------------------------- kehadiran
    def simpan_kehadiran(self, id_karyawan, periode, hari_kerja, hari_alpha,
                         hari_lembur, jam_lembur):
        if not RE_PERIODE.match(periode or ""):
            raise ValidasiError("Periode harus format YYYY-MM, contoh 2026-11.")
        if not self.get_karyawan(id_karyawan):
            raise ValidasiError("Karyawan tidak ditemukan.")
        if self.conn.execute("SELECT 1 FROM penggajian WHERE id_karyawan=? AND periode=?",
                             (id_karyawan, periode)).fetchone():
            raise ValidasiError("Gaji periode ini sudah diproses; kehadiran dikunci.")
        if not 1 <= hari_kerja <= 31:
            raise ValidasiError("Hari kerja harus 1–31.")
        if not 0 <= hari_alpha <= hari_kerja:
            raise ValidasiError("Hari alpha harus 0 s.d. hari kerja.")
        if hari_lembur < 0 or jam_lembur < 0:
            raise ValidasiError("Lembur tidak boleh negatif.")
        if jam_lembur and jam_lembur < hari_lembur:
            raise ValidasiError("Jam lembur harus >= hari lembur.")
        if hari_lembur and not jam_lembur:
            raise ValidasiError("Hari lembur diisi tapi jam lembur 0.")
        with self.conn:
            self.conn.execute(
                """INSERT INTO kehadiran (id_karyawan, periode, hari_kerja, hari_alpha,
                                          hari_lembur, jam_lembur)
                   VALUES (?,?,?,?,?,?)
                   ON CONFLICT(id_karyawan, periode) DO UPDATE SET
                       hari_kerja=excluded.hari_kerja, hari_alpha=excluded.hari_alpha,
                       hari_lembur=excluded.hari_lembur, jam_lembur=excluded.jam_lembur""",
                (id_karyawan, periode, hari_kerja, hari_alpha, hari_lembur, jam_lembur))

    def list_kehadiran(self, periode: str):
        return self.conn.execute(
            """SELECT h.*, k.nama,
                      EXISTS(SELECT 1 FROM penggajian p
                             WHERE p.id_kehadiran = h.id_kehadiran) AS sudah_diproses
               FROM kehadiran h JOIN karyawan k ON k.id_karyawan = h.id_karyawan
               WHERE h.periode = ? ORDER BY h.id_karyawan""", (periode,)).fetchall()

    # --------------------------------------------------------- penggajian
    def proses_gaji(self, periode: str) -> dict:
        """
        Hitung & simpan slip untuk semua karyawan aktif yang:
          - sudah punya data kehadiran di periode tsb, dan
          - belum punya slip di periode tsb.
        Semua dalam SATU transaksi: gagal satu -> batal semua.
        """
        if not RE_PERIODE.match(periode or ""):
            raise ValidasiError("Periode harus format YYYY-MM, contoh 2026-11.")

        kandidat = self.conn.execute(
            """SELECT k.id_karyawan, k.nama, k.status_ptkp, k.kode_bank, k.no_rekening,
                      j.gaji_pokok, j.tunjangan_jabatan, h.*
               FROM karyawan k
               JOIN jabatan j   ON j.id_jabatan = k.id_jabatan
               JOIN kehadiran h ON h.id_karyawan = k.id_karyawan AND h.periode = ?
               WHERE k.status_aktif = 1
                 AND NOT EXISTS (SELECT 1 FROM penggajian p
                                 WHERE p.id_karyawan = k.id_karyawan AND p.periode = ?)""",
            (periode, periode)).fetchall()

        tanpa_kehadiran = [r["id_karyawan"] for r in self.conn.execute(
            """SELECT id_karyawan FROM karyawan k WHERE status_aktif = 1
               AND NOT EXISTS (SELECT 1 FROM kehadiran h
                               WHERE h.id_karyawan = k.id_karyawan AND h.periode = ?)""",
            (periode,))]

        diproses = []
        with self.conn:
            for r in kandidat:
                h = hitung_gaji(r["gaji_pokok"], r["tunjangan_jabatan"], r["hari_kerja"],
                                r["hari_alpha"], r["hari_lembur"], r["jam_lembur"],
                                r["status_ptkp"])
                self.conn.execute(
                    """INSERT INTO penggajian (id_karyawan, id_kehadiran, periode,
                           gaji_pokok, tunjangan_jabatan, uang_lembur, gaji_kotor,
                           potongan_alpha, bpjs_kesehatan, bpjs_jht, bpjs_jp, pph21,
                           total_potongan, gaji_bersih, kode_bank, no_rekening)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (r["id_karyawan"], r["id_kehadiran"], periode, h.gaji_pokok,
                     h.tunjangan_jabatan, h.uang_lembur, h.gaji_kotor, h.potongan_alpha,
                     h.bpjs_kesehatan, h.bpjs_jht, h.bpjs_jp, h.pph21,
                     h.total_potongan, h.gaji_bersih, r["kode_bank"], r["no_rekening"]))
                diproses.append(r["id_karyawan"])
        return {"diproses": diproses, "tanpa_kehadiran": tanpa_kehadiran}

    def list_penggajian(self, periode: str):
        return self.conn.execute(
            """SELECT p.*, k.nama FROM penggajian p
               JOIN karyawan k ON k.id_karyawan = p.id_karyawan
               WHERE p.periode = ? ORDER BY p.id_karyawan""", (periode,)).fetchall()

    def get_slip(self, id_slip: int):
        return self.conn.execute(
            """SELECT p.*, k.nama, k.nama_pemilik_rekening, j.nama_jabatan,
                      d.nama_departemen, h.hari_kerja, h.hari_alpha,
                      h.hari_lembur, h.jam_lembur
               FROM penggajian p
               JOIN karyawan k   ON k.id_karyawan = p.id_karyawan
               JOIN jabatan j    ON j.id_jabatan = k.id_jabatan
               JOIN departemen d ON d.id_departemen = k.id_departemen
               JOIN kehadiran h  ON h.id_kehadiran = p.id_kehadiran
               WHERE p.id_slip = ?""", (id_slip,)).fetchone()

    def batalkan_gaji(self, id_slip: int):
        """Hapus slip supaya bisa dihitung ulang (mis. salah input kehadiran)."""
        with self.conn:
            self.conn.execute("DELETE FROM penggajian WHERE id_slip = ?", (id_slip,))
