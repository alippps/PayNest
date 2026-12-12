-- =====================================================================
-- Skema Database: Sistem Perhitungan Gaji Karyawan
-- DBMS        : SQLite 3 (sintaks kompatibel ke MySQL/PostgreSQL dgn sedikit
--               penyesuaian, mis. AUTOINCREMENT -> AUTO_INCREMENT / SERIAL)
-- =====================================================================
PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------
-- Master: Departemen
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS departemen (
    id_departemen   INTEGER PRIMARY KEY AUTOINCREMENT,
    nama_departemen TEXT    NOT NULL UNIQUE
);

-- ---------------------------------------------------------------------
-- Master: Jabatan (menentukan gaji pokok & tunjangan jabatan)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS jabatan (
    id_jabatan        INTEGER PRIMARY KEY AUTOINCREMENT,
    nama_jabatan      TEXT    NOT NULL UNIQUE,
    gaji_pokok        INTEGER NOT NULL CHECK (gaji_pokok > 0),
    tunjangan_jabatan INTEGER NOT NULL DEFAULT 0 CHECK (tunjangan_jabatan >= 0)
);

-- ---------------------------------------------------------------------
-- Master: Bank
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS bank (
    kode_bank TEXT PRIMARY KEY,          -- contoh: BCA, BRI, MANDIRI
    nama_bank TEXT NOT NULL UNIQUE
);

-- ---------------------------------------------------------------------
-- Karyawan
--   * id_karyawan  : UNIK (PRIMARY KEY), dibuat otomatis format EMP-0001
--   * no_rekening  : UNIK per bank -> UNIQUE(kode_bank, no_rekening)
--                    Disimpan TEXT supaya angka 0 di depan tidak hilang.
--   * email        : UNIK
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS karyawan (
    id_karyawan           TEXT    PRIMARY KEY,
    nama                  TEXT    NOT NULL,
    email                 TEXT    NOT NULL UNIQUE,
    id_departemen         INTEGER NOT NULL REFERENCES departemen(id_departemen),
    id_jabatan            INTEGER NOT NULL REFERENCES jabatan(id_jabatan),
    kode_bank             TEXT    NOT NULL REFERENCES bank(kode_bank),
    no_rekening           TEXT    NOT NULL CHECK (no_rekening GLOB '[0-9]*'
                                                  AND length(no_rekening) BETWEEN 6 AND 20),
    nama_pemilik_rekening TEXT    NOT NULL,
    status_ptkp           TEXT    NOT NULL DEFAULT 'TK/0'
                          CHECK (status_ptkp IN ('TK/0','TK/1','TK/2','TK/3',
                                                 'K/0','K/1','K/2','K/3')),
    tanggal_masuk         TEXT    NOT NULL,       -- format YYYY-MM-DD
    status_aktif          INTEGER NOT NULL DEFAULT 1 CHECK (status_aktif IN (0,1)),
    kenaikan_gaji         INTEGER NOT NULL DEFAULT 0 CHECK (kenaikan_gaji >= 0),
                                          -- total kenaikan gaji pokok yg disetujui
                                          -- (gaji pokok efektif = jabatan + kenaikan)
    UNIQUE (kode_bank, no_rekening)
);

-- ---------------------------------------------------------------------
-- Kehadiran & lembur per periode (1 baris per karyawan per bulan)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS kehadiran (
    id_kehadiran INTEGER PRIMARY KEY AUTOINCREMENT,
    id_karyawan  TEXT    NOT NULL REFERENCES karyawan(id_karyawan),
    periode      TEXT    NOT NULL,                    -- format YYYY-MM
    hari_kerja   INTEGER NOT NULL CHECK (hari_kerja BETWEEN 1 AND 31),
    hari_alpha   INTEGER NOT NULL DEFAULT 0 CHECK (hari_alpha >= 0),
    hari_lembur  INTEGER NOT NULL DEFAULT 0 CHECK (hari_lembur >= 0),
    jam_lembur   INTEGER NOT NULL DEFAULT 0 CHECK (jam_lembur >= 0),
    CHECK (hari_alpha <= hari_kerja),
    CHECK (jam_lembur >= hari_lembur),               -- tiap hari lembur min. 1 jam
    UNIQUE (id_karyawan, periode)
);

-- ---------------------------------------------------------------------
-- Penggajian / slip gaji (1 slip per karyawan per bulan)
-- Nilai komponen DISALIN (snapshot) supaya slip lama tidak berubah
-- walaupun gaji pokok di tabel jabatan dinaikkan.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS penggajian (
    id_slip           INTEGER PRIMARY KEY AUTOINCREMENT,
    id_karyawan       TEXT    NOT NULL REFERENCES karyawan(id_karyawan),
    id_kehadiran      INTEGER NOT NULL UNIQUE REFERENCES kehadiran(id_kehadiran),
    periode           TEXT    NOT NULL,
    gaji_pokok        INTEGER NOT NULL,
    tunjangan_jabatan INTEGER NOT NULL,
    uang_lembur       INTEGER NOT NULL,
    gaji_kotor        INTEGER NOT NULL,
    potongan_alpha    INTEGER NOT NULL,
    bpjs_kesehatan    INTEGER NOT NULL,
    bpjs_jht          INTEGER NOT NULL,
    bpjs_jp           INTEGER NOT NULL,
    pph21             INTEGER NOT NULL,
    total_potongan    INTEGER NOT NULL,
    gaji_bersih       INTEGER NOT NULL,
    kode_bank         TEXT    NOT NULL,     -- snapshot rekening tujuan transfer
    no_rekening       TEXT    NOT NULL,
    tanggal_proses    TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    UNIQUE (id_karyawan, periode)          -- cegah gaji dobel di bulan yg sama
);

-- ---------------------------------------------------------------------
-- Rekrutmen: calon yang lulus interview (diinput HRD), menunggu Finance
-- melengkapi rekening & PTKP. Setelah lengkap -> masuk tabel karyawan.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS rekrutmen (
    id_rekrutmen      INTEGER PRIMARY KEY AUTOINCREMENT,
    nama              TEXT    NOT NULL,
    email             TEXT    NOT NULL,
    id_departemen     INTEGER NOT NULL REFERENCES departemen(id_departemen),
    id_jabatan        INTEGER NOT NULL REFERENCES jabatan(id_jabatan),
    tanggal_masuk     TEXT    NOT NULL,
    catatan_interview TEXT    NOT NULL DEFAULT '',
    status            TEXT    NOT NULL DEFAULT 'menunggu_finance'
                      CHECK (status IN ('menunggu_finance','selesai','dibatalkan')),
    id_karyawan       TEXT    REFERENCES karyawan(id_karyawan),
    diajukan_oleh     TEXT    NOT NULL,
    diproses_oleh     TEXT,
    tanggal_ajuan     TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    tanggal_proses    TEXT
);

-- ---------------------------------------------------------------------
-- Pengajuan antar role:
--   kenaikan_gaji : Dirut mengajukan -> Finance konfirmasi
--   pemberhentian : HRD mengajukan  -> Dirut setuju/tolak, atau
--                   Dirut memerintahkan -> HRD melaksanakan
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pengajuan (
    id_pengajuan      INTEGER PRIMARY KEY AUTOINCREMENT,
    jenis             TEXT    NOT NULL CHECK (jenis IN ('kenaikan_gaji','pemberhentian')),
    id_karyawan       TEXT    NOT NULL REFERENCES karyawan(id_karyawan),
    nominal           INTEGER NOT NULL DEFAULT 0 CHECK (nominal >= 0),
    alasan            TEXT    NOT NULL,
    status            TEXT    NOT NULL
                      CHECK (status IN ('menunggu_finance','menunggu_dirut','menunggu_hrd',
                                        'selesai','ditolak')),
    diajukan_oleh     TEXT    NOT NULL,
    diputuskan_oleh   TEXT,
    catatan_keputusan TEXT,
    tanggal_ajuan     TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    tanggal_putus     TEXT
);

-- ---------------------------------------------------------------------
-- Data awal (seed)
-- ---------------------------------------------------------------------
INSERT OR IGNORE INTO departemen (nama_departemen) VALUES
    ('IT'), ('Keuangan'), ('HRD'), ('Operasional');

INSERT OR IGNORE INTO jabatan (nama_jabatan, gaji_pokok, tunjangan_jabatan) VALUES
    ('Staff',      5000000,  500000),
    ('Supervisor', 8000000, 1500000),
    ('Manager',   14000000, 3500000);

INSERT OR IGNORE INTO bank (kode_bank, nama_bank) VALUES
    ('BCA', 'Bank Central Asia'),
    ('BRI', 'Bank Rakyat Indonesia'),
    ('BNI', 'Bank Negara Indonesia'),
    ('MANDIRI', 'Bank Mandiri'),
    ('BSI', 'Bank Syariah Indonesia');
