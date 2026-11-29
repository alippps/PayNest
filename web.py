"""PayNest web app: Flask + Jinja2 + Bootstrap."""
import csv
import io
from datetime import date
from flask import Flask, Response, abort, flash, g, redirect, render_template, request, url_for
from database import Database, ValidasiError
from kalkulasi import PTKP, rupiah

app = Flask(__name__)
app.config["SECRET_KEY"] = "paynest-dev-secret-change-me"
app.jinja_env.filters["rupiah"] = rupiah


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


def employee_form():
    return {k: request.form.get(k, "") for k in (
        "nama", "email", "id_departemen", "id_jabatan", "kode_bank",
        "no_rekening", "nama_pemilik_rekening", "status_ptkp", "tanggal_masuk")}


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
    form = {k: "" for k in ("nama", "email", "id_departemen", "id_jabatan", "kode_bank", "no_rekening", "nama_pemilik_rekening", "status_ptkp", "tanggal_masuk")}
    form.update(status_ptkp="TK/0", tanggal_masuk=date.today().isoformat())
    if edit_id:
        row = db().get_karyawan(edit_id)
        if not row:
            abort(404)
        form = {k: str(row[k]) for k in form}
    return render_template("employees.html", title="Karyawan", rows=db().list_karyawan(request.args.get("q", "")), form=form, edit_id=edit_id,
                           departments=db().list_departemen(), positions=db().list_jabatan(), banks=db().list_bank(), ptkp=list(PTKP), q=request.args.get("q", ""))


@app.post("/karyawan")
def add_employee():
    try:
        new_id = db().tambah_karyawan(employee_form())
        flash(f"Karyawan {new_id} berhasil ditambahkan.", "success")
        return redirect(url_for("employees"))
    except (ValidasiError, ValueError) as error:
        flash(str(error), "danger")
        return redirect(url_for("employees"))


@app.post("/karyawan/<id_karyawan>/edit")
def update_employee(id_karyawan):
    try:
        db().update_karyawan(id_karyawan, employee_form())
        flash("Data karyawan berhasil diperbarui.", "success")
    except (ValidasiError, ValueError) as error:
        flash(str(error), "danger")
    return redirect(url_for("employees"))


@app.post("/karyawan/<id_karyawan>/status")
def toggle_employee(id_karyawan):
    row = db().get_karyawan(id_karyawan)
    if not row:
        abort(404)
    db().set_status_aktif(id_karyawan, not bool(row["status_aktif"]))
    flash("Status karyawan berhasil diubah.", "success")
    return redirect(url_for("employees"))


@app.get("/kehadiran")
def attendance():
    p = periode()
    return render_template("attendance.html", title="Kehadiran", periode=p,
                           rows=db().list_kehadiran(p), employees=db().list_karyawan(hanya_aktif=True))


@app.post("/kehadiran")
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
