# Program Perhitungan Gaji Karyawan

PayNest — aplikasi payroll berbasis Flask + Jinja2 + Bootstrap + SQLite.
Versi desktop Tkinter tetap tersedia lewat `app.py`.

## Cara menjalankan

```bash
cd gaji
python app.py
```

File `gaji.db` otomatis dibuat saat pertama kali jalan, lengkap dengan data awal
departemen, jabatan, dan bank.

> Kalau muncul `No module named 'tkinter'` di Linux: `sudo apt install python3-tk`.
> Di Windows/macOS (installer python.org) Tkinter sudah ikut.

## Alur pemakaian

1. **Data Karyawan**: isi form, klik *Simpan Baru* → ID dibuat otomatis (EMP-0001).
   No. rekening yang sudah dipakai di bank yang sama akan ditolak.
2. **Kehadiran & Lembur**: pilih periode (YYYY-MM) dan karyawan, isi hari kerja,
   hari alpha, hari lembur, jam lembur → *Simpan Kehadiran*.
3. **Proses Gaji & Slip**: isi periode → *Proses Gaji*. Klik dua kali baris untuk
   lihat slip. *Export CSV* untuk daftar transfer ke bank.

## Struktur file

| File | Isi |
|---|---|
| `app.py` | GUI (3 tab) |
| `database.py` | Semua query SQL, validasi, cek keunikan |
| `kalkulasi.py` | Rumus gaji (lembur, alpha, BPJS, PPh 21) |
| `schema.sql` | Struktur tabel + constraint + data awal |

## Keunikan data

- `id_karyawan` → PRIMARY KEY, dibuat otomatis.
- `UNIQUE(kode_bank, no_rekening)` → satu rekening di satu bank hanya untuk satu karyawan.
  Mau unik global (tanpa melihat bank)? Ganti jadi `no_rekening TEXT NOT NULL UNIQUE`
  di `schema.sql`, lalu hapus `gaji.db` supaya dibuat ulang.
- `email` → UNIQUE.
- `UNIQUE(id_karyawan, periode)` di tabel penggajian → gaji tidak bisa diproses dua kali.

Tarif BPJS/PPh 21 ada di bagian atas `kalkulasi.py` sebagai konstanta; PPh 21 memakai
metode disetahunkan (sederhana), bukan TER. Cek ulang sebelum dipakai untuk gaji sungguhan.
