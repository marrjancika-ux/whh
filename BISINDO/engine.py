"""Mesin hitung laporan stok & storage charge PT. NL (tanpa dependensi Streamlit)."""
import datetime
import io
import os

import numpy as np
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

DB_FILE = "database_gudang.xlsx"

# ==============================================================================
# MASTER ITEM & PARAMETER DEFAULT
# ==============================================================================
MASTER_ITEM = {
    3627: {"desc": "PAC 30DW 25kg Bag", "unit": "Bag", "per_pallet": 40, "kg": 25},
    3181: {"desc": "SDIC 60% 25kg Drum", "unit": "Pail", "per_pallet": 27, "kg": 25},
}
DEFAULT_PARAMS = {
    "base": 90000,  # Rp / pallet (tarif penuh)
    "t1": 7,        # hari 0..t1  -> 25%
    "t2": 15,       # hari t1+1..t2 -> 50%, di atas itu 100%
    "per_pallet": {k: v["per_pallet"] for k, v in MASTER_ITEM.items()},
}

BAL_COLS = [
    "Inbound Date", "Item_C", "Description", "Batch No.", "Qty In", "Qty Out (FIFO)",
    "Ending Stock", "Unit", "N/W (kg)", "Qty Pallet Bag", "Qty Pallet Pail",
    "Aging (Days)", "Kategori Aging", "Tarif", "Cut-Off Charge (Rp)", "Remarks",
]
BAL_EXTRA = ["Qty Pallet", "Sisa (%)", "Status"]   # hanya untuk tampilan, tidak ikut Excel
SHP_EXTRA = ["Cek FIFO"]                           # hanya untuk tampilan
SUM_COLS = [
    "Description", "Unit", "Charge Outbound (Rp)", "Cut-Off: Stok Awal Tersisa (Rp)",
    "Cut-Off: Stok Penerimaan Berikutnya (Rp)", "Total Storage Charge (Rp)",
]


# ==============================================================================
# FORMAT ANGKA (gaya Indonesia: 1.234.567,8)
# ==============================================================================
def idn(x, dec=0):
    if x is None or pd.isna(x):
        return "–"
    return f"{x:,.{dec}f}".replace(",", "§").replace(".", ",").replace("§", ".")


def rupiah(x):
    return "–" if x is None or pd.isna(x) else "Rp " + idn(x)


# ==============================================================================
# DATA: BACA & SIMPAN
# ==============================================================================
def _seed_data():
    d = datetime.date
    df_rec = pd.DataFrame([
        {"Inbound Date": d(2026, 11, 1), "From": "NL", "DN Number": "214/NL/X/2026", "Item_C": 3627, "Batch No": "OFT03550", "Pkg Normal": 1006, "Pkg Abnormal": 1, "Remarks": "1 Bag sobek, sudah didobel karung"},
        {"Inbound Date": d(2026, 11, 1), "From": "NL", "DN Number": "214/NL/X/2026", "Item_C": 3181, "Batch No": "OFT03562", "Pkg Normal": 256, "Pkg Abnormal": 0, "Remarks": ""},
        {"Inbound Date": d(2026, 11, 19), "From": "NL", "DN Number": "224/NL/XI/2026", "Item_C": 3181, "Batch No": "OFT03580", "Pkg Normal": 600, "Pkg Abnormal": 0, "Remarks": ""},
    ])
    df_shp = pd.DataFrame([
        {"Outbound Date": d(2026, 11, 2), "Customer Name": "CV SHQ", "Customer Order No.": "F091747", "Item_C": 3181, "Batch No.": "OFT03562", "Pkg": 72, "Truck NO.": "DW 8381 AH", "Remarks": ""},
        {"Outbound Date": d(2026, 11, 9), "Customer Name": "CV AOK", "Customer Order No.": "F091858", "Item_C": 3627, "Batch No.": "OFT03550", "Pkg": 136, "Truck NO.": "DD 8825 YV & DD 8541 GE", "Remarks": ""},
        {"Outbound Date": d(2026, 11, 10), "Customer Name": "PT VSD", "Customer Order No.": "F091889", "Item_C": 3181, "Batch No.": "OFT03562", "Pkg": 60, "Truck NO.": "DD 8758 SF", "Remarks": ""},
        {"Outbound Date": d(2026, 11, 11), "Customer Name": "CV AOK", "Customer Order No.": "F091858", "Item_C": 3627, "Batch No.": "OFT03550", "Pkg": 31, "Truck NO.": "DD 8230 DG", "Remarks": "1 Bag sobek, sudah dilakban"},
        {"Outbound Date": d(2026, 11, 11), "Customer Name": "CV AOK", "Customer Order No.": "F091858", "Item_C": 3627, "Batch No.": "OFT03550", "Pkg": 169, "Truck NO.": "DD 8230 DG", "Remarks": ""},
        {"Outbound Date": d(2026, 11, 11), "Customer Name": "CV AOK", "Customer Order No.": "F091931", "Item_C": 3181, "Batch No.": "OFT03562", "Pkg": 36, "Truck NO.": "DD 8230 DG", "Remarks": ""},
        {"Outbound Date": d(2026, 11, 17), "Customer Name": "CV SHQ", "Customer Order No.": "F092035", "Item_C": 3181, "Batch No.": "OFT03562", "Pkg": 64, "Truck NO.": "DD 8621 VG", "Remarks": ""},
    ])
    return df_rec, df_shp


def save_data(df_rec, df_shp, path=DB_FILE):
    """Tulis ke file sementara dulu, baru ditukar: file lama tidak rusak kalau proses terputus."""
    root, ext = os.path.splitext(path)
    tmp = root + ".tmp" + ext
    with pd.ExcelWriter(tmp, engine="openpyxl") as writer:
        df_rec.to_excel(writer, sheet_name="Receiving", index=False)
        df_shp.to_excel(writer, sheet_name="Shipping", index=False)
    os.replace(tmp, path)


def load_data(path=DB_FILE):
    if not os.path.exists(path):
        df_rec, df_shp = _seed_data()
        save_data(df_rec, df_shp, path)
        return df_rec, df_shp
    df_rec = pd.read_excel(path, sheet_name="Receiving")
    df_shp = pd.read_excel(path, sheet_name="Shipping")
    df_rec["Inbound Date"] = pd.to_datetime(df_rec["Inbound Date"]).dt.date
    df_shp["Outbound Date"] = pd.to_datetime(df_shp["Outbound Date"]).dt.date
    df_rec["Batch No"] = df_rec["Batch No"].astype(str)
    df_shp["Batch No."] = df_shp["Batch No."].astype(str)
    # sel kosong di Excel terbaca NaN -> dulu tampil "None" di dashboard
    df_rec["Remarks"] = df_rec["Remarks"].fillna("").astype(str)
    df_shp["Remarks"] = df_shp["Remarks"].fillna("").astype(str)
    return df_rec, df_shp


# ==============================================================================
# TARIF AGING
# ==============================================================================
def aging_rate(days, P):
    """Return (persen, tarif Rp/pallet). Menerima angka tunggal maupun array."""
    d = np.asarray(days)
    pct = np.where(d <= P["t1"], 0.25, np.where(d <= P["t2"], 0.50, 1.00))
    return pct, (P["base"] * pct).astype(int)


def _map_item(series, key, default):
    return series.map(lambda x: MASTER_ITEM.get(x, {}).get(key, default))


# ==============================================================================
# STOK PER BATCH (semua data, tanpa filter cut-off) — untuk validasi form
# ==============================================================================
def batch_stock(df_rec, df_shp):
    out = df_shp.groupby(["Item_C", "Batch No."])["Pkg"].sum()
    rows = []
    for _, r in df_rec.iterrows():
        qty_in = int(r["Pkg Normal"] or 0) + int(r["Pkg Abnormal"] or 0)
        sent = int(out.get((r["Item_C"], r["Batch No"]), 0))
        rows.append({"Item_C": r["Item_C"], "Batch No": r["Batch No"],
                     "Inbound Date": r["Inbound Date"], "Sisa": qty_in - sent})
    return pd.DataFrame(rows, columns=["Item_C", "Batch No", "Inbound Date", "Sisa"])


# ==============================================================================
# AUDIT FIFO
# ==============================================================================
def fifo_check(rec, shp):
    """Untuk tiap pengeluaran: apakah masih ada batch yang lebih tua (item sama) yang belum habis?"""
    res = []
    for _, s in shp.iterrows():
        mine = rec[(rec["Item_C"] == s["Item_C"]) & (rec["Batch No"] == s["Batch No."])]
        if mine.empty:
            res.append("Batch tidak ditemukan")
            continue
        older = rec[(rec["Item_C"] == s["Item_C"]) & (rec["Inbound Date"] < mine["Inbound Date"].iloc[0])]
        left = 0
        for _, o in older.iterrows():
            sent = shp[(shp["Item_C"] == o["Item_C"]) & (shp["Batch No."] == o["Batch No"])
                       & (shp["Outbound Date"] <= s["Outbound Date"])]["Pkg"].sum()
            left += max(int(o["Qty In"]) - int(sent), 0)
        res.append("OK" if left == 0 else f"Batch lebih tua masih sisa {left}")
    return res


# ==============================================================================
# SALDO HARIAN (untuk grafik)
# ==============================================================================
def daily_balance(rec, shp, cut):
    empty = pd.DataFrame(columns=["Tanggal", "Item", "Pallet"])
    if rec.empty:
        return empty
    parts = [pd.DataFrame({"Tanggal": rec["Inbound Date"], "Item_C": rec["Item_C"], "Pallet": rec["Qty Pallet"]})]
    if not shp.empty:
        parts.append(pd.DataFrame({"Tanggal": shp["Outbound Date"], "Item_C": shp["Item_C"], "Pallet": -shp["Qty Pallet"]}))
    ev = pd.concat(parts, ignore_index=True)
    ev["Item"] = ev["Item_C"].map(lambda x: MASTER_ITEM[x]["desc"])
    piv = ev.pivot_table(index="Tanggal", columns="Item", values="Pallet", aggfunc="sum", fill_value=0)
    piv = piv.reindex(pd.date_range(piv.index.min(), cut), fill_value=0).cumsum()
    piv.index.name = "Tanggal"
    return piv.reset_index().melt("Tanggal", var_name="Item", value_name="Pallet")


# ==============================================================================
# ENGINE UTAMA
# ==============================================================================
def calculate_all(df_rec, df_shp, cutoff, P):
    cut = pd.Timestamp(cutoff)
    rec = df_rec.copy()
    shp = df_shp.copy()
    rec["Inbound Date"] = pd.to_datetime(rec["Inbound Date"])
    shp["Outbound Date"] = pd.to_datetime(shp["Outbound Date"])

    # transaksi setelah cut-off tidak ikut dihitung
    n_after = int((rec["Inbound Date"] > cut).sum() + (shp["Outbound Date"] > cut).sum())
    rec = rec[rec["Inbound Date"] <= cut].sort_values("Inbound Date", kind="stable").reset_index(drop=True)
    shp = shp[shp["Outbound Date"] <= cut].sort_values("Outbound Date", kind="stable").reset_index(drop=True)

    # ---- Receiving ----
    rec["Description"] = _map_item(rec["Item_C"], "desc", "")
    rec["Unit"] = _map_item(rec["Item_C"], "unit", "")
    rec["Qty In"] = rec["Pkg Normal"].fillna(0) + rec["Pkg Abnormal"].fillna(0)
    rec["N/W (kg)"] = rec["Qty In"] * _map_item(rec["Item_C"], "kg", 25).astype(float)
    rec["Qty Pallet"] = rec["Qty In"] / rec["Item_C"].map(lambda x: P["per_pallet"].get(x, np.nan)).astype(float)

    # ---- Shipping ----
    shp["Description"] = _map_item(shp["Item_C"], "desc", "")
    shp["Unit"] = _map_item(shp["Item_C"], "unit", "")
    inb = {(r["Item_C"], r["Batch No"]): r["Inbound Date"] for _, r in rec.iterrows()}
    first_in = rec.groupby("Item_C")["Inbound Date"].min().to_dict()
    starts = [inb.get((s["Item_C"], s["Batch No."]), first_in.get(s["Item_C"], s["Outbound Date"]))
              for _, s in shp.iterrows()]
    shp["Start Storage Date"] = pd.Series(pd.to_datetime(starts), index=shp.index) if starts else pd.Series(dtype="datetime64[ns]")
    shp["N/W (kg)"] = shp["Pkg"] * _map_item(shp["Item_C"], "kg", 25).astype(float)
    shp["Storage Period (Days)"] = (shp["Outbound Date"] - shp["Start Storage Date"]).dt.days.clip(lower=0)
    shp["Qty Pallet"] = shp["Pkg"] / shp["Item_C"].map(lambda x: P["per_pallet"].get(x, np.nan)).astype(float)
    pct, rate = aging_rate(shp["Storage Period (Days)"].to_numpy(), P)
    shp["Kategori Aging"] = [f"{int(round(p * 100))}%" for p in pct]
    shp["Tarif"] = rate
    shp["Storage Charge"] = (shp["Qty Pallet"] * shp["Tarif"]).round(0)
    shp["Cek FIFO"] = fifo_check(rec, shp)

    # ---- Saldo stok per batch (dipotong sesuai batch yang benar-benar dikirim) ----
    out_by_batch = shp.groupby(["Item_C", "Batch No."])["Pkg"].sum()
    rows = []
    for _, r in rec.iterrows():
        item = r["Item_C"]
        qty_in = int(r["Qty In"])
        qty_out = int(out_by_batch.get((item, r["Batch No"]), 0))
        ending = qty_in - qty_out
        pal = ending / P["per_pallet"][item]
        days = max(0, (cut - r["Inbound Date"]).days)
        p, t = aging_rate(days, P)
        p, t = float(p), int(t)
        if ending < 0:
            status = "Stok minus"
        elif ending == 0:
            status = "Habis"
        elif days > P["t2"]:
            status = "Tarif penuh"
        else:
            status = "Aktif"
        rows.append({
            "Inbound Date": r["Inbound Date"].date(),
            "Item_C": item,
            "Description": r["Description"],
            "Batch No.": r["Batch No"],
            "Qty In": qty_in,
            "Qty Out (FIFO)": qty_out,
            "Ending Stock": ending,
            "Unit": r["Unit"],
            "N/W (kg)": ending * MASTER_ITEM[item]["kg"],
            "Qty Pallet Bag": round(pal, 3) if r["Unit"] == "Bag" else 0.0,
            "Qty Pallet Pail": round(pal, 3) if r["Unit"] == "Pail" else 0.0,
            "Aging (Days)": days,
            "Kategori Aging": f"{int(round(p * 100))}%",
            "Tarif": t,
            "Cut-Off Charge (Rp)": round(max(pal, 0) * t, 0),
            "Remarks": r["Remarks"] if pd.notna(r["Remarks"]) else "",
            "Qty Pallet": pal,
            "Sisa (%)": (ending / qty_in * 100) if qty_in else 0.0,
            "Status": status,
        })
    df_balance = pd.DataFrame(rows, columns=BAL_COLS + BAL_EXTRA)

    # ---- Summary storage charge per item ----
    srows = []
    for item, info in MASTER_ITEM.items():
        out_chg = float(shp.loc[shp["Item_C"] == item, "Storage Charge"].sum())
        b = df_balance[df_balance["Item_C"] == item].reset_index(drop=True)
        awal = float(b.loc[0, "Cut-Off Charge (Rp)"]) if len(b) >= 1 else 0.0
        nxt = float(b.loc[1:, "Cut-Off Charge (Rp)"].sum()) if len(b) >= 2 else 0.0
        srows.append({
            "Description": info["desc"], "Unit": info["unit"],
            "Charge Outbound (Rp)": out_chg,
            "Cut-Off: Stok Awal Tersisa (Rp)": awal,
            "Cut-Off: Stok Penerimaan Berikutnya (Rp)": nxt,
            "Total Storage Charge (Rp)": out_chg + awal + nxt,
        })
    df_summary = pd.DataFrame(srows, columns=SUM_COLS)

    daily = daily_balance(rec, shp, cut)

    # kembalikan kolom tanggal ke tipe date untuk tampilan/ekspor
    rec["Inbound Date"] = rec["Inbound Date"].dt.date
    shp["Outbound Date"] = shp["Outbound Date"].dt.date
    shp["Start Storage Date"] = shp["Start Storage Date"].dt.date

    return {"balance": df_balance, "rec": rec, "shp": shp, "summary": df_summary,
            "daily": daily, "n_after": n_after}


# ==============================================================================
# NARASI OTOMATIS (draf — silakan ubah kalimatnya sesuai gaya sendiri)
# ==============================================================================
def build_insights(R, P):
    bal, summ, shp = R["balance"], R["summary"], R["shp"]
    out = []
    total = summ["Total Storage Charge (Rp)"].sum()
    if total > 0:
        top = summ.sort_values("Total Storage Charge (Rp)", ascending=False).iloc[0]
        v = top["Total Storage Charge (Rp)"]
        out.append(f"**{top['Description']}** menyumbang {v / total:.0%} dari total storage charge ({rupiah(v)}).")
    live = bal[bal["Ending Stock"] > 0]
    if not live.empty:
        pal_all = live["Qty Pallet"].sum()
        pal_old = live.loc[live["Aging (Days)"] > P["t2"], "Qty Pallet"].sum()
        out.append(f"{idn(pal_old, 1)} dari {idn(pal_all, 1)} pallet stok ({pal_old / pal_all:.0%}) "
                   f"sudah melewati {P['t2']} hari dan dikenai tarif penuh.")
        o = live.sort_values("Aging (Days)", ascending=False).iloc[0]
        out.append(f"Batch tertua yang masih tersimpan: **{o['Batch No.']}** ({o['Description']}), "
                   f"umur {o['Aging (Days)']} hari, sisa {idn(o['Ending Stock'])} {o['Unit']}.")
    if not shp.empty:
        bad = int((shp["Cek FIFO"] != "OK").sum())
        out.append("Semua pengeluaran mengikuti urutan FIFO." if bad == 0
                   else f"{bad} pengeluaran tidak mengikuti urutan FIFO — rincian ada di tab Metode & Audit.")
    return out


# ==============================================================================
# EXPORT EXCEL (isi kolom sama seperti sebelumnya, ditambah styling)
# ==============================================================================
_HEADER_FILL = PatternFill("solid", fgColor="0F4C5C")


def _style_header(ws, row):
    for c in ws[row]:
        if c.value is not None:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = _HEADER_FILL
            c.alignment = Alignment(wrap_text=True, vertical="center")


def _number_formats(ws, header_row, last_row):
    for c in ws[header_row]:
        name = str(c.value or "")
        if "(Rp)" in name or name in ("Tarif", "Storage Charge"):
            fmt = "#,##0"
        elif name.startswith("Qty Pallet"):
            fmt = "0.000"
        else:
            continue
        for r in range(header_row + 1, last_row + 1):
            ws.cell(r, c.column).number_format = fmt


def _autofit(ws):
    for col in ws.columns:
        lens = [len(str(c.value)) for c in col if c.value is not None and len(str(c.value)) < 40]
        ws.column_dimensions[get_column_letter(col[0].column)].width = min(max(lens, default=8) + 2, 38)


def build_report_excel(R, cutoff):
    bal = R["balance"].drop(columns=BAL_EXTRA)
    rec = R["rec"].copy()
    rec["Qty Pallet"] = rec["Qty Pallet"].round(3)
    shp = R["shp"].drop(columns=SHP_EXTRA)
    summ = R["summary"]

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        bal.to_excel(w, sheet_name="Monthly Balance Stock Report", index=False)
        rec.to_excel(w, sheet_name="Receiving Monthly ReportData", index=False)
        shp.to_excel(w, sheet_name="Shipping Monthly Report Data", index=False, startrow=1)
        ws = w.sheets["Shipping Monthly Report Data"]
        ws["A1"] = f"Cut Off : {cutoff}"
        start_sum = len(shp) + 4
        ws.cell(start_sum, 1, "SUMMARY STORAGE CHARGE (ZAK & PAIL)").font = Font(bold=True)
        summ.to_excel(w, sheet_name="Shipping Monthly Report Data", index=False, startrow=start_sum)

        for name, ws_ in w.sheets.items():
            if name == "Shipping Monthly Report Data":
                _style_header(ws_, 2)
                _number_formats(ws_, 2, 2 + len(shp))
                _style_header(ws_, start_sum + 1)
                _number_formats(ws_, start_sum + 1, start_sum + 1 + len(summ))
                ws_["A1"].font = Font(bold=True)
            else:
                _style_header(ws_, 1)
                _number_formats(ws_, 1, ws_.max_row)
                ws_.freeze_panes = "A2"
            _autofit(ws_)
    return buf.getvalue()
