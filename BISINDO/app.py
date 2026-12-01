import calendar
import datetime
import hmac
import html
import math
import os
import re

import altair as alt
import pandas as pd
import streamlit as st

import engine as E
from engine import MASTER_ITEM, idn, rupiah

st.set_page_config(page_title="Inventory & Storage Charge — PT. NL", layout="wide")

# ==============================================================================
# IDENTITAS VISUAL
#   Forest  #0B3B2C  header, judul, angka utama
#   Moss    #1F7A4D  aksen utama (tombol, garis catatan)
#   Fern    #4FA467  tarif 50%
#   Leaf    #7CC25A  item kedua pada grafik
#   Lime    #B5DB7C  tarif 25%
#   Amber   #E0952F  tarif penuh (satu-satunya warna non-hijau, tanda biaya naik)
#   Font: Bricolage Grotesque (judul & angka besar), Instrument Sans (teks), IBM Plex Mono (kolom angka)
# ==============================================================================
FOREST, MOSS, FERN, LEAF, LIME, AMBER = "#0B3B2C", "#1F7A4D", "#4FA467", "#7CC25A", "#B5DB7C", "#E0952F"
FONT = "Instrument Sans"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,600;12..96,700&family=Instrument+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap');

.stApp, .stApp p, .stApp label, .stApp input, .stApp textarea, .stApp button {font-family:'Instrument Sans',system-ui,sans-serif;}
.block-container {padding-top: 3.6rem; padding-bottom: 4rem; max-width: 1320px;}
[data-testid="stSidebar"] {background:#E6EEE8; border-right:1px solid #CFDCD3;}

/* tab: blok hijau untuk tab aktif */
.stTabs [data-baseweb="tab-list"] {gap:6px; border-bottom:none;}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {display:none;}
.stTabs [data-baseweb="tab"] {height:auto; padding:.5rem 1.05rem; border-radius:4px; background:#E6EEE8;}
.stTabs [data-baseweb="tab"] p {color:#2C4A3B; font-weight:500;}
.stTabs [aria-selected="true"] {background:#0B3B2C;}
.stTabs [aria-selected="true"] p {color:#FFFFFF; font-weight:600;}
.stTabs [data-baseweb="tab-panel"] {padding-top:1.4rem;}

/* masthead */
.mast {display:flex; justify-content:space-between; align-items:flex-end; gap:2rem; flex-wrap:wrap;
  background-color:#0B3B2C; color:#fff; border-radius:6px; padding:1.5rem 1.8rem;
  background-image:linear-gradient(rgba(181,219,124,.08) 1px, transparent 1px), linear-gradient(90deg, rgba(181,219,124,.08) 1px, transparent 1px);
  background-size:24px 24px;}
.mast-l {display:flex; gap:1rem; align-items:center;}
.mark {width:44px; height:44px; border-radius:4px; background:#B5DB7C; color:#0B3B2C; display:flex; align-items:center; justify-content:center;
  font-family:'Bricolage Grotesque',sans-serif; font-weight:700; font-size:1.05rem; flex:none;}
.mast-t {font-family:'Bricolage Grotesque',sans-serif; font-size:1.9rem; font-weight:600; letter-spacing:-.015em; line-height:1.15;}
.mast-s {color:#A9D1B3; font-size:.95rem; margin-top:.2rem;}
.mast-r {display:flex; gap:2rem; flex-wrap:wrap;}
.mast-r div div:first-child {color:#8DBF9B; font-size:.78rem;}
.mast-r div div:last-child {color:#fff; font-size:.95rem; font-weight:500;}

/* halaman depan: angka utama + denah pallet */
.front {padding-top:.4rem;}
.big-l {color:#4A5D52; font-size:.95rem;}
.big {font-family:'Bricolage Grotesque',sans-serif; font-size:3.7rem; font-weight:600; color:#0B3B2C; line-height:1.05; letter-spacing:-.025em;}
.split {display:flex; height:10px; border-radius:2px; overflow:hidden; background:#DCE6DF; margin:1.1rem 0 .55rem;}
.split span {display:block; height:100%;}
.leg {display:flex; gap:1.6rem; flex-wrap:wrap; font-size:.86rem; color:#3B5246;}
.leg i {display:inline-block; width:10px; height:10px; border-radius:2px; margin-right:.45rem;}
.figs {display:grid; grid-template-columns:repeat(3,1fr); margin-top:1.7rem; border-top:1px solid #C9D8CE;}
.fig {padding:1rem 1rem 0 0;}
.fig + .fig {border-left:1px solid #D5E0D7; padding-left:1rem;}
.fig b {display:block; font-family:'Bricolage Grotesque',sans-serif; font-size:1.8rem; font-weight:600; color:#0B3B2C; line-height:1.2;}
.fig span {font-size:.84rem; color:#5A6B60;}

.panel {background:#fff; border:1px solid #D5E0D7; border-radius:4px; padding:1.1rem 1.25rem 1rem;}
.sub {font-family:'Bricolage Grotesque',sans-serif; font-weight:600; color:#0B3B2C; font-size:1.02rem; margin-bottom:.25rem;}
.muted {color:#5A6B60; font-size:.85rem;}
.waffle {display:grid; grid-template-columns:repeat(auto-fill,26px); gap:4px; margin:.9rem 0 1rem;}
.waffle i {display:block; width:26px; height:26px; border-radius:2px;}
.waffle .t1 {background:#B5DB7C;} .waffle .t2 {background:#4FA467;} .waffle .t3 {background:#E0952F;}
.waffle .part.t1 {background:linear-gradient(to top,#B5DB7C var(--f),#E4ECE6 var(--f));}
.waffle .part.t2 {background:linear-gradient(to top,#4FA467 var(--f),#E4ECE6 var(--f));}
.waffle .part.t3 {background:linear-gradient(to top,#E0952F var(--f),#E4ECE6 var(--f));}

/* judul bagian: garis tipis, tanpa kartu */
.sec {margin:2.4rem 0 .9rem; padding-top:.9rem; border-top:1px solid #C9D8CE;}
.sec-t {font-family:'Bricolage Grotesque',sans-serif; font-size:1.3rem; font-weight:600; color:#0B3B2C;}
.sec-n {color:#5A6B60; font-size:.86rem; margin-top:.1rem;}

.notes {border-left:3px solid #1F7A4D; padding-left:1rem; margin-top:.5rem;}
.note {margin:0 0 .75rem; font-size:.93rem; line-height:1.5; color:#14231B;}

/* tabel */
.tbl-wrap {overflow:auto; border:1px solid #D5E0D7; border-radius:4px; background:#fff;}
.tbl {border-collapse:collapse; width:100%; font-size:.86rem;}
.tbl th {position:sticky; top:0; background:#EEF4EF; text-align:left; font-weight:600; color:#35493D; padding:.6rem .85rem; border-bottom:2px solid #0B3B2C; white-space:nowrap;}
.tbl th.num {text-align:right;}
.tbl td {padding:.55rem .85rem; border-bottom:1px solid #E6EDE8; white-space:nowrap; color:#14231B;}
.tbl .num {text-align:right; font-family:'IBM Plex Mono',ui-monospace,monospace; font-size:.82rem;}
.tbl td.wrap {white-space:normal; min-width:200px;}
.tbl .dim {color:#9AAB9F;}
.tbl tbody tr:hover td {background:#F5F9F5;}
.tbl tr.r-warn td {background:#FFF7EA;}
.tbl tr.r-bad td {background:#FDF0EE;}
.tbl tr.last td {font-weight:700; border-top:2px solid #0B3B2C; background:#EEF4EF;}
.pill {display:inline-block; padding:.08rem .65rem; border-radius:999px; font-size:.76rem; font-weight:600;}
.ok {background:#DDF0E3; color:#14633F;} .warn {background:#FCEBCF; color:#8A4F0A;} .bad {background:#FADDD9; color:#9B2B20;}
.mute {background:#ECEFED; color:#5A6B60;} .chip {background:#fff; color:#35493D; border:1px solid #CFDCD3;}
.t1p {background:#EAF5D6; color:#42651A;} .t2p {background:#D2EBD9; color:#14633F;} .t3p {background:#FCEBCF; color:#8A4F0A;}

/* sidebar */
.brand {display:flex; gap:.7rem; align-items:center; margin-bottom:1.2rem;}
.brand b {display:block; font-family:'Bricolage Grotesque',sans-serif; font-size:1.05rem; color:#0B3B2C;}
.brand span {font-size:.8rem; color:#5A6B60;}
.brand .mark {width:38px; height:38px; font-size:.95rem;}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"]
BLN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
WITA = datetime.timezone(datetime.timedelta(hours=8))  # server Streamlit Cloud berjalan di UTC


def today_wita():
    return datetime.datetime.now(WITA).date()


def month_end(d):
    return d.replace(day=calendar.monthrange(d.year, d.month)[1])


def d_long(d):
    return f"{d.day} {BULAN[d.month - 1]} {d.year}"


def d_short(d):
    return f"{d.day:02d} {BLN[d.month - 1]} {d.year}"


def esc(x):
    return html.escape(str(x)).replace("$", "&#36;")


def bold(text):
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", esc(text))


# ==============================================================================
# AKSES (opsional): aktif kalau APP_PASSWORD diisi di Settings > Secrets
# ==============================================================================
def require_password():
    try:
        expected = st.secrets["APP_PASSWORD"]
    except Exception:
        return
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
    # ganti "NL" dengan logo perusahaan: st.logo("logo.png") atau st.image("logo.png")
    st.markdown('<div class="brand"><div class="mark">NL</div><div><b>Storage Charge</b><span>Gudang PT. NL</span></div></div>',
                unsafe_allow_html=True)
    st.subheader("Parameter laporan")
    cutoff_date = st.date_input("Tanggal cut-off", value=month_end(today_wita()), format="DD/MM/YYYY")
    with st.expander("Tarif dan kapasitas pallet"):
        base_rate = st.number_input("Tarif dasar (Rp/pallet)", min_value=0, value=E.DEFAULT_PARAMS["base"], step=5000)
        t1 = st.number_input("Tarif 25% sampai hari ke-", min_value=1, value=E.DEFAULT_PARAMS["t1"], step=1)
        t2 = st.number_input("Tarif 50% sampai hari ke-", min_value=1, value=E.DEFAULT_PARAMS["t2"], step=1)
        if t2 <= t1:
            st.warning("Batas hari 50% harus lebih besar dari batas 25%.")
        per_pallet = {
            item: st.number_input(f"Isi per pallet: {info['desc']}", min_value=1, value=info["per_pallet"], step=1, key=f"pp_{item}")
            for item, info in MASTER_ITEM.items()
        }
    P = {"base": int(base_rate), "t1": int(t1), "t2": int(t2), "per_pallet": {k: int(v) for k, v in per_pallet.items()}}

    st.divider()
    st.caption("Data tersimpan di file database_gudang.xlsx pada server. Di Streamlit Cloud file ini bisa hilang saat app di-reboot atau di-deploy ulang, jadi unduh backup secara berkala.")
    if os.path.exists(E.DB_FILE):
        with open(E.DB_FILE, "rb") as f:
            st.download_button("Unduh backup database", f.read(), file_name=f"backup_database_gudang_{today_wita()}.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

R = E.calculate_all(df_rec_raw, df_shp_raw, cutoff_date, P)
bal, rec_v, shp_v, summ, daily = R["balance"], R["rec"], R["shp"], R["summary"], R["daily"]


# ==============================================================================
# KOMPONEN TAMPILAN
# ==============================================================================
def tier(days):
    return "t1" if days <= P["t1"] else ("t2" if days <= P["t2"] else "t3")


def sec(title, note=""):
    n = f'<div class="sec-n">{esc(note)}</div>' if note else ""
    st.markdown(f'<div class="sec"><div class="sec-t">{esc(title)}</div>{n}</div>', unsafe_allow_html=True)


def _fmt(col, v, money, ints, decs, dates):
    if v is None or (not isinstance(v, str) and pd.isna(v)) or v == "":
        return "–"
    if col in money:
        return rupiah(v)
    if col in ints:
        return idn(v)
    if col in decs:
        return idn(v, decs[col])
    if col in dates:
        return d_short(v)
    return str(v)


def html_table(df, money=(), ints=(), decs=None, dates=(), pills=None, row_cls=None, last_bold=False, max_h=480):
    if df.empty:
        st.markdown('<div class="muted">Belum ada data untuk ditampilkan.</div>', unsafe_allow_html=True)
        return
    decs, pills = decs or {}, pills or {}
    num = set(money) | set(ints) | set(decs)
    head = "".join(f'<th class="{"num" if c in num else ""}">{esc(c)}</th>' for c in df.columns)
    rows = []
    for i, (_, r) in enumerate(df.iterrows()):
        cls = row_cls(r) if row_cls else ""
        if last_bold and i == len(df) - 1:
            cls += " last"
        tds = []
        for c in df.columns:
            txt = _fmt(c, r[c], money, ints, decs, dates)
            if c in pills and txt != "–":
                tds.append(f'<td><span class="pill {pills[c](r[c])}">{esc(txt)}</span></td>')
            else:
                k = ("num " if c in num else "") + ("dim " if txt == "–" else "") + ("wrap" if c == "Remarks" else "")
                tds.append(f'<td class="{k.strip()}">{esc(txt)}</td>')
        rows.append(f'<tr class="{cls.strip()}">{"".join(tds)}</tr>')
    st.markdown(
        f'<div class="tbl-wrap" style="max-height:{max_h}px"><table class="tbl"><thead><tr>{head}</tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>',
        unsafe_allow_html=True,
    )


PILL_STATUS = lambda v: {"Aktif": "ok", "Habis": "mute", "Tarif penuh": "warn", "Stok minus": "bad"}.get(v, "mute")
PILL_AGING = lambda v: {"25%": "t1p", "50%": "t2p", "100%": "t3p"}.get(v, "mute")
PILL_FIFO = lambda v: "ok" if v == "OK" else "bad"
PILL_UNIT = lambda v: "chip"


def masthead(n_rec, n_shp):
    return (
        '<div class="mast"><div class="mast-l"><div class="mark">NL</div><div>'
        '<div class="mast-t" role="heading" aria-level="1">Inventory &amp; Storage Charge</div>'
        f'<div class="mast-s">PT. NL, posisi per {d_long(cutoff_date)}</div></div></div>'
        '<div class="mast-r">'
        f'<div><div>Tarif dasar</div><div>{rupiah(P["base"])} per pallet</div></div>'
        f'<div><div>Penerimaan dihitung</div><div>{n_rec} batch</div></div>'
        f'<div><div>Pengeluaran dihitung</div><div>{n_shp} pengiriman</div></div>'
        '</div></div>'
    )


def front_html(total, out_c, rest_c, stock_pal, out_pal, old_pct, n_shp):
    w_out = (out_c / total * 100) if total else 0
    w_rest = (100 - w_out) if total else 0
    return (
        '<div class="front"><div class="big-l">Total storage charge sampai cut-off</div>'
        f'<div class="big">{rupiah(total)}</div>'
        f'<div class="split"><span style="width:{w_out:.1f}%;background:{FOREST}"></span>'
        f'<span style="width:{w_rest:.1f}%;background:{LIME}"></span></div>'
        f'<div class="leg"><span><i style="background:{FOREST}"></i>Pengeluaran {rupiah(out_c)}</span>'
        f'<span><i style="background:{LIME}"></i>Sisa stok di gudang {rupiah(rest_c)}</span></div>'
        '<div class="figs">'
        f'<div class="fig"><b>{idn(stock_pal, 1)}</b><span>pallet di gudang</span></div>'
        f'<div class="fig"><b>{idn(out_pal, 1)}</b><span>pallet sudah keluar dalam {n_shp} pengiriman</span></div>'
        f'<div class="fig"><b>{old_pct:.0%}</b><span>stok sudah kena tarif penuh</span></div>'
        '</div></div>'
    )


def waffle_html(max_cells=120):
    live = bal[bal["Ending Stock"] > 0].sort_values("Inbound Date", kind="stable")
    total = live["Qty Pallet"].sum()
    if live.empty or total <= 0:
        return '<div class="panel"><div class="sub">Denah pallet di gudang</div><div class="muted">Tidak ada stok tersisa pada tanggal cut-off.</div></div>'
    unit = max(1, math.ceil(total / max_cells))
    cells = []
    for _, r in live.iterrows():
        tc = tier(r["Aging (Days)"])
        n = r["Qty Pallet"] / unit
        full, frac = int(n), n - int(n)
        tip = esc(f"{r['Batch No.']}, {r['Description']}, umur {r['Aging (Days)']} hari, {idn(r['Qty Pallet'], 1)} pallet")
        cells += [f'<i class="{tc}" title="{tip}"></i>'] * full
        if frac >= 0.05:
            cells.append(f'<i class="{tc} part" style="--f:{frac * 100:.0f}%" title="{tip}"></i>')
    caption = "Satu kotak mewakili satu pallet." if unit == 1 else f"Satu kotak mewakili {unit} pallet."
    return (
        '<div class="panel"><div class="sub">Denah pallet di gudang</div>'
        f'<div class="muted">{caption} Arahkan kursor ke kotak untuk melihat batch dan umurnya.</div>'
        f'<div class="waffle">{"".join(cells)}</div>'
        '<div class="leg">'
        f'<span><i style="background:{LIME}"></i>0–{P["t1"]} hari, tarif 25%</span>'
        f'<span><i style="background:{FERN}"></i>{P["t1"] + 1}–{P["t2"]} hari, tarif 50%</span>'
        f'<span><i style="background:{AMBER}"></i>lebih dari {P["t2"]} hari, tarif penuh</span>'
        '</div></div>'
    )


def style_chart(ch):
    return (
        ch.configure_view(strokeWidth=0)
        .configure_axis(labelFont=FONT, titleFont=FONT, labelColor="#4A5D52", titleColor="#4A5D52",
                        gridColor="#E3ECE6", domainColor="#C9D8CE", tickColor="#C9D8CE")
        .configure_legend(labelFont=FONT, labelColor="#14231B", symbolType="square")
    )


def chart_daily(df):
    domain = [v["desc"] for v in MASTER_ITEM.values()]
    base = alt.Chart(df).encode(
        x=alt.X("Tanggal:T", title=None, axis=alt.Axis(format="%d %b", grid=False)),
        y=alt.Y("Pallet:Q", title="Pallet", stack=None),
        color=alt.Color("Item:N", scale=alt.Scale(domain=domain, range=[FOREST, LEAF]),
                        legend=alt.Legend(orient="top", title=None)),
    )
    area = base.mark_area(interpolate="step-after", opacity=0.10)
    line = base.mark_line(interpolate="step-after", strokeWidth=2.5).encode(
        tooltip=[alt.Tooltip("Tanggal:T", format="%d %b %Y"), "Item:N", alt.Tooltip("Pallet:Q", format=".1f")])
    return style_chart(alt.layer(area, line).properties(height=300))


def aging_data():
    live = bal[bal["Ending Stock"] > 0].copy()
    labels = [f"0–{P['t1']} hari (25%)", f"{P['t1'] + 1}–{P['t2']} hari (50%)", f"> {P['t2']} hari (100%)"]
    idx = live["Aging (Days)"].map(lambda d: 0 if d <= P["t1"] else (1 if d <= P["t2"] else 2))
    live["Kelompok"] = idx.map(lambda i: labels[i])
    out = live.groupby(["Description", "Kelompok"], as_index=False)["Qty Pallet"].sum().rename(columns={"Qty Pallet": "Pallet"})
    return out, labels


def chart_aging(b, labels):
    return style_chart(
        alt.Chart(b).mark_bar(size=26).encode(
            y=alt.Y("Description:N", title=None),
            x=alt.X("sum(Pallet):Q", title="Pallet"),
            color=alt.Color("Kelompok:N", scale=alt.Scale(domain=labels, range=[LIME, FERN, AMBER]),
                            legend=alt.Legend(orient="bottom", title=None)),
            tooltip=["Description:N", "Kelompok:N", alt.Tooltip("sum(Pallet):Q", format=".1f")],
        ).properties(height=300)
    )


def chart_charge(s):
    labels = {
        "Charge Outbound (Rp)": "Pengeluaran",
        "Cut-Off: Stok Awal Tersisa (Rp)": "Sisa batch awal",
        "Cut-Off: Stok Penerimaan Berikutnya (Rp)": "Penerimaan berikutnya",
    }
    comp = s.melt(id_vars="Description", value_vars=list(labels), var_name="Komponen", value_name="Rp")
    comp["Komponen"] = comp["Komponen"].map(labels)
    return style_chart(
        alt.Chart(comp).mark_bar(size=26).encode(
            y=alt.Y("Description:N", title=None, sort="-x"),
            x=alt.X("sum(Rp):Q", title="Juta rupiah",
                    axis=alt.Axis(labelExpr="datum.value / 1000000 + ' jt'", grid=True)),
            color=alt.Color("Komponen:N", scale=alt.Scale(domain=list(labels.values()), range=[FOREST, FERN, LIME]),
                            legend=alt.Legend(orient="bottom", title=None)),
            tooltip=["Description:N", "Komponen:N", alt.Tooltip("sum(Rp):Q", title="Rp", format=",.0f")],
        ).properties(height=300)
    )


# ==============================================================================
# HALAMAN
# ==============================================================================
st.markdown(masthead(len(rec_v), len(shp_v)), unsafe_allow_html=True)
st.write("")

tab_sum, tab_bal, tab_rec, tab_shp, tab_meth = st.tabs(
    ["Ringkasan", "Saldo stok", "Receiving", "Shipping", "Metode dan audit"]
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

    left, right = st.columns([11, 9], gap="large")
    with left:
        st.markdown(front_html(total_charge, out_charge, total_charge - out_charge, stock_pal, out_pal, old_pct, len(shp_v)),
                    unsafe_allow_html=True)
    with right:
        st.markdown(waffle_html(), unsafe_allow_html=True)

    sec("Alur stok harian", "Saldo pallet per item sampai tanggal cut-off")
    c_chart, c_notes = st.columns([3, 2], gap="large")
    with c_chart:
        if daily.empty:
            st.info("Belum ada penerimaan sampai tanggal cut-off.")
        else:
            st.altair_chart(chart_daily(daily), use_container_width=True)
    with c_notes:
        st.markdown('<div class="sub">Temuan</div>', unsafe_allow_html=True)
        st.markdown('<div class="notes">' + "".join(f'<div class="note">{bold(t)}</div>' for t in E.build_insights(R, P)) + "</div>",
                    unsafe_allow_html=True)

    sec("Umur stok dan komponen biaya")
    c_age, c_cost = st.columns(2, gap="large")
    with c_age:
        st.markdown('<div class="sub">Sisa stok menurut umur batch</div>', unsafe_allow_html=True)
        age_df, age_labels = aging_data()
        if age_df.empty:
            st.info("Tidak ada stok tersisa.")
        else:
            st.altair_chart(chart_aging(age_df, age_labels), use_container_width=True)
    with c_cost:
        st.markdown('<div class="sub">Dari mana biaya berasal</div>', unsafe_allow_html=True)
        st.altair_chart(chart_charge(summ), use_container_width=True)

    sec("Rincian per item")
    money_cols = [c for c in E.SUM_COLS if "(Rp)" in c]
    total_row = {"Description": "Total", "Unit": ""}
    total_row.update({c: summ[c].sum() for c in money_cols})
    html_table(pd.concat([summ, pd.DataFrame([total_row])], ignore_index=True), money=money_cols,
               pills={"Unit": PILL_UNIT}, last_bold=True)
    st.write("")
    st.download_button(
        "Unduh laporan Excel (3 sheet)",
        E.build_report_excel(R, cutoff_date),
        file_name=f"Report_Gudang_PTNL_{cutoff_date}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
    )

# ------------------------------------------------------------------ SALDO STOK
with tab_bal:
    sec("Saldo stok per batch", "Baris kuning: batch sudah kena tarif penuh. Baris merah: stok minus, data perlu dicek.")
    cols = ["Inbound Date", "Item_C", "Description", "Batch No.", "Qty In", "Qty Out (FIFO)", "Ending Stock", "Unit",
            "Sisa (%)", "Qty Pallet", "N/W (kg)", "Aging (Days)", "Kategori Aging", "Tarif", "Cut-Off Charge (Rp)",
            "Status", "Remarks"]
    html_table(
        bal[cols], money=["Tarif", "Cut-Off Charge (Rp)"], ints=["Qty In", "Qty Out (FIFO)", "Ending Stock", "N/W (kg)"],
        decs={"Qty Pallet": 2, "Sisa (%)": 0}, dates=["Inbound Date"],
        pills={"Status": PILL_STATUS, "Kategori Aging": PILL_AGING, "Unit": PILL_UNIT},
        row_cls=lambda r: {"Tarif penuh": "r-warn", "Stok minus": "r-bad"}.get(r["Status"], ""), max_h=560,
    )

# ------------------------------------------------------------------ RECEIVING
with tab_rec:
    sec("Riwayat penerimaan")
    cols = ["Inbound Date", "From", "DN Number", "Item_C", "Description", "Batch No", "Pkg Normal", "Pkg Abnormal",
            "Qty In", "Qty Pallet", "Remarks"]
    html_table(rec_v[cols], ints=["Pkg Normal", "Pkg Abnormal", "Qty In"], decs={"Qty Pallet": 3}, dates=["Inbound Date"])

    st.write("")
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
    sec("Riwayat pengeluaran", "Baris merah: pengiriman tidak mengikuti urutan FIFO.")
    cols = ["Outbound Date", "Customer Name", "Customer Order No.", "Description", "Batch No.", "Pkg", "Truck NO.",
            "Storage Period (Days)", "Kategori Aging", "Tarif", "Storage Charge", "Cek FIFO", "Remarks"]
    html_table(shp_v[cols], money=["Tarif", "Storage Charge"], ints=["Pkg"], dates=["Outbound Date"],
               pills={"Kategori Aging": PILL_AGING, "Cek FIFO": PILL_FIFO},
               row_cls=lambda r: "r-bad" if r["Cek FIFO"] != "OK" else "")

    st.write("")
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
                                         format_func=lambda b: f"{b}, sisa {idn(sisa_map[b])} {unit}")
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
    sec("Cara hitung")
    st.markdown(
        f"""
1. **Qty In** = Pkg Normal + Pkg Abnormal. **Pallet** = qty ÷ isi per pallet (pecahan tidak dibulatkan).
2. **Umur batch** = tanggal keluar (atau tanggal cut-off, untuk sisa stok) − tanggal masuk batch.
3. **Tarif** mengikuti umur batch, dari tarif dasar {rupiah(P['base'])} per pallet.
4. **Charge** = pallet × tarif. **Total** = charge outbound + sisa batch awal saat cut-off + penerimaan berikutnya saat cut-off.
"""
    )
    html_table(pd.DataFrame({
        "Umur batch (hari)": [f"0–{P['t1']}", f"{P['t1'] + 1}–{P['t2']}", f"lebih dari {P['t2']}"],
        "Porsi tarif": ["25%", "50%", "100%"],
        "Tarif per pallet": [rupiah(int(P["base"] * 0.25)), rupiah(int(P["base"] * 0.5)), rupiah(P["base"])],
    }), pills={"Porsi tarif": PILL_AGING})

    sec("Audit data")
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
        html_table(bad[["Outbound Date", "Customer Order No.", "Description", "Batch No.", "Pkg", "Cek FIFO"]],
                   ints=["Pkg"], dates=["Outbound Date"], pills={"Cek FIFO": PILL_FIFO})

    sec("Asumsi yang dipakai")
    st.markdown(
        """
- Saldo stok dipotong dari **batch yang tercatat di pengiriman**, bukan otomatis dari batch tertua. Kalau tidak sesuai FIFO, muncul di audit di atas.
- “Stok awal tersisa” = batch paling awal per item; “penerimaan berikutnya” = batch sesudahnya.
- Pallet dihitung pecahan (pro rata). Kalau kontrak memakai pembulatan ke atas, rumus perlu disesuaikan.
"""
    )
