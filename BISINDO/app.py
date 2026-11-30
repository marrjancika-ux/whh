import calendar
import datetime
import hmac
import os

import altair as alt
import pandas as pd
import streamlit as st

import engine as E
from engine import MASTER_ITEM, idn, rupiah

st.set_page_config(page_title="Inventory & Storage Charge — PT. NL", layout="wide")

TEAL, AMBER, SLATE = "#0F4C5C", "#E36414", "#8D99AE"
WITA = datetime.timezone(datetime.timedelta(hours=8))  # server Streamlit Cloud berjalan di UTC


def today_wita():
    return datetime.datetime.now(WITA).date()


def month_end(d):
    return d.replace(day=calendar.monthrange(d.year, d.month)[1])


st.markdown(
    """
<style>
.block-container {padding-top: 3.5rem; max-width: 1400px;}
h1 {font-size: 1.8rem !important; font-weight: 650 !important; letter-spacing: -0.01em;}
h4 {margin-top: 1.6rem !important;}
[data-testid="stMetricValue"] {font-variant-numeric: tabular-nums; font-size: 1.7rem;}
[data-testid="stMetricLabel"] {color: #5C6770;}
</style>
""",
    unsafe_allow_html=True,
)


# ==============================================================================
# AKSES (opsional): aktif kalau APP_PASSWORD diisi di Settings > Secrets
# ==============================================================================
def require_password():
    try:
        expected = st.secrets["APP_PASSWORD"]
    except Exception:
        return  # tidak ada secret -> tanpa password
    if st.session_state.get("auth"):
        return
    pw = st.text_input("Password", type="password")
    if pw:
        if hmac.compare_digest(pw, str(expected)):
            st.session_state["auth"] = True
            st.rerun()
        else:
            st.error("Password salah.")
    st.stop()


require_password()

# ==============================================================================
# DATA & PARAMETER
# ==============================================================================
df_rec_raw, df_shp_raw = E.load_data()

if "flash" in st.session_state:
    st.toast(st.session_state.pop("flash"))

with st.sidebar:
    st.header("Parameter laporan")
    cutoff_date = st.date_input("Tanggal cut-off", value=month_end(today_wita()), format="DD/MM/YYYY")
    with st.expander("Tarif & kapasitas pallet"):
        base_rate = st.number_input("Tarif dasar (Rp/pallet)", min_value=0, value=E.DEFAULT_PARAMS["base"], step=5000)
        t1 = st.number_input("Tarif 25% sampai hari ke-", min_value=1, value=E.DEFAULT_PARAMS["t1"], step=1)
        t2 = st.number_input("Tarif 50% sampai hari ke-", min_value=1, value=E.DEFAULT_PARAMS["t2"], step=1)
        if t2 <= t1:
            st.warning("Batas hari 50% harus lebih besar dari batas 25%.")
        per_pallet = {
            item: st.number_input(f"Isi per pallet · {info['desc']}", min_value=1, value=info["per_pallet"], step=1, key=f"pp_{item}")
            for item, info in MASTER_ITEM.items()
        }
    P = {"base": int(base_rate), "t1": int(t1), "t2": int(t2), "per_pallet": {k: int(v) for k, v in per_pallet.items()}}

    st.divider()
    st.caption("Data tersimpan di file `database_gudang.xlsx` pada server. Di Streamlit Cloud file ini bisa hilang saat app di-reboot atau di-deploy ulang, jadi unduh backup secara berkala.")
    if os.path.exists(E.DB_FILE):
        with open(E.DB_FILE, "rb") as f:
            st.download_button("Unduh backup database", f.read(), file_name=f"backup_database_gudang_{today_wita()}.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

R = E.calculate_all(df_rec_raw, df_shp_raw, cutoff_date, P)
bal, rec_v, shp_v, summ, daily = R["balance"], R["rec"], R["shp"], R["summary"], R["daily"]


# ==============================================================================
# HELPER TAMPILAN
# ==============================================================================
def show_table(df, money=(), ints=(), decs=None, dates=(), highlight=None):
    d = df.copy()
    if "Remarks" in d:
        d["Remarks"] = d["Remarks"].replace("", "–").fillna("–")
    fmt = {c: rupiah for c in money if c in d}
    fmt.update({c: idn for c in ints if c in d})
    for c, k in (decs or {}).items():
        if c in d:
            fmt[c] = lambda v, k=k: idn(v, k)
    for c in dates:
        if c in d:
            fmt[c] = lambda v: v.strftime("%d %b %Y") if pd.notna(v) else "–"
    sty = d.style.format(fmt, na_rep="–")
    if highlight is not None:
        sty = sty.apply(highlight, axis=1)
    st.dataframe(sty, use_container_width=True, hide_index=True)


def hl_balance(row):
    color = {"Stok minus": "#F8D7DA", "Tarif penuh": "#FDEBDD"}.get(row["Status"], "")
    return [f"background-color: {color}" if color else ""] * len(row)


def hl_fifo(row):
    return ["background-color: #F8D7DA" if row["Cek FIFO"] != "OK" else ""] * len(row)


def hl_total(row):
    return ["font-weight: 700" if row["Description"] == "Total" else ""] * len(row)


def chart_daily(df):
    domain = [v["desc"] for v in MASTER_ITEM.values()]
    return (
        alt.Chart(df)
        .mark_line(interpolate="step-after", strokeWidth=2.5)
        .encode(
            x=alt.X("Tanggal:T", title=None, axis=alt.Axis(format="%d %b", grid=False)),
            y=alt.Y("Pallet:Q", title="Pallet"),
            color=alt.Color("Item:N", scale=alt.Scale(domain=domain, range=[TEAL, AMBER]),
                            legend=alt.Legend(orient="top", title=None)),
            tooltip=[alt.Tooltip("Tanggal:T", format="%d %b %Y"), "Item:N", alt.Tooltip("Pallet:Q", format=".1f")],
        )
        .properties(height=300)
        .configure_view(strokeWidth=0)
    )


def chart_charge(s):
    labels = {
        "Charge Outbound (Rp)": "Pengeluaran (outbound)",
        "Cut-Off: Stok Awal Tersisa (Rp)": "Sisa batch awal",
        "Cut-Off: Stok Penerimaan Berikutnya (Rp)": "Penerimaan berikutnya",
    }
    comp = s.melt(id_vars="Description", value_vars=list(labels), var_name="Komponen", value_name="Rp")
    comp["Komponen"] = comp["Komponen"].map(labels)
    return (
        alt.Chart(comp)
        .mark_bar(size=28)
        .encode(
            y=alt.Y("Description:N", title=None, sort="-x"),
            x=alt.X("sum(Rp):Q", title="Storage charge (juta Rp)",
                    axis=alt.Axis(labelExpr="datum.value / 1000000 + ' jt'", grid=False)),
            color=alt.Color("Komponen:N", scale=alt.Scale(domain=list(labels.values()), range=[TEAL, AMBER, SLATE]),
                            legend=alt.Legend(orient="bottom", title=None)),
            tooltip=["Description:N", "Komponen:N", alt.Tooltip("sum(Rp):Q", title="Rp", format=",.0f")],
        )
        .properties(height=300)
        .configure_view(strokeWidth=0)
    )


# ==============================================================================
# HEADER & TAB
# ==============================================================================
st.title("Inventory & Storage Charge — PT. NL")
st.caption(f"Posisi per {cutoff_date:%d %B %Y}  ·  tarif dasar {rupiah(P['base'])}/pallet  ·  hanya transaksi sampai tanggal cut-off")

tab_sum, tab_bal, tab_rec, tab_shp, tab_meth = st.tabs(
    ["Ringkasan", "Saldo Stok", "Receiving", "Shipping", "Metode & Audit"]
)

# ------------------------------------------------------------------ RINGKASAN
with tab_sum:
    live = bal[bal["Ending Stock"] > 0]
    stock_pal = live["Qty Pallet"].sum()
    old_pal = live.loc[live["Aging (Days)"] > P["t2"], "Qty Pallet"].sum()
    old_pct = (old_pal / stock_pal) if stock_pal else 0
    out_pal = shp_v["Qty Pallet"].sum()
    total_charge = summ["Total Storage Charge (Rp)"].sum()
    out_charge = summ["Charge Outbound (Rp)"].sum()

    k = st.columns(4)
    with k[0].container(border=True):
        st.metric("Stok di gudang", f"{idn(stock_pal, 1)} pallet")
        st.caption(" · ".join(f"{info['desc'].split()[0]} {idn(live.loc[live['Item_C'] == i, 'Qty Pallet'].sum(), 1)}"
                              for i, info in MASTER_ITEM.items()))
    with k[1].container(border=True):
        st.metric("Pallet keluar", f"{idn(out_pal, 1)} pallet")
        st.caption(f"{len(shp_v)} baris pengiriman")
    with k[2].container(border=True):
        st.metric("Total storage charge", rupiah(total_charge))
        st.caption(f"outbound {rupiah(out_charge)} · sisa stok {rupiah(total_charge - out_charge)}")
    with k[3].container(border=True):
        st.metric(f"Stok > {P['t2']} hari", f"{old_pct:.0%}")
        st.caption(f"{idn(old_pal, 1)} pallet kena tarif penuh")

    st.markdown("#### Temuan utama")
    for line in E.build_insights(R, P):
        st.markdown(f"- {line}")

    c_left, c_right = st.columns(2)
    with c_left:
        st.markdown("#### Saldo stok harian (pallet)")
        if daily.empty:
            st.info("Belum ada penerimaan sampai tanggal cut-off.")
        else:
            st.altair_chart(chart_daily(daily), use_container_width=True)
    with c_right:
        st.markdown("#### Komposisi storage charge")
        st.altair_chart(chart_charge(summ), use_container_width=True)

    st.markdown("#### Rincian storage charge per item")
    money_cols = [c for c in E.SUM_COLS if "(Rp)" in c]
    total_row = {"Description": "Total", "Unit": ""}
    total_row.update({c: summ[c].sum() for c in money_cols})
    show_table(pd.concat([summ, pd.DataFrame([total_row])], ignore_index=True), money=money_cols, highlight=hl_total)

    st.download_button(
        "Unduh laporan Excel (3 sheet)",
        E.build_report_excel(R, cutoff_date),
        file_name=f"Report_Gudang_PTNL_{cutoff_date}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
    )

# ------------------------------------------------------------------ SALDO STOK
with tab_bal:
    st.markdown("#### Saldo stok per batch")
    st.caption("Baris oranye: batch sudah kena tarif penuh. Baris merah: stok minus (data perlu dicek).")
    cols = ["Inbound Date", "Item_C", "Description", "Batch No.", "Qty In", "Qty Out (FIFO)", "Ending Stock", "Unit",
            "Sisa (%)", "Qty Pallet", "N/W (kg)", "Aging (Days)", "Kategori Aging", "Tarif", "Cut-Off Charge (Rp)",
            "Status", "Remarks"]
    show_table(bal[cols], money=["Tarif", "Cut-Off Charge (Rp)"], ints=["Qty In", "Qty Out (FIFO)", "Ending Stock", "N/W (kg)"],
               decs={"Qty Pallet": 2, "Sisa (%)": 0}, dates=["Inbound Date"], highlight=hl_balance)

# ------------------------------------------------------------------ RECEIVING
with tab_rec:
    st.markdown("#### Riwayat penerimaan")
    cols = ["Inbound Date", "From", "DN Number", "Item_C", "Description", "Batch No", "Pkg Normal", "Pkg Abnormal",
            "Qty In", "Qty Pallet", "Remarks"]
    show_table(rec_v[cols], ints=["Pkg Normal", "Pkg Abnormal", "Qty In"], decs={"Qty Pallet": 3}, dates=["Inbound Date"])

    with st.expander("Tambah penerimaan baru"):
        with st.form("form_in", clear_on_submit=True):
            c1, c2, c3, c4 = st.columns(4)
            in_date = c1.date_input("Inbound Date", value=today_wita(), format="DD/MM/YYYY")
            from_src = c2.text_input("From", value="NL")
            dn_num = c3.text_input("DN Number", placeholder="225/NL/XI/2026")
            item_c = c4.selectbox("Item", options=list(MASTER_ITEM),
                                  format_func=lambda x: f"{x} — {MASTER_ITEM[x]['desc']} ({MASTER_ITEM[x]['unit']})")
            c5, c6, c7, c8 = st.columns(4)
            batch_no = c5.text_input("Batch No.", placeholder="OFT03590")
            pkg_norm = c6.number_input("Pkg Normal", min_value=0, step=1)
            pkg_abn = c7.number_input("Pkg Abnormal", min_value=0, step=1)
            remarks_in = c8.text_input("Remarks")

            if st.form_submit_button("Simpan penerimaan", type="primary"):
                batch = batch_no.strip()
                errors = []
                if not batch:
                    errors.append("Batch No. wajib diisi.")
                elif (df_rec_raw["Batch No"].str.upper() == batch.upper()).any():
                    errors.append(f"Batch {batch} sudah pernah diinput.")
                if pkg_norm + pkg_abn <= 0:
                    errors.append("Jumlah paket (normal + abnormal) harus lebih dari 0.")
                if errors:
                    for e in errors:
                        st.error(e)
                else:
                    new_rec = pd.DataFrame([{
                        "Inbound Date": in_date, "From": from_src.strip(), "DN Number": dn_num.strip(), "Item_C": item_c,
                        "Batch No": batch, "Pkg Normal": int(pkg_norm), "Pkg Abnormal": int(pkg_abn),
                        "Remarks": remarks_in.strip(),
                    }])
                    E.save_data(pd.concat([df_rec_raw, new_rec], ignore_index=True), df_shp_raw)
                    st.session_state["flash"] = f"Batch {batch} tersimpan."
                    st.rerun()

# ------------------------------------------------------------------ SHIPPING
with tab_shp:
    st.markdown("#### Riwayat pengeluaran")
    cols = ["Outbound Date", "Customer Name", "Customer Order No.", "Description", "Batch No.", "Pkg", "Truck NO.",
            "Storage Period (Days)", "Kategori Aging", "Tarif", "Storage Charge", "Cek FIFO", "Remarks"]
    show_table(shp_v[cols], money=["Tarif", "Storage Charge"], ints=["Pkg"], dates=["Outbound Date"], highlight=hl_fifo)

    with st.expander("Tambah pengeluaran baru"):
        # item dipilih di luar form supaya daftar batch ikut berubah
        item_out = st.selectbox("Item", options=list(MASTER_ITEM), key="item_out",
                                format_func=lambda x: f"{x} — {MASTER_ITEM[x]['desc']}")
        stock = E.batch_stock(df_rec_raw, df_shp_raw)
        avail = stock[(stock["Item_C"] == item_out) & (stock["Sisa"] > 0)].sort_values("Inbound Date", kind="stable")
        unit = MASTER_ITEM[item_out]["unit"]

        if avail.empty:
            st.warning("Tidak ada stok tersisa untuk item ini.")
        else:
            sisa_map = dict(zip(avail["Batch No"], avail["Sisa"]))
            inb_map = dict(zip(avail["Batch No"], avail["Inbound Date"]))
            st.caption("Batch diurutkan dari yang tertua (FIFO). Pilih batch paling atas kecuali ada alasan khusus.")
            with st.form("form_out", clear_on_submit=True):
                c1, c2, c3, c4 = st.columns(4)
                out_date = c1.date_input("Outbound Date", value=today_wita(), format="DD/MM/YYYY")
                cust_name = c2.text_input("Customer Name", placeholder="CV SHQ")
                order_no = c3.text_input("Customer Order No.", placeholder="F092100")
                batch_out = c4.selectbox("Batch No.", options=list(sisa_map),
                                         format_func=lambda b: f"{b} · sisa {idn(sisa_map[b])} {unit}")
                c5, c6, c7 = st.columns(3)
                pkg_out = c5.number_input(f"Pkg (Qty Out, {unit})", min_value=1, step=1)
                truck_no = c6.text_input("Truck No.", placeholder="DD 8825 YV")
                remarks_out = c7.text_input("Remarks")

                if st.form_submit_button("Simpan pengeluaran", type="primary"):
                    errors = []
                    if not cust_name.strip():
                        errors.append("Customer Name wajib diisi.")
                    if not order_no.strip():
                        errors.append("Customer Order No. wajib diisi.")
                    if pkg_out > sisa_map[batch_out]:
                        errors.append(f"Qty keluar ({idn(pkg_out)}) melebihi sisa batch {batch_out} ({idn(sisa_map[batch_out])} {unit}).")
                    if out_date < inb_map[batch_out]:
                        errors.append(f"Tanggal keluar lebih awal dari tanggal masuk batch ({inb_map[batch_out]:%d/%m/%Y}).")
                    if errors:
                        for e in errors:
                            st.error(e)
                    else:
                        new_shp = pd.DataFrame([{
                            "Outbound Date": out_date, "Customer Name": cust_name.strip(),
                            "Customer Order No.": order_no.strip(), "Item_C": item_out, "Batch No.": batch_out,
                            "Pkg": int(pkg_out), "Truck NO.": truck_no.strip(), "Remarks": remarks_out.strip(),
                        }])
                        E.save_data(df_rec_raw, pd.concat([df_shp_raw, new_shp], ignore_index=True))
                        st.session_state["flash"] = "Pengeluaran tersimpan, storage charge dihitung ulang."
                        st.rerun()

# ------------------------------------------------------------------ METODE & AUDIT
with tab_meth:
    st.markdown("#### Cara hitung")
    st.markdown(
        f"""
1. **Qty In** = Pkg Normal + Pkg Abnormal. **Pallet** = qty ÷ isi per pallet (pecahan tidak dibulatkan).
2. **Umur batch** = tanggal keluar (atau tanggal cut-off, untuk sisa stok) − tanggal masuk batch.
3. **Tarif** mengikuti umur batch, dari tarif dasar {rupiah(P['base'])}/pallet.
4. **Charge** = pallet × tarif. **Total** = charge outbound + sisa batch awal saat cut-off + penerimaan berikutnya saat cut-off.
"""
    )
    st.dataframe(
        pd.DataFrame({
            "Umur batch (hari)": [f"0 – {P['t1']}", f"{P['t1'] + 1} – {P['t2']}", f"> {P['t2']}"],
            "Porsi tarif": ["25%", "50%", "100%"],
            "Tarif per pallet": [rupiah(int(P["base"] * 0.25)), rupiah(int(P["base"] * 0.5)), rupiah(P["base"])],
        }),
        hide_index=True, use_container_width=True,
    )

    st.markdown("#### Audit data")
    if R["n_after"]:
        st.info(f"{R['n_after']} transaksi bertanggal setelah cut-off tidak ikut dihitung.")
    neg = bal[bal["Ending Stock"] < 0]
    if neg.empty:
        st.success("Tidak ada batch dengan stok minus.")
    else:
        st.error("Batch dengan stok minus: " + ", ".join(neg["Batch No."]) + ". Cek apakah ada input pengeluaran yang salah.")
    bad = shp_v[shp_v["Cek FIFO"] != "OK"]
    if bad.empty:
        st.success("Semua pengeluaran mengikuti urutan FIFO.")
    else:
        st.warning(f"{len(bad)} pengeluaran mengambil dari batch yang lebih baru padahal batch lebih tua masih ada.")
        show_table(bad[["Outbound Date", "Customer Order No.", "Description", "Batch No.", "Pkg", "Cek FIFO"]],
                   ints=["Pkg"], dates=["Outbound Date"])

    st.markdown("#### Asumsi yang dipakai")
    st.markdown(
        """
- Saldo stok dipotong dari **batch yang tercatat di pengiriman**, bukan otomatis dari batch tertua. Kalau tidak sesuai FIFO, muncul di audit di atas.
- “Stok awal tersisa” = batch paling awal per item; “penerimaan berikutnya” = batch sesudahnya.
- Pallet dihitung pecahan (pro rata). Kalau kontrak memakai pembulatan ke atas, rumus perlu disesuaikan.
"""
    )
