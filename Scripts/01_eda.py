"""
01_eda.py - Exploratory data analysis on the RAW OceanLink logistics workbooks.

Usage:
    python 01_eda.py --raw "<folder with raw xlsx>" --out "<reports folder>"

Produces Reports/EDA_Report.xlsx with:
    Table_Summary   - rows, columns, duplicate rows, duplicate keys per table
    Column_Profile  - nulls, distinct values, ranges, top values per column
    Status_Values   - every distinct value of status/type columns (spot inconsistent text)
    Date_Checks     - unparseable dates and date ordering problems
    Key_Checks      - orphan foreign keys between transaction and master tables
    Numeric_Checks  - negative / zero values and cost-total reconciliation
"""
import argparse
from pathlib import Path
import pandas as pd
from common import load_raw, profile, PRIMARY_KEYS, FOREIGN_KEYS


def parse_date(s):
    return pd.to_datetime(s, errors="coerce", format="mixed", dayfirst=False)


def main(raw, out):
    out.mkdir(parents=True, exist_ok=True)
    data = load_raw(raw)

    summary, profiles, statuses, dates, keys, nums = [], [], [], [], [], []
    for t, df in data.items():
        pk = PRIMARY_KEYS[t]
        summary.append({
            "Table": t, "Rows": len(df), "Columns": df.shape[1],
            "Exact_Duplicate_Rows": int(df.duplicated().sum()),
            "Primary_Key": pk or "(none - voyage level)",
            "Duplicate_Keys": int(df[pk].duplicated().sum()) if pk else None,
            "Columns_List": ", ".join(df.columns),
        })
        profiles.append(profile(df, t))
        for c in df.columns:
            if any(k in c for k in ("Status", "Type", "Location")) and df[c].nunique() <= 60:
                for v, n in df[c].value_counts(dropna=False).items():
                    statuses.append({"Table": t, "Column": c, "Value": v, "Count": n})
            if "Date" in c:
                parsed = parse_date(df[c])
                bad = df[c].notna() & parsed.isna()
                dates.append({"Table": t, "Column": c, "Nulls": int(df[c].isna().sum()),
                              "Unparseable": int(bad.sum()),
                              "Bad_Examples": "; ".join(map(str, df.loc[bad, c].unique()[:5])),
                              "Min": parsed.min(), "Max": parsed.max()})
            if df[c].dtype != object or c.endswith(("Cost", "Fee", "Weight", "Capacity")):
                n = pd.to_numeric(df[c], errors="coerce")
                if n.notna().any():
                    nums.append({"Table": t, "Column": c, "Negative": int((n < 0).sum()),
                                 "Zero": int((n == 0).sum()), "Null": int(n.isna().sum()),
                                 "Min": n.min(), "Max": n.max(), "Mean": round(n.mean(), 2)})

    for child, ccol, parent, pcol in FOREIGN_KEYS:
        orphans = ~data[child][ccol].isin(set(data[parent][pcol]))
        keys.append({"Child": f"{child}.{ccol}", "Parent": f"{parent}.{pcol}",
                     "Orphan_Rows": int(orphans.sum()),
                     "Examples": "; ".join(map(str, data[child].loc[orphans, ccol].unique()[:5]))})

    # date ordering + cross-field logic on shipments
    s = data["Shipment_Details"]
    sd, ed, ad = parse_date(s.Shipment_Date), parse_date(s.Expected_Delivery_Date), parse_date(s.Actual_Delivery_Date)
    st = s.Shipment_Status.astype(str).str.strip().str.lower()
    logic = [
        ("Actual_Delivery_Date before Shipment_Date", (ad < sd).sum()),
        ("Expected_Delivery_Date before Shipment_Date", (ed < sd).sum()),
        ("Status Delivered but no Actual_Delivery_Date", ((st == "delivered") & ad.isna()).sum()),
        ("Status Booked/In Transit but has Actual_Delivery_Date", (st.isin(["booked", "in transit"]) & ad.notna()).sum()),
        ("Shipment_Status missing", s.Shipment_Status.isna().sum()),
    ]
    v = data["Vessel_Schedule"]
    logic.append(("Vessel Arrival_Date before Departure_Date", (parse_date(v.Arrival_Date) < parse_date(v.Departure_Date)).sum()))
    cc = data["Customs_Clearance"]
    logic.append(("Customs Cleared but no Clearance_Date", ((cc.Clearance_Status == "Cleared") & cc.Clearance_Date.isna()).sum()))
    logic_df = pd.DataFrame(logic, columns=["Check", "Rows"])

    c = data["Cost_Analysis"]
    comp = c[["Transportation_Cost", "Warehouse_Cost", "Customs_Cost"]].apply(pd.to_numeric).sum(axis=1)
    mismatch = (comp - pd.to_numeric(c.Total_Logistics_Cost)).abs() > 1
    nums.append({"Table": "Cost_Analysis", "Column": "Total <> sum of components (>1)", "Negative": None,
                 "Zero": None, "Null": None, "Min": None, "Max": None, "Mean": int(mismatch.sum())})

    with pd.ExcelWriter(out / "EDA_Report.xlsx") as xw:
        pd.DataFrame(summary).to_excel(xw, "Table_Summary", index=False)
        pd.concat(profiles).to_excel(xw, "Column_Profile", index=False)
        pd.DataFrame(statuses).to_excel(xw, "Status_Values", index=False)
        pd.DataFrame(dates).to_excel(xw, "Date_Checks", index=False)
        logic_df.to_excel(xw, "Logic_Checks", index=False)
        pd.DataFrame(keys).to_excel(xw, "Key_Checks", index=False)
        pd.DataFrame(nums).to_excel(xw, "Numeric_Checks", index=False)
    print(pd.DataFrame(summary)[["Table", "Rows", "Exact_Duplicate_Rows", "Duplicate_Keys"]].to_string(index=False))
    print(logic_df.to_string(index=False))
    print(f"EDA report written to {out / 'EDA_Report.xlsx'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    main(a.raw, a.out)
