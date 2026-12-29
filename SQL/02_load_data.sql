/* =====================================================================
   02_load_data.sql  -  Import cleaned CSVs (output of 02_data_cleaning.py)
   SQL Server 2017+ (BULK INSERT ... FORMAT = 'CSV').

   >>> Set @path to your Cleaned_Data\csv folder (trailing backslash) <<<
   The SQL Server service account needs read access to that folder.
   Alternative: SSMS > Tasks > Import Flat File, one CSV per table, same order.
   ===================================================================== */
USE OceanLink_Logistics;
GO

DECLARE @path NVARCHAR(400) =
    N'C:\path\to\Cleaned_Data\csv\';

DECLARE @tables TABLE (seq INT, tbl SYSNAME);
INSERT INTO @tables VALUES
 (1,'Port_Master'),(2,'Carrier_Master'),(3,'Customer_Master'),(4,'Container_Master'),
 (5,'Warehouse_Master'),(6,'Dim_Date'),(7,'Dim_Vessel'),(8,'Vessel_Schedule'),
 (9,'Shipment_Details'),(10,'Cost_Analysis'),(11,'Customs_Clearance'),(12,'Delivery_Tracking');

DECLARE @t SYSNAME, @sql NVARCHAR(MAX), @i INT = 1;
WHILE @i <= 12
BEGIN
    SELECT @t = tbl FROM @tables WHERE seq = @i;
    -- Tables are empty after 01_create_schema.sql (re-run 01 before reloading)
    SET @sql = N'BULK INSERT dbo.' + QUOTENAME(@t) + N' FROM ''' + @path + @t + N'.csv''
                 WITH (FORMAT = ''CSV'', FIRSTROW = 2, CODEPAGE = ''65001'',
                       FIELDQUOTE = ''"'', ROWTERMINATOR = ''0x0a'', KEEPNULLS, TABLOCK);';
    EXEC sp_executesql @sql;
    PRINT CONCAT('Loaded ', @t);
    SET @i += 1;
END
GO

/* Row counts after load - expected values from Reports/Data_Quality_Report.xlsx */
SELECT 'Shipment_Details'  AS tbl, COUNT(*) AS rows_loaded, 20000 AS expected FROM dbo.Shipment_Details  UNION ALL
SELECT 'Cost_Analysis',            COUNT(*), 20000 FROM dbo.Cost_Analysis     UNION ALL
SELECT 'Customs_Clearance',        COUNT(*), 20000 FROM dbo.Customs_Clearance UNION ALL
SELECT 'Delivery_Tracking',        COUNT(*), 60054 FROM dbo.Delivery_Tracking UNION ALL
SELECT 'Vessel_Schedule',          COUNT(*),  5000 FROM dbo.Vessel_Schedule   UNION ALL
SELECT 'Port_Master',              COUNT(*),    59 FROM dbo.Port_Master       UNION ALL
SELECT 'Carrier_Master',           COUNT(*),    40 FROM dbo.Carrier_Master    UNION ALL
SELECT 'Customer_Master',          COUNT(*),   552 FROM dbo.Customer_Master   UNION ALL
SELECT 'Container_Master',         COUNT(*),   500 FROM dbo.Container_Master  UNION ALL
SELECT 'Warehouse_Master',         COUNT(*),    50 FROM dbo.Warehouse_Master  UNION ALL
SELECT 'Dim_Vessel',               COUNT(*),   140 FROM dbo.Dim_Vessel        UNION ALL
SELECT 'Dim_Date',                 COUNT(*),  1461 FROM dbo.Dim_Date;
GO
