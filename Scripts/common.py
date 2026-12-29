"""Shared helpers for the OceanLink Global Logistics data pipeline."""
from pathlib import Path
import pandas as pd

TABLES = [
    "Shipment_Details", "Container_Master", "Port_Master", "Vessel_Schedule",
    "Warehouse_Master", "Carrier_Master", "Customer_Master", "Customs_Clearance",
    "Delivery_Tracking", "Cost_Analysis",
]

PRIMARY_KEYS = {
    "Shipment_Details": "Shipment_ID", "Container_Master": "Container_ID",
    "Port_Master": "Port_ID", "Vessel_Schedule": None,  # one row per voyage, Vessel_ID repeats
    "Warehouse_Master": "Warehouse_ID", "Carrier_Master": "Carrier_ID",
    "Customer_Master": "Customer_ID", "Customs_Clearance": "Clearance_ID",
    "Delivery_Tracking": "Tracking_ID", "Cost_Analysis": "Cost_ID",
}

# child table, child column, parent table, parent column
FOREIGN_KEYS = [
    ("Shipment_Details", "Customer_ID", "Customer_Master", "Customer_ID"),
    ("Shipment_Details", "Container_ID", "Container_Master", "Container_ID"),
    ("Shipment_Details", "Carrier_ID", "Carrier_Master", "Carrier_ID"),
    ("Shipment_Details", "Origin_Port_ID", "Port_Master", "Port_ID"),
    ("Shipment_Details", "Destination_Port_ID", "Port_Master", "Port_ID"),
    ("Shipment_Details", "Vessel_ID", "Vessel_Schedule", "Vessel_ID"),
    ("Vessel_Schedule", "Carrier_ID", "Carrier_Master", "Carrier_ID"),
    ("Vessel_Schedule", "Origin_Port_ID", "Port_Master", "Port_ID"),
    ("Vessel_Schedule", "Destination_Port_ID", "Port_Master", "Port_ID"),
    ("Customs_Clearance", "Shipment_ID", "Shipment_Details", "Shipment_ID"),
    ("Delivery_Tracking", "Shipment_ID", "Shipment_Details", "Shipment_ID"),
    ("Cost_Analysis", "Shipment_ID", "Shipment_Details", "Shipment_ID"),
]


def load_raw(raw_dir: Path) -> dict:
    """Read every source workbook (first sheet) as raw values, no type coercion."""
    data = {}
    for t in TABLES:
        f = Path(raw_dir) / f"{t}.xlsx"
        if not f.exists():
            raise FileNotFoundError(f"Missing source file: {f}")
        data[t] = pd.read_excel(f, sheet_name=0, dtype=object)
    return data


def profile(df: pd.DataFrame, table: str) -> pd.DataFrame:
    """Column-level profile: type, nulls, distinct values, examples, min/max."""
    rows = []
    for c in df.columns:
        s = df[c]
        num = pd.to_numeric(s, errors="coerce")
        is_num = num.notna().sum() == s.notna().sum() and s.notna().any()
        rows.append({
            "Table": table, "Column": c, "Rows": len(s),
            "Nulls": int(s.isna().sum()), "Null_%": round(s.isna().mean() * 100, 2),
            "Distinct": int(s.nunique(dropna=True)),
            "Inferred_Type": "numeric" if is_num else type(s.dropna().iloc[0]).__name__ if s.notna().any() else "empty",
            "Min": num.min() if is_num else None, "Max": num.max() if is_num else None,
            "Mean": round(num.mean(), 2) if is_num else None,
            "Top_Values": "; ".join(f"{k} ({v})" for k, v in s.value_counts().head(5).items()),
        })
    return pd.DataFrame(rows)
