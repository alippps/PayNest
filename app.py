"""
app.py — GUI Sistem Perhitungan Gaji Karyawan (Tkinter + SQLite).

Jalankan:  python app.py
"""
import csv
import tkinter as tk
from datetime import date
from tkinter import ttk, messagebox, filedialog

from database import Database, ValidasiError
from kalkulasi import PTKP, rupiah


class App(tk.Tk):
    def __init__(self, db: Database):
        super().__init__()
        self.db = db
        self.title("Sistem Perhitungan Gaji Karyawan")
        self.geometry("1150x640")
        self.minsize(1000, 560)

        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Treeview", rowheight=24)
        style.configure("Judul.TLabel", font=("Segoe UI", 11, "bold"))

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=8, pady=8)
        self.tab_karyawan = TabKaryawan(nb, self)
        self.tab_kehadiran = TabKehadiran(nb, self)
        self.tab_gaji = TabPenggajian(nb, self)
        nb.add(self.tab_karyawan, text="  Data Karyawan  ")
        nb.add(self.tab_kehadiran, text="  Kehadiran & Lembur  ")
        nb.add(self.tab_gaji, text="  Proses Gaji & Slip  ")
        nb.bind("<<NotebookTabChanged>>", lambda e: self.refresh_semua())

        self.protocol("WM_DELETE_WINDOW", self.keluar)

    def refresh_semua(self):
        self.tab_karyawan.muat_tabel()
        self.tab_kehadiran.muat_karyawan()
        self.tab_kehadiran.muat_tabel()
        self.tab_gaji.muat_tabel()

    def keluar(self):
        self.db.close()
        self.destroy()


def periode_sekarang() -> str:
    return date.today().strftime("%Y-%m")


def buat_tree(parent, kolom: list[tuple[str, str, int]]) -> ttk.Treeview:
    frame = ttk.Frame(parent)
    frame.pack(fill="both", expand=True)
    tree = ttk.Treeview(frame, columns=[k for k, _, _ in kolom], show="headings",
                        selectmode="browse")
    for key, judul, lebar in kolom:
        tree.heading(key, text=judul)
        tree.column(key, width=lebar, minwidth=50, anchor="w", stretch=False)
    sb_y = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    sb_x = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=sb_y.set, xscrollcommand=sb_x.set)
    tree.grid(row=0, column=0, sticky="nsew")
    sb_y.grid(row=0, column=1, sticky="ns")
    sb_x.grid(row=1, column=0, sticky="ew")
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    return tree


# =========================================================== TAB KARYAWAN
class TabKaryawan(ttk.Frame):
    def __init__(self, parent, app: App):
        super().__init__(parent, padding=10)
        self.app = app
        self.id_terpilih = None

        # --- data master untuk combobox: label -> id
        self.map_dept = {r["nama_departemen"]: r["id_departemen"] for r in app.db.list_departemen()}
        self.map_jab = {f'{r["nama_jabatan"]} ({rupiah(r["gaji_pokok"])})': r["id_jabatan"]
                        for r in app.db.list_jabatan()}
        self.map_bank = {f'{r["kode_bank"]} - {r["nama_bank"]}': r["kode_bank"]
                         for r in app.db.list_bank()}

        # --- form kiri
        form = ttk.LabelFrame(self, text="Form Karyawan", padding=10)
        form.pack(side="left", fill="y", padx=(0, 10))

        self.lbl_id = ttk.Label(form, text="ID Karyawan: (otomatis)", style="Judul.TLabel")
        self.lbl_id.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))

        self.v = {k: tk.StringVar() for k in
                  ["nama", "email", "dept", "jab", "bank", "no_rekening",
                   "nama_pemilik_rekening", "status_ptkp", "tanggal_masuk"]}
        self.v["status_ptkp"].set("TK/0")
        self.v["tanggal_masuk"].set(date.today().isoformat())

        baris = [
            ("Nama Lengkap", ttk.Entry(form, textvariable=self.v["nama"], width=32)),
            ("Email", ttk.Entry(form, textvariable=self.v["email"], width=32)),
            ("Departemen", ttk.Combobox(form, textvariable=self.v["dept"], state="readonly",
                                        values=list(self.map_dept), width=30)),
            ("Jabatan", ttk.Combobox(form, textvariable=self.v["jab"], state="readonly",
                                     values=list(self.map_jab), width=30)),
            ("Bank", ttk.Combobox(form, textvariable=self.v["bank"], state="readonly",
                                  values=list(self.map_bank), width=30)),
            ("No. Rekening", ttk.Entry(form, textvariable=self.v["no_rekening"], width=32)),
            ("Nama di Rekening", ttk.Entry(form, textvariable=self.v["nama_pemilik_rekening"],
                                           width=32)),
            ("Status PTKP", ttk.Combobox(form, textvariable=self.v["status_ptkp"],
                                         state="readonly", values=list(PTKP), width=30)),
            ("Tgl Masuk (YYYY-MM-DD)", ttk.Entry(form, textvariable=self.v["tanggal_masuk"],
                                                 width=32)),
        ]
        for i, (label, widget) in enumerate(baris, start=1):
            ttk.Label(form, text=label).grid(row=i, column=0, sticky="w", pady=3)
            widget.grid(row=i, column=1, sticky="we", pady=3)

        tombol = ttk.Frame(form)
        tombol.grid(row=len(baris) + 1, column=0, columnspan=2, pady=(12, 0), sticky="we")
        ttk.Button(tombol, text="Simpan Baru", command=self.simpan_baru).pack(fill="x", pady=2)
        ttk.Button(tombol, text="Update Data", command=self.update).pack(fill="x", pady=2)
        ttk.Button(tombol, text="Aktif / Nonaktifkan", command=self.toggle_aktif).pack(fill="x", pady=2)
        ttk.Button(tombol, text="Bersihkan Form", command=self.bersihkan).pack(fill="x", pady=2)

        # --- tabel kanan
        kanan = ttk.Frame(self)
        kanan.pack(side="left", fill="both", expand=True)
        cari_bar = ttk.Frame(kanan)
        cari_bar.pack(fill="x", pady=(0, 6))
        ttk.Label(cari_bar, text="Cari (ID / nama / no. rek):").pack(side="left")
        self.v_cari = tk.StringVar()
        e = ttk.Entry(cari_bar, textvariable=self.v_cari, width=30)
        e.pack(side="left", padx=6)
        e.bind("<KeyRelease>", lambda _e: self.muat_tabel())

        self.tree = buat_tree(kanan, [
            ("id", "ID", 80), ("nama", "Nama", 160), ("dept", "Departemen", 100),
            ("jab", "Jabatan", 90), ("bank", "Bank", 70), ("rek", "No. Rekening", 130),
            ("ptkp", "PTKP", 50), ("status", "Status", 70)])
        self.tree.bind("<<TreeviewSelect>>", self.pilih_baris)
        self.muat_tabel()

    def _data_form(self) -> dict:
        return {
            "nama": self.v["nama"].get(),
            "email": self.v["email"].get(),
            "id_departemen": self.map_dept.get(self.v["dept"].get()),
            "id_jabatan": self.map_jab.get(self.v["jab"].get()),
            "kode_bank": self.map_bank.get(self.v["bank"].get()),
            "no_rekening": self.v["no_rekening"].get(),
            "nama_pemilik_rekening": self.v["nama_pemilik_rekening"].get(),
            "status_ptkp": self.v["status_ptkp"].get(),
            "tanggal_masuk": self.v["tanggal_masuk"].get(),
        }

    def simpan_baru(self):
        try:
            id_baru = self.app.db.tambah_karyawan(self._data_form())
        except ValidasiError as e:
            messagebox.showerror("Gagal menyimpan", str(e))
            return
        messagebox.showinfo("Berhasil", f"Karyawan tersimpan dengan ID {id_baru}.")
        self.bersihkan()
        self.muat_tabel()

    def update(self):
        if not self.id_terpilih:
            messagebox.showwarning("Pilih data", "Pilih karyawan di tabel dulu.")
            return
        try:
            self.app.db.update_karyawan(self.id_terpilih, self._data_form())
        except ValidasiError as e:
            messagebox.showerror("Gagal update", str(e))
            return
        messagebox.showinfo("Berhasil", f"Data {self.id_terpilih} diperbarui.")
        self.muat_tabel()

    def toggle_aktif(self):
        if not self.id_terpilih:
            messagebox.showwarning("Pilih data", "Pilih karyawan di tabel dulu.")
            return
        k = self.app.db.get_karyawan(self.id_terpilih)
        aktif_baru = not bool(k["status_aktif"])
        aksi = "mengaktifkan" if aktif_baru else "menonaktifkan"
        if messagebox.askyesno("Konfirmasi", f"Yakin {aksi} {k['nama']}?"):
            self.app.db.set_status_aktif(self.id_terpilih, aktif_baru)
            self.muat_tabel()

    def bersihkan(self):
        self.id_terpilih = None
        self.lbl_id.config(text="ID Karyawan: (otomatis)")
        for k, var in self.v.items():
            var.set("")
        self.v["status_ptkp"].set("TK/0")
        self.v["tanggal_masuk"].set(date.today().isoformat())
        self.tree.selection_remove(self.tree.selection())

    def pilih_baris(self, _event=None):
        sel = self.tree.selection()
        if not sel:
            return
        k = self.app.db.get_karyawan(sel[0])
        self.id_terpilih = k["id_karyawan"]
        self.lbl_id.config(text=f"ID Karyawan: {k['id_karyawan']}")
        self.v["nama"].set(k["nama"])
        self.v["email"].set(k["email"])
        self.v["dept"].set(next(l for l, i in self.map_dept.items() if i == k["id_departemen"]))
        self.v["jab"].set(next(l for l, i in self.map_jab.items() if i == k["id_jabatan"]))
        self.v["bank"].set(next(l for l, i in self.map_bank.items() if i == k["kode_bank"]))
        self.v["no_rekening"].set(k["no_rekening"])
        self.v["nama_pemilik_rekening"].set(k["nama_pemilik_rekening"])
        self.v["status_ptkp"].set(k["status_ptkp"])
        self.v["tanggal_masuk"].set(k["tanggal_masuk"])

    def muat_tabel(self):
        self.tree.delete(*self.tree.get_children())
        for r in self.app.db.list_karyawan(self.v_cari.get()):
            self.tree.insert("", "end", iid=r["id_karyawan"], values=(
                r["id_karyawan"], r["nama"], r["nama_departemen"], r["nama_jabatan"],
                r["kode_bank"], r["no_rekening"], r["status_ptkp"],
                "Aktif" if r["status_aktif"] else "Nonaktif"))


# ========================================================== TAB KEHADIRAN
class TabKehadiran(ttk.Frame):
    def __init__(self, parent, app: App):
        super().__init__(parent, padding=10)
        self.app = app
        self.map_kar = {}

        form = ttk.LabelFrame(self, text="Input Kehadiran Bulanan", padding=10)
        form.pack(side="left", fill="y", padx=(0, 10))

        self.v_periode = tk.StringVar(value=periode_sekarang())
        self.v_kar = tk.StringVar()
        self.v_num = {k: tk.IntVar(value=v) for k, v in
                      [("hari_kerja", 22), ("hari_alpha", 0), ("hari_lembur", 0), ("jam_lembur", 0)]}

        ttk.Label(form, text="Periode (YYYY-MM)").grid(row=0, column=0, sticky="w", pady=3)
        ep = ttk.Entry(form, textvariable=self.v_periode, width=28)
        ep.grid(row=0, column=1, pady=3)
        ep.bind("<FocusOut>", lambda _e: self.muat_tabel())

        ttk.Label(form, text="Karyawan (aktif)").grid(row=1, column=0, sticky="w", pady=3)
        self.cb_kar = ttk.Combobox(form, textvariable=self.v_kar, state="readonly", width=26)
        self.cb_kar.grid(row=1, column=1, pady=3)

        label = {"hari_kerja": "Hari kerja", "hari_alpha": "Hari alpha (tanpa ket.)",
                 "hari_lembur": "Jumlah hari lembur", "jam_lembur": "Total jam lembur"}
        for i, (k, var) in enumerate(self.v_num.items(), start=2):
            ttk.Label(form, text=label[k]).grid(row=i, column=0, sticky="w", pady=3)
            ttk.Spinbox(form, from_=0, to=300, textvariable=var, width=26).grid(
                row=i, column=1, pady=3)

        ttk.Label(form, text="Lembur: jam ke-1 tiap hari 1,5x,\njam berikutnya 2x upah sejam.",
                  foreground="#555").grid(row=7, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Button(form, text="Simpan Kehadiran", command=self.simpan).grid(
            row=8, column=0, columnspan=2, sticky="we", pady=(12, 0))

        kanan = ttk.Frame(self)
        kanan.pack(side="left", fill="both", expand=True)
        ttk.Label(kanan, text="Kehadiran periode terpilih", style="Judul.TLabel").pack(
            anchor="w", pady=(0, 6))
        self.tree = buat_tree(kanan, [
            ("id", "ID", 80), ("nama", "Nama", 180), ("hk", "Hari Kerja", 80),
            ("alpha", "Alpha", 60), ("hl", "Hari Lembur", 90), ("jl", "Jam Lembur", 90),
            ("status", "Status Gaji", 110)])
        self.tree.bind("<<TreeviewSelect>>", self.pilih_baris)
        self.muat_karyawan()
        self.muat_tabel()

    def muat_karyawan(self):
        self.map_kar = {f'{r["id_karyawan"]} - {r["nama"]}': r["id_karyawan"]
                        for r in self.app.db.list_karyawan(hanya_aktif=True)}
        self.cb_kar["values"] = list(self.map_kar)

    def simpan(self):
        id_kar = self.map_kar.get(self.v_kar.get())
        if not id_kar:
            messagebox.showwarning("Pilih karyawan", "Pilih karyawan dulu.")
            return
        try:
            nilai = {k: int(v.get()) for k, v in self.v_num.items()}
            self.app.db.simpan_kehadiran(id_kar, self.v_periode.get().strip(), **nilai)
        except (tk.TclError, ValueError):
            messagebox.showerror("Input salah", "Isian hari/jam harus angka bulat.")
            return
        except ValidasiError as e:
            messagebox.showerror("Gagal menyimpan", str(e))
            return
        self.muat_tabel()

    def pilih_baris(self, _e=None):
        sel = self.tree.selection()
        if not sel:
            return
        vals = self.tree.item(sel[0], "values")
        label = next((l for l, i in self.map_kar.items() if i == vals[0]), "")
        self.v_kar.set(label)
        for k, v in zip(["hari_kerja", "hari_alpha", "hari_lembur", "jam_lembur"], vals[2:6]):
            self.v_num[k].set(int(v))

    def muat_tabel(self):
        self.tree.delete(*self.tree.get_children())
        for r in self.app.db.list_kehadiran(self.v_periode.get().strip()):
            self.tree.insert("", "end", iid=r["id_karyawan"], values=(
                r["id_karyawan"], r["nama"], r["hari_kerja"], r["hari_alpha"],
                r["hari_lembur"], r["jam_lembur"],
                "Sudah diproses" if r["sudah_diproses"] else "Belum"))


# ========================================================= TAB PENGGAJIAN
class TabPenggajian(ttk.Frame):
    def __init__(self, parent, app: App):
        super().__init__(parent, padding=10)
        self.app = app

        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(0, 8))
        ttk.Label(bar, text="Periode (YYYY-MM):").pack(side="left")
        self.v_periode = tk.StringVar(value=periode_sekarang())
        ttk.Entry(bar, textvariable=self.v_periode, width=10).pack(side="left", padx=6)
        ttk.Button(bar, text="Tampilkan", command=self.muat_tabel).pack(side="left", padx=2)
        ttk.Button(bar, text="Proses Gaji", command=self.proses).pack(side="left", padx=2)
        ttk.Button(bar, text="Lihat Slip", command=self.lihat_slip).pack(side="left", padx=2)
        ttk.Button(bar, text="Batalkan Slip", command=self.batalkan).pack(side="left", padx=2)
        ttk.Button(bar, text="Export CSV (transfer)", command=self.export_csv).pack(side="left", padx=2)

        self.tree = buat_tree(self, [
            ("slip", "No. Slip", 65), ("id", "ID", 75), ("nama", "Nama", 150),
            ("kotor", "Gaji Kotor", 115), ("potongan", "Total Potongan", 115),
            ("pph", "PPh 21", 95), ("bersih", "Gaji Bersih", 120),
            ("bank", "Bank", 70), ("rek", "No. Rekening", 125)])
        self.tree.bind("<Double-1>", lambda _e: self.lihat_slip())

        self.lbl_total = ttk.Label(self, text="", style="Judul.TLabel")
        self.lbl_total.pack(anchor="e", pady=(6, 0))
        self.muat_tabel()

    def proses(self):
        periode = self.v_periode.get().strip()
        if not messagebox.askyesno("Konfirmasi", f"Proses gaji periode {periode}?"):
            return
        try:
            hasil = self.app.db.proses_gaji(periode)
        except (ValidasiError, ValueError) as e:
            messagebox.showerror("Gagal", str(e))
            return
        pesan = f"{len(hasil['diproses'])} slip gaji dibuat."
        if hasil["tanpa_kehadiran"]:
            pesan += ("\n\nBelum ada data kehadiran (tidak diproses):\n"
                      + ", ".join(hasil["tanpa_kehadiran"]))
        messagebox.showinfo("Selesai", pesan)
        self.muat_tabel()

    def _slip_terpilih(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Pilih slip", "Pilih baris slip di tabel dulu.")
            return None
        return int(sel[0])

    def lihat_slip(self):
        id_slip = self._slip_terpilih()
        if id_slip is None:
            return
        s = self.app.db.get_slip(id_slip)
        teks = buat_teks_slip(s)
        win = tk.Toplevel(self)
        win.title(f"Slip Gaji {s['id_karyawan']} - {s['periode']}")
        txt = tk.Text(win, width=58, height=34, font=("Consolas", 10))
        txt.insert("1.0", teks)
        txt.config(state="disabled")
        txt.pack(padx=10, pady=10)

    def batalkan(self):
        id_slip = self._slip_terpilih()
        if id_slip is None:
            return
        if messagebox.askyesno("Konfirmasi",
                               "Batalkan slip ini? Slip akan dihapus dan kehadiran "
                               "bisa diedit lalu diproses ulang."):
            self.app.db.batalkan_gaji(id_slip)
            self.muat_tabel()

    def export_csv(self):
        rows = self.app.db.list_penggajian(self.v_periode.get().strip())
        if not rows:
            messagebox.showwarning("Kosong", "Belum ada slip di periode ini.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", initialfile=f"transfer_gaji_{self.v_periode.get()}.csv",
            filetypes=[("CSV", "*.csv")])
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["id_karyawan", "nama", "kode_bank", "no_rekening", "gaji_bersih"])
            for r in rows:
                w.writerow([r["id_karyawan"], r["nama"], r["kode_bank"],
                            r["no_rekening"], r["gaji_bersih"]])
        messagebox.showinfo("Berhasil", f"File tersimpan:\n{path}")

    def muat_tabel(self):
        self.tree.delete(*self.tree.get_children())
        total = 0
        rows = self.app.db.list_penggajian(self.v_periode.get().strip())
        for r in rows:
            total += r["gaji_bersih"]
            self.tree.insert("", "end", iid=str(r["id_slip"]), values=(
                r["id_slip"], r["id_karyawan"], r["nama"], rupiah(r["gaji_kotor"]),
                rupiah(r["total_potongan"]), rupiah(r["pph21"]), rupiah(r["gaji_bersih"]),
                r["kode_bank"], r["no_rekening"]))
        self.lbl_total.config(
            text=f"{len(rows)} slip  |  Total gaji bersih: {rupiah(total)}")


def buat_teks_slip(s) -> str:
    def baris(label, nilai, minus=False):
        n = rupiah(nilai)
        return f"  {label:<28}{('-' if minus else ' ')}{n:>20}\n"

    garis = "=" * 54 + "\n"
    t = garis
    t += "            SLIP GAJI KARYAWAN\n"
    t += f"            Periode: {s['periode']}\n" + garis
    t += f"  ID          : {s['id_karyawan']}\n"
    t += f"  Nama        : {s['nama']}\n"
    t += f"  Jabatan     : {s['nama_jabatan']} / {s['nama_departemen']}\n"
    t += f"  Rekening    : {s['kode_bank']} {s['no_rekening']}\n"
    t += f"  a.n.        : {s['nama_pemilik_rekening']}\n"
    t += f"  Kehadiran   : {s['hari_kerja']} hari kerja, {s['hari_alpha']} alpha\n"
    t += f"  Lembur      : {s['jam_lembur']} jam / {s['hari_lembur']} hari\n"
    t += "-" * 54 + "\n  PENDAPATAN\n"
    t += baris("Gaji Pokok", s["gaji_pokok"])
    t += baris("Tunjangan Jabatan", s["tunjangan_jabatan"])
    t += baris("Uang Lembur", s["uang_lembur"])
    t += baris("GAJI KOTOR", s["gaji_kotor"])
    t += "-" * 54 + "\n  POTONGAN\n"
    t += baris("Potongan Alpha", s["potongan_alpha"], True)
    t += baris("BPJS Kesehatan (1%)", s["bpjs_kesehatan"], True)
    t += baris("BPJS TK - JHT (2%)", s["bpjs_jht"], True)
    t += baris("BPJS TK - JP (1%)", s["bpjs_jp"], True)
    t += baris("PPh 21", s["pph21"], True)
    t += baris("TOTAL POTONGAN", s["total_potongan"], True)
    t += garis
    t += baris("GAJI BERSIH (TRANSFER)", s["gaji_bersih"])
    t += garis
    t += f"  Diproses: {s['tanggal_proses']}\n"
    return t


if __name__ == "__main__":
    db = Database()
    App(db).mainloop()
