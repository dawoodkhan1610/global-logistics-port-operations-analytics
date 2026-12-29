/* =====================================================================
   OceanLink Global Logistics & Port Operations Analytics
   01_create_schema.sql  -  Database + tables (SQL Server / T-SQL)
   Run once. Tables mirror Cleaned_Data/csv produced by 02_data_cleaning.py
   ===================================================================== */

IF DB_ID('OceanLink_Logistics') IS NULL
    CREATE DATABASE OceanLink_Logistics;
GO
USE OceanLink_Logistics;
GO

/* Drop in dependency order so the script can be re-run */
DROP VIEW  IF EXISTS dbo.vw_Shipment_Fact, dbo.vw_Carrier_Performance, dbo.vw_Port_Operations,
                     dbo.vw_Route_Performance, dbo.vw_Monthly_KPI, dbo.vw_Cost_Summary,
                     dbo.vw_Warehouse_Capacity, dbo.vw_Container_Utilization, dbo.vw_Executive_KPI;
DROP TABLE IF EXISTS dbo.Delivery_Tracking, dbo.Customs_Clearance, dbo.Cost_Analysis,
                     dbo.Shipment_Details, dbo.Vessel_Schedule, dbo.Dim_Vessel, dbo.Container_Master,
                     dbo.Customer_Master, dbo.Carrier_Master, dbo.Port_Master, dbo.Warehouse_Master, dbo.Dim_Date;
GO

/* ---------------- Master / dimension tables ---------------- */
CREATE TABLE dbo.Port_Master (
    Port_ID        VARCHAR(10)   NOT NULL PRIMARY KEY,
    Port_Name      NVARCHAR(100) NOT NULL,
    Country        NVARCHAR(60)  NOT NULL,
    Port_Type      VARCHAR(30)   NOT NULL,
    Port_Status    VARCHAR(20)   NOT NULL,
    Port_Source    VARCHAR(40)   NOT NULL,   -- 'Source master' or 'Added (not in source master)'
    Region         VARCHAR(30)   NOT NULL
);

CREATE TABLE dbo.Carrier_Master (
    Carrier_ID      VARCHAR(10)   NOT NULL PRIMARY KEY,
    Carrier_Name    NVARCHAR(100) NOT NULL,
    Carrier_Type    VARCHAR(50)   NOT NULL,
    Contact_Details NVARCHAR(120) NULL,
    Service_Status  VARCHAR(30)   NOT NULL
);

CREATE TABLE dbo.Customer_Master (
    Customer_ID       VARCHAR(12)   NOT NULL PRIMARY KEY,
    Customer_Name     NVARCHAR(120) NOT NULL,
    Customer_Type     VARCHAR(30)   NOT NULL,
    Customer_Location NVARCHAR(100) NOT NULL,
    Contact_Details   NVARCHAR(120) NULL,
    Customer_Status   VARCHAR(20)   NOT NULL,
    City              NVARCHAR(60)  NULL,
    Country           NVARCHAR(60)  NULL
);

CREATE TABLE dbo.Container_Master (
    Container_ID     VARCHAR(12) NOT NULL PRIMARY KEY,
    Container_Number VARCHAR(15) NOT NULL UNIQUE,
    Container_Type   VARCHAR(40) NOT NULL,
    Capacity         INT         NOT NULL CHECK (Capacity >= 0),
    Container_Status VARCHAR(30) NOT NULL,
    Container_Size   VARCHAR(10) NULL,
    Is_In_Use        BIT         NOT NULL        -- 1 = Loaded or In Transit
);

CREATE TABLE dbo.Warehouse_Master (
    Warehouse_ID       VARCHAR(10)   NOT NULL PRIMARY KEY,
    Warehouse_Name     NVARCHAR(120) NOT NULL,
    Warehouse_Location NVARCHAR(100) NOT NULL,
    Storage_Capacity   INT           NOT NULL CHECK (Storage_Capacity >= 0),
    Warehouse_Type     VARCHAR(50)   NOT NULL,
    City               NVARCHAR(60)  NULL,
    Country            NVARCHAR(60)  NULL
);

CREATE TABLE dbo.Dim_Vessel (
    Vessel_ID   VARCHAR(10)   NOT NULL PRIMARY KEY,
    Vessel_Name NVARCHAR(100) NOT NULL,
    Carrier_ID  VARCHAR(10)   NOT NULL REFERENCES dbo.Carrier_Master(Carrier_ID),
    Voyages     INT           NOT NULL
);

CREATE TABLE dbo.Dim_Date (
    [Date]      DATE        NOT NULL PRIMARY KEY,
    [Year]      INT         NOT NULL,
    [Quarter]   CHAR(2)     NOT NULL,
    Month_No    INT         NOT NULL,
    [Month]     CHAR(3)     NOT NULL,
    Year_Month  CHAR(7)     NOT NULL,
    Month_Start DATE        NOT NULL,
    Week_No     INT         NOT NULL,
    Weekday     CHAR(3)     NOT NULL,
    Weekday_No  INT         NOT NULL
);

/* ---------------- Transaction / fact tables ---------------- */
CREATE TABLE dbo.Vessel_Schedule (
    Voyage_ID           VARCHAR(12)   NOT NULL PRIMARY KEY,
    Vessel_ID           VARCHAR(10)   NOT NULL REFERENCES dbo.Dim_Vessel(Vessel_ID),
    Vessel_Name         NVARCHAR(100) NOT NULL,
    Carrier_ID          VARCHAR(10)   NOT NULL REFERENCES dbo.Carrier_Master(Carrier_ID),
    Origin_Port_ID      VARCHAR(10)   NOT NULL REFERENCES dbo.Port_Master(Port_ID),
    Destination_Port_ID VARCHAR(10)   NOT NULL REFERENCES dbo.Port_Master(Port_ID),
    Departure_Date      DATE          NOT NULL,
    Arrival_Date        DATE          NULL,      -- NULL for Scheduled voyages
    Vessel_Status       VARCHAR(20)   NOT NULL,
    Transit_Days        INT           NULL,
    Is_Delayed          BIT           NOT NULL,
    Route               NVARCHAR(30)  NOT NULL
);

CREATE TABLE dbo.Shipment_Details (
    Shipment_ID              VARCHAR(12)   NOT NULL PRIMARY KEY,
    Shipment_Date            DATE          NOT NULL,
    Customer_ID              VARCHAR(12)   NOT NULL REFERENCES dbo.Customer_Master(Customer_ID),
    Container_ID             VARCHAR(12)   NOT NULL REFERENCES dbo.Container_Master(Container_ID),
    Carrier_ID               VARCHAR(10)   NOT NULL REFERENCES dbo.Carrier_Master(Carrier_ID),
    Origin_Port_ID           VARCHAR(10)   NOT NULL REFERENCES dbo.Port_Master(Port_ID),
    Destination_Port_ID      VARCHAR(10)   NOT NULL REFERENCES dbo.Port_Master(Port_ID),
    Vessel_ID                VARCHAR(10)   NOT NULL REFERENCES dbo.Dim_Vessel(Vessel_ID),
    Shipment_Weight          DECIMAL(12,2) NOT NULL CHECK (Shipment_Weight > 0),
    Shipment_Status          VARCHAR(20)   NOT NULL
        CHECK (Shipment_Status IN ('Booked','In Transit','Delivered','Delayed','Cancelled')),
    Expected_Delivery_Date   DATE          NOT NULL,
    Actual_Delivery_Date     DATE          NULL,
    DQ_Flag                  VARCHAR(200)  NULL,
    Route                    NVARCHAR(30)  NOT NULL,
    Planned_Transit_Days     INT           NULL,
    Is_Completed_Delivery    BIT           NOT NULL,  -- Delivered/Delayed with an actual date
    Transit_Days             INT           NULL,      -- Actual - Shipment date (completed only)
    Delay_Days               INT           NULL,      -- Actual - Expected (completed only)
    Is_On_Time               BIT           NULL,      -- Actual <= Expected (completed only)
    Delivery_Performance     VARCHAR(20)   NOT NULL,
    Latest_Tracking_Status   VARCHAR(30)   NULL,
    Latest_Tracking_Location VARCHAR(20)   NULL
);

CREATE TABLE dbo.Cost_Analysis (
    Cost_ID              VARCHAR(12)   NOT NULL PRIMARY KEY,
    Shipment_ID          VARCHAR(12)   NOT NULL UNIQUE REFERENCES dbo.Shipment_Details(Shipment_ID),
    Transportation_Cost  DECIMAL(14,2) NOT NULL CHECK (Transportation_Cost >= 0),
    Warehouse_Cost       DECIMAL(14,2) NOT NULL CHECK (Warehouse_Cost >= 0),
    Customs_Cost         DECIMAL(14,2) NOT NULL CHECK (Customs_Cost >= 0),
    Total_Logistics_Cost DECIMAL(14,2) NOT NULL CHECK (Total_Logistics_Cost >= 0)
);

CREATE TABLE dbo.Customs_Clearance (
    Clearance_ID     VARCHAR(12)   NOT NULL PRIMARY KEY,
    Shipment_ID      VARCHAR(12)   NOT NULL UNIQUE REFERENCES dbo.Shipment_Details(Shipment_ID),
    Clearance_Status VARCHAR(20)   NOT NULL,
    Clearance_Date   DATE          NULL,
    Customs_Fee      DECIMAL(14,2) NOT NULL CHECK (Customs_Fee >= 0),
    DQ_Flag          VARCHAR(200)  NULL,
    Clearance_Days   INT           NULL           -- Clearance_Date - Shipment_Date
);

CREATE TABLE dbo.Delivery_Tracking (
    Tracking_ID      VARCHAR(12) NOT NULL PRIMARY KEY,
    Shipment_ID      VARCHAR(12) NOT NULL REFERENCES dbo.Shipment_Details(Shipment_ID),
    Current_Location VARCHAR(20) NOT NULL,
    Delivery_Status  VARCHAR(30) NOT NULL,
    Delivery_Date    DATE        NULL,
    Event_Seq        INT         NOT NULL,
    Is_Latest_Event  BIT         NOT NULL,
    Location_Type    VARCHAR(10) NOT NULL
);
GO

CREATE INDEX IX_Shipment_Carrier  ON dbo.Shipment_Details(Carrier_ID);
CREATE INDEX IX_Shipment_Date     ON dbo.Shipment_Details(Shipment_Date);
CREATE INDEX IX_Shipment_Dest     ON dbo.Shipment_Details(Destination_Port_ID);
CREATE INDEX IX_Tracking_Shipment ON dbo.Delivery_Tracking(Shipment_ID);
CREATE INDEX IX_Voyage_DestPort   ON dbo.Vessel_Schedule(Destination_Port_ID);
GO
