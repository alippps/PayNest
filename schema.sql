-- ============================================================
-- Struktur database PayNest (SQLite)
-- Ada 5 tabel:
--   departemen  -> unit kerja (IT, Keuangan, ...)
--   jabatan     -> posisi + gaji pokok + tunjangan
--   karyawan    -> data orang
--   kehadiran   -> absen & lembur per bulan
--   penggajian  -> slip gaji per bulan (dibuat HRD, disetujui Finance)
-- ============================================================

CREATE TABLE IF NOT EXISTS departemen (
    id_departemen   INTEGER PRIMARY KEY AUTOINCREMENT,
    nama_departemen TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS jabatan (
    id_jabatan   INTEGER PRIMARY KEY AUTOINCREMENT,
    nama_jabatan TEXT    NOT NULL UNIQUE,
    gaji_pokok   INTEGER NOT NULL,
    tunjangan    INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS karyawan (
    id_karyawan   INTEGER PRIMARY KEY AUTOINCREMENT,
    nama          TEXT    NOT NULL,
    id_departemen INTEGER NOT NULL REFERENCES departemen(id_departemen),
    id_jabatan    INTEGER NOT NULL REFERENCES jabatan(id_jabatan),
    bank          TEXT    NOT NULL,
    no_rekening   TEXT    NOT NULL UNIQUE,     -- 1 rekening = 1 karyawan
    aktif         INTEGER NOT NULL DEFAULT 1   -- 1 = aktif, 0 = nonaktif
);

CREATE TABLE IF NOT EXISTS kehadiran (
    id_kehadiran INTEGER PRIMARY KEY AUTOINCREMENT,
    id_karyawan  INTEGER NOT NULL REFERENCES karyawan(id_karyawan),
    periode      TEXT    NOT NULL,             -- contoh: 2026-12
    hari_kerja   INTEGER NOT NULL CHECK (hari_kerja BETWEEN 1 AND 31),
    hari_alpha   INTEGER NOT NULL CHECK (hari_alpha BETWEEN 0 AND hari_kerja),
    jam_lembur   INTEGER NOT NULL CHECK (jam_lembur >= 0),
    UNIQUE (id_karyawan, periode)              -- 1 karyawan cuma 1 data per bulan
);

CREATE TABLE IF NOT EXISTS penggajian (
    id_slip        INTEGER PRIMARY KEY AUTOINCREMENT,
    id_karyawan    INTEGER NOT NULL REFERENCES karyawan(id_karyawan),
    periode        TEXT    NOT NULL,
    gaji_pokok     INTEGER NOT NULL,
    tunjangan      INTEGER NOT NULL,
    uang_lembur    INTEGER NOT NULL,
    potongan_alpha INTEGER NOT NULL,
    bpjs           INTEGER NOT NULL,
    pph21          INTEGER NOT NULL,
    gaji_bersih    INTEGER NOT NULL,
    status         TEXT    NOT NULL DEFAULT 'menunggu'           -- diubah oleh Finance
                   CHECK (status IN ('menunggu', 'disetujui', 'ditolak')),
    alasan_tolak   TEXT,                       -- diisi Finance kalau slip ditolak
    UNIQUE (id_karyawan, periode)              -- gaji tidak bisa dibayar 2x sebulan
);

-- Data awal
INSERT OR IGNORE INTO departemen (nama_departemen) VALUES
    ('IT'), ('Keuangan'), ('HRD'), ('Operasional');

INSERT OR IGNORE INTO jabatan (nama_jabatan, gaji_pokok, tunjangan) VALUES
    ('Staff',       5000000,  500000),
    ('Supervisor',  8000000, 1500000),
    ('Manager',    14000000, 3500000);
