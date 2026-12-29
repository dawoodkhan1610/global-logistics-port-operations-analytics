/* =====================================================================
   06_dashboard_views.sql  -  Views for Power BI / Tableau
   ===================================================================== */
USE OceanLink_Logistics;
GO

/* Wide shipment fact: one row per shipment with cost, customs and names */
CREATE OR ALTER VIEW dbo.vw_Shipment_Fact AS
SELECT s.Shipment_ID, s.Shipment_Date, s.Expected_Delivery_Date, s.Actual_Delivery_Date,
       s.Shipment_Status, s.Delivery_Performance, s.Is_Completed_Delivery, s.Is_On_Time,
       s.Transit_Days, s.Planned_Transit_Days, s.Delay_Days, s.Shipment_Weight, s.Route,
       s.Customer_ID, cu.Customer_Name, cu.Customer_Type, cu.Country AS Customer_Country,
       s.Carrier_ID, ca.Carrier_Name, ca.Carrier_Type, ca.Service_Status AS Carrier_Service_Status,
       s.Origin_Port_ID, o.Port_Name AS Origin_Port, o.Country AS Origin_Country, o.Region AS Origin_Region,
       s.Destination_Port_ID, d.Port_Name AS Destination_Port, d.Country AS Destination_Country,
       d.Region AS Destination_Region,
       s.Container_ID, co.Container_Type, s.Vessel_ID, vs.Vessel_Name,
       c.Transportation_Cost, c.Warehouse_Cost, c.Customs_Cost, c.Total_Logistics_Cost,
       cc.Clearance_Status, cc.Clearance_Date, cc.Clearance_Days, cc.Customs_Fee,
       s.Latest_Tracking_Status, s.Latest_Tracking_Location, s.DQ_Flag
FROM dbo.Shipment_Details s
JOIN dbo.Customer_Master   cu ON cu.Customer_ID  = s.Customer_ID
JOIN dbo.Carrier_Master    ca ON ca.Carrier_ID   = s.Carrier_ID
JOIN dbo.Port_Master       o  ON o.Port_ID       = s.Origin_Port_ID
JOIN dbo.Port_Master       d  ON d.Port_ID       = s.Destination_Port_ID
JOIN dbo.Container_Master  co ON co.Container_ID = s.Container_ID
JOIN dbo.Dim_Vessel        vs ON vs.Vessel_ID    = s.Vessel_ID
LEFT JOIN dbo.Cost_Analysis     c  ON c.Shipment_ID  = s.Shipment_ID
LEFT JOIN dbo.Customs_Clearance cc ON cc.Shipment_ID = s.Shipment_ID;
GO

/* Headline KPIs (single row) */
CREATE OR ALTER VIEW dbo.vw_Executive_KPI AS
SELECT
    (SELECT COUNT(*) FROM dbo.Shipment_Details) AS Total_Shipments,
    (SELECT ROUND(100.0 * SUM(CAST(Is_On_Time AS INT)) / NULLIF(SUM(CAST(Is_Completed_Delivery AS INT)), 0), 2)
       FROM dbo.Shipment_Details) AS On_Time_Delivery_Pct,
    (SELECT ROUND(AVG(CAST(Transit_Days AS DECIMAL(10,2))), 2) FROM dbo.Shipment_Details) AS Avg_Transit_Days,
    (SELECT ROUND(100.0 * SUM(CAST(Is_Delayed AS INT)) / COUNT(*), 2) FROM dbo.Vessel_Schedule) AS Port_Congestion_Rate_Pct,
    (SELECT ROUND(100.0 * SUM(CAST(Is_In_Use AS INT)) / COUNT(*), 2) FROM dbo.Container_Master) AS Container_Utilization_Pct,
    (SELECT SUM(Total_Logistics_Cost) FROM dbo.Cost_Analysis) AS Total_Logistics_Cost,
    (SELECT ROUND(SUM(Transportation_Cost) / COUNT(*), 2) FROM dbo.Cost_Analysis) AS Transport_Cost_per_Shipment,
    (SELECT ROUND(AVG(CAST(Clearance_Days AS DECIMAL(10,2))), 2) FROM dbo.Customs_Clearance) AS Avg_Customs_Clearance_Days,
    (SELECT ROUND(100.0 * SUM(CAST(Is_Completed_Delivery AS INT))
            / NULLIF(SUM(CASE WHEN Shipment_Status IN ('Delivered','Delayed','Cancelled') THEN 1 ELSE 0 END), 0), 2)
       FROM dbo.Shipment_Details) AS Delivery_Success_Rate_Pct;
GO

/* Monthly KPI trend */
CREATE OR ALTER VIEW dbo.vw_Monthly_KPI AS
SELECT DATEFROMPARTS(YEAR(s.Shipment_Date), MONTH(s.Shipment_Date), 1) AS Month_Start,
       COUNT(*)                                  AS Shipments,
       SUM(CAST(s.Is_Completed_Delivery AS INT)) AS Completed_Deliveries,
       SUM(CAST(s.Is_On_Time AS INT))            AS On_Time_Deliveries,
       ROUND(100.0 * SUM(CAST(s.Is_On_Time AS INT)) / NULLIF(SUM(CAST(s.Is_Completed_Delivery AS INT)), 0), 2) AS On_Time_Pct,
       ROUND(AVG(CAST(s.Transit_Days AS DECIMAL(10,2))), 2) AS Avg_Transit_Days,
       SUM(c.Total_Logistics_Cost)               AS Total_Logistics_Cost
FROM dbo.Shipment_Details s
JOIN dbo.Cost_Analysis c ON c.Shipment_ID = s.Shipment_ID
GROUP BY DATEFROMPARTS(YEAR(s.Shipment_Date), MONTH(s.Shipment_Date), 1);
GO

/* Carrier performance */
CREATE OR ALTER VIEW dbo.vw_Carrier_Performance AS
SELECT ca.Carrier_ID, ca.Carrier_Name, ca.Carrier_Type, ca.Service_Status,
       COUNT(*)                                  AS Shipments,
       SUM(CAST(s.Is_Completed_Delivery AS INT)) AS Completed_Deliveries,
       ROUND(100.0 * SUM(CAST(s.Is_On_Time AS INT)) / NULLIF(SUM(CAST(s.Is_Completed_Delivery AS INT)), 0), 2) AS SLA_Compliance_Pct,
       ROUND(AVG(CAST(s.Delay_Days AS DECIMAL(10,2))), 2)   AS Avg_Delay_Days,
       ROUND(AVG(CAST(s.Transit_Days AS DECIMAL(10,2))), 2) AS Avg_Transit_Days,
       SUM(c.Transportation_Cost)                AS Transportation_Cost,
       ROUND(SUM(c.Transportation_Cost) / COUNT(*), 2) AS Transport_Cost_per_Shipment
FROM dbo.Shipment_Details s
JOIN dbo.Carrier_Master ca ON ca.Carrier_ID = s.Carrier_ID
JOIN dbo.Cost_Analysis  c  ON c.Shipment_ID = s.Shipment_ID
GROUP BY ca.Carrier_ID, ca.Carrier_Name, ca.Carrier_Type, ca.Service_Status;
GO

/* Port operations: vessel calls (arrivals) + shipment flows */
CREATE OR ALTER VIEW dbo.vw_Port_Operations AS
WITH calls AS (
    SELECT Destination_Port_ID AS Port_ID, COUNT(*) AS Vessel_Calls,
           SUM(CAST(Is_Delayed AS INT)) AS Delayed_Calls,
           AVG(CAST(Transit_Days AS DECIMAL(10,2))) AS Avg_Voyage_Days
    FROM dbo.Vessel_Schedule GROUP BY Destination_Port_ID
), outb AS (
    SELECT Origin_Port_ID AS Port_ID, COUNT(*) AS Outbound_Shipments
    FROM dbo.Shipment_Details GROUP BY Origin_Port_ID
), inb AS (
    SELECT Destination_Port_ID AS Port_ID, COUNT(*) AS Inbound_Shipments,
           ROUND(100.0 * SUM(CAST(Is_On_Time AS INT)) / NULLIF(SUM(CAST(Is_Completed_Delivery AS INT)), 0), 2) AS Inbound_On_Time_Pct
    FROM dbo.Shipment_Details GROUP BY Destination_Port_ID
)
SELECT p.Port_ID, p.Port_Name, p.Country, p.Region, p.Port_Type, p.Port_Source,
       COALESCE(calls.Vessel_Calls, 0)  AS Vessel_Calls,
       COALESCE(calls.Delayed_Calls, 0) AS Delayed_Calls,
       ROUND(100.0 * calls.Delayed_Calls / NULLIF(calls.Vessel_Calls, 0), 2) AS Congestion_Rate_Pct,
       ROUND(calls.Avg_Voyage_Days, 2)  AS Avg_Voyage_Days,
       COALESCE(outb.Outbound_Shipments, 0) AS Outbound_Shipments,
       COALESCE(inb.Inbound_Shipments, 0)   AS Inbound_Shipments,
       inb.Inbound_On_Time_Pct
FROM dbo.Port_Master p
LEFT JOIN calls ON calls.Port_ID = p.Port_ID
LEFT JOIN outb  ON outb.Port_ID  = p.Port_ID
LEFT JOIN inb   ON inb.Port_ID   = p.Port_ID;
GO

/* Route performance (Tableau: Route Performance Analysis) */
CREATE OR ALTER VIEW dbo.vw_Route_Performance AS
SELECT s.Route, s.Origin_Port_ID, s.Destination_Port_ID,
       o.Region AS Origin_Region, d.Region AS Destination_Region,
       COUNT(*) AS Shipments,
       ROUND(100.0 * SUM(CAST(s.Is_On_Time AS INT)) / NULLIF(SUM(CAST(s.Is_Completed_Delivery AS INT)), 0), 2) AS On_Time_Pct,
       ROUND(AVG(CAST(s.Transit_Days AS DECIMAL(10,2))), 2) AS Avg_Transit_Days,
       ROUND(AVG(CAST(s.Delay_Days AS DECIMAL(10,2))), 2)   AS Avg_Delay_Days,
       ROUND(AVG(c.Total_Logistics_Cost), 2)                AS Avg_Cost_per_Shipment
FROM dbo.Shipment_Details s
JOIN dbo.Port_Master o   ON o.Port_ID = s.Origin_Port_ID
JOIN dbo.Port_Master d   ON d.Port_ID = s.Destination_Port_ID
JOIN dbo.Cost_Analysis c ON c.Shipment_ID = s.Shipment_ID
GROUP BY s.Route, s.Origin_Port_ID, s.Destination_Port_ID, o.Region, d.Region;
GO

/* Cost summary by month and carrier type */
CREATE OR ALTER VIEW dbo.vw_Cost_Summary AS
SELECT DATEFROMPARTS(YEAR(s.Shipment_Date), MONTH(s.Shipment_Date), 1) AS Month_Start,
       ca.Carrier_Type,
       COUNT(*)                    AS Shipments,
       SUM(c.Transportation_Cost)  AS Transportation_Cost,
       SUM(c.Warehouse_Cost)       AS Warehouse_Cost,
       SUM(c.Customs_Cost)         AS Customs_Cost,
       SUM(c.Total_Logistics_Cost) AS Total_Logistics_Cost
FROM dbo.Shipment_Details s
JOIN dbo.Cost_Analysis  c  ON c.Shipment_ID = s.Shipment_ID
JOIN dbo.Carrier_Master ca ON ca.Carrier_ID = s.Carrier_ID
GROUP BY DATEFROMPARTS(YEAR(s.Shipment_Date), MONTH(s.Shipment_Date), 1), ca.Carrier_Type;
GO

/* Warehouse capacity (utilization not available in source data) */
CREATE OR ALTER VIEW dbo.vw_Warehouse_Capacity AS
SELECT Warehouse_ID, Warehouse_Name, Warehouse_Type, City, Country, Storage_Capacity,
       ROUND(100.0 * Storage_Capacity / SUM(Storage_Capacity) OVER (), 2) AS Share_of_Network_Capacity_Pct
FROM dbo.Warehouse_Master;
GO

/* Container utilization by type and status */
CREATE OR ALTER VIEW dbo.vw_Container_Utilization AS
SELECT Container_Type, Container_Size, Container_Status, Is_In_Use,
       COUNT(*) AS Containers, SUM(Capacity) AS Total_Capacity
FROM dbo.Container_Master
GROUP BY Container_Type, Container_Size, Container_Status, Is_In_Use;
GO
