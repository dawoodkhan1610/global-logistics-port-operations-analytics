/* =====================================================================
   05_analytical_queries.sql  -  Aggregate reports & deeper analysis
   ===================================================================== */
USE OceanLink_Logistics;
GO

/* 1. Monthly trend: volume, on-time %, cost, with month-over-month change */
WITH m AS (
    SELECT DATEFROMPARTS(YEAR(s.Shipment_Date), MONTH(s.Shipment_Date), 1) AS Month_Start,
           COUNT(*)                                       AS Shipments,
           SUM(CAST(s.Is_Completed_Delivery AS INT))      AS Completed,
           SUM(CAST(s.Is_On_Time AS INT))                 AS On_Time,
           SUM(c.Total_Logistics_Cost)                    AS Total_Cost
    FROM dbo.Shipment_Details s
    JOIN dbo.Cost_Analysis c ON c.Shipment_ID = s.Shipment_ID
    GROUP BY DATEFROMPARTS(YEAR(s.Shipment_Date), MONTH(s.Shipment_Date), 1)
)
SELECT Month_Start, Shipments,
       ROUND(100.0 * On_Time / NULLIF(Completed, 0), 2)                         AS On_Time_Pct,
       Total_Cost,
       ROUND(100.0 * (Shipments - LAG(Shipments) OVER (ORDER BY Month_Start))
             / NULLIF(LAG(Shipments) OVER (ORDER BY Month_Start), 0), 2)        AS Shipments_MoM_Pct,
       SUM(Shipments) OVER (PARTITION BY YEAR(Month_Start) ORDER BY Month_Start
                            ROWS UNBOUNDED PRECEDING)                           AS Shipments_YTD
FROM m
ORDER BY Month_Start;
GO

/* 2. Top 10 routes by volume with performance */
SELECT TOP 10
       s.Route, o.Port_Name AS Origin_Port, d.Port_Name AS Destination_Port,
       COUNT(*)                                                       AS Shipments,
       ROUND(100.0 * SUM(CAST(s.Is_On_Time AS INT))
             / NULLIF(SUM(CAST(s.Is_Completed_Delivery AS INT)), 0), 2) AS On_Time_Pct,
       ROUND(AVG(CAST(s.Transit_Days AS DECIMAL(10,2))), 1)           AS Avg_Transit_Days,
       ROUND(AVG(c.Total_Logistics_Cost), 2)                          AS Avg_Cost_per_Shipment
FROM dbo.Shipment_Details s
JOIN dbo.Port_Master o   ON o.Port_ID = s.Origin_Port_ID
JOIN dbo.Port_Master d   ON d.Port_ID = s.Destination_Port_ID
JOIN dbo.Cost_Analysis c ON c.Shipment_ID = s.Shipment_ID
GROUP BY s.Route, o.Port_Name, d.Port_Name
ORDER BY Shipments DESC;
GO

/* 3. Delay severity distribution */
SELECT Delivery_Performance, COUNT(*) AS Shipments,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS Pct_of_Completed
FROM dbo.Shipment_Details
WHERE Is_Completed_Delivery = 1
GROUP BY Delivery_Performance
ORDER BY MIN(Delay_Days);
GO

/* 4. Cost structure by carrier type */
SELECT ca.Carrier_Type,
       COUNT(*)                                    AS Shipments,
       SUM(c.Transportation_Cost)                  AS Transportation_Cost,
       SUM(c.Warehouse_Cost)                       AS Warehouse_Cost,
       SUM(c.Customs_Cost)                         AS Customs_Cost,
       SUM(c.Total_Logistics_Cost)                 AS Total_Logistics_Cost,
       ROUND(100.0 * SUM(c.Customs_Cost) / SUM(c.Total_Logistics_Cost), 2) AS Customs_Share_Pct,
       ROUND(SUM(c.Total_Logistics_Cost) / SUM(s.Shipment_Weight), 2)      AS Cost_per_kg
FROM dbo.Shipment_Details s
JOIN dbo.Cost_Analysis c   ON c.Shipment_ID = s.Shipment_ID
JOIN dbo.Carrier_Master ca ON ca.Carrier_ID = s.Carrier_ID
GROUP BY ca.Carrier_Type
ORDER BY Total_Logistics_Cost DESC;
GO

/* 5. Top 10 customers by logistics spend */
SELECT TOP 10 cu.Customer_ID, cu.Customer_Name, cu.Customer_Type, cu.Country,
       COUNT(*) AS Shipments, SUM(c.Total_Logistics_Cost) AS Total_Spend,
       ROUND(100.0 * SUM(CAST(s.Is_On_Time AS INT))
             / NULLIF(SUM(CAST(s.Is_Completed_Delivery AS INT)), 0), 2) AS On_Time_Pct
FROM dbo.Shipment_Details s
JOIN dbo.Customer_Master cu ON cu.Customer_ID = s.Customer_ID
JOIN dbo.Cost_Analysis c    ON c.Shipment_ID = s.Shipment_ID
GROUP BY cu.Customer_ID, cu.Customer_Name, cu.Customer_Type, cu.Country
ORDER BY Total_Spend DESC;
GO

/* 6. Customs: held/rejected exposure by destination country */
SELECT p.Country AS Destination_Country,
       COUNT(*)                                                                   AS Shipments,
       SUM(CASE WHEN cc.Clearance_Status IN ('Held','Rejected') THEN 1 ELSE 0 END) AS Held_or_Rejected,
       ROUND(100.0 * SUM(CASE WHEN cc.Clearance_Status IN ('Held','Rejected') THEN 1 ELSE 0 END)
             / COUNT(*), 2)                                                       AS Held_Rejected_Pct,
       ROUND(AVG(CAST(cc.Clearance_Days AS DECIMAL(10,2))), 1)                    AS Avg_Clearance_Days
FROM dbo.Customs_Clearance cc
JOIN dbo.Shipment_Details s ON s.Shipment_ID = cc.Shipment_ID
JOIN dbo.Port_Master p      ON p.Port_ID = s.Destination_Port_ID
GROUP BY p.Country
ORDER BY Held_Rejected_Pct DESC;
GO

/* 7. Carrier service status vs performance (are suspended carriers still carrying freight?) */
SELECT ca.Service_Status, COUNT(DISTINCT ca.Carrier_ID) AS Carriers, COUNT(*) AS Shipments,
       ROUND(100.0 * SUM(CAST(s.Is_On_Time AS INT))
             / NULLIF(SUM(CAST(s.Is_Completed_Delivery AS INT)), 0), 2) AS On_Time_Pct
FROM dbo.Shipment_Details s
JOIN dbo.Carrier_Master ca ON ca.Carrier_ID = s.Carrier_ID
GROUP BY ca.Service_Status;
GO
