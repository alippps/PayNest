"""
kalkulasi.py - Rumus menghitung gaji.

File ini TIDAK tahu apa-apa soal database atau web.
Isinya cuma rumus: masukkan angka -> keluar hasil hitungan.

Catatan: tarif di bawah ini disederhanakan untuk tugas kuliah,
bukan aturan pajak/BPJS yang sebenarnya.
"""

JAM_KERJA_SEBULAN = 173   # dipakai untuk menghitung upah per jam
TARIF_LEMBUR = 1.5        # lembur dibayar 1,5x upah per jam
TARIF_BPJS = 0.03         # potongan BPJS 3% dari gaji tetap
TARIF_PPH21 = 0.05        # potongan pajak 5% dari penghasilan


def hitung_gaji(gaji_pokok, tunjangan, hari_kerja, hari_alpha, jam_lembur):
    """Hitung semua komponen gaji, hasilnya berupa dictionary."""
    gaji_tetap = gaji_pokok + tunjangan

    # 1. Tambahan: uang lembur
    upah_per_jam = gaji_tetap / JAM_KERJA_SEBULAN
    uang_lembur = round(jam_lembur * upah_per_jam * TARIF_LEMBUR)

    # 2. Potongan: tidak masuk kerja (alpha)
    gaji_per_hari = gaji_pokok / hari_kerja
    potongan_alpha = round(hari_alpha * gaji_per_hari)

    # 3. Potongan: BPJS dan pajak
    bpjs = round(gaji_tetap * TARIF_BPJS)
    penghasilan = gaji_tetap + uang_lembur - potongan_alpha
    pph21 = round(penghasilan * TARIF_PPH21)

    # 4. Gaji bersih = penghasilan - BPJS - pajak
    gaji_bersih = penghasilan - bpjs - pph21

    return {
        "gaji_pokok": gaji_pokok,
        "tunjangan": tunjangan,
        "uang_lembur": uang_lembur,
        "potongan_alpha": potongan_alpha,
        "bpjs": bpjs,
        "pph21": pph21,
        "gaji_bersih": gaji_bersih,
    }


def rupiah(angka):
    """Ubah 5000000 menjadi 'Rp 5.000.000'."""
    return "Rp " + f"{angka:,}".replace(",", ".")


# Coba jalankan:  python kalkulasi.py
if __name__ == "__main__":
    hasil = hitung_gaji(5000000, 500000, hari_kerja=22, hari_alpha=1, jam_lembur=4)
    for nama, nilai in hasil.items():
        print(f"{nama:15} {rupiah(nilai)}")
