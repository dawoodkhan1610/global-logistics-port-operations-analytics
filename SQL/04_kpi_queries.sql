/* =====================================================================
   04_kpi_queries.sql  -  BRD section 7 business KPIs
   KPI definitions (same in Power BI DAX):
     On-Time Delivery %      = completed deliveries with Actual <= Expected / completed deliveries
                               (completed = status Delivered or Delayed AND has Actual_Delivery_Date)
     Shipment Delay %        = 100 - On-Time Delivery %
     Average Transit Time    = AVG(Actual_Delivery_Date - Shipment_Date) over completed deliveries
     Port Congestion Rate    = vessel calls with status Delayed / all vessel calls
     Warehouse Utilization % = NOT AVAILABLE (no warehouse throughput/inventory data) - capacity only
     Container Utilization % = containers Loaded or In Transit / all containers
     Carrier SLA Compliance  = carrier-level On-Time Delivery %
     Transport Cost / Shipm. = SUM(Transportation_Cost) / shipments
     Customs Clearance Time  = AVG(Clearance_Date - Shipment_Date) in days
     Delivery Success Rate   = completed deliveries / closed shipments (Delivered + Delayed + Cancelled)
   ===================================================================== */
USE OceanLink_Logistics;
GO

/* ---------- 1. Headline KPI scorecard (one row) ---------- */
WITH s AS (
    SELECT COUNT(*)                                                    AS total_shipments,
           SUM(CAST(Is_Completed_Delivery AS INT))                     AS completed,
           SUM(CAST(Is_On_Time AS INT))                                AS on_time,
           AVG(CAST(Transit_Days AS DECIMAL(10,2)))                    AS avg_transit_days,
           SUM(CASE WHEN Shipment_Status IN ('Delivered','Delayed','Cancelled') THEN 1 ELSE 0 END) AS closed
    FROM dbo.Shipment_Details
), v AS (
    SELECT SUM(CAST(Is_Delayed AS INT)) AS delayed_calls, COUNT(*) AS calls FROM dbo.Vessel_Schedule
), c AS (
    SELECT SUM(Total_Logistics_Cost) AS total_cost, SUM(Transportation_Cost) AS transport_cost
    FROM dbo.Cost_Analysis
), k AS (
    SELECT SUM(CAST(Is_In_Use AS INT)) AS in_use, COUNT(*) AS containers FROM dbo.Container_Master
), cc AS (
    SELECT AVG(CAST(Clearance_Days AS DECIMAL(10,2))) AS avg_clearance_days FROM dbo.Customs_Clearance
)
SELECT s.total_shipments                                          AS Total_Shipments,
       ROUND(100.0 * s.on_time / NULLIF(s.completed, 0), 2)       AS On_Time_Delivery_Pct,
       ROUND(100.0 - 100.0 * s.on_time / NULLIF(s.completed, 0), 2) AS Shipment_Delay_Pct,
       ROUND(s.avg_transit_days, 2)                               AS Avg_Transit_Days,
       ROUND(100.0 * v.delayed_calls / NULLIF(v.calls, 0), 2)     AS Port_Congestion_Rate_Pct,
       ROUND(100.0 * k.in_use / NULLIF(k.containers, 0), 2)       AS Container_Utilization_Pct,
       ROUND(100.0 * s.on_time / NULLIF(s.completed, 0), 2)       AS Carrier_SLA_Compliance_Pct,
       ROUND(c.transport_cost / NULLIF(s.total_shipments, 0), 2)  AS Transport_Cost_per_Shipment,
       c.total_cost                                               AS Total_Logistics_Cost,
       ROUND(cc.avg_clearance_days, 2)                            AS Avg_Customs_Clearance_Days,
       ROUND(100.0 * s.completed / NULLIF(s.closed, 0), 2)        AS Delivery_Success_Rate_Pct
FROM s CROSS JOIN v CROSS JOIN c CROSS JOIN k CROSS JOIN cc;
GO

/* ---------- 2. Carrier SLA compliance (ranked) ---------- */
SELECT ca.Carrier_ID, ca.Carrier_Name, ca.Carrier_Type, ca.Service_Status,
       COUNT(*)                                                         AS Shipments,
       SUM(CAST(s.Is_Completed_Delivery AS INT))                        AS Completed,
       ROUND(100.0 * SUM(CAST(s.Is_On_Time AS INT))
             / NULLIF(SUM(CAST(s.Is_Completed_Delivery AS INT)), 0), 2) AS SLA_Compliance_Pct,
       ROUND(AVG(CAST(s.Delay_Days AS DECIMAL(10,2))), 2)               AS Avg_Delay_Days,
       RANK() OVER (ORDER BY 1.0 * SUM(CAST(s.Is_On_Time AS INT))
             / NULLIF(SUM(CAST(s.Is_Completed_Delivery AS INT)), 0) DESC) AS SLA_Rank
FROM dbo.Shipment_Details s
JOIN dbo.Carrier_Master ca ON ca.Carrier_ID = s.Carrier_ID
GROUP BY ca.Carrier_ID, ca.Carrier_Name, ca.Carrier_Type, ca.Service_Status
ORDER BY SLA_Rank;
GO

/* ---------- 3. Port congestion rate by arrival port ---------- */
SELECT p.Port_ID, p.Port_Name, p.Country, p.Region,
       COUNT(*)                                                       AS Vessel_Calls,
       SUM(CAST(v.Is_Delayed AS INT))                                 AS Delayed_Calls,
       ROUND(100.0 * SUM(CAST(v.Is_Delayed AS INT)) / COUNT(*), 2)    AS Congestion_Rate_Pct,
       ROUND(AVG(CAST(v.Transit_Days AS DECIMAL(10,2))), 1)           AS Avg_Voyage_Days
FROM dbo.Vessel_Schedule v
JOIN dbo.Port_Master p ON p.Port_ID = v.Destination_Port_ID
GROUP BY p.Port_ID, p.Port_Name, p.Country, p.Region
ORDER BY Congestion_Rate_Pct DESC;
GO

/* ---------- 4. Container utilization by type ---------- */
SELECT Container_Type,
       COUNT(*)                                                 AS Containers,
       SUM(CAST(Is_In_Use AS INT))                              AS In_Use,
       ROUND(100.0 * SUM(CAST(Is_In_Use AS INT)) / COUNT(*), 2) AS Utilization_Pct,
       SUM(Capacity)                                            AS Total_Capacity
FROM dbo.Container_Master
GROUP BY Container_Type
ORDER BY Utilization_Pct DESC;
GO

/* ---------- 5. Warehouse capacity (utilization not computable from source) ---------- */
SELECT Warehouse_Type, Country,
       COUNT(*)              AS Warehouses,
       SUM(Storage_Capacity) AS Total_Storage_Capacity,
       AVG(Storage_Capacity) AS Avg_Storage_Capacity
FROM dbo.Warehouse_Master
GROUP BY Warehouse_Type, Country
ORDER BY Total_Storage_Capacity DESC;
GO

/* ---------- 6. Customs clearance time by status ---------- */
SELECT Clearance_Status,
       COUNT(*)                                             AS Records,
       ROUND(AVG(CAST(Clearance_Days AS DECIMAL(10,2))), 2) AS Avg_Clearance_Days,
       SUM(Customs_Fee)                                     AS Total_Customs_Fee
FROM dbo.Customs_Clearance
GROUP BY Clearance_Status
ORDER BY Records DESC;
GO
