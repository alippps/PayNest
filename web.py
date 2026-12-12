"""PayNest web app: Flask + Jinja2 + Bootstrap."""
import csv
import io
from functools import wraps
from datetime import date
from flask import Flask, Response, abort, flash, g, redirect, render_template, request, session, url_for
from database import Database, ValidasiError
from kalkulasi import PTKP, rupiah

app = Flask(__name__)
app.config["SECRET_KEY"] = "paynest-dev-secret-change-me"
app.jinja_env.filters["rupiah"] = rupiah

# Akun dummy untuk login (hanya untuk demo/tugas, bukan autentikasi sungguhan).
# level = urutan jabatan: Dirut (tertinggi) > HRD > Finance.
DUMMY_USERS = {
    "dirut": {"password": "dirut123", "nama": "Direktur Utama", "role": "dirut", "level": 3},
    "hrd": {"password": "hrd123", "nama": "Staf HRD", "role": "hrd", "level": 2},
    "finance": {"password": "finance123", "nama": "Staf Finance", "role": "finance", "level": 1},
}
ROLE_LABEL = {"dirut": "Dirut", "hrd": "HRD", "finance": "Finance"}

# Field karyawan yang boleh diubah tiap role.
FIELD_HRD = ("nama", "email", "id_departemen", "id_jabatan", "tanggal_masuk")
FIELD_FINANCE = ("kode_bank", "no_rekening", "nama_pemilik_rekening", "status_ptkp")
FIELD_EDIT = {"hrd": FIELD_HRD, "finance": FIELD_FINANCE}


def role():
    return session.get("role")


def pelaku():
    return f"{session.get('nama')} ({ROLE_LABEL.get(role(), '-')})"


def butuh_role(*roles):
    """Batasi route untuk role tertentu; selain itu ditolak dengan pesan."""
    def dekorator(view):
        @wraps(view)
        def bungkus(*args, **kwargs):
            if role() not in roles:
                flash("Akses ditolak: aksi ini hanya untuk "
                      + " / ".join(ROLE_LABEL[r] for r in roles) + ".", "danger")
                asal = request.referrer or ""
                return redirect(asal if asal.startswith(request.host_url) else url_for("dashboard"))
            return view(*args, **kwargs)
        return bungkus
    return dekorator


@app.before_request
def wajib_login():
    if request.endpoint in ("login", "static"):
        return None
    if session.get("username") not in DUMMY_USERS:
        session.clear()
        return redirect(url_for("login", next=request.full_path.rstrip("?")))
    return None


@app.context_processor
def info_user():
    if not role():
        return {}
    return {"role": role(), "role_label": ROLE_LABEL[role()], "tugas": db().hitung_tugas(role())}


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("username") in DUMMY_USERS:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        user = DUMMY_USERS.get(username)
        if user and request.form.get("password") == user["password"]:
            session.clear()
            session.update(username=username, nama=user["nama"], role=user["role"])
            flash(f"Selamat datang, {user['nama']}!", "success")
            tujuan = request.args.get("next", "")
            return redirect(tujuan if tujuan.startswith("/") and not tujuan.startswith("//") else url_for("dashboard"))
        flash("Username atau password salah.", "danger")
    users = sorted(DUMMY_USERS.items(), key=lambda x: -x[1]["level"])
    return render_template("login.html", title="Login", users=users, role_label=ROLE_LABEL)


@app.post("/logout")
def logout():
    session.clear()
    flash("Anda sudah logout.", "success")
    return redirect(url_for("login"))


def db():
    if "db" not in g:
        g.db = Database()
    return g.db


@app.teardown_appcontext
def close_db(_error):
    connection = g.pop("db", None)
    if connection:
        connection.close()


def periode():
    return (request.args.get("periode") or request.form.get("periode")
            or date.today().strftime("%Y-%m")).strip()


@app.get("/")
def dashboard():
    p = periode()
    employees = db().list_karyawan(hanya_aktif=True)
    slips = db().list_penggajian(p)
    attendance = db().list_kehadiran(p)
    return render_template("dashboard.html", title="Dashboard", periode=p,
                           employees=employees, slips=slips, attendance=attendance,
                           total_payroll=sum(x["gaji_bersih"] for x in slips))


@app.get("/karyawan")
def employees():
    edit_id = request.args.get("edit", "")
    form = {}
    if edit_id:
        if role() not in FIELD_EDIT:
            flash("Hanya HRD / Finance yang bisa mengubah data karyawan.", "danger")
            return redirect(url_for("employees"))
        row = db().get_karyawan(edit_id)
        if not row:
            abort(404)
        form = {k: str(row[k]) for k in FIELD_HRD + FIELD_FINANCE}
    return render_template("employees.html", title="Karyawan", rows=db().list_karyawan(request.args.get("q", "")),
                           form=form, edit_id=edit_id, editable=FIELD_EDIT.get(role(), ()),
                           departments=db().list_departemen(), positions=db().list_jabatan(), banks=db().list_bank(),
                           ptkp=list(PTKP), q=request.args.get("q", ""))


@app.post("/karyawan/<id_karyawan>/edit")
@butuh_role("hrd", "finance")
def update_employee(id_karyawan):
    row = db().get_karyawan(id_karyawan)
    if not row:
        abort(404)
    # Mulai dari data lama; hanya field milik role ini yang diganti dari form.
    data = {k: str(row[k]) for k in FIELD_HRD + FIELD_FINANCE}
    data.update({k: request.form.get(k, "") for k in FIELD_EDIT[role()]})
    try:
        db().update_karyawan(id_karyawan, data)
        flash("Data karyawan berhasil diperbarui.", "success")
    except (ValidasiError, ValueError) as error:
        flash(str(error), "danger")
        return redirect(url_for("employees", edit=id_karyawan))
    return redirect(url_for("employees"))


# ----------------------------------------------------------- rekrutmen
@app.get("/rekrutmen")
def recruitment():
    lengkapi = None
    if request.args.get("lengkapi") and role() == "finance":
        lengkapi = db().get_rekrutmen(request.args.get("lengkapi", type=int) or 0)
        if not lengkapi or lengkapi["status"] != "menunggu_finance":
            flash("Data rekrutmen tidak ditemukan atau sudah diproses.", "warning")
            return redirect(url_for("recruitment"))
    return render_template("recruitment.html", title="Rekrutmen", rows=db().list_rekrutmen(), lengkapi=lengkapi,
                           departments=db().list_departemen(), positions=db().list_jabatan(), banks=db().list_bank(),
                           ptkp=list(PTKP), today=date.today().isoformat())


@app.post("/rekrutmen")
@butuh_role("hrd")
def add_recruitment():
    try:
        db().tambah_rekrutmen(request.form, pelaku())
        flash(f"{request.form.get('nama')} dikirim ke Finance untuk dilengkapi rekening & PTKP.", "success")
    except (ValidasiError, ValueError) as error:
        flash(str(error), "danger")
    return redirect(url_for("recruitment"))


@app.post("/rekrutmen/<int:id_rekrutmen>/lengkapi")
@butuh_role("finance")
def complete_recruitment(id_rekrutmen):
    try:
        new_id = db().selesaikan_rekrutmen(id_rekrutmen, request.form, pelaku())
        flash(f"Karyawan {new_id} aktif dan siap masuk payroll.", "success")
    except (ValidasiError, ValueError) as error:
        flash(str(error), "danger")
        return redirect(url_for("recruitment", lengkapi=id_rekrutmen))
    return redirect(url_for("recruitment"))


@app.post("/rekrutmen/<int:id_rekrutmen>/batalkan")
@butuh_role("hrd")
def cancel_recruitment(id_rekrutmen):
    try:
        db().batalkan_rekrutmen(id_rekrutmen, pelaku())
        flash("Rekrutmen dibatalkan.", "warning")
    except ValidasiError as error:
        flash(str(error), "danger")
    return redirect(url_for("recruitment"))


# ----------------------------------------------------------- pengajuan
@app.get("/pengajuan")
def requests_page():
    return render_template("requests.html", title="Pengajuan", rows=db().list_pengajuan(),
                           employees=db().list_karyawan(hanya_aktif=True))


@app.post("/pengajuan/kenaikan")
@butuh_role("dirut")
def propose_raise():
    try:
        db().ajukan_kenaikan(request.form.get("id_karyawan", ""), request.form.get("nominal", ""),
                             request.form.get("alasan", ""), pelaku())
        flash("Kenaikan gaji diajukan, menunggu konfirmasi Finance.", "success")
    except (ValidasiError, ValueError) as error:
        flash(str(error), "danger")
    return redirect(url_for("requests_page"))


@app.post("/pengajuan/pemberhentian")
@butuh_role("hrd", "dirut")
def propose_termination():
    # HRD mengusulkan -> butuh persetujuan Dirut; Dirut memerintahkan -> HRD melaksanakan.
    menunggu = "menunggu_dirut" if role() == "hrd" else "menunggu_hrd"
    try:
        db().ajukan_pemberhentian(request.form.get("id_karyawan", ""), request.form.get("alasan", ""),
                                  pelaku(), menunggu)
        flash("Usulan pemberhentian dikirim ke Dirut." if role() == "hrd"
              else "Perintah pemberhentian dikirim ke HRD.", "success")
    except (ValidasiError, ValueError) as error:
        flash(str(error), "danger")
    return redirect(url_for("requests_page"))


@app.post("/pengajuan/<int:id_pengajuan>/konfirmasi")
@butuh_role("finance")
def confirm_raise(id_pengajuan):
    try:
        db().konfirmasi_kenaikan(id_pengajuan, pelaku())
        flash("Kenaikan gaji diterapkan; berlaku di payroll berikutnya.", "success")
    except ValidasiError as error:
        flash(str(error), "danger")
    return redirect(url_for("requests_page"))


@app.post("/pengajuan/<int:id_pengajuan>/putuskan")
@butuh_role("dirut")
def decide_termination(id_pengajuan):
    setuju = request.form.get("keputusan") == "setuju"
    try:
        db().putuskan_pemberhentian(id_pengajuan, setuju, pelaku(), request.form.get("catatan", ""))
        flash("Pemberhentian disetujui; karyawan dinonaktifkan." if setuju
              else "Usulan pemberhentian ditolak.", "success" if setuju else "warning")
    except ValidasiError as error:
        flash(str(error), "danger")
    return redirect(url_for("requests_page"))


@app.post("/pengajuan/<int:id_pengajuan>/laksanakan")
@butuh_role("hrd")
def execute_termination(id_pengajuan):
    try:
        db().laksanakan_pemberhentian(id_pengajuan, pelaku())
        flash("Perintah Dirut dilaksanakan; karyawan dinonaktifkan.", "success")
    except ValidasiError as error:
        flash(str(error), "danger")
    return redirect(url_for("requests_page"))


@app.get("/kehadiran")
def attendance():
    p = periode()
    return render_template("attendance.html", title="Kehadiran", periode=p,
                           rows=db().list_kehadiran(p), employees=db().list_karyawan(hanya_aktif=True))


@app.post("/kehadiran")
@butuh_role("hrd")
def save_attendance():
    try:
        db().simpan_kehadiran(request.form["id_karyawan"], request.form["periode"],
                              int(request.form["hari_kerja"]), int(request.form["hari_alpha"]),
                              int(request.form["hari_lembur"]), int(request.form["jam_lembur"]))
        flash("Data kehadiran berhasil disimpan.", "success")
    except (ValidasiError, ValueError, KeyError) as error:
        flash(str(error), "danger")
    return redirect(url_for("attendance", periode=request.form.get("periode")))


@app.get("/penggajian")
def payroll():
    p = periode()
    rows = db().list_penggajian(p)
    return render_template("payroll.html", title="Payroll", periode=p, rows=rows, total=sum(x["gaji_bersih"] for x in rows))


@app.post("/penggajian/proses")
@butuh_role("finance")
def process_payroll():
    try:
        result = db().proses_gaji(request.form["periode"])
        flash(f"{len(result['diproses'])} slip berhasil dibuat.", "success")
        if result["tanpa_kehadiran"]:
            flash("Belum ada kehadiran: " + ", ".join(result["tanpa_kehadiran"]), "warning")
    except (ValidasiError, ValueError) as error:
        flash(str(error), "danger")
    return redirect(url_for("payroll", periode=request.form.get("periode")))


@app.post("/penggajian/<int:id_slip>/batalkan")
@butuh_role("finance")
def cancel_payroll(id_slip):
    db().batalkan_gaji(id_slip)
    flash("Slip berhasil dibatalkan.", "warning")
    return redirect(url_for("payroll", periode=request.form.get("periode")))


@app.get("/slip/<int:id_slip>")
def payslip(id_slip):
    slip = db().get_slip(id_slip)
    if not slip:
        abort(404)
    return render_template("slip.html", title="Slip Gaji", slip=slip)


@app.get("/penggajian/export.csv")
@butuh_role("finance")
def export_csv():
    rows = db().list_penggajian(periode())
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id_karyawan", "nama", "kode_bank", "no_rekening", "gaji_bersih"])
    for row in rows:
        writer.writerow([row["id_karyawan"], row["nama"], row["kode_bank"], row["no_rekening"], row["gaji_bersih"]])
    return Response(output.getvalue().encode("utf-8-sig"), mimetype="text/csv", headers={"Content-Disposition": f'attachment; filename="paynest_{periode()}.csv"'})


if __name__ == "__main__":
    app.run(debug=True)
