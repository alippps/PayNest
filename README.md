# PayNest: Aplikasi Penggajian Karyawan

Aplikasi web sederhana untuk menghitung gaji karyawan.
Dibuat dengan **Python (Flask)**, **SQLite** sebagai database, dan **Bootstrap** untuk tampilan.

## Cara menjalankan

```bash
pip install flask
python app.py
```

Buka **http://127.0.0.1:5000**, lalu login dengan salah satu akun berikut:

| Role | Username | Password |
|---|---|---|
| HRD | `hrd` | `hrd123` |
| Finance | `finance` | `finance123` |

Daftar akun ada di `AKUN` di `app.py`. Role disimpan di `session["role"]` saat login.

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

Urusan gaji dibagi ke 2 role:

- **HRD** menyiapkan data dasar (karyawan, kehadiran, lembur), lalu memproses gaji.
- **Finance** memeriksa slip, menyetujui atau menolaknya, lalu meng-export daftar transfer.

Langkah terakhir selalu di **Finance**. Kalau ditolak, slip kembali ke HRD untuk diperbaiki,
lalu diperiksa Finance lagi.

```
HRD: isi karyawan → isi kehadiran → Proses gaji  ◄─────────────────────┐
                                        ↓                              │
                          slip berstatus "Menunggu Finance"            │
                                        ↓                              │
Finance: periksa slip ─── salah ──► Tolak + alasan                     │
             │                          ↓                              │
            benar           HRD: Batalkan slip → perbaiki kehadiran ───┘
             ↓
          Setujui → Export CSV → transfer (SELESAI)
```

1. **Master** (semua role): lihat departemen dan jabatan (jabatan menentukan gaji pokok + tunjangan).
2. **Karyawan** (HRD): tambah karyawan, pilih departemen, jabatan, dan rekening bank.
3. **Kehadiran** (HRD): isi hari kerja, hari alpha, dan jam lembur per bulan.
4. **Proses gaji** (HRD): slip dibuat otomatis dengan status *Menunggu Finance*.
   Kalau ada yang salah, HRD bisa *Batalkan* slip, perbaiki kehadiran, lalu proses ulang.
5. **Setujui / Tolak** (Finance): slip yang benar disetujui. Slip yang salah ditolak
   dengan alasan, lalu HRD membatalkannya, memperbaiki kehadiran, dan memproses ulang.
6. **Export CSV** (Finance): daftar transfer, hanya berisi slip yang sudah disetujui.

## Hak akses

Diatur di `HAK_AKSES` di `app.py` dan dicek di fungsi `cek_login()` sebelum setiap halaman dibuka.

| Halaman / tombol | HRD | Finance |
|---|---|---|
| Dashboard, Master, daftar Penggajian, Lihat slip | ✓ | ✓ |
| Karyawan (tambah, edit, nonaktifkan, hapus) | ✓ | |
| Kehadiran | ✓ | |
| Proses gaji, Batalkan slip | ✓ | |
| Setujui / Tolak slip, Export CSV | | ✓ |

Menu dan tombol yang bukan hak role-nya disembunyikan. Kalau URL-nya dibuka langsung,
server tetap menolak dan mengembalikan ke dashboard.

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
- Slip yang sudah disetujui Finance tidak bisa dibatalkan HRD.
- Finance hanya bisa menyetujui / menolak slip yang masih *Menunggu Finance*, dan alasan tolak wajib diisi.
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
