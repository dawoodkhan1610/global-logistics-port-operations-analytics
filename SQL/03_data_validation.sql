/* =====================================================================
   03_data_validation.sql  -  Post-load data quality checks
   Every query returns the number of problem rows; all should be 0
   except the informational rows marked (info).
   ===================================================================== */
USE OceanLink_Logistics;
GO

/* 1. Duplicate keys / one-record-per-shipment rules */
SELECT 'Duplicate Shipment_ID' AS check_name, COUNT(*) AS issue_rows
FROM (SELECT Shipment_ID FROM dbo.Shipment_Details GROUP BY Shipment_ID HAVING COUNT(*) > 1) d
UNION ALL
SELECT 'Shipments with >1 cost record', COUNT(*)
FROM (SELECT Shipment_ID FROM dbo.Cost_Analysis GROUP BY Shipment_ID HAVING COUNT(*) > 1) d
UNION ALL
SELECT 'Shipments with >1 customs record', COUNT(*)
FROM (SELECT Shipment_ID FROM dbo.Customs_Clearance GROUP BY Shipment_ID HAVING COUNT(*) > 1) d
UNION ALL
SELECT 'Duplicate tracking events', COUNT(*)
FROM (SELECT Shipment_ID, Current_Location, Delivery_Status, Delivery_Date
      FROM dbo.Delivery_Tracking
      GROUP BY Shipment_ID, Current_Location, Delivery_Status, Delivery_Date HAVING COUNT(*) > 1) d

/* 2. Referential integrity (FKs enforce this; queries prove it) */
UNION ALL
SELECT 'Shipments missing cost record', COUNT(*)
FROM dbo.Shipment_Details s LEFT JOIN dbo.Cost_Analysis c ON c.Shipment_ID = s.Shipment_ID
WHERE c.Shipment_ID IS NULL
UNION ALL
SELECT 'Shipments missing customs record', COUNT(*)
FROM dbo.Shipment_Details s LEFT JOIN dbo.Customs_Clearance c ON c.Shipment_ID = s.Shipment_ID
WHERE c.Shipment_ID IS NULL
UNION ALL
SELECT 'Shipments with unknown port', COUNT(*)
FROM dbo.Shipment_Details s
LEFT JOIN dbo.Port_Master o ON o.Port_ID = s.Origin_Port_ID
LEFT JOIN dbo.Port_Master d ON d.Port_ID = s.Destination_Port_ID
WHERE o.Port_ID IS NULL OR d.Port_ID IS NULL
UNION ALL
SELECT 'Shipments with unknown carrier/customer/container', COUNT(*)
FROM dbo.Shipment_Details s
LEFT JOIN dbo.Carrier_Master   ca ON ca.Carrier_ID   = s.Carrier_ID
LEFT JOIN dbo.Customer_Master  cu ON cu.Customer_ID  = s.Customer_ID
LEFT JOIN dbo.Container_Master co ON co.Container_ID = s.Container_ID
WHERE ca.Carrier_ID IS NULL OR cu.Customer_ID IS NULL OR co.Container_ID IS NULL

/* 3. Date logic */
UNION ALL
SELECT 'Actual delivery before shipment date', COUNT(*)
FROM dbo.Shipment_Details WHERE Actual_Delivery_Date < Shipment_Date
UNION ALL
SELECT 'Expected delivery before shipment date', COUNT(*)
FROM dbo.Shipment_Details WHERE Expected_Delivery_Date < Shipment_Date
UNION ALL
SELECT 'Vessel arrival before departure', COUNT(*)
FROM dbo.Vessel_Schedule WHERE Arrival_Date < Departure_Date
UNION ALL
SELECT 'Clearance date before shipment date', COUNT(*)
FROM dbo.Customs_Clearance c JOIN dbo.Shipment_Details s ON s.Shipment_ID = c.Shipment_ID
WHERE c.Clearance_Date < s.Shipment_Date

/* 4. Status consistency */
UNION ALL
SELECT 'Delivered/Delayed without actual date', COUNT(*)
FROM dbo.Shipment_Details
WHERE Shipment_Status IN ('Delivered','Delayed') AND Actual_Delivery_Date IS NULL
UNION ALL
SELECT '(info) Open shipment that has a delivery date - flagged', COUNT(*)
FROM dbo.Shipment_Details
WHERE Shipment_Status IN ('Booked','In Transit') AND Actual_Delivery_Date IS NOT NULL
UNION ALL
SELECT 'Status not in allowed list', COUNT(*)
FROM dbo.Shipment_Details
WHERE Shipment_Status NOT IN ('Booked','In Transit','Delivered','Delayed','Cancelled')
UNION ALL
SELECT 'Cancelled shipment not cancelled in tracking', COUNT(*)
FROM dbo.Shipment_Details WHERE Shipment_Status = 'Cancelled' AND Latest_Tracking_Status <> 'Cancelled'
UNION ALL
SELECT '(info) Customs Cleared without clearance date - flagged', COUNT(*)
FROM dbo.Customs_Clearance WHERE Clearance_Status = 'Cleared' AND Clearance_Date IS NULL

/* 5. Numeric validity */
UNION ALL
SELECT 'Negative or zero cost/weight', COUNT(*)
FROM dbo.Shipment_Details s JOIN dbo.Cost_Analysis c ON c.Shipment_ID = s.Shipment_ID
WHERE s.Shipment_Weight <= 0 OR c.Transportation_Cost < 0 OR c.Warehouse_Cost < 0
   OR c.Customs_Cost < 0 OR c.Total_Logistics_Cost <= 0
UNION ALL
SELECT 'Total cost <> sum of components', COUNT(*)
FROM dbo.Cost_Analysis
WHERE ABS(Transportation_Cost + Warehouse_Cost + Customs_Cost - Total_Logistics_Cost) > 1
UNION ALL
SELECT '(info) Customs fee differs from Customs_Cost', COUNT(*)
FROM dbo.Customs_Clearance cc JOIN dbo.Cost_Analysis c ON c.Shipment_ID = cc.Shipment_ID
WHERE ABS(cc.Customs_Fee - c.Customs_Cost) > 0.01;
GO

/* 6. Profile of DQ flags carried over from the Python pipeline */
SELECT DQ_Flag, COUNT(*) AS shipments
FROM dbo.Shipment_Details
WHERE DQ_Flag IS NOT NULL AND DQ_Flag <> ''
GROUP BY DQ_Flag
ORDER BY shipments DESC;
GO
