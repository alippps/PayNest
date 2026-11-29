"""
kalkulasi.py — Logika perhitungan gaji (murni, tanpa database & tanpa GUI).

Dipisah supaya gampang dites dan gampang diganti kalau aturan berubah.
Semua nilai uang dalam RUPIAH BULAT (int), pembulatan ke rupiah terdekat.

CATATAN PENTING:
  Tarif BPJS, batas upah, PTKP, dan tarif PPh 21 di bawah adalah nilai
  default untuk keperluan tugas/simulasi. Cek ulang ke aturan terbaru
  sebelum dipakai untuk penggajian sungguhan. PPh 21 di sini memakai
  metode "disetahunkan" (sederhana), BUKAN metode TER bulanan.
"""
from dataclasses import dataclass, asdict

# ---------------------------------------------------------------- konfigurasi
JAM_KERJA_SEBULAN = 173            # pembagi upah sejam (aturan lembur)
TARIF_BPJS_KES = 0.01              # porsi karyawan
BATAS_UPAH_BPJS_KES = 12_000_000
TARIF_JHT = 0.02                   # porsi karyawan
TARIF_JP = 0.01                    # porsi karyawan
BATAS_UPAH_JP = 10_547_400         # berubah tiap tahun -> sesuaikan
BIAYA_JABATAN_PERSEN = 0.05
BIAYA_JABATAN_MAKS_SETAHUN = 6_000_000

PTKP = {
    "TK/0": 54_000_000, "TK/1": 58_500_000, "TK/2": 63_000_000, "TK/3": 67_500_000,
    "K/0": 58_500_000,  "K/1": 63_000_000,  "K/2": 67_500_000,  "K/3": 72_000_000,
}

# (batas atas lapisan PKP setahun, tarif)
LAPISAN_PPH21 = [
    (60_000_000, 0.05),
    (250_000_000, 0.15),
    (500_000_000, 0.25),
    (5_000_000_000, 0.30),
    (float("inf"), 0.35),
]


@dataclass
class HasilGaji:
    gaji_pokok: int
    tunjangan_jabatan: int
    uang_lembur: int
    gaji_kotor: int
    potongan_alpha: int
    bpjs_kesehatan: int
    bpjs_jht: int
    bpjs_jp: int
    pph21: int
    total_potongan: int
    gaji_bersih: int

    def to_dict(self):
        return asdict(self)


def bulat(x: float) -> int:
    """Pembulatan ke rupiah terdekat (half-up), hindari banker's rounding."""
    return int(x + 0.5) if x >= 0 else -int(-x + 0.5)


def hitung_lembur(upah_bulanan: int, hari_lembur: int, jam_lembur: int) -> int:
    """
    Jam pertama tiap hari lembur dibayar 1,5x upah sejam,
    jam-jam berikutnya 2x upah sejam. Upah sejam = upah bulanan / 173.
    """
    if jam_lembur == 0:
        return 0
    if hari_lembur < 1 or jam_lembur < hari_lembur:
        raise ValueError("Jam lembur harus >= hari lembur (min. 1 jam per hari lembur).")
    upah_sejam = upah_bulanan / JAM_KERJA_SEBULAN
    jam_pertama = hari_lembur
    jam_berikutnya = jam_lembur - hari_lembur
    return bulat(upah_sejam * (1.5 * jam_pertama + 2 * jam_berikutnya))


def hitung_pph21_bulanan(bruto_bulanan: int, iuran_pensiun_bulanan: int,
                         status_ptkp: str) -> int:
    """PPh 21 metode disetahunkan, lalu dibagi 12."""
    if status_ptkp not in PTKP:
        raise ValueError(f"Status PTKP tidak dikenal: {status_ptkp}")
    bruto_setahun = bruto_bulanan * 12
    biaya_jabatan = min(bruto_setahun * BIAYA_JABATAN_PERSEN, BIAYA_JABATAN_MAKS_SETAHUN)
    neto_setahun = bruto_setahun - biaya_jabatan - iuran_pensiun_bulanan * 12
    pkp = neto_setahun - PTKP[status_ptkp]
    if pkp <= 0:
        return 0
    pkp = int(pkp // 1000) * 1000          # PKP dibulatkan ke bawah ribuan

    pajak, batas_bawah = 0.0, 0
    for batas_atas, tarif in LAPISAN_PPH21:
        if pkp <= batas_bawah:
            break
        kena = min(pkp, batas_atas) - batas_bawah
        pajak += kena * tarif
        batas_bawah = batas_atas
    return bulat(pajak / 12)


def hitung_gaji(gaji_pokok: int, tunjangan_jabatan: int, hari_kerja: int,
                hari_alpha: int, hari_lembur: int, jam_lembur: int,
                status_ptkp: str) -> HasilGaji:
    # --- validasi input
    if gaji_pokok <= 0:
        raise ValueError("Gaji pokok harus > 0.")
    if not 1 <= hari_kerja <= 31:
        raise ValueError("Hari kerja harus 1–31.")
    if not 0 <= hari_alpha <= hari_kerja:
        raise ValueError("Hari alpha harus 0 s.d. hari kerja.")
    if hari_lembur < 0 or jam_lembur < 0:
        raise ValueError("Lembur tidak boleh negatif.")

    upah_tetap = gaji_pokok + tunjangan_jabatan

    # --- pendapatan
    uang_lembur = hitung_lembur(upah_tetap, hari_lembur, jam_lembur)
    gaji_kotor = upah_tetap + uang_lembur

    # --- potongan
    potongan_alpha = bulat(gaji_pokok / hari_kerja * hari_alpha)
    bpjs_kes = bulat(min(upah_tetap, BATAS_UPAH_BPJS_KES) * TARIF_BPJS_KES)
    bpjs_jht = bulat(upah_tetap * TARIF_JHT)
    bpjs_jp = bulat(min(upah_tetap, BATAS_UPAH_JP) * TARIF_JP)

    bruto_pajak = gaji_kotor - potongan_alpha
    pph21 = hitung_pph21_bulanan(bruto_pajak, bpjs_jht + bpjs_jp, status_ptkp)

    total_potongan = potongan_alpha + bpjs_kes + bpjs_jht + bpjs_jp + pph21
    gaji_bersih = gaji_kotor - total_potongan

    return HasilGaji(
        gaji_pokok=gaji_pokok,
        tunjangan_jabatan=tunjangan_jabatan,
        uang_lembur=uang_lembur,
        gaji_kotor=gaji_kotor,
        potongan_alpha=potongan_alpha,
        bpjs_kesehatan=bpjs_kes,
        bpjs_jht=bpjs_jht,
        bpjs_jp=bpjs_jp,
        pph21=pph21,
        total_potongan=total_potongan,
        gaji_bersih=gaji_bersih,
    )


def rupiah(n: int) -> str:
    """Format 5000000 -> 'Rp 5.000.000'."""
    tanda = "-" if n < 0 else ""
    return f"{tanda}Rp {abs(n):,}".replace(",", ".")
