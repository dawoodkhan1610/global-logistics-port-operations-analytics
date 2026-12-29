# OceanLink Global Logistics & Port Operations Analytics — Logic & Definitions

This document records the data sources, data-quality findings, cleaning rules, derived columns, KPI definitions, Power BI model, DAX measures, and report pages. The original Downloads folder was left untouched. In this public copy, customer names are pseudonymized and customer/carrier contact fields are marked `REDACTED`.

## Public data treatment

The source folder was not changed. In this public copy, customer names are replaced with stable pseudonyms, and customer/carrier contact fields are replaced with `REDACTED`. The PBIX binaries and ZIP bundles are omitted because they embed the original records. The text-based Power BI report/model definitions, SQL, scripts, reports, documentation, and redacted source/cleaned workbooks remain.

## 1. Folder layout

| Folder / file | Contents |
|---|---|
| `*.xlsx` (project root) | Raw source data — read only |
| `Scripts/01_eda.py` | Exploratory data analysis on raw data → `Reports/EDA_Report.xlsx` |
| `Scripts/02_data_cleaning.py` | Validation + cleaning → `Cleaned_Data/` and `Reports/Data_Quality_Report.xlsx` |
| `Scripts/03_build_powerbi_project.py` | Generates the Power BI model (TMDL) and report pages (PBIR) |
| `Scripts/common.py` | Shared table list, keys, foreign keys, profiling helper |
| `Cleaned_Data/*.xlsx`, `Cleaned_Data/csv/*.csv` | Cleaned tables (Excel deliverable; CSV used by SQL and Power BI) |
| `Reports/` | `EDA_Report.xlsx`, `Data_Quality_Report.xlsx` |
| `SQL/01–06` | SQL Server: schema, load, validation, KPIs, analysis, dashboard views |
| `PowerBI/OceanLink_Logistics.Report/` + `PowerBI/OceanLink_Logistics.SemanticModel/` | Text-based report and semantic model definitions; local state and PBIX binaries are excluded |

## 2. Run order

```bash
pip install pandas openpyxl numpy
cd Scripts
python 01_eda.py           --raw ".." --out "../Reports"
python 02_data_cleaning.py --raw ".." --out ".."
# optional – regenerate the Power BI project from code
python 03_build_powerbi_project.py --csv "<full path>\Cleaned_Data\csv" --pbip "../PowerBI"
```
SQL Server (SSMS), in order: `01_create_schema.sql` → `02_load_data.sql` (set `@path` first) → `03_data_validation.sql` → `04_kpi_queries.sql` → `05_analytical_queries.sql` → `06_dashboard_views.sql`.

Power BI: this public copy keeps the text-based report and semantic model definitions under `PowerBI/`. PBIX binaries and ZIP bundles are omitted because they embed the original contact records. The `DataFolder` parameter points to `Cleaned_Data/csv`; change it to the local path before refreshing or rebuilding a report.

## 3. Source data vs BRD

| BRD / dictionary says | Actual data | Treatment |
|---|---|---|
| Shipment_Details: Planned_Delivery_Date | Column is `Expected_Delivery_Date` | Used as the planned/expected date |
| Shipment_Details: 10 columns | Also has `Vessel_ID`, `Shipment_Weight` | Kept; Vessel_ID links to vessels, weight used for cost per kg |
| Vessel_Schedule: planned & actual departure/arrival | Only `Departure_Date`, `Arrival_Date`, `Vessel_Status` | Delay taken from `Vessel_Status = Delayed` |
| Vessel_ID unique | Vessel_ID repeats once per voyage (140 vessels, 5,000 voyages) | Added surrogate `Voyage_ID`; built `Dim_Vessel` |
| Port_Master covers all ports | 19 port codes used in data are missing; 19 master ports unused | Missing codes added (see R16) |
| Warehouse_Master linked to operations | No table references Warehouse_ID | Warehouse shown as capacity only; utilization % not computable |
| Customs_Fee and Customs_Cost | Same value for 99.4% of shipments | Cost_Analysis is the single cost source (avoids double counting) |

## 4. Data-quality findings and cleaning rules

All rules live in `Scripts/02_data_cleaning.py`; each run writes the counts to `Reports/Data_Quality_Report.xlsx` → `Issue_Log`. Repaired rows carry a `DQ_Flag` value.

| Rule | Logic | Rows affected |
|---|---|---|
| R01 | Trim leading/trailing spaces and collapse repeated spaces in every text column. | 0 |
| R02 | Drop exact duplicate shipment rows. | 47 |
| R03 | Standardise Shipment_Status case: `BOOKED`→Booked, `In transit`→In Transit, `DELIVERED`/`delivered`→Delivered. Allowed values: Booked, In Transit, Delivered, Delayed, Cancelled. | 64 |
| R04 | Missing Shipment_Status filled from the latest Delivery_Tracking event (Picked Up / In Transit → In Transit, Booking Confirmed → Booked). Flag `STATUS_FROM_TRACKING`. | 18 |
| R05 | Impossible Shipment_Date values (`32/01/2024`, `2025-13-15`, `31/02/2025`) replaced with the first tracking event date (it equals Shipment_Date for 99.9% of valid rows); fallback Expected_Delivery_Date − median lead time (19 days). Flag `SHIPDATE_IMPUTED`. | 21 |
| R06 | Missing Shipment_Weight imputed with the median weight of the same Container_Type. Flag `WEIGHT_IMPUTED`. | 72 |
| R07 | Status Delivered but no Actual_Delivery_Date → filled from the tracking ‘Delivered’ event date. Flag `ACTUAL_DATE_FROM_TRACKING`. | 5 |
| R08 | Booked/In Transit shipments that have an Actual_Delivery_Date are kept but flagged `OPEN_STATUS_HAS_DELIVERY_DATE`; they are excluded from delivery KPIs because only Delivered/Delayed count as completed. | 34 |
| R09 | Cost_Analysis and Customs_Clearance: one record per shipment. For the 47 duplicated shipments the original record (lowest ID) is kept and the re-appended copy (IDs ≥ …1020000) dropped. | 94 |
| R10 | Missing Customs_Fee set to 0 (Customs_Cost is 0 for the same shipments). Flag `FEE_MISSING_SET_0`. | 41 |
| R11 | Customs ‘Cleared’ with no Clearance_Date flagged `CLEARED_NO_DATE`; clearance dates before the shipment date would be flagged `CLEARANCE_BEFORE_SHIPMENT`. Both excluded from clearance time. | 2 |
| R12 | Delivery_Tracking: drop duplicate events (same shipment, location, status and date). | 87 |
| R13 | Vessel_Schedule: add `Voyage_ID` (VOY000001…) as the primary key; dates typed. | 5000 |
| R14 | Referential-integrity check of every foreign key on the cleaned data (all 0 orphans after R16). | 0 orphans |
| R15 | Negative-value checks on cost, fee, weight, capacity (none found); Total_Logistics_Cost recomputed if it ≠ sum of components (none found). | 0 |
| R16 | Port codes used by shipments/voyages but missing from Port_Master are added with their UN/LOCODE port name and country, `Port_Source = 'Added (not in source master)'`. `Region` column added to all ports. | 19 |

Ports added under R16: AUSYD Sydney, CNQDG Qingdao, CNXMN Xiamen, COCTG Cartagena, EGALY Alexandria, ESVLC Valencia, IDJKT Tanjung Priok (Jakarta), JPTYO Tokyo, JPYOK Yokohama, KRINC Incheon, MXVER Veracruz, MYTPP Tanjung Pelepas, PHMNL Manila, QADOH Hamad Port (Doha), SADMM Dammam, TWKHH Kaohsiung, USHOU Houston, USSAV Savannah, VNHCM Ho Chi Minh City.

Regions: East Asia (China, South Korea, Hong Kong SAR, Japan, Taiwan); Southeast Asia (Singapore, Malaysia, Thailand, Vietnam, Indonesia, Philippines); South Asia (India); Middle East (UAE, Saudi Arabia, Oman, Qatar); Europe (Netherlands, Belgium, Germany, France, Spain, Italy, Greece, UK); North America (US, Canada, Mexico); Latin America (Brazil, Chile, Panama, Colombia); Africa (South Africa, Egypt); Oceania (Australia, New Zealand).

Warehouse City/Country split from `Warehouse_Location` ("City, Country"); city-states (Singapore, Hong Kong) use the city as country.

### Row reconciliation

| Table | Raw rows | Clean rows | Removed | Flagged |
|---|---|---|---|---|
| Shipment_Details | 20,047 | 20,000 | 47 | 141 |
| Container_Master | 500 | 500 | 0 | 0 |
| Port_Master | 40 | 59 | -19 | 0 |
| Vessel_Schedule | 5,000 | 5,000 | 0 | 0 |
| Warehouse_Master | 50 | 50 | 0 | 0 |
| Carrier_Master | 40 | 40 | 0 | 0 |
| Customer_Master | 552 | 552 | 0 | 0 |
| Customs_Clearance | 20,047 | 20,000 | 47 | 43 |
| Delivery_Tracking | 60,141 | 60,054 | 87 | 0 |
| Cost_Analysis | 20,047 | 20,000 | 47 | 0 |
| Dim_Vessel |  | 140 |  | 0 |
| Dim_Date |  | 1,461 |  | 0 |

## 5. Derived columns (added by the cleaning script)

| Table | Column | Logic |
|---|---|---|
| Shipment_Details | Route | `Origin_Port_ID → Destination_Port_ID` |
| Shipment_Details | Planned_Transit_Days | Expected_Delivery_Date − Shipment_Date |
| Shipment_Details | Is_Completed_Delivery | 1 if status is Delivered or Delayed **and** Actual_Delivery_Date exists, else 0 |
| Shipment_Details | Transit_Days | Actual_Delivery_Date − Shipment_Date (completed only) |
| Shipment_Details | Delay_Days | Actual_Delivery_Date − Expected_Delivery_Date (completed only; ≤0 = early/on time) |
| Shipment_Details | Is_On_Time | 1 if Actual ≤ Expected, 0 if later (completed only, blank otherwise) |
| Shipment_Details | Delivery_Performance | Not Delivered / On Time (Delay ≤ 0) / Late 1-3 Days / Late 4-7 Days / Late 8+ Days |
| Shipment_Details | Latest_Tracking_Status, Latest_Tracking_Location | Last tracking event for the shipment |
| Customs_Clearance | Clearance_Days | Clearance_Date − Shipment_Date |
| Vessel_Schedule | Voyage_ID | Surrogate key |
| Vessel_Schedule | Transit_Days | Arrival_Date − Departure_Date |
| Vessel_Schedule | Is_Delayed | 1 if Vessel_Status = Delayed |
| Container_Master | Container_Size | 20 FT / 40 FT from Container_Type |
| Container_Master | Is_In_Use | 1 if Container_Status is Loaded or In Transit |
| Delivery_Tracking | Event_Seq, Is_Latest_Event, Location_Type | Event order per shipment, last-event flag, Port vs Hub |
| Dim_Vessel | — | One row per vessel (name, carrier, voyage count) |
| Dim_Date | — | Continuous calendar 2023-01-01 → 2026-12-31 with Year, Quarter, Month, Year_Month, Month_Start, Week, Weekday |

## 6. Business KPI definitions (identical in Python, SQL and DAX)

| BRD KPI | Definition | Baseline (all data) |
|---|---|---|
| Total Shipments | Count of unique shipments | 20,000 |
| On-Time Delivery % | Completed deliveries with Actual ≤ Expected ÷ completed deliveries. *Completed* = status Delivered or Delayed with an actual delivery date; Cancelled, Booked and In Transit are excluded | 36.61% |
| Shipment Delay % | Completed deliveries with Actual > Expected ÷ completed deliveries (= 100% − On-Time %) | 63.39% |
| Average Transit Time | Average of (Actual delivery − Shipment date) in days, completed deliveries | 21.13 days |
| Port Congestion Rate | Vessel calls with Vessel_Status = Delayed ÷ all vessel calls; by port = arrival (destination) port | 5.78% |
| Warehouse Utilization % | **Not computable** – the source has no warehouse inventory/throughput. Dashboard shows storage capacity by type and location instead | — |
| Container Utilization % | Containers with status Loaded or In Transit ÷ all containers | 48.40% |
| Carrier SLA Compliance % | On-Time Delivery % evaluated per carrier (no contractual SLA target in source) | 36.61% overall |
| Transportation Cost per Shipment | Σ Transportation_Cost ÷ shipments | 36,222.24 |
| Total Logistics Cost | Σ Total_Logistics_Cost from Cost_Analysis (= transport + warehouse + customs) | 3,739,950,092.33 |
| Customs Clearance Time | Average of (Clearance_Date − Shipment_Date) in days; pending clearances have no date and are excluded | 18.74 days |
| Delivery Success Rate | Completed deliveries ÷ closed shipments (Delivered + Delayed + Cancelled) | 92.70% |

Costs carry no currency in the source; values are shown as plain numbers. Number formatting follows the PC locale (en-IN).

## 7. Power BI data model

Import mode. Every table is loaded from `Cleaned_Data/csv/<file>.csv` through Power Query: read CSV (UTF-8) → promote headers → keep listed columns → empty text → null → set data types (en-US parsing). `Shipments` also gets `Delivery_Performance_Sort` (0–4) so delay buckets sort On Time → Late 8+.

| Power BI table | Source CSV | Role |
|---|---|---|
| Shipments | Shipment_Details.csv | Fact – one row per shipment |
| Cost | Cost_Analysis.csv | Fact – 1 row per shipment |
| Customs | Customs_Clearance.csv | Fact – 1 row per shipment |
| Tracking | Delivery_Tracking.csv | Fact – tracking events |
| Voyages | Vessel_Schedule.csv | Fact – one row per vessel voyage |
| Carrier | Carrier_Master.csv | Dimension |
| Customer | Customer_Master.csv | Dimension |
| Container | Container_Master.csv | Dimension (+ container KPIs) |
| Warehouse | Warehouse_Master.csv | Standalone (no relationship in source) |
| Vessel | Dim_Vessel.csv | Dimension |
| Origin Port | Port_Master.csv | Dimension (role-playing copy of Port_Master) |
| Destination Port | Port_Master.csv | Dimension (role-playing copy of Port_Master) |
| Calendar | Dim_Date.csv | Date dimension, marked as date table |
| _Measures | — | Holds all DAX measures (hidden dummy column) |

Relationships (all many-to-one, single direction, filter flows from the ‘one’ side):

| From (many) | To (one) |
|---|---|
| Shipments[Shipment_Date] | Calendar[Date] |
| Shipments[Carrier_ID] | Carrier[Carrier_ID] |
| Shipments[Customer_ID] | Customer[Customer_ID] |
| Shipments[Container_ID] | Container[Container_ID] |
| Shipments[Origin_Port_ID] | Origin Port[Port_ID] |
| Shipments[Destination_Port_ID] | Destination Port[Port_ID] |
| Shipments[Vessel_ID] | Vessel[Vessel_ID] |
| Cost[Shipment_ID] | Shipments[Shipment_ID] |
| Customs[Shipment_ID] | Shipments[Shipment_ID] |
| Tracking[Shipment_ID] | Shipments[Shipment_ID] |
| Voyages[Departure_Date] | Calendar[Date] |
| Voyages[Carrier_ID] | Carrier[Carrier_ID] |
| Voyages[Vessel_ID] | Vessel[Vessel_ID] |
| Voyages[Origin_Port_ID] | Origin Port[Port_ID] |
| Voyages[Destination_Port_ID] | Destination Port[Port_ID] |

Notes: Shipments use `Shipment_Date` and Voyages use `Departure_Date` for the Calendar, so the Year slicer filters shipments by shipment date and vessel calls by departure date. Auto date/time is off. Container KPIs read the Container table directly, so they are not filtered by Year/Carrier/Region slicers.

## 8. DAX measures (`_Measures` table)


### Shipment

| Measure | DAX | Format | Meaning |
|---|---|---|---|
| Total Shipments | `COUNTROWS(Shipments)` | `#,0` | Unique shipments |
| Completed Deliveries | `CALCULATE(COUNTROWS(Shipments), Shipments[Is_Completed_Delivery] = 1)` | `#,0` | Delivered or Delayed shipments that have an actual delivery date |
| On-Time Deliveries | `CALCULATE(COUNTROWS(Shipments), Shipments[Is_On_Time] = 1)` | `#,0` | Actual <= Expected |
| Late Deliveries | `[Completed Deliveries] - [On-Time Deliveries]` | `#,0` | Actual > Expected |
| On-Time Delivery % | `DIVIDE([On-Time Deliveries], [Completed Deliveries])` | `0.0%` | On-time deliveries / completed deliveries |
| Shipment Delay % | `DIVIDE([Late Deliveries], [Completed Deliveries])` | `0.0%` | Late deliveries / completed deliveries |
| Avg Transit Days | `AVERAGE(Shipments[Transit_Days])` | `#,0.0` | Actual delivery date - shipment date |
| Avg Planned Transit Days | `AVERAGE(Shipments[Planned_Transit_Days])` | `#,0.0` | Expected delivery date - shipment date |
| Avg Delay Days (Late) | `CALCULATE(AVERAGE(Shipments[Delay_Days]), Shipments[Delay_Days] > 0)` | `#,0.0` | Average days late, late deliveries only |
| Closed Shipments | `CALCULATE(COUNTROWS(Shipments), Shipments[Shipment_Status] IN {"Delivered", "Delayed", "Cancelled"})` | `#,0` | Delivered + Delayed + Cancelled |
| Delivery Success Rate | `DIVIDE([Completed Deliveries], [Closed Shipments])` | `0.0%` | Completed deliveries / closed shipments |
| Cancelled Shipments | `CALCULATE(COUNTROWS(Shipments), Shipments[Shipment_Status] = "Cancelled")` | `#,0` |  |
| Open Shipments | `CALCULATE(COUNTROWS(Shipments), Shipments[Shipment_Status] IN {"Booked", "In Transit"})` | `#,0` |  |
| Shipments LY | `CALCULATE([Total Shipments], SAMEPERIODLASTYEAR('Calendar'[Date]))` | `#,0` | Same period last year |
| Shipments YoY % | `DIVIDE([Total Shipments] - [Shipments LY], [Shipments LY])` | `0.0%` |  |
| Total Weight (t) | `DIVIDE(SUM(Shipments[Shipment_Weight]), 1000)` | `#,0` | Shipment weight in tonnes |

### Carrier

| Measure | DAX | Format | Meaning |
|---|---|---|---|
| Carrier SLA Compliance % | `[On-Time Delivery %]` | `0.0%` | On-time delivery % in carrier context |
| Active Carriers | `DISTINCTCOUNT(Shipments[Carrier_ID])` | `#,0` | Carriers with shipments |

### Port

| Measure | DAX | Format | Meaning |
|---|---|---|---|
| Vessel Calls | `COUNTROWS(Voyages)` | `#,0` | Voyages arriving at the port |
| Delayed Vessel Calls | `CALCULATE(COUNTROWS(Voyages), Voyages[Is_Delayed] = 1)` | `#,0` |  |
| Port Congestion Rate | `DIVIDE(COALESCE([Delayed Vessel Calls], 0), [Vessel Calls])` | `0.0%` | Delayed vessel calls / all vessel calls |
| Avg Voyage Days | `AVERAGE(Voyages[Transit_Days])` | `#,0.0` | Arrival - departure |
| Ports Served | `DISTINCTCOUNT(Voyages[Destination_Port_ID])` | `#,0` |  |

### Customs

| Measure | DAX | Format | Meaning |
|---|---|---|---|
| Avg Customs Clearance Days | `AVERAGE(Customs[Clearance_Days])` | `#,0.0` | Clearance date - shipment date |
| Customs Held/Rejected % | `DIVIDE(CALCULATE(COUNTROWS(Customs), Customs[Clearance_Status] IN {"Held", "Rejected"}), COUNTROWS(Customs))` | `0.0%` |  |
| Pending Clearances | `CALCULATE(COUNTROWS(Customs), Customs[Clearance_Status] = "Pending")` | `#,0` |  |

### Container & Warehouse

| Measure | DAX | Format | Meaning |
|---|---|---|---|
| Total Containers | `COUNTROWS(Container)` | `#,0` |  |
| Containers In Use | `CALCULATE(COUNTROWS(Container), Container[Is_In_Use] = 1)` | `#,0` | Loaded or In Transit |
| Container Utilization % | `DIVIDE(COALESCE([Containers In Use], 0), [Total Containers])` | `0.0%` | Containers in use / all containers |
| Warehouses | `COUNTROWS(Warehouse)` | `#,0` |  |
| Total Storage Capacity | `SUM(Warehouse[Storage_Capacity])` | `#,0` |  |
| Avg Storage Capacity | `AVERAGE(Warehouse[Storage_Capacity])` | `#,0` |  |

### Cost

| Measure | DAX | Format | Meaning |
|---|---|---|---|
| Total Logistics Cost | `SUM(Cost[Total_Logistics_Cost])` | `#,0` |  |
| Transportation Cost | `SUM(Cost[Transportation_Cost])` | `#,0` |  |
| Warehouse Cost | `SUM(Cost[Warehouse_Cost])` | `#,0` |  |
| Customs Cost | `SUM(Cost[Customs_Cost])` | `#,0` |  |
| Transport Cost per Shipment | `DIVIDE([Transportation Cost], [Total Shipments])` | `#,0` |  |
| Avg Cost per Shipment | `DIVIDE([Total Logistics Cost], [Total Shipments])` | `#,0` |  |
| Customs Cost Share % | `DIVIDE([Customs Cost], [Total Logistics Cost])` | `0.0%` |  |
| Cost per kg | `DIVIDE([Total Logistics Cost], SUM(Shipments[Shipment_Weight]))` | `#,0.00` |  |

## 9. Report pages

Canvas 1280×720, custom theme `OceanLink` (colour-blind-validated palette, white cards on light-grey page). Slicers **Year** (Calendar[Year]), **Month** (Calendar[Month], sorted Jan→Dec by Month_No; combine with Year for a single month or leave Year blank to compare the same month across years), **Carrier Type** (Carrier[Carrier_Type]) and **Destination Region** (Destination Port[Region]) are synced across pages 1, 2, 3, 5, 6. The Warehouse page has its own **Warehouse Type** and **Warehouse Country** slicers.

### Executive Overview
_OceanLink Global Logistics — headline KPIs across shipments, ports, carriers and cost_

KPI cards: Total Shipments, On-Time Delivery %, Avg Transit Days, Total Logistics Cost, Delivery Success Rate, Avg Customs Clearance Days

| Visual | Type | Fields | Sort |
|---|---|---|---|
| Shipments by month | Line chart | Category: Month_Start; Y: Total Shipments | Month_Start ascending |
| On-time delivery % by month | Line chart | Category: Month_Start; Y: On-Time Delivery % | Month_Start ascending |
| Shipments by status | Bar chart | Category: Shipment_Status; Y: Total Shipments | Total Shipments descending |
| Delivery performance (completed deliveries) | Column chart | Category: Delivery_Performance; Y: Completed Deliveries | Delivery_Performance ascending |
| Logistics cost by destination region | Bar chart | Category: Region; Y: Total Logistics Cost | Total Logistics Cost descending |

### Shipment Performance
_Delivery reliability, transit time and route performance_

KPI cards: Total Shipments, Completed Deliveries, On-Time Delivery %, Shipment Delay %, Avg Transit Days, Avg Delay Days (Late)

| Visual | Type | Fields | Sort |
|---|---|---|---|
| Delay severity | Column chart | Category: Delivery_Performance; Y: Completed Deliveries | Delivery_Performance ascending |
| Actual vs planned transit days by month | Line chart | Category: Month_Start; Y: Avg Transit Days, Avg Planned Transit Days | Month_Start ascending |
| Route performance | Table | Values: Route, Shipments, On-Time %, Avg Transit (days), Avg Delay, late (days), Avg Cost / Shipment | Total Shipments descending |
| On-time delivery % by customer type | Bar chart | Category: Customer_Type; Y: On-Time Delivery % | On-Time Delivery % descending |

### Port Operations
_Vessel calls and congestion by arrival port (congestion = delayed vessel calls ÷ all calls)_

KPI cards: Vessel Calls, Delayed Vessel Calls, Port Congestion Rate, Avg Voyage Days, Ports Served, Customs Held/Rejected %

| Visual | Type | Fields | Sort |
|---|---|---|---|
| Port congestion rate by arrival port | Bar chart | Category: Port_Name; Y: Port Congestion Rate | Port Congestion Rate descending |
| Vessel calls by status | Column chart | Category: Vessel_Status; Y: Vessel Calls | Vessel Calls descending |
| Port scorecard | Table | Values: Port, Country, Calls, Delayed, Congestion %, Clearance (days) | Vessel Calls descending |

### Warehouse Performance
_Storage capacity by type and location · container utilization (warehouse utilization % needs throughput data not in source)_

KPI cards: Warehouses, Total Storage Capacity, Avg Storage Capacity, Total Containers, Containers In Use, Container Utilization %

| Visual | Type | Fields | Sort |
|---|---|---|---|
| Storage capacity by country | Bar chart | Category: Country; Y: Total Storage Capacity | Total Storage Capacity descending |
| Storage capacity by warehouse type | Bar chart | Category: Warehouse_Type; Y: Total Storage Capacity | Total Storage Capacity descending |
| Warehouse list | Table | Values: Warehouse, Type, City, Country, Capacity | Total Storage Capacity descending |
| Container utilization % by type | Bar chart | Category: Container_Type; Y: Container Utilization % | Container Utilization % descending |

### Carrier Performance
_SLA compliance (= on-time delivery %), delays and transport cost by carrier_

KPI cards: Active Carriers, Carrier SLA Compliance %, Avg Delay Days (Late), Transport Cost per Shipment, Total Shipments, Vessel Calls

| Visual | Type | Fields | Sort |
|---|---|---|---|
| SLA compliance by carrier | Bar chart | Category: Carrier_Name; Y: Carrier SLA Compliance % | Carrier SLA Compliance % descending |
| SLA compliance by carrier service status | Column chart | Category: Service_Status; Y: Carrier SLA Compliance % | Carrier SLA Compliance % descending |
| Carrier scorecard | Table | Values: Carrier, Type, Shipments, SLA %, Avg Delay (days), Transport Cost / Shipment | Total Shipments descending |

### Cost Analysis
_Logistics cost structure, trend and cost drivers_

KPI cards: Total Logistics Cost, Transportation Cost, Warehouse Cost, Customs Cost, Avg Cost per Shipment, Customs Cost Share %

| Visual | Type | Fields | Sort |
|---|---|---|---|
| Monthly logistics cost by component | Stacked column chart | Category: Month_Start; Y: Transportation Cost, Warehouse Cost, Customs Cost | Month_Start ascending |
| Cost mix | Donut | Y: Transportation Cost, Warehouse Cost, Customs Cost |  |
| Cost per kg by container type | Bar chart | Category: Container_Type; Y: Cost per kg | Cost per kg descending |
| Avg cost per shipment by carrier type | Bar chart | Category: Carrier_Type; Y: Avg Cost per Shipment | Avg Cost per Shipment descending |
| Top customers by logistics spend | Table | Values: Customer, Shipments, Total Cost | Total Logistics Cost descending |

## 10. SQL layer

| Script | Purpose |
|---|---|
| 01_create_schema.sql | Database `OceanLink_Logistics`, 12 tables with primary keys, foreign keys, CHECK constraints (non-negative costs, allowed statuses), indexes |
| 02_load_data.sql | BULK INSERT of the cleaned CSVs (UTF-8) + row-count check against expected values |
| 03_data_validation.sql | Duplicates, orphan keys, date logic, status consistency, numeric validity, DQ-flag profile (all checks should return 0 except rows marked info) |
| 04_kpi_queries.sql | Headline KPI scorecard, carrier SLA ranking, port congestion, container utilization, warehouse capacity, customs time |
| 05_analytical_queries.sql | Monthly trend with MoM % and YTD, top routes, delay severity, cost structure by carrier type, top customers, customs held/rejected by country, carrier service status |
| 06_dashboard_views.sql | vw_Shipment_Fact, vw_Executive_KPI, vw_Monthly_KPI, vw_Carrier_Performance, vw_Port_Operations, vw_Route_Performance, vw_Cost_Summary, vw_Warehouse_Capacity, vw_Container_Utilization |

## 11. Verification

- SQL KPIs (run on the cleaned data) match the Python KPI snapshot exactly.
- Power BI cards match both (overall) and also with Year = 2025: 10,072 shipments, On-Time 36.8%, Avg Transit 21.1 days, Total Cost 1.88bn, Delivery Success 93.0%, 2,542 vessel calls, Congestion 5.6%.
- Month filter check: Year 2025 + Month Mar = 823 shipments, On-Time 39.5%, Avg Transit 21.2 days (matches Python); filter carries across pages.
- Carrier and port spot checks: K Line SLA 42.0%, Port of Savannah congestion 13.3% (same in SQL and Power BI).

## 12. Assumptions and limitations

- Warehouse utilization cannot be calculated from the source data; add inventory or throughput data to enable it.
- Carrier SLA compliance uses on-time delivery because the source has no SLA targets.
- Port congestion is a proxy (share of delayed vessel calls) – no berth, wait-time or dwell data exists.
- Customs clearance time is measured from shipment date, because there is no port-arrival date per shipment.
- 19 missing ports were added to the cleaned Port_Master from standard UN/LOCODE names; flagged by `Port_Source`.
- Vessel `Departed` voyages may already carry an arrival date in the source; status is used as given.
- Costs have no currency in the source.
