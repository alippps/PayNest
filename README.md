# PayNest: Aplikasi Penggajian Karyawan

Aplikasi web sederhana untuk menghitung gaji karyawan.
Dibuat dengan **Python (Flask)**, **SQLite** sebagai database, dan **Bootstrap** untuk tampilan.

## Cara menjalankan

```bash
pip install flask
python app.py
```

Buka **http://127.0.0.1:5000**, lalu login dengan username `admin` dan password `admin123`.

Saat pertama kali dijalankan, file database `gaji.db` dibuat otomatis dan diisi 3 karyawan contoh.
Mau mulai dari nol? Hapus `gaji.db`, lalu jalankan `python app.py` lagi.

## Isi folder

| File | Gunanya |
|---|---|
| `app.py` | Daftar halaman web (rute). Menghubungkan URL, data, dan HTML |
| `database.py` | Fungsi untuk simpan & ambil data dari database |
| `kalkulasi.py` | Rumus hitung gaji |
| `schema.sql` | Struktur tabel database + data awal |
| `templates/` | File HTML untuk tiap halaman |
| `static/style.css` | Desain tampilan |

## Mulai baca dari mana?

Kalau baru belajar, baca kodenya dengan urutan ini:

1. **`kalkulasi.py`**: paling gampang, isinya cuma rumus. Coba jalankan `python kalkulasi.py`.
2. **`schema.sql`**: lihat tabel apa saja yang ada di database.
3. **`database.py`**: lihat bagaimana data disimpan dan diambil pakai SQL.
4. **`app.py`**: lihat bagaimana tiap alamat (URL) memanggil fungsi database lalu menampilkan HTML.
5. **`templates/`**: lihat bagaimana data ditampilkan di HTML pakai `{{ ... }}` dan `{% for %}`.

## Cara kerja (alur)

```
Browser buka /karyawan
      ↓
app.py  → fungsi karyawan()
      ↓
database.py → ambil data dari gaji.db
      ↓
templates/karyawan.html → ditampilkan ke browser
```

## Alur pemakaian

1. **Master**: lihat daftar departemen dan jabatan (jabatan menentukan gaji pokok + tunjangan).
2. **Karyawan**: tambah karyawan, pilih departemen, jabatan, dan rekening bank.
3. **Kehadiran**: isi hari kerja, hari alpha, dan jam lembur per bulan.
4. **Penggajian**: klik *Proses gaji* → slip dibuat otomatis → *Lihat slip* / *Export CSV*.

## Rumus gaji (`kalkulasi.py`)

```
gaji tetap     = gaji pokok + tunjangan
uang lembur    = jam lembur × (gaji tetap ÷ 173) × 1,5
potongan alpha = hari alpha × (gaji pokok ÷ hari kerja)
penghasilan    = gaji tetap + uang lembur − potongan alpha
BPJS           = 3% × gaji tetap
PPh 21         = 5% × penghasilan
GAJI BERSIH    = penghasilan − BPJS − PPh 21
```

Contoh: Staff (pokok Rp5.000.000 + tunjangan Rp500.000), 22 hari kerja, 1 hari alpha, 4 jam lembur.
Hasilnya bisa dicek dengan `python kalkulasi.py`.

> Tarif BPJS dan PPh 21 disederhanakan untuk tugas kuliah, bukan aturan resmi.

## Aturan data

- 1 nomor rekening hanya boleh dipakai 1 karyawan (`UNIQUE` di database).
- 1 karyawan hanya punya 1 data kehadiran & 1 slip per bulan.
- Kehadiran dikunci kalau gaji bulan itu sudah diproses (batalkan slip dulu untuk mengubah).
- Ada 2 cara "menghapus" karyawan:
  - **Nonaktifkan** = *soft delete*. Data masih ada dan bisa diaktifkan lagi. Karyawan
    nonaktif tidak muncul di form kehadiran dan tidak ikut proses gaji, tapi riwayat slipnya tetap ada.
  - **Hapus** = *hard delete*. Tombol ini baru muncul setelah karyawan dinonaktifkan. Data karyawan
    dihapus permanen **beserta semua kehadiran dan slip gajinya** (dalam 1 transaksi).
  - Kalau cuma salah ketik, cukup pakai **Edit**.
- Proses gaji yang tidak menghasilkan slip baru akan memberi tahu alasannya
  (kehadiran belum diisi, atau semua gaji bulan itu sudah diproses).

## Latihan (coba ubah sendiri)

1. Ganti tarif BPJS jadi 4% di `kalkulasi.py`, lalu proses ulang gaji. Apa yang berubah di slip?
2. Tambah jabatan baru "Direktur" di bagian *Data awal* `schema.sql`, lalu jalankan ulang `python app.py` dan cek halaman Master.
3. Tambah bank "CIMB" ke `DAFTAR_BANK` di `app.py`.
4. Tambah satu kotak angka baru di `templates/dashboard.html`, misalnya "Rata-rata gaji".
