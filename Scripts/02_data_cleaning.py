"""
02_data_cleaning.py - Validate and clean the RAW OceanLink logistics workbooks.

Usage:
    python 02_data_cleaning.py --raw "<folder with raw xlsx>" --out "<output root>"

Writes:
    <out>/Cleaned_Data/<Table>.xlsx      cleaned workbook per table (Excel deliverable)
    <out>/Cleaned_Data/csv/<Table>.csv   same data as UTF-8 CSV (SQL bulk load + Power BI)
    <out>/Reports/Data_Quality_Report.xlsx  issue log, row reconciliation, KPI snapshot

Raw files are only read, never modified.

Cleaning rules (each logged in the issue log with affected row counts):
  R01 Trim whitespace / collapse spaces in every text column.
  R02 Shipment_Details: drop exact duplicate rows.
  R03 Shipment_Status: standardise case (BOOKED, In transit, delivered -> Booked, In Transit, Delivered).
  R04 Shipment_Status missing: fill from the latest Delivery_Tracking status.
  R05 Shipment_Date invalid (e.g. 32/01/2024): replace with first tracking event date
      (matches Shipment_Date for 99.9% of valid rows); else Expected date minus median lead time.
  R06 Shipment_Weight missing: impute median weight of the same Container_Type.
  R07 Delivered with no Actual_Delivery_Date: fill from tracking 'Delivered' event date when present.
  R08 Booked/In Transit with Actual_Delivery_Date: flagged (kept, excluded from delivery KPIs by status).
  R09 Cost_Analysis / Customs_Clearance: one record per shipment - keep the original (lowest ID),
      drop the re-appended duplicate for the 47 duplicated shipments.
  R10 Customs_Fee missing: set to 0 (Cost_Analysis.Customs_Cost is 0 for the same shipments).
  R11 Customs 'Cleared' with no Clearance_Date: flagged, excluded from clearance-time KPI.
  R12 Delivery_Tracking: drop duplicate events (same shipment, location, status, date).
  R13 Vessel_Schedule: add Voyage_ID surrogate key (Vessel_ID repeats per voyage), typed dates.
  R14 Referential integrity check for every foreign key (orphans reported).
  R15 Negative numeric values check on cost, fee, weight, capacity columns.
"""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from common import load_raw, FOREIGN_KEYS

STATUS_MAP = {"delivered": "Delivered", "in transit": "In Transit", "booked": "Booked",
              "delayed": "Delayed", "cancelled": "Cancelled"}
TRACK_TO_SHIP = {"Delivered": "Delivered", "Delayed": "Delayed", "Cancelled": "Cancelled",
                 "In Transit": "In Transit", "Picked Up": "In Transit", "Booking Confirmed": "Booked"}

# Port codes referenced by transactions but absent from Port_Master (standard UN/LOCODE names)
MISSING_PORTS = {
    "AUSYD": ("Port of Sydney (Port Botany)", "Australia"), "CNQDG": ("Port of Qingdao", "China"),
    "CNXMN": ("Port of Xiamen", "China"), "COCTG": ("Port of Cartagena", "Colombia"),
    "EGALY": ("Port of Alexandria", "Egypt"), "ESVLC": ("Port of Valencia", "Spain"),
    "IDJKT": ("Port of Tanjung Priok (Jakarta)", "Indonesia"), "JPTYO": ("Port of Tokyo", "Japan"),
    "JPYOK": ("Port of Yokohama", "Japan"), "KRINC": ("Port of Incheon", "South Korea"),
    "MXVER": ("Port of Veracruz", "Mexico"), "MYTPP": ("Port of Tanjung Pelepas", "Malaysia"),
    "PHMNL": ("Port of Manila", "Philippines"), "QADOH": ("Hamad Port (Doha)", "Qatar"),
    "SADMM": ("Port of Dammam (SADMM)", "Saudi Arabia"), "TWKHH": ("Port of Kaohsiung", "Taiwan"),
    "USHOU": ("Port of Houston", "United States"), "USSAV": ("Port of Savannah", "United States"),
    "VNHCM": ("Port of Ho Chi Minh City (VNHCM)", "Vietnam"),
}
REGION = {
    **dict.fromkeys(["China", "South Korea", "Hong Kong SAR", "Japan", "Taiwan"], "East Asia"),
    **dict.fromkeys(["Singapore", "Malaysia", "Thailand", "Vietnam", "Indonesia", "Philippines"], "Southeast Asia"),
    "India": "South Asia",
    **dict.fromkeys(["United Arab Emirates", "Saudi Arabia", "Oman", "Qatar"], "Middle East"),
    **dict.fromkeys(["Netherlands", "Belgium", "Germany", "France", "Spain", "Italy", "Greece", "United Kingdom"], "Europe"),
    **dict.fromkeys(["United States", "Canada", "Mexico"], "North America"),
    **dict.fromkeys(["Brazil", "Chile", "Panama", "Colombia"], "Latin America"),
    **dict.fromkeys(["South Africa", "Egypt"], "Africa"),
    **dict.fromkeys(["Australia", "New Zealand"], "Oceania"),
}

issues = []


def log(rule, table, column, rows, action):
    issues.append({"Rule": rule, "Table": table, "Column": column, "Rows_Affected": int(rows), "Action": action})


def add_flag(df, mask, flag):
    df.loc[mask, "DQ_Flag"] = np.where(df.loc[mask, "DQ_Flag"].eq(""), flag, df.loc[mask, "DQ_Flag"] + "|" + flag)


def to_date(s):
    return pd.to_datetime(s, errors="coerce", format="mixed")


def trim_text(df, table):
    n = 0
    for c in df.columns:
        if df[c].dtype == object:
            mask = df[c].map(lambda x: isinstance(x, str))
            cleaned = df.loc[mask, c].str.strip().str.replace(r"\s+", " ", regex=True)
            n += int((cleaned != df.loc[mask, c]).sum())
            df.loc[mask, c] = cleaned
    log("R01", table, "all text", n, "Trimmed leading/trailing/multiple spaces")
    return df


def clean(raw: Path, out: Path):
    data = load_raw(raw)
    raw_counts = {t: len(df) for t, df in data.items()}
    for t in data:
        data[t] = trim_text(data[t], t)

    # ---------- Delivery_Tracking (needed first to repair shipments) ----------
    trk = data["Delivery_Tracking"].copy()
    trk["Delivery_Date"] = to_date(trk.Delivery_Date)
    trk = trk.sort_values("Tracking_ID")
    before = len(trk)
    trk = trk.drop_duplicates(subset=["Shipment_ID", "Current_Location", "Delivery_Status", "Delivery_Date"], keep="first")
    log("R12", "Delivery_Tracking", "row", before - len(trk), "Dropped duplicate tracking events")
    trk["Event_Seq"] = trk.groupby("Shipment_ID").cumcount() + 1
    trk["Is_Latest_Event"] = (trk.Event_Seq == trk.groupby("Shipment_ID").Event_Seq.transform("max")).astype(int)
    trk["Location_Type"] = np.where(trk.Current_Location.str.contains("Hub"), "Hub", "Port")
    first_evt = trk[trk.Event_Seq == 1].set_index("Shipment_ID")
    last_evt = trk[trk.Is_Latest_Event == 1].set_index("Shipment_ID")
    delivered_evt = trk[trk.Delivery_Status == "Delivered"].groupby("Shipment_ID").Delivery_Date.max()

    # ---------- Shipment_Details ----------
    s = data["Shipment_Details"].copy()
    before = len(s)
    s = s.drop_duplicates()
    log("R02", "Shipment_Details", "row", before - len(s), "Dropped exact duplicate rows")
    assert s.Shipment_ID.is_unique, "Shipment_ID still not unique after removing exact duplicates"
    s["DQ_Flag"] = ""

    raw_status = s.Shipment_Status.copy()
    s["Shipment_Status"] = s.Shipment_Status.str.lower().map(STATUS_MAP)
    changed = raw_status.notna() & (raw_status != s.Shipment_Status)
    log("R03", "Shipment_Details", "Shipment_Status", changed.sum(), "Standardised status case")
    miss = s.Shipment_Status.isna()
    s.loc[miss, "Shipment_Status"] = s.loc[miss, "Shipment_ID"].map(last_evt.Delivery_Status).map(TRACK_TO_SHIP)
    add_flag(s, miss, "STATUS_FROM_TRACKING")
    log("R04", "Shipment_Details", "Shipment_Status", miss.sum(), "Filled missing status from latest tracking event")

    sd = to_date(s.Shipment_Date.where(s.Shipment_Date.map(lambda x: not isinstance(x, str)), None))
    sd_str = pd.to_datetime(s.Shipment_Date.where(s.Shipment_Date.map(lambda x: isinstance(x, str))), errors="coerce", format="%Y-%m-%d")
    sd = sd.fillna(sd_str)
    bad = sd.isna()
    s["Expected_Delivery_Date"] = to_date(s.Expected_Delivery_Date)
    s["Actual_Delivery_Date"] = to_date(s.Actual_Delivery_Date)
    lead = int((s.Expected_Delivery_Date - sd).dt.days.median())
    fix = s.loc[bad, "Shipment_ID"].map(first_evt.Delivery_Date)
    fix = fix.fillna(s.loc[bad, "Expected_Delivery_Date"] - pd.Timedelta(days=lead))
    sd.loc[bad] = fix
    s["Shipment_Date"] = sd
    add_flag(s, bad, "SHIPDATE_IMPUTED")
    log("R05", "Shipment_Details", "Shipment_Date", bad.sum(),
        f"Invalid dates replaced with first tracking event date (fallback: expected date - {lead} days)")

    s["Shipment_Weight"] = pd.to_numeric(s.Shipment_Weight)
    ctype = s.Container_ID.map(data["Container_Master"].set_index("Container_ID").Container_Type)
    miss = s.Shipment_Weight.isna()
    s.loc[miss, "Shipment_Weight"] = s.Shipment_Weight.groupby(ctype).transform("median")[miss].round(2)
    add_flag(s, miss, "WEIGHT_IMPUTED")
    log("R06", "Shipment_Details", "Shipment_Weight", miss.sum(), "Imputed median weight by container type")

    nodate = (s.Shipment_Status == "Delivered") & s.Actual_Delivery_Date.isna()
    fill = s.loc[nodate, "Shipment_ID"].map(delivered_evt)
    s.loc[nodate, "Actual_Delivery_Date"] = fill
    filled = nodate & s.Actual_Delivery_Date.notna()
    add_flag(s, filled, "ACTUAL_DATE_FROM_TRACKING")
    add_flag(s, nodate & ~filled, "DELIVERED_NO_DATE")
    log("R07", "Shipment_Details", "Actual_Delivery_Date", nodate.sum(),
        f"Delivered without date: {filled.sum()} filled from tracking, {(nodate & ~filled).sum()} flagged")

    odd = s.Shipment_Status.isin(["Booked", "In Transit"]) & s.Actual_Delivery_Date.notna()
    add_flag(s, odd, "OPEN_STATUS_HAS_DELIVERY_DATE")
    log("R08", "Shipment_Details", "Actual_Delivery_Date", odd.sum(),
        "Open shipment with delivery date flagged; excluded from delivery KPIs by status")

    # derived columns for analysis
    s["Route"] = s.Origin_Port_ID + " → " + s.Destination_Port_ID
    s["Planned_Transit_Days"] = (s.Expected_Delivery_Date - s.Shipment_Date).dt.days
    completed = s.Shipment_Status.isin(["Delivered", "Delayed"]) & s.Actual_Delivery_Date.notna()
    s["Is_Completed_Delivery"] = completed.astype(int)
    s["Transit_Days"] = np.where(completed, (s.Actual_Delivery_Date - s.Shipment_Date).dt.days, np.nan)
    s["Delay_Days"] = np.where(completed, (s.Actual_Delivery_Date - s.Expected_Delivery_Date).dt.days, np.nan)
    s["Is_On_Time"] = np.where(completed, (s.Actual_Delivery_Date <= s.Expected_Delivery_Date).astype(int), np.nan)
    s["Delivery_Performance"] = np.select(
        [~completed, s.Delay_Days <= 0, s.Delay_Days <= 3, s.Delay_Days <= 7],
        ["Not Delivered", "On Time", "Late 1-3 Days", "Late 4-7 Days"], "Late 8+ Days")
    for col in ["Transit_Days", "Delay_Days", "Is_On_Time", "Planned_Transit_Days"]:
        s[col] = pd.Series(s[col]).astype("Int64")
    s["Latest_Tracking_Status"] = s.Shipment_ID.map(last_evt.Delivery_Status)
    s["Latest_Tracking_Location"] = s.Shipment_ID.map(last_evt.Current_Location)
    s["Shipment_Date"] = s.Shipment_Date.dt.date
    s["Expected_Delivery_Date"] = s.Expected_Delivery_Date.dt.date
    s["Actual_Delivery_Date"] = s.Actual_Delivery_Date.dt.date
    s = s.sort_values("Shipment_ID")
    ship_ids = set(s.Shipment_ID)
    ship_date = s.set_index("Shipment_ID").Shipment_Date

    # ---------- Cost_Analysis ----------
    c = data["Cost_Analysis"].copy().sort_values("Cost_ID")
    before = len(c)
    c = c.drop_duplicates("Shipment_ID", keep="first")
    log("R09", "Cost_Analysis", "Shipment_ID", before - len(c), "Kept original record per shipment, dropped re-appended duplicate")
    for col in ["Transportation_Cost", "Warehouse_Cost", "Customs_Cost", "Total_Logistics_Cost"]:
        c[col] = pd.to_numeric(c[col]).round(2)
        log("R15", "Cost_Analysis", col, (c[col] < 0).sum(), "Negative values (0 = none found)")
    mism = (c.Transportation_Cost + c.Warehouse_Cost + c.Customs_Cost - c.Total_Logistics_Cost).abs() > 1
    c.loc[mism, "Total_Logistics_Cost"] = (c.Transportation_Cost + c.Warehouse_Cost + c.Customs_Cost)[mism]
    log("R15", "Cost_Analysis", "Total_Logistics_Cost", mism.sum(), "Total recomputed where it did not equal sum of components")

    # ---------- Customs_Clearance ----------
    cc = data["Customs_Clearance"].copy().sort_values("Clearance_ID")
    before = len(cc)
    cc = cc.drop_duplicates("Shipment_ID", keep="first")
    log("R09", "Customs_Clearance", "Shipment_ID", before - len(cc), "Kept original record per shipment, dropped re-appended duplicate")
    cc["DQ_Flag"] = ""
    cc["Customs_Fee"] = pd.to_numeric(cc.Customs_Fee)
    miss = cc.Customs_Fee.isna()
    cc.loc[miss, "Customs_Fee"] = 0.0
    add_flag(cc, miss, "FEE_MISSING_SET_0")
    log("R10", "Customs_Clearance", "Customs_Fee", miss.sum(), "Missing fee set to 0 (Customs_Cost is 0 for these shipments)")
    cc["Clearance_Date"] = to_date(cc.Clearance_Date)
    nod = (cc.Clearance_Status == "Cleared") & cc.Clearance_Date.isna()
    add_flag(cc, nod, "CLEARED_NO_DATE")
    log("R11", "Customs_Clearance", "Clearance_Date", nod.sum(), "Cleared without date flagged; excluded from clearance time")
    days = (cc.Clearance_Date - pd.to_datetime(cc.Shipment_ID.map(ship_date))).dt.days
    neg = days < 0
    add_flag(cc, neg, "CLEARANCE_BEFORE_SHIPMENT")
    log("R11", "Customs_Clearance", "Clearance_Date", neg.sum(), "Clearance date before shipment date (excluded from KPI)")
    cc["Clearance_Days"] = days.where(~neg).astype("Int64")
    cc["Clearance_Date"] = cc.Clearance_Date.dt.date

    # ---------- Vessel_Schedule ----------
    v = data["Vessel_Schedule"].copy()
    v.insert(0, "Voyage_ID", [f"VOY{i:06d}" for i in range(1, len(v) + 1)])
    v["Departure_Date"] = to_date(v.Departure_Date)
    v["Arrival_Date"] = to_date(v.Arrival_Date)
    v["Transit_Days"] = (v.Arrival_Date - v.Departure_Date).dt.days.astype("Int64")
    v["Is_Delayed"] = (v.Vessel_Status == "Delayed").astype(int)
    v["Route"] = v.Origin_Port_ID + " → " + v.Destination_Port_ID
    v["Departure_Date"] = v.Departure_Date.dt.date
    v["Arrival_Date"] = v.Arrival_Date.dt.date
    log("R13", "Vessel_Schedule", "Voyage_ID", len(v), "Added Voyage_ID surrogate key; Vessel_ID repeats once per voyage")
    dim_vessel = (v.sort_values("Voyage_ID").groupby("Vessel_ID", as_index=False)
                  .agg(Vessel_Name=("Vessel_Name", "first"), Carrier_ID=("Carrier_ID", "first"),
                       Voyages=("Voyage_ID", "count")))

    # ---------- Masters ----------
    pm = data["Port_Master"].copy()
    pm["Port_Source"] = "Source master"
    used = set(s.Origin_Port_ID) | set(s.Destination_Port_ID) | set(v.Origin_Port_ID) | set(v.Destination_Port_ID)
    missing_ports = sorted(used - set(pm.Port_ID))
    add = pd.DataFrame([{"Port_ID": p, "Port_Name": MISSING_PORTS.get(p, (f"Unknown port {p}", "Unknown"))[0],
                         "Country": MISSING_PORTS.get(p, ("", "Unknown"))[1], "Port_Type": "Seaport",
                         "Port_Status": "Active", "Port_Source": "Added (not in source master)"} for p in missing_ports])
    pm = pd.concat([pm, add], ignore_index=True)
    pm["Region"] = pm.Country.map(REGION).fillna("Other")
    log("R16", "Port_Master", "Port_ID", len(add),
        "Port codes used in shipments/voyages but missing from master added with UN/LOCODE name (Port_Source flag)")
    cm = data["Container_Master"].copy()
    cm["Capacity"] = pd.to_numeric(cm.Capacity)
    cm["Container_Size"] = cm.Container_Type.str.extract(r"^(\d+ FT)")
    cm["Is_In_Use"] = cm.Container_Status.isin(["Loaded", "In Transit"]).astype(int)
    wm = data["Warehouse_Master"].copy()
    wm["Storage_Capacity"] = pd.to_numeric(wm.Storage_Capacity)
    wm[["City", "Country"]] = wm.Warehouse_Location.str.rsplit(", ", n=1, expand=True)
    wm["Country"] = wm.Country.fillna(wm.City)  # city-states (Singapore, Hong Kong) have no ", Country"
    cust = data["Customer_Master"].copy()
    cust[["City", "Country"]] = cust.Customer_Location.str.rsplit(", ", n=1, expand=True)
    for t, col in [("Container_Master", "Capacity"), ("Warehouse_Master", "Storage_Capacity")]:
        log("R15", t, col, (pd.to_numeric(data[t][col]) < 0).sum(), "Negative values (0 = none found)")

    # ---------- Delivery_Tracking final ----------
    trk = trk[trk.Shipment_ID.isin(ship_ids)]
    trk["Delivery_Date"] = trk.Delivery_Date.dt.date

    # ---------- Date dimension ----------
    all_dates = pd.concat([pd.to_datetime(s[c]) for c in ["Shipment_Date", "Expected_Delivery_Date", "Actual_Delivery_Date"]] +
                          [pd.to_datetime(v.Departure_Date), pd.to_datetime(v.Arrival_Date)]).dropna()
    rng = pd.date_range(f"{all_dates.min().year}-01-01", f"{all_dates.max().year}-12-31")
    dim_date = pd.DataFrame({"Date": rng.date, "Year": rng.year, "Quarter": "Q" + rng.quarter.astype(str),
                             "Month_No": rng.month, "Month": rng.strftime("%b"),
                             "Year_Month": rng.strftime("%Y-%m"), "Month_Start": rng.to_period("M").start_time.date,
                             "Week_No": rng.isocalendar().week.values, "Weekday": rng.strftime("%a"),
                             "Weekday_No": rng.weekday + 1})

    cleaned = {
        "Shipment_Details": s, "Container_Master": cm, "Port_Master": pm,
        "Vessel_Schedule": v, "Warehouse_Master": wm, "Carrier_Master": data["Carrier_Master"],
        "Customer_Master": cust, "Customs_Clearance": cc, "Delivery_Tracking": trk,
        "Cost_Analysis": c, "Dim_Vessel": dim_vessel, "Dim_Date": dim_date,
    }

    # ---------- Referential integrity on cleaned data ----------
    ri = []
    for child, ccol, parent, pcol in FOREIGN_KEYS:
        orphans = ~cleaned[child][ccol].isin(set(cleaned[parent][pcol]))
        ri.append({"Child": f"{child}.{ccol}", "Parent": f"{parent}.{pcol}", "Orphans": int(orphans.sum())})
        log("R14", child, ccol, orphans.sum(), f"Orphans vs {parent}.{pcol} (0 = clean)")
    for t in ["Cost_Analysis", "Customs_Clearance"]:
        missing = len(ship_ids - set(cleaned[t].Shipment_ID))
        log("R14", t, "Shipment_ID", missing, "Shipments without a record in this table")

    # ---------- Write outputs ----------
    cdir, csvdir, rdir = out / "Cleaned_Data", out / "Cleaned_Data" / "csv", out / "Reports"
    for d in (cdir, csvdir, rdir):
        d.mkdir(parents=True, exist_ok=True)
    for t, df in cleaned.items():
        df.to_excel(cdir / f"{t}.xlsx", index=False, sheet_name=t[:31])
        df.to_csv(csvdir / f"{t}.csv", index=False, encoding="utf-8", lineterminator="\n")

    recon = pd.DataFrame([{"Table": t, "Raw_Rows": raw_counts.get(t), "Clean_Rows": len(df),
                           "Removed": (raw_counts[t] - len(df)) if t in raw_counts else None,
                           "Flagged_Rows": int(df.DQ_Flag.ne("").sum()) if "DQ_Flag" in df else 0}
                          for t, df in cleaned.items()])
    s_ = s[s.Is_Completed_Delivery == 1]
    kpi = pd.DataFrame([
        ("Total Shipments", len(s)),
        ("Completed Deliveries (base for on-time)", len(s_)),
        ("On-Time Delivery %", round(s_.Is_On_Time.mean() * 100, 2)),
        ("Shipment Delay %", round((1 - s_.Is_On_Time.mean()) * 100, 2)),
        ("Average Transit Time (days)", round(s_.Transit_Days.mean(), 2)),
        ("Delivery Success Rate %", round(len(s_) / s.Shipment_Status.isin(["Delivered", "Delayed", "Cancelled"]).sum() * 100, 2)),
        ("Port Congestion Rate % (delayed vessel calls)", round(v.Is_Delayed.mean() * 100, 2)),
        ("Container Utilization %", round(cm.Is_In_Use.mean() * 100, 2)),
        ("Carrier SLA Compliance % (= on-time across carriers)", round(s_.Is_On_Time.mean() * 100, 2)),
        ("Total Logistics Cost", round(c.Total_Logistics_Cost.sum(), 2)),
        ("Transportation Cost per Shipment", round(c.Transportation_Cost.sum() / len(s), 2)),
        ("Avg Customs Clearance Time (days)", round(cc.Clearance_Days.mean(), 2)),
        ("Total Warehouse Storage Capacity", int(wm.Storage_Capacity.sum())),
    ], columns=["KPI", "Value"])

    with pd.ExcelWriter(rdir / "Data_Quality_Report.xlsx") as xw:
        pd.DataFrame(issues).to_excel(xw, "Issue_Log", index=False)
        recon.to_excel(xw, "Row_Reconciliation", index=False)
        pd.DataFrame(ri).to_excel(xw, "Referential_Integrity", index=False)
        kpi.to_excel(xw, "KPI_Snapshot", index=False)
        s[s.DQ_Flag.ne("")][["Shipment_ID", "DQ_Flag"]].to_excel(xw, "Flagged_Shipments", index=False)
        cc[cc.DQ_Flag.ne("")][["Clearance_ID", "Shipment_ID", "DQ_Flag"]].to_excel(xw, "Flagged_Customs", index=False)
    print(pd.DataFrame(issues).query("Rows_Affected > 0").to_string(index=False))
    print(recon.to_string(index=False))
    print(kpi.to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    clean(a.raw, a.out)
