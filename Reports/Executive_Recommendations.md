# OceanLink Global Logistics — Executive Recommendations

**Scope:** 20,000 shipments, 5,000 vessel voyages, 40 carriers, 59 ports, 552 customers, Dec 2023 – Dec 2025 (cleaned data).
**Source of figures:** `Cleaned_Data/` and the Power BI dashboard (`PowerBI/`). KPI definitions are in `README.md`, section 6.

---

## 1. Headline

OceanLink delivers most shipments (92.7% delivery success), but **only 36.6% arrive on or before the promised date**, and **customs makes up 76.5% of total logistics cost**. These two issues hurt customer satisfaction and margin most, and both can be fixed with process and commercial changes rather than new assets.

| KPI | Current | Dashboard page |
|---|---|---|
| Total shipments | 20,000 | Executive Overview |
| On-time delivery | 36.6% | Shipment Performance |
| Shipment delay | 63.4% | Shipment Performance |
| Average transit time | 21.1 days (planned 19.0) | Shipment Performance |
| Delivery success rate | 92.7% | Executive Overview |
| Port congestion rate | 5.8% of vessel calls | Port Operations |
| Container utilization | 48.4% | Warehouse Performance |
| Carrier SLA compliance | 31.9% – 42.0% across carriers | Carrier Performance |
| Total logistics cost | 3.74bn | Cost Analysis |
| Transportation cost per shipment | 36,222 | Cost Analysis |
| Customs clearance time | 18.7 days | Port Operations |
| Warehouse utilization | Not measurable (no data) | Warehouse Performance |

---

## 2. Key findings

**F1. Delivery promises are set too tight.** Planned transit averages **19.0 days**, but actual transit averages **21.1 days**. Most late deliveries are only slightly late:
- 35.7% of completed deliveries arrive 1–3 days late.
- 18.4% arrive 4–7 days late, and 9.3% arrive 8 or more days late.
- 72.3% arrive within 3 days of the promised date.

**F2. The "Delivered" status hides lateness.** 56.8% of shipments marked *Delivered* actually arrived after the expected date. Only 1,964 shipments carry the *Delayed* status, so status reports understate the problem.

**F3. On-time performance is flat.** On-time delivery was 36.4% in 2024 and 36.8% in 2025, with similar volumes (9,865 vs 10,072 shipments). Nothing currently in place is moving it.

**F4. Customs is the biggest cost driver.**
- Customs is 76.5% of cost: about 143K per shipment, four times transportation (36K).
- 21% of clearances are Held (16.0%) or Rejected (4.9%), and 25.4% are still Pending.
- Held shipments arrive on time only 9.9% of the time, against 43.0% for cleared shipments.
- Destination countries with the highest Held/Rejected rates: Singapore 25.2%, India 24.5%, Philippines 23.7%, France 23.1% and Italy 22.8%. The lowest is Mexico at 17.9%.

**F5. Carrier performance varies, and suspended carriers are still in use.**
- On-time delivery ranges from **31.9%** (Wan Hai Lines) to **42.0%** (K Line).
- Bottom five: Wan Hai, Evergreen, COSCO, Gold Star Line and DHL Global Forwarding.
- Top five: K Line, HMM, TS Lines, Unifeeder and GEODIS.
- **4 carriers marked *Suspended* still carried 1,888 shipments (9.4%)**, and 4 *Limited Service* carriers carried 2,029.
- Transport cost per shipment ranges from 30.2K to 42.5K by carrier, with no matching gain in reliability.

**F6. Congestion is concentrated in a few ports.** Network congestion is 5.8%, but it is much higher at:
- Port of Savannah: 13.3%
- Vancouver: 9.6%
- Antwerp-Bruges: 9.4%
- Jebel Ali: 9.1%
- Hamad (Doha): 8.6%

**F7. Some routes are chronically late.** Among routes with 25 or more shipments, the worst are:
- Xiamen → Rotterdam: 21.4% on time
- Incheon → Ningbo: 26.7%
- Goa → Mundra: 27.6%
- Alexandria → Cartagena: 28.0%

Latin America (34.9%) and South Asia (35.0%) are the weakest destination regions.

**F8. Containers are underused.**
- Only 48.4% of the 500 containers are in use (Loaded or In Transit).
- 103 are Available, 73 Empty, 57 Reserved and 25 Under Maintenance.
- 20 FT Dry containers are in use only 29.4% of the time; 40 FT Flat Racks 62.7%.

**F9. Data gaps limit visibility.**
- Warehouses are not linked to any shipment, so warehouse utilization and inventory movement (BRD problem 3) cannot be measured.
- 19 ports used in operations were missing from the port master.
- Vessel data has no planned-vs-actual times.

---

## 3. Recommendations

Priority: **High** = start within 30 days · **Medium** = within 90 days · **Low** = within 6 months.

### R1. Re-baseline delivery promises and target the 1–3-day slippage (High)
*Addresses F1 and F3. Owner: Operations + Customer Service.*
- Set expected delivery dates from actual route-level transit history, not the current planning standard. Promises are about 2 days short on average.
- Focus recovery efforts on the shipments that slip 1–3 days. They are 35.7% of deliveries, and each one recovered moves the on-time KPI directly.
- **Target:** on-time delivery from 36.6% to 55% within two quarters. Then measure separately against the new promise dates, so the gain isn't only from re-baselining.

### R2. Launch a customs clearance improvement programme (High)
*Addresses F4. Owner: Customs & Compliance.*
- Find out why clearances are held or rejected, starting with Singapore, India, the Philippines, France and Italy.
- Introduce pre-shipment document checks and pre-filing for these lanes.
- Review customs fee arrangements and brokers. Customs is 76.5% of cost, so a 5% reduction saves about 143M, more than the entire warehouse cost line (153M).
- **Targets:** Held/Rejected from 21% to below 12%; clearance time from 18.7 to 14 days; customs cost share below 70%.

### R3. Enforce carrier governance and consolidate volume (High)
*Addresses F5. Owner: Procurement.*
- Stop booking *Suspended* carriers right away (1,888 shipments, 9.4% of volume), and require approval to book *Limited Service* carriers.
- Hold quarterly reviews with the bottom five carriers by on-time delivery, with formal SLA targets and penalties. The source data has no SLA targets today; add them to Carrier_Master.
- Move volume toward the top-performing carriers where rates are comparable.
- **Target:** every active carrier at 40% or more on-time within two quarters; no bookings on suspended carriers.

### R4. Fix the worst routes and congested ports (Medium)
*Addresses F6 and F7. Owner: Network Planning.*
- Create a recovery plan for each of the five worst routes: alternative carriers, transhipment hubs or added buffer days.
- Add 1–2 days of planning buffer for shipments arriving at Savannah, Vancouver, Antwerp-Bruges and Jebel Ali. Consider alternative nearby ports when congestion exceeds 10%.
- **Target:** network congestion below 5%; no route with 25+ shipments below 30% on time.

### R5. Raise container utilization (Medium)
*Addresses F8. Owner: Equipment / Fleet Management.*
- Reposition or sublease the 103 available and 73 empty containers, starting with 20 FT Dry (29.4% in use) and 20 FT Flat Rack (34.8%).
- Cut maintenance turnaround for the 25 containers out of service.
- **Target:** container utilization from 48.4% to 60%.

### R6. Make shipment statuses truthful (Medium)
*Addresses F2. Owner: Operations Systems.*
- Set status automatically from dates: if the actual date is later than the expected date, mark the shipment *Delivered – Late* (or *Delayed*) rather than *Delivered*.
- Block delivery dates on shipments that are still Booked or In Transit (34 such records found).

### R7. Close the data gaps (Low)
*Addresses F9. Owner: Data / BI team.*
- Add Warehouse_ID to shipments and record inventory movement, so warehouse utilization (a BRD KPI) can be reported.
- Add planned and actual vessel departure/arrival times to measure true port congestion and berth delays.
- Keep Port_Master complete; the cleaning script now flags missing ports.
- Add carrier SLA targets and a port arrival date per shipment, for exact SLA and customs-time KPIs.
- Schedule `02_data_cleaning.py` plus a Power BI refresh to replace manual reporting (BRD problem 8).

---

## 4. 90-day action plan

| Timeline | Actions |
|---|---|
| Days 0–30 | Stop suspended-carrier bookings (R3); start the customs root-cause review on the top 5 countries (R2); define route-level promise dates (R1) |
| Days 31–60 | Go live with new promise dates and status rules (R1, R6); bottom-5 carrier reviews with SLA targets (R3); container repositioning plan (R5) |
| Days 61–90 | Customs pre-filing pilot (R2); recovery plans for the worst routes and congested ports (R4); data-capture changes for warehouse, vessel and SLA data (R7) |

## 5. How to monitor

Use the Power BI dashboard each month, filtered by Year and Month:
- **Executive Overview:** on-time %, success rate, cost trend.
- **Shipment Performance:** delay severity mix, route table.
- **Port Operations:** congestion by port, Held/Rejected %.
- **Carrier Performance:** SLA compliance by carrier and service status.
- **Cost Analysis:** customs cost share, cost per shipment.
- **Warehouse Performance:** container utilization.

## 6. Notes on the figures

- On-time % uses completed deliveries only: Delivered or Delayed shipments that have an actual delivery date (12,938 shipments).
- Port congestion = share of vessel calls with status *Delayed*. Carrier SLA = carrier on-time %. Customs time is measured from shipment date. These are stand-ins required by the available data (see `README.md`).
- Costs have no currency in the source and are shown as plain numbers.
- Targets are proposed starting points for management to confirm. They are not derived from industry benchmarks.
