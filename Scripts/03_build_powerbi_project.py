"""
03_build_powerbi_project.py - Generate the Power BI Project (PBIP: TMDL model + PBIR report)
for the OceanLink Global Logistics dashboard from the cleaned CSVs.

Usage:
    python 03_build_powerbi_project.py --csv "<Cleaned_Data/csv folder on the PC that opens the report>"
                                       --pbip "<PowerBI folder containing OceanLink_Logistics.pbip>"
Then open OceanLink_Logistics.pbip in Power BI Desktop and Refresh.
Names are deterministic, so re-running overwrites the same files.
"""
import argparse, hashlib, json, uuid
from pathlib import Path

PROJ = "OceanLink_Logistics"
FIRST_PAGE = "0742e69a15279e26269f"          # page folder created by Desktop - reused
NS = uuid.UUID("6f1c2b8e-0d55-4a8e-9a77-2c4b9d0e1f00")


def lt(*k):  # deterministic lineage tag
    return str(uuid.uuid5(NS, "|".join(k)))


def hid(*k):  # deterministic 20-hex PBIR object name
    return hashlib.md5("|".join(k).encode()).hexdigest()[:20]


def q(name):  # TMDL / DAX identifier quoting
    return name if name.replace("_", "").isalnum() and not name[0].isdigit() else f"'{name}'"


# ---------------------------------------------------------------- semantic model
# table name -> (csv file, [(column, type, format, summarize, hidden)])
T, I, D, F = "string", "int64", "dateTime", "double"
TABLES = {
    "Shipments": ("Shipment_Details", [
        ("Shipment_ID", T), ("Shipment_Date", D), ("Customer_ID", T), ("Container_ID", T),
        ("Carrier_ID", T), ("Origin_Port_ID", T), ("Destination_Port_ID", T), ("Vessel_ID", T),
        ("Shipment_Weight", F), ("Shipment_Status", T), ("Expected_Delivery_Date", D),
        ("Actual_Delivery_Date", D), ("DQ_Flag", T), ("Route", T), ("Planned_Transit_Days", I),
        ("Is_Completed_Delivery", I), ("Transit_Days", I), ("Delay_Days", I), ("Is_On_Time", I),
        ("Delivery_Performance", T), ("Latest_Tracking_Status", T), ("Latest_Tracking_Location", T)]),
    "Cost": ("Cost_Analysis", [
        ("Cost_ID", T), ("Shipment_ID", T), ("Transportation_Cost", F), ("Warehouse_Cost", F),
        ("Customs_Cost", F), ("Total_Logistics_Cost", F)]),
    "Customs": ("Customs_Clearance", [
        ("Clearance_ID", T), ("Shipment_ID", T), ("Clearance_Status", T), ("Clearance_Date", D),
        ("Customs_Fee", F), ("DQ_Flag", T), ("Clearance_Days", I)]),
    "Tracking": ("Delivery_Tracking", [
        ("Tracking_ID", T), ("Shipment_ID", T), ("Current_Location", T), ("Delivery_Status", T),
        ("Delivery_Date", D), ("Event_Seq", I), ("Is_Latest_Event", I), ("Location_Type", T)]),
    "Voyages": ("Vessel_Schedule", [
        ("Voyage_ID", T), ("Vessel_ID", T), ("Vessel_Name", T), ("Carrier_ID", T),
        ("Origin_Port_ID", T), ("Destination_Port_ID", T), ("Departure_Date", D), ("Arrival_Date", D),
        ("Vessel_Status", T), ("Transit_Days", I), ("Is_Delayed", I), ("Route", T)]),
    "Carrier": ("Carrier_Master", [
        ("Carrier_ID", T), ("Carrier_Name", T), ("Carrier_Type", T), ("Contact_Details", T),
        ("Service_Status", T)]),
    "Customer": ("Customer_Master", [
        ("Customer_ID", T), ("Customer_Name", T), ("Customer_Type", T), ("Customer_Location", T),
        ("Contact_Details", T), ("Customer_Status", T), ("City", T), ("Country", T)]),
    "Container": ("Container_Master", [
        ("Container_ID", T), ("Container_Number", T), ("Container_Type", T), ("Capacity", I),
        ("Container_Status", T), ("Container_Size", T), ("Is_In_Use", I)]),
    "Warehouse": ("Warehouse_Master", [
        ("Warehouse_ID", T), ("Warehouse_Name", T), ("Warehouse_Location", T),
        ("Storage_Capacity", I), ("Warehouse_Type", T), ("City", T), ("Country", T)]),
    "Vessel": ("Dim_Vessel", [("Vessel_ID", T), ("Vessel_Name", T), ("Carrier_ID", T), ("Voyages", I)]),
    "Origin Port": ("Port_Master", [
        ("Port_ID", T), ("Port_Name", T), ("Country", T), ("Port_Type", T), ("Port_Status", T),
        ("Port_Source", T), ("Region", T)]),
    "Destination Port": ("Port_Master", [
        ("Port_ID", T), ("Port_Name", T), ("Country", T), ("Port_Type", T), ("Port_Status", T),
        ("Port_Source", T), ("Region", T)]),
    "Calendar": ("Dim_Date", [
        ("Date", D), ("Year", I), ("Quarter", T), ("Month_No", I), ("Month", T), ("Year_Month", T),
        ("Month_Start", D), ("Week_No", I), ("Weekday", T), ("Weekday_No", I)]),
}
SORT_BY = {("Calendar", "Month"): "Month_No", ("Calendar", "Weekday"): "Weekday_No",
           ("Shipments", "Delivery_Performance"): "Delivery_Performance_Sort"}
NO_SUM = {"Delivery_Performance_Sort", "Year", "Month_No", "Week_No", "Weekday_No", "Event_Seq", "Is_Latest_Event", "Is_In_Use",
          "Is_Delayed", "Is_On_Time", "Is_Completed_Delivery", "Voyages", "Capacity",
          "Transit_Days", "Delay_Days", "Planned_Transit_Days", "Clearance_Days", "Storage_Capacity"}
M_TYPE = {T: "type text", I: "Int64.Type", D: "type date", F: "type number"}

RELATIONSHIPS = [  # many side -> one side
    ("Shipments", "Shipment_Date", "Calendar", "Date"),
    ("Shipments", "Carrier_ID", "Carrier", "Carrier_ID"),
    ("Shipments", "Customer_ID", "Customer", "Customer_ID"),
    ("Shipments", "Container_ID", "Container", "Container_ID"),
    ("Shipments", "Origin_Port_ID", "Origin Port", "Port_ID"),
    ("Shipments", "Destination_Port_ID", "Destination Port", "Port_ID"),
    ("Shipments", "Vessel_ID", "Vessel", "Vessel_ID"),
    ("Cost", "Shipment_ID", "Shipments", "Shipment_ID"),
    ("Customs", "Shipment_ID", "Shipments", "Shipment_ID"),
    ("Tracking", "Shipment_ID", "Shipments", "Shipment_ID"),
    ("Voyages", "Departure_Date", "Calendar", "Date"),
    ("Voyages", "Carrier_ID", "Carrier", "Carrier_ID"),
    ("Voyages", "Vessel_ID", "Vessel", "Vessel_ID"),
    ("Voyages", "Origin_Port_ID", "Origin Port", "Port_ID"),
    ("Voyages", "Destination_Port_ID", "Destination Port", "Port_ID"),
]

PCT, INT, DEC1, NUM = "0.0%", "#,0", "#,0.0", "#,0"
MEASURES = [  # name, DAX, format, folder, description
    ("Total Shipments", "COUNTROWS(Shipments)", INT, "1 Shipment", "Unique shipments"),
    ("Completed Deliveries", "CALCULATE(COUNTROWS(Shipments), Shipments[Is_Completed_Delivery] = 1)", INT, "1 Shipment",
     "Delivered or Delayed shipments that have an actual delivery date"),
    ("On-Time Deliveries", "CALCULATE(COUNTROWS(Shipments), Shipments[Is_On_Time] = 1)", INT, "1 Shipment", "Actual <= Expected"),
    ("Late Deliveries", "[Completed Deliveries] - [On-Time Deliveries]", INT, "1 Shipment", "Actual > Expected"),
    ("On-Time Delivery %", "DIVIDE([On-Time Deliveries], [Completed Deliveries])", PCT, "1 Shipment",
     "On-time deliveries / completed deliveries"),
    ("Shipment Delay %", "DIVIDE([Late Deliveries], [Completed Deliveries])", PCT, "1 Shipment",
     "Late deliveries / completed deliveries"),
    ("Avg Transit Days", "AVERAGE(Shipments[Transit_Days])", DEC1, "1 Shipment", "Actual delivery date - shipment date"),
    ("Avg Planned Transit Days", "AVERAGE(Shipments[Planned_Transit_Days])", DEC1, "1 Shipment", "Expected delivery date - shipment date"),
    ("Avg Delay Days (Late)", "CALCULATE(AVERAGE(Shipments[Delay_Days]), Shipments[Delay_Days] > 0)", DEC1, "1 Shipment",
     "Average days late, late deliveries only"),
    ("Closed Shipments", 'CALCULATE(COUNTROWS(Shipments), Shipments[Shipment_Status] IN {"Delivered", "Delayed", "Cancelled"})',
     INT, "1 Shipment", "Delivered + Delayed + Cancelled"),
    ("Delivery Success Rate", "DIVIDE([Completed Deliveries], [Closed Shipments])", PCT, "1 Shipment",
     "Completed deliveries / closed shipments"),
    ("Cancelled Shipments", 'CALCULATE(COUNTROWS(Shipments), Shipments[Shipment_Status] = "Cancelled")', INT, "1 Shipment", ""),
    ("Open Shipments", 'CALCULATE(COUNTROWS(Shipments), Shipments[Shipment_Status] IN {"Booked", "In Transit"})', INT, "1 Shipment", ""),
    ("Shipments LY", "CALCULATE([Total Shipments], SAMEPERIODLASTYEAR('Calendar'[Date]))", INT, "1 Shipment", "Same period last year"),
    ("Shipments YoY %", "DIVIDE([Total Shipments] - [Shipments LY], [Shipments LY])", PCT, "1 Shipment", ""),
    ("Total Weight (t)", "DIVIDE(SUM(Shipments[Shipment_Weight]), 1000)", INT, "1 Shipment", "Shipment weight in tonnes"),
    ("Carrier SLA Compliance %", "[On-Time Delivery %]", PCT, "2 Carrier", "On-time delivery % in carrier context"),
    ("Active Carriers", "DISTINCTCOUNT(Shipments[Carrier_ID])", INT, "2 Carrier", "Carriers with shipments"),
    ("Vessel Calls", "COUNTROWS(Voyages)", INT, "3 Port", "Voyages arriving at the port"),
    ("Delayed Vessel Calls", "CALCULATE(COUNTROWS(Voyages), Voyages[Is_Delayed] = 1)", INT, "3 Port", ""),
    ("Port Congestion Rate", "DIVIDE(COALESCE([Delayed Vessel Calls], 0), [Vessel Calls])", PCT, "3 Port",
     "Delayed vessel calls / all vessel calls"),
    ("Avg Voyage Days", "AVERAGE(Voyages[Transit_Days])", DEC1, "3 Port", "Arrival - departure"),
    ("Ports Served", "DISTINCTCOUNT(Voyages[Destination_Port_ID])", INT, "3 Port", ""),
    ("Avg Customs Clearance Days", "AVERAGE(Customs[Clearance_Days])", DEC1, "4 Customs", "Clearance date - shipment date"),
    ("Customs Held/Rejected %", 'DIVIDE(CALCULATE(COUNTROWS(Customs), Customs[Clearance_Status] IN {"Held", "Rejected"}), COUNTROWS(Customs))',
     PCT, "4 Customs", ""),
    ("Pending Clearances", 'CALCULATE(COUNTROWS(Customs), Customs[Clearance_Status] = "Pending")', INT, "4 Customs", ""),
    ("Total Containers", "COUNTROWS(Container)", INT, "5 Container & Warehouse", ""),
    ("Containers In Use", "CALCULATE(COUNTROWS(Container), Container[Is_In_Use] = 1)", INT, "5 Container & Warehouse",
     "Loaded or In Transit"),
    ("Container Utilization %", "DIVIDE(COALESCE([Containers In Use], 0), [Total Containers])", PCT, "5 Container & Warehouse",
     "Containers in use / all containers"),
    ("Warehouses", "COUNTROWS(Warehouse)", INT, "5 Container & Warehouse", ""),
    ("Total Storage Capacity", "SUM(Warehouse[Storage_Capacity])", INT, "5 Container & Warehouse", ""),
    ("Avg Storage Capacity", "AVERAGE(Warehouse[Storage_Capacity])", INT, "5 Container & Warehouse", ""),
    ("Total Logistics Cost", "SUM(Cost[Total_Logistics_Cost])", NUM, "6 Cost", ""),
    ("Transportation Cost", "SUM(Cost[Transportation_Cost])", NUM, "6 Cost", ""),
    ("Warehouse Cost", "SUM(Cost[Warehouse_Cost])", NUM, "6 Cost", ""),
    ("Customs Cost", "SUM(Cost[Customs_Cost])", NUM, "6 Cost", ""),
    ("Transport Cost per Shipment", "DIVIDE([Transportation Cost], [Total Shipments])", NUM, "6 Cost", ""),
    ("Avg Cost per Shipment", "DIVIDE([Total Logistics Cost], [Total Shipments])", NUM, "6 Cost", ""),
    ("Customs Cost Share %", "DIVIDE([Customs Cost], [Total Logistics Cost])", PCT, "6 Cost", ""),
    ("Cost per kg", "DIVIDE([Total Logistics Cost], SUM(Shipments[Shipment_Weight]))", "#,0.00", "6 Cost", ""),
]


def m_source(csv_file, cols, table):
    types = ", ".join(f'{{"{c}", {M_TYPE[t]}}}' for c, t in cols)
    lines = [
        "let",
        f'    Source = Csv.Document(File.Contents(DataFolder & "{csv_file}.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
        "    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
        f"    Kept = Table.SelectColumns(Promoted, {{{', '.join(chr(34) + c + chr(34) for c, _ in cols)}}}),",
        '    Nulls = Table.TransformColumns(Kept, {}, each if _ = "" then null else _),',
        f'    Typed = Table.TransformColumnTypes(Nulls, {{{types}}}, "en-US")',
    ]
    last = "Typed"
    if table == "Shipments":
        lines[-1] += ","
        lines.append('    Sorted = Table.AddColumn(Typed, "Delivery_Performance_Sort", each List.PositionOf('
                     '{"On Time", "Late 1-3 Days", "Late 4-7 Days", "Late 8+ Days", "Not Delivered"}, '
                     '[Delivery_Performance]), Int64.Type)')
        last = "Sorted"
    lines += ["in", f"    {last}"]
    return lines


def table_tmdl(name, csv_file, cols):
    out = [f"table {q(name)}", f"\tlineageTag: {lt('t', name)}"]
    if name == "Calendar":
        out.append("\tdataCategory: Time")
    out.append("")
    allcols = list(cols) + ([("Delivery_Performance_Sort", I)] if name == "Shipments" else [])
    for c, t in allcols:
        out.append(f"\tcolumn {q(c)}")
        out.append(f"\t\tdataType: {t}")
        if t == D:
            out.append("\t\tformatString: dd-mmm-yyyy")
        elif t == I:
            out.append("\t\tformatString: 0")
        elif t == F:
            out.append("\t\tformatString: #,0.00")
        if name == "Calendar" and c == "Date":
            out.append("\t\tisKey")
        if c in ("Delivery_Performance_Sort",) or (c.endswith("_ID") and name in ("Cost", "Customs", "Tracking")
                                                    and c == "Shipment_ID"):
            out.append("\t\tisHidden")
        out.append(f"\t\tlineageTag: {lt('c', name, c)}")
        summ = "sum" if t in (I, F) and c not in NO_SUM else "none"
        out.append(f"\t\tsummarizeBy: {summ}")
        out.append(f"\t\tsourceColumn: {c}")
        if (name, c) in SORT_BY:
            out.append(f"\t\tsortByColumn: {SORT_BY[(name, c)]}")
        out.append("")
        out.append("\t\tannotation SummarizationSetBy = Automatic")
        out.append("")
    out.append(f"\tpartition {q(name)} = m")
    out.append("\t\tmode: import")
    out.append("\t\tsource =")
    out += ["\t\t\t\t" + l for l in m_source(csv_file, cols, name)]
    out += ["", "\tannotation PBI_ResultType = Table", ""]
    return "\n".join(out)


def measures_tmdl():
    out = ["table _Measures", f"\tlineageTag: {lt('t', '_Measures')}", ""]
    for name, dax, fmt, folder, desc in MEASURES:
        if desc:
            out.append(f"\t/// {desc}")
        out.append(f"\tmeasure {q(name)} = {dax}")
        out.append(f"\t\tformatString: {fmt}")
        out.append(f"\t\tdisplayFolder: {folder}")
        out.append(f"\t\tlineageTag: {lt('m', name)}")
        out.append("")
    out += ["\tcolumn Dummy", "\t\tdataType: int64", "\t\tisHidden", "\t\tformatString: 0",
            f"\t\tlineageTag: {lt('c', '_Measures', 'Dummy')}", "\t\tsummarizeBy: none", "\t\tsourceColumn: Dummy", "",
            "\tpartition _Measures = m", "\t\tmode: import", "\t\tsource =",
            "\t\t\t\tlet", "\t\t\t\t    Source = #table(type table [Dummy = Int64.Type], {{1}})", "\t\t\t\tin",
            "\t\t\t\t    Source", "", "\tannotation PBI_ResultType = Table", ""]
    return "\n".join(out)


def build_model(sm: Path, csv_dir: str):
    d = sm / "definition"
    (d / "tables").mkdir(parents=True, exist_ok=True)
    order = ["_Measures"] + list(TABLES)
    (d / "model.tmdl").write_text("\n".join([
        "model Model", "\tculture: en-IN", "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tsourceQueryCulture: en-IN", "\tvalueFilterBehavior: independent", "\tdataAccessOptions",
        "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "",
        "annotation __PBI_TimeIntelligenceEnabled = 0", "",
        f"annotation PBI_QueryOrder = {json.dumps(['DataFolder'] + order)}", "",
        'annotation PBI_ProTooling = ["DevMode"]', ""] +
        [f"ref table {q(t)}" for t in order] + ["", "ref cultureInfo en-IN", ""]), encoding="utf-8")
    folder = csv_dir.rstrip("\\/") + "\\"
    (d / "expressions.tmdl").write_text("\n".join([
        f'expression DataFolder = "{folder}" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]',
        f"\tlineageTag: {lt('e', 'DataFolder')}", "",
        "\tannotation PBI_ResultType = Text", ""]), encoding="utf-8")
    (d / "tables" / "_Measures.tmdl").write_text(measures_tmdl(), encoding="utf-8")
    for name, (csv_file, cols) in TABLES.items():
        (d / "tables" / f"{name}.tmdl").write_text(table_tmdl(name, csv_file, cols), encoding="utf-8")
    rel = []
    for ft, fc, tt, tc in RELATIONSHIPS:
        rel += [f"relationship {lt('r', ft, fc, tt)}", f"\tfromColumn: {q(ft)}.{q(fc)}",
                f"\ttoColumn: {q(tt)}.{q(tc)}", ""]
    (d / "relationships.tmdl").write_text("\n".join(rel), encoding="utf-8")
    # model diagram: dimensions around the two fact tables
    pos = {"_Measures": (20, 20), "Calendar": (300, 20), "Carrier": (600, 20), "Customer": (900, 20),
           "Origin Port": (20, 300), "Shipments": (320, 300), "Voyages": (700, 300), "Destination Port": (1000, 300),
           "Container": (20, 620), "Cost": (300, 620), "Customs": (560, 620), "Tracking": (820, 620),
           "Vessel": (1080, 620), "Warehouse": (1300, 20)}
    nodes = [{"location": {"x": x, "y": y}, "nodeIndex": t, "nodeLineageTag": lt("t", t),
              "size": {"height": 260 if t in ("Shipments", "Voyages") else 180, "width": 234}, "zIndex": i}
             for i, (t, (x, y)) in enumerate(pos.items())]
    (sm / "diagramLayout.json").write_text(json.dumps({
        "version": "1.1.0", "diagrams": [{"ordinal": 0, "scrollPosition": {"x": 0, "y": 0}, "nodes": nodes,
                                          "name": "All tables", "zoomValue": 80, "pinKeyFieldsToTop": False,
                                          "showExtraHeaderInfo": False, "hideKeyFieldsWhenCollapsed": False,
                                          "tablesLocked": False}],
        "selectedDiagram": "All tables", "defaultDiagram": "All tables"}, indent=2), encoding="utf-8")


# ---------------------------------------------------------------- report
VIS_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.13.0/schema.json"
PAGE_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json"
W, H, M, G = 1280, 720, 16, 12      # page size, margin, gutter


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def meas(n):
    return ({"Measure": {"Expression": {"SourceRef": {"Entity": "_Measures"}}, "Property": n}},
            f"_Measures.{n}", n)


def col(t, c):
    return ({"Column": {"Expression": {"SourceRef": {"Entity": t}}, "Property": c}}, f"{t}.{c}", c)


def proj(f, label=None):
    field, qref, native = f
    p = {"field": field, "queryRef": qref, "nativeQueryRef": native}
    if label:
        p["displayName"] = label
    return p


class Page:
    def __init__(self, key, title, subtitle, folder=None):
        self.key, self.title, self.subtitle = key, title, subtitle
        self.name = folder or hid("page", key)
        self.visuals, self.z, self.deferred = [], 0, []

    def add(self, key, vtype, x, y, w, h, roles=None, title=None, objects=None, sort=None,
            container=None, extra=None):
        v = {"visualType": vtype}
        if roles:
            v["query"] = {"queryState": {r: {"projections": [proj(*f) if len(f) == 2 else proj(f)
                                                             for f in fs]} for r, fs in roles.items()}}
            if sort:
                v["query"]["sortDefinition"] = {"sort": [{"field": sort[0][0], "direction": sort[1]}],
                                                "isDefaultSort": True}
        if objects:
            v["objects"] = objects
        vco = dict(container or {})
        if title:
            vco["title"] = [{"properties": {"show": lit("true"), "text": lit(f"'{title}'")}}]
        if vco:
            v["visualContainerObjects"] = vco
        if extra:
            v.update(extra)
        v["drillFilterOtherVisuals"] = True
        self.visuals.append({"$schema": VIS_SCHEMA, "name": hid("vis", self.key, key),
                             "position": {"x": x, "y": y, "z": self.z * 1000, "height": h, "width": w,
                                          "tabOrder": self.z * 1000}, "visual": v})
        self.z += 1

    # ---- building blocks
    def header(self, slicers):
        self.add("title", "textbox", M, 4, 580, 68, objects={"general": [{"properties": {"paragraphs": [
            {"textRuns": [{"value": self.title, "textStyle": {"fontWeight": "bold", "fontSize": "18pt",
                                                                "color": "#0E3D7E"}}]},
            {"textRuns": [{"value": self.subtitle, "textStyle": {"fontSize": "9pt", "color": "#666666"}}]}]}}]})
        sw = 150
        for i, (label, f, sync) in enumerate(slicers):
            x = W - M - (len(slicers) - i) * (sw + G) + G
            extra = {"syncGroup": {"groupName": sync, "fieldChanges": True, "filterChanges": True}} if sync else None
            args = (f"slicer_{i}", "slicer", x, 10, sw, 56)
            kw = dict(roles={"Values": [f]}, extra=extra,
                      objects={"data": [{"properties": {"mode": lit("'Dropdown'")}}],
                               "header": [{"properties": {"text": lit(f"'{label}'")}}]})
            if sync == "Month":          # added last so existing visuals keep their layer order
                self.deferred.append((args, kw))
            else:
                self.add(*args, **kw)

    def cards(self, measures, y=76, h=92):
        n = len(measures)
        w = (W - 2 * M - (n - 1) * G) / n
        for i, mname in enumerate(measures):
            obj = {"labels": [{"properties": {"labelPrecision": lit("2L")}}]} if mname in PRECISE else None
            self.add(f"card_{i}", "card", round(M + i * (w + G)), y, round(w), h, roles={"Values": [meas(mname)]},
                     objects=obj)

    def write(self, pages_dir: Path):
        for args, kw in self.deferred:
            self.add(*args, **kw)
        self.deferred = []
        pd_ = pages_dir / self.name
        (pd_ / "visuals").mkdir(parents=True, exist_ok=True)
        (pd_ / "page.json").write_text(json.dumps({
            "$schema": PAGE_SCHEMA, "name": self.name, "displayName": self.title,
            "displayOption": "FitToPage", "height": H, "width": W}, indent=2), encoding="utf-8")
        for v in self.visuals:
            vd = pd_ / "visuals" / v["name"]
            vd.mkdir(parents=True, exist_ok=True)
            (vd / "visual.json").write_text(json.dumps(v, indent=2, ensure_ascii=False), encoding="utf-8")


PRECISE = {"Total Logistics Cost", "Transportation Cost", "Warehouse Cost", "Customs Cost",
           "Total Storage Capacity", "Transport Cost per Shipment", "Avg Cost per Shipment"}
TABLE_OBJ = {"columnHeaders": [{"properties": {"wordWrap": lit("true")}}]}
GLOBAL_SLICERS = [("Year", col("Calendar", "Year"), "Year"),
                  ("Month", col("Calendar", "Month"), "Month"),
                  ("Carrier Type", col("Carrier", "Carrier_Type"), "CarrierType"),
                  ("Destination Region", col("Destination Port", "Region"), "DestRegion")]
LABELS_ON = {"labels": [{"properties": {"show": lit("true")}}]}
DESC, ASC = "Descending", "Ascending"
Y1, Y2 = 180, 450                        # chart row tops
H1, H2 = 258, 254                        # chart row heights
HALF = (W - 2 * M - G) // 2
THIRD = (W - 2 * M - 2 * G) // 3
TWO3 = THIRD * 2 + G
FULLH = H - Y1 - M


def pages():
    ps = []
    # 1 Executive Overview
    p = Page("exec", "Executive Overview", "OceanLink Global Logistics — headline KPIs across shipments, ports, carriers and cost", FIRST_PAGE)
    p.header(GLOBAL_SLICERS)
    p.cards(["Total Shipments", "On-Time Delivery %", "Avg Transit Days", "Total Logistics Cost",
             "Delivery Success Rate", "Avg Customs Clearance Days"])
    p.add("ship_trend", "lineChart", M, Y1, HALF, H1, {"Category": [col("Calendar", "Month_Start")],
          "Y": [meas("Total Shipments")]}, "Shipments by month", sort=(col("Calendar", "Month_Start"), ASC))
    p.add("otd_trend", "lineChart", M + HALF + G, Y1, HALF, H1, {"Category": [col("Calendar", "Month_Start")],
          "Y": [meas("On-Time Delivery %")]}, "On-time delivery % by month", sort=(col("Calendar", "Month_Start"), ASC))
    p.add("status", "clusteredBarChart", M, Y2, THIRD, H2, {"Category": [col("Shipments", "Shipment_Status")],
          "Y": [meas("Total Shipments")]}, "Shipments by status", LABELS_ON, sort=(meas("Total Shipments"), DESC))
    p.add("perf", "clusteredColumnChart", M + THIRD + G, Y2, THIRD, H2,
          {"Category": [col("Shipments", "Delivery_Performance")], "Y": [meas("Completed Deliveries")]},
          "Delivery performance (completed deliveries)", LABELS_ON, sort=(col("Shipments", "Delivery_Performance"), ASC))
    p.add("cost_type", "clusteredBarChart", M + 2 * (THIRD + G), Y2, THIRD, H2,
          {"Category": [col("Destination Port", "Region")], "Y": [meas("Total Logistics Cost")]},
          "Logistics cost by destination region", LABELS_ON, sort=(meas("Total Logistics Cost"), DESC))
    ps.append(p)

    # 2 Shipment Performance
    p = Page("ship", "Shipment Performance", "Delivery reliability, transit time and route performance")
    p.header(GLOBAL_SLICERS)
    p.cards(["Total Shipments", "Completed Deliveries", "On-Time Delivery %", "Shipment Delay %",
             "Avg Transit Days", "Avg Delay Days (Late)"])
    p.add("perf", "clusteredColumnChart", M, Y1, THIRD, H1,
          {"Category": [col("Shipments", "Delivery_Performance")], "Y": [meas("Completed Deliveries")]},
          "Delay severity", LABELS_ON, sort=(col("Shipments", "Delivery_Performance"), ASC))
    p.add("transit", "lineChart", M + THIRD + G, Y1, TWO3, H1, {"Category": [col("Calendar", "Month_Start")],
          "Y": [meas("Avg Transit Days"), meas("Avg Planned Transit Days")]},
          "Actual vs planned transit days by month", sort=(col("Calendar", "Month_Start"), ASC))
    p.add("routes", "tableEx", M, Y2, TWO3, H2, {"Values": [
        (col("Shipments", "Route"), "Route"), (meas("Total Shipments"), "Shipments"),
        (meas("On-Time Delivery %"), "On-Time %"), (meas("Avg Transit Days"), "Avg Transit (days)"),
        (meas("Avg Delay Days (Late)"), "Avg Delay, late (days)"), (meas("Avg Cost per Shipment"), "Avg Cost / Shipment")]},
          "Route performance", TABLE_OBJ, sort=(meas("Total Shipments"), DESC))
    p.add("cust", "clusteredBarChart", M + TWO3 + G, Y2, THIRD, H2,
          {"Category": [col("Customer", "Customer_Type")], "Y": [meas("On-Time Delivery %")]},
          "On-time delivery % by customer type", LABELS_ON, sort=(meas("On-Time Delivery %"), DESC))
    ps.append(p)

    # 3 Port Operations
    p = Page("port", "Port Operations", "Vessel calls and congestion by arrival port (congestion = delayed vessel calls ÷ all calls)")
    p.header(GLOBAL_SLICERS)
    p.cards(["Vessel Calls", "Delayed Vessel Calls", "Port Congestion Rate", "Avg Voyage Days",
             "Ports Served", "Customs Held/Rejected %"])
    p.add("cong", "clusteredBarChart", M, Y1, HALF, FULLH,
          {"Category": [col("Destination Port", "Port_Name")], "Y": [meas("Port Congestion Rate")]},
          "Port congestion rate by arrival port", LABELS_ON, sort=(meas("Port Congestion Rate"), DESC))
    p.add("vstatus", "clusteredColumnChart", M + HALF + G, Y1, HALF, H1,
          {"Category": [col("Voyages", "Vessel_Status")], "Y": [meas("Vessel Calls")]},
          "Vessel calls by status", LABELS_ON, sort=(meas("Vessel Calls"), DESC))
    p.add("ports", "tableEx", M + HALF + G, Y2, HALF, H2, {"Values": [
        (col("Destination Port", "Port_Name"), "Port"), (col("Destination Port", "Country"), "Country"),
        (meas("Vessel Calls"), "Calls"), (meas("Delayed Vessel Calls"), "Delayed"),
        (meas("Port Congestion Rate"), "Congestion %"), (meas("Avg Customs Clearance Days"), "Clearance (days)")]},
          "Port scorecard", TABLE_OBJ, sort=(meas("Vessel Calls"), DESC))
    ps.append(p)

    # 4 Warehouse Performance
    p = Page("wh", "Warehouse Performance",
             "Storage capacity by type and location · container utilization (warehouse utilization % needs throughput data not in source)")
    p.header([("Warehouse Type", col("Warehouse", "Warehouse_Type"), None),
              ("Warehouse Country", col("Warehouse", "Country"), None)])
    p.cards(["Warehouses", "Total Storage Capacity", "Avg Storage Capacity", "Total Containers",
             "Containers In Use", "Container Utilization %"])
    p.add("cap_country", "clusteredBarChart", M, Y1, HALF, H1,
          {"Category": [col("Warehouse", "Country")], "Y": [meas("Total Storage Capacity")]},
          "Storage capacity by country", LABELS_ON, sort=(meas("Total Storage Capacity"), DESC))
    p.add("cap_type", "clusteredBarChart", M + HALF + G, Y1, HALF, H1,
          {"Category": [col("Warehouse", "Warehouse_Type")], "Y": [meas("Total Storage Capacity")]},
          "Storage capacity by warehouse type", LABELS_ON, sort=(meas("Total Storage Capacity"), DESC))
    p.add("wh_list", "tableEx", M, Y2, HALF, H2, {"Values": [
        (col("Warehouse", "Warehouse_Name"), "Warehouse"), (col("Warehouse", "Warehouse_Type"), "Type"),
        (col("Warehouse", "City"), "City"), (col("Warehouse", "Country"), "Country"),
        (meas("Total Storage Capacity"), "Capacity")]},
          "Warehouse list", TABLE_OBJ, sort=(meas("Total Storage Capacity"), DESC))
    p.add("cont_util", "clusteredBarChart", M + HALF + G, Y2, HALF, H2,
          {"Category": [col("Container", "Container_Type")], "Y": [meas("Container Utilization %")]},
          "Container utilization % by type", LABELS_ON, sort=(meas("Container Utilization %"), DESC))
    ps.append(p)

    # 5 Carrier Performance
    p = Page("carrier", "Carrier Performance", "SLA compliance (= on-time delivery %), delays and transport cost by carrier")
    p.header(GLOBAL_SLICERS)
    p.cards(["Active Carriers", "Carrier SLA Compliance %", "Avg Delay Days (Late)", "Transport Cost per Shipment",
             "Total Shipments", "Vessel Calls"])
    p.add("sla", "clusteredBarChart", M, Y1, HALF, FULLH,
          {"Category": [col("Carrier", "Carrier_Name")], "Y": [meas("Carrier SLA Compliance %")]},
          "SLA compliance by carrier", LABELS_ON, sort=(meas("Carrier SLA Compliance %"), DESC))
    p.add("sla_type", "clusteredColumnChart", M + HALF + G, Y1, HALF, H1,
          {"Category": [col("Carrier", "Service_Status")], "Y": [meas("Carrier SLA Compliance %")]},
          "SLA compliance by carrier service status", LABELS_ON, sort=(meas("Carrier SLA Compliance %"), DESC))
    p.add("scorecard", "tableEx", M + HALF + G, Y2, HALF, H2, {"Values": [
        (col("Carrier", "Carrier_Name"), "Carrier"), (col("Carrier", "Carrier_Type"), "Type"),
        (meas("Total Shipments"), "Shipments"), (meas("Carrier SLA Compliance %"), "SLA %"),
        (meas("Avg Delay Days (Late)"), "Avg Delay (days)"), (meas("Transport Cost per Shipment"), "Transport Cost / Shipment")]},
          "Carrier scorecard", TABLE_OBJ, sort=(meas("Total Shipments"), DESC))
    ps.append(p)

    # 6 Cost Analysis
    p = Page("cost", "Cost Analysis", "Logistics cost structure, trend and cost drivers")
    p.header(GLOBAL_SLICERS)
    p.cards(["Total Logistics Cost", "Transportation Cost", "Warehouse Cost", "Customs Cost",
             "Avg Cost per Shipment", "Customs Cost Share %"])
    p.add("trend", "columnChart", M, Y1, TWO3, H1, {"Category": [col("Calendar", "Month_Start")],
          "Y": [meas("Transportation Cost"), meas("Warehouse Cost"), meas("Customs Cost")]},
          "Monthly logistics cost by component", sort=(col("Calendar", "Month_Start"), ASC))
    p.add("mix", "donutChart", M + TWO3 + G, Y1, THIRD, H1,
          {"Y": [meas("Transportation Cost"), meas("Warehouse Cost"), meas("Customs Cost")]}, "Cost mix",
          {"centerValue": [{"properties": {"show": lit("false")}}],
           "labels": [{"properties": {"labelStyle": lit("'Category, percent of total'")}}]})
    p.add("cpk", "clusteredBarChart", M, Y2, THIRD, H2,
          {"Category": [col("Container", "Container_Type")], "Y": [meas("Cost per kg")]},
          "Cost per kg by container type", LABELS_ON, sort=(meas("Cost per kg"), DESC))
    p.add("ctype", "clusteredBarChart", M + THIRD + G, Y2, THIRD, H2,
          {"Category": [col("Carrier", "Carrier_Type")], "Y": [meas("Avg Cost per Shipment")]},
          "Avg cost per shipment by carrier type", LABELS_ON, sort=(meas("Avg Cost per Shipment"), DESC))
    p.add("cust", "tableEx", M + 2 * (THIRD + G), Y2, THIRD, H2, {"Values": [
        (col("Customer", "Customer_Name"), "Customer"), (meas("Total Shipments"), "Shipments"),
        (meas("Total Logistics Cost"), "Total Cost")]},
          "Top customers by logistics spend", TABLE_OBJ, sort=(meas("Total Logistics Cost"), DESC))
    ps.append(p)
    return ps


THEME = {
    "name": "OceanLink",
    "dataColors": ["#257DE0", "#F47230", "#00B894", "#F2A600", "#EE7FAC", "#008A17", "#6A4CE2", "#EC4647"],
    "foreground": "#191919", "foregroundNeutralSecondary": "#666666", "background": "#FFFFFF",
    "backgroundLight": "#F4F6F9", "tableAccent": "#257DE0",
    "good": "#0AAC23", "neutral": "#FBB315", "bad": "#DC3C3D",
    "textClasses": {
        "title": {"fontFace": "Segoe UI Semibold", "fontSize": 11, "color": "#191919"},
        "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 24, "color": "#0E3D7E"},
        "label": {"fontFace": "Segoe UI", "fontSize": 9, "color": "#666666"}},
    "visualStyles": {
        "page": {"*": {"background": [{"color": {"solid": {"color": "#F4F6F9"}}, "transparency": 0}]}},
        "*": {"*": {
            "background": [{"show": True, "color": {"solid": {"color": "#FFFFFF"}}, "transparency": 0}],
            "border": [{"show": True, "color": {"solid": {"color": "#E3E7ED"}}, "radius": 8}],
            "dropShadow": [{"show": False}],
            "subTitle": [{"show": False}],
            "padding": [{"top": 8, "bottom": 8, "left": 10, "right": 10}],
            "title": [{"show": True, "fontColor": {"solid": {"color": "#191919"}}, "fontSize": 11, "bold": True}],
            "categoryAxis": [{"gridlineShow": False, "labelColor": {"solid": {"color": "#666666"}}}],
            "valueAxis": [{"gridlineColor": {"solid": {"color": "#E7E7E7"}}, "labelColor": {"solid": {"color": "#666666"}}}]}},
        "textbox": {"*": {"background": [{"show": False}], "border": [{"show": False}], "title": [{"show": False}]}},
        "slicer": {"*": {"title": [{"show": False}]}},
        "card": {"*": {"labels": [{"color": {"solid": {"color": "#0E3D7E"}}, "fontSize": 22}],
                       "categoryLabels": [{"show": True, "color": {"solid": {"color": "#666666"}}, "fontSize": 10}],
                       "title": [{"show": False}]}},
        "lineChart": {"*": {"lineStyles": [{"strokeWidth": 2}]}},
        "tableEx": {"*": {"grid": [{"rowPadding": 2}]}},
    },
}


def build_report(rp: Path):
    d = rp / "definition"
    pages_dir = d / "pages"
    ps = pages()
    for p in ps:
        p.write(pages_dir)
    (pages_dir / "pages.json").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.1.0/schema.json",
        "pageOrder": [p.name for p in ps], "activePageName": ps[0].name}, indent=2), encoding="utf-8")
    report = json.loads((d / "report.json").read_text(encoding="utf-8")) if (d / "report.json").exists() else None
    if report is None:
        raise SystemExit("report.json from Desktop not found - save a blank PBIP from Power BI Desktop first")
    ver = report["themeCollection"]["baseTheme"]["reportVersionAtImport"]
    report["themeCollection"]["customTheme"] = {"name": "OceanLink.json", "reportVersionAtImport": ver,
                                               "type": "RegisteredResources"}
    report["resourcePackages"] = [r for r in report["resourcePackages"] if r["type"] != "RegisteredResources"]
    report["resourcePackages"].append({"name": "RegisteredResources", "type": "RegisteredResources",
                                       "items": [{"name": "OceanLink.json", "path": "OceanLink.json",
                                                  "type": "CustomTheme"}]})
    (d / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    reg = rp / "StaticResources" / "RegisteredResources"
    reg.mkdir(parents=True, exist_ok=True)
    (reg / "OceanLink.json").write_text(json.dumps(THEME, indent=2), encoding="utf-8")
    return ps


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True, help="Cleaned_Data\\csv folder path as seen by Power BI Desktop")
    ap.add_argument("--pbip", required=True, type=Path, help="folder that holds OceanLink_Logistics.pbip")
    a = ap.parse_args()
    build_model(a.pbip / f"{PROJ}.SemanticModel", a.csv)
    ps = build_report(a.pbip / f"{PROJ}.Report")
    print(f"Model: {len(TABLES) + 1} tables, {len(RELATIONSHIPS)} relationships, {len(MEASURES)} measures")
    print(f"Report: {len(ps)} pages, {sum(len(p.visuals) for p in ps)} visuals")
