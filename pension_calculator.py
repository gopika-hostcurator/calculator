import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import date, datetime, timedelta
import calendar

RETIREMENT_AGE_NORMAL = 56
RETIREMENT_AGE_FTM = 60
MAX_QUALIFYING_YEARS = 30
DEFAULT_COMMUTATION_FACTOR = 11.10
DEFAULT_DCRG_CEILING = 1700000   # please verify the current ceiling
MIN_QUALIFYING_YEARS = 10


def inr(x, dec=2):
    s = f"{abs(x):.{dec}f}"
    ip, _, fp = s.partition(".")
    if len(ip) > 3:
        last3, rest, groups = ip[-3:], ip[:-3], []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        ip = ",".join(groups + [last3])
    return ("-" if x < 0 else "") + ip + (("." + fp) if dec else "")


def parse_date(text, label):
    try:
        return datetime.strptime(text.strip(), "%d/%m/%Y").date()
    except ValueError:
        raise ValueError(f"{label}: enter date as DD/MM/YYYY")


def add_years(d, years):
    try:
        return d.replace(year=d.year + years)
    except ValueError:
        return d.replace(year=d.year + years, day=28)


def end_of_month(y, m):
    return date(y, m, calendar.monthrange(y, m)[1])


def retirement_date_from(dob, age):
    sup = add_years(dob, age)
    if sup.day == 1:
        y, m = (sup.year, sup.month - 1) if sup.month > 1 else (sup.year - 1, 12)
    else:
        y, m = sup.year, sup.month
    return sup, end_of_month(y, m)


def service(start, end_inclusive):
    """Returns (years, months, days) of service."""
    e = end_inclusive + timedelta(days=1)
    m = (e.year - start.year) * 12 + (e.month - start.month)
    if e.day < start.day:
        m -= 1
    m = max(m, 0)
    t = start.year * 12 + (start.month - 1) + m
    ay, am = divmod(t, 12)
    am += 1
    anchor = date(ay, am, min(start.day, calendar.monthrange(ay, am)[1]))
    return m // 12, m % 12, max((e - anchor).days, 0)


def qualifying_years(y, m, d):
    """Above 6 months counts as the next full year."""
    up = 1 if (m > 6 or (m == 6 and d > 0)) else 0
    return min(y + up, MAX_QUALIFYING_YEARS)


def run():
    pay_rows = []

    def add_row():
        f = ttk.Frame(rows_frame)
        f.pack(fill="x", pady=2)
        p = ttk.Entry(f, width=11)
        p.pack(side="left")
        m = ttk.Entry(f, width=7)
        m.pack(side="left", padx=6)
        entry = (f, p, m)
        pay_rows.append(entry)

        def remove():
            f.destroy()
            pay_rows.remove(entry)
        ttk.Button(f, text="x", width=3, command=remove).pack(side="left")

    def toggle_rows():
        if chg_var.get():
            chg_box.grid()
            if not pay_rows:
                add_row()
                add_row()
        else:
            chg_box.grid_remove()

    def on_calculate():
        try:
            name = e_name.get().strip()
            dob = parse_date(e_dob.get(), "Date of Birth")
            doj = parse_date(e_doj.get(), "Date of commencement of service")
            basic = float(e_basic.get().replace(",", ""))
            da = float((e_da.get() or "0").replace(",", ""))
            factor = float(e_factor.get())
            ceiling = float(e_ceiling.get().replace(",", ""))
            if basic <= 0:
                raise ValueError("Basic pay must be greater than zero")

            age = RETIREMENT_AGE_FTM if ftm_var.get() else RETIREMENT_AGE_NORMAL
            sup, retire = retirement_date_from(dob, age)
            if doj >= retire:
                raise ValueError("Date of joining must be before retirement date.")

            y, m, d = service(doj, retire)
            qs = qualifying_years(y, m, d)

            avg, rows = basic, []
            if chg_var.get():
                tm = tp = 0
                for _, pe, me in pay_rows:
                    ps, ms = pe.get().strip(), me.get().strip()
                    if not ps and not ms:
                        continue
                    try:
                        p, mo = float(ps.replace(",", "")), float(ms)
                    except ValueError:
                        raise ValueError("Fill both pay and months in every row (or remove the empty row).")
                    if p <= 0 or mo <= 0:
                        raise ValueError("Pay and months must be greater than zero.")
                    tm += mo
                    tp += p * mo
                    rows.append((p, mo))
                if tm != 10:
                    raise ValueError(f"Months in the pay rows must total 10 (now {tm:g}).")
                avg = tp / 10
        except ValueError as err:
            messagebox.showerror("Invalid input", str(err))
            return

        pension = round(0.5 * avg * qs / 30)
        dcrg_raw = (basic + da) * qs / 2
        dcrg = min(dcrg_raw, ceiling)
        comm_pension = round(0.40 * pension)
        comm_amount = 0.40 * pension * 12 * factor
        reduced = pension - comm_pension

        L = ["PENSION CALCULATION", "=" * 52]
        if name:
            L.append(f"Employee name             : {name}")
        L += [
            f"Date of Birth             : {dob:%d/%m/%Y}",
            f"Retirement age            : {age} yrs {'(FTM)' if ftm_var.get() else ''}",
            f"Superannuation            : {sup:%d/%m/%Y}",
            f"Retirement date           : {retire:%d/%m/%Y}",
            f"Date of commencement      : {doj:%d/%m/%Y}",
            f"Last basic pay            : Rs. {inr(basic)}",
            f"Total service             : {y} yrs {m} m {d} d",
            f"Qualifying service        : {qs} yrs (above 6 months = next year)",
        ]
        if qs < MIN_QUALIFYING_YEARS:
            L.append(f"  ** WARNING: below {MIN_QUALIFYING_YEARS} years minimum qualifying service **")
        L += ["", "1) PENSION  = 50% of Avg Emoluments x Qualifying Service / 30"]
        for p, mo in rows:
            L.append(f"   Rs. {inr(p)} x {mo:g} months = Rs. {inr(p * mo)}")
        L += [
            f"   Average emoluments (10 months): Rs. {inr(avg)}",
            f"   Monthly pension        : Rs. {inr(pension, 0)}",
            "",
            "2) DCRG  = (Last Basic + DA) x Qualifying Service / 2",
            f"   Calculated             : Rs. {inr(dcrg_raw)}",
        ]
        if dcrg_raw > ceiling:
            L.append(f"   Limited to ceiling     : Rs. {inr(ceiling)}")
        L += [
            f"   DCRG payable           : Rs. {inr(dcrg)}",
            "",
            f"3) COMMUTATION  = 40% of Pension x 12 x {factor:g}",
            f"   Commuted pension       : Rs. {inr(comm_pension, 0)} per month",
            f"   Commutation amount     : Rs. {inr(comm_amount)}",
            f"   Reduced monthly pension: Rs. {inr(reduced, 0)}",
            "",
            "4) FAMILY PENSION",
            f"   50% of last basic (up to 7 yrs) : Rs. {inr(round(0.5 * basic), 0)} per month",
            f"   Thereafter 30% of last basic    : Rs. {inr(round(0.3 * basic), 0)} per month",
        ]
        out.config(state="normal")
        out.delete("1.0", "end")
        out.insert("1.0", "\n".join(L))
        out.config(state="disabled")

    def on_save():
        text = out.get("1.0", "end").strip()
        if not text:
            return
        path = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Text file", "*.txt")])
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)

    root = tk.Tk()
    root.title("Pension Calculator")
    root.geometry("980x700")
    left = ttk.Frame(root, padding=12)
    left.pack(side="left", fill="y")
    right = ttk.Frame(root, padding=12)
    right.pack(side="right", fill="both", expand=True)

    r = [0]

    def add_entry(label, default=""):
        ttk.Label(left, text=label).grid(row=r[0], column=0, sticky="w", pady=3)
        e = ttk.Entry(left, width=20)
        e.grid(row=r[0], column=1, pady=3, padx=6)
        e.insert(0, default)
        r[0] += 1
        return e

    e_name = add_entry("Employee name")
    e_dob = add_entry("Date of Birth (DD/MM/YYYY)")
    e_doj = add_entry("Date of commencement (DD/MM/YYYY)")
    e_basic = add_entry("Last Basic Pay (Rs.)")
    e_da = add_entry("DA at retirement (Rs.)", "0")
    ftm_var = tk.BooleanVar()
    ttk.Checkbutton(left, text="FTM (retirement age 60)", variable=ftm_var).grid(row=r[0], column=0, columnspan=2, sticky="w")
    r[0] += 1
    chg_var = tk.BooleanVar()
    ttk.Checkbutton(left, text="Pay changed (increment) in last 10 months",
                    variable=chg_var, command=toggle_rows).grid(row=r[0], column=0, columnspan=2, sticky="w", pady=(8, 0))
    r[0] += 1
    chg_box = ttk.Frame(left)
    chg_box.grid(row=r[0], column=0, columnspan=2, sticky="w")
    r[0] += 1
    ttk.Label(chg_box, text="Pay (Rs.)        Months (total must be 10)").pack(anchor="w")
    rows_frame = ttk.Frame(chg_box)
    rows_frame.pack(anchor="w")
    ttk.Button(chg_box, text="+ Add row", command=add_row).pack(anchor="w", pady=4)
    chg_box.grid_remove()

    ttk.Separator(left).grid(row=r[0], column=0, columnspan=2, sticky="ew", pady=8)
    r[0] += 1
    ttk.Label(left, text="Settings").grid(row=r[0], column=0, sticky="w")
    r[0] += 1
    e_factor = add_entry("Commutation factor", str(DEFAULT_COMMUTATION_FACTOR))
    e_ceiling = add_entry("DCRG ceiling (Rs.)", str(DEFAULT_DCRG_CEILING))
    bf = ttk.Frame(left)
    bf.grid(row=r[0], column=0, columnspan=2, pady=12, sticky="w")
    ttk.Button(bf, text="Calculate", command=on_calculate).pack(side="left")
    ttk.Button(bf, text="Save result", command=on_save).pack(side="left", padx=8)

    out = tk.Text(right, font=("Consolas", 10), state="disabled", wrap="none")
    out.pack(fill="both", expand=True)
    root.bind("<Return>", lambda e: on_calculate())
    root.mainloop()


if __name__ == "__main__":
    run()
