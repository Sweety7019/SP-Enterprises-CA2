-- SP Enterprises - normalised MySQL schema (CA 2)
-- Source: SP_Enterprises_Dataset.csv (1,200 rows x 37 columns) from CA 1.
-- Run in MySQL Workbench, or let `python import_data.py` run it for you.
-- The CA 1 table `sales_clean` (if it exists) is NOT touched by this script.

CREATE DATABASE IF NOT EXISTS sp_enterprises CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE sp_enterprises;

CREATE TABLE IF NOT EXISTS customers (
    customer_id    VARCHAR(10)  NOT NULL,
    customer_name  VARCHAR(100) NOT NULL,
    customer_type  VARCHAR(30)  NOT NULL,
    city           VARCHAR(50)  NOT NULL,
    state          VARCHAR(30)  NOT NULL,
    PRIMARY KEY (customer_id),
    UNIQUE KEY uq_customer_name (customer_name),
    KEY idx_customer_state_city (state, city)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS suppliers (
    supplier_id      VARCHAR(10)  NOT NULL,
    supplier_name    VARCHAR(100) NOT NULL,
    source_location  VARCHAR(50)  NOT NULL,
    PRIMARY KEY (supplier_id),
    UNIQUE KEY uq_supplier_name (supplier_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS transporters (
    transporter_id    VARCHAR(10)  NOT NULL,
    transporter_name  VARCHAR(100) NOT NULL,
    PRIMARY KEY (transporter_id),
    UNIQUE KEY uq_transporter_name (transporter_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS coal_products (
    coal_id           INT          NOT NULL AUTO_INCREMENT,
    coal_type         VARCHAR(50)  NOT NULL,
    coal_grade        VARCHAR(10)  NOT NULL,
    gcv               INT          NOT NULL,
    ash_percent       DECIMAL(5,2) NOT NULL,
    moisture_percent  DECIMAL(5,2) NOT NULL,
    sulphur_percent   DECIMAL(5,2) NOT NULL,
    PRIMARY KEY (coal_id),
    UNIQUE KEY uq_coal_type_grade (coal_type, coal_grade),
    CONSTRAINT ck_coal_gcv CHECK (gcv > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS sales (
    transaction_id           VARCHAR(10)   NOT NULL,
    invoice_no               VARCHAR(20)   NOT NULL,
    invoice_date             DATE          NOT NULL,
    customer_id              VARCHAR(10)   NOT NULL,
    supplier_id              VARCHAR(10)   NOT NULL,
    coal_id                  INT           NOT NULL,
    transporter_id           VARCHAR(10)   NOT NULL,
    vehicle_no               VARCHAR(15)   NOT NULL,
    quantity_tonnes          DECIMAL(10,2) NOT NULL,
    purchase_rate_per_tonne  DECIMAL(12,2) NOT NULL,
    selling_rate_per_tonne   DECIMAL(12,2) NOT NULL,
    total_purchase_cost      DECIMAL(14,2) NOT NULL,
    total_sales              DECIMAL(14,2) NOT NULL,
    distance_km              INT           NOT NULL,
    transport_cost           DECIMAL(14,2) NOT NULL,
    dispatch_date            DATE          NOT NULL,
    delivery_date            DATE          NULL,       -- NULL = not delivered (all 18 Cancelled orders)
    order_status             VARCHAR(20)   NOT NULL,
    gross_profit             DECIMAL(14,2) NOT NULL,
    profit_margin_percent    DECIMAL(6,2)  NOT NULL,
    PRIMARY KEY (transaction_id),
    UNIQUE KEY uq_invoice_no (invoice_no),
    KEY idx_sales_date (invoice_date),
    CONSTRAINT fk_sales_customer    FOREIGN KEY (customer_id)    REFERENCES customers (customer_id)       ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_sales_supplier    FOREIGN KEY (supplier_id)    REFERENCES suppliers (supplier_id)       ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_sales_coal        FOREIGN KEY (coal_id)        REFERENCES coal_products (coal_id)       ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_sales_transporter FOREIGN KEY (transporter_id) REFERENCES transporters (transporter_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT ck_sales_qty    CHECK (quantity_tonnes > 0),
    CONSTRAINT ck_sales_rates  CHECK (purchase_rate_per_tonne > 0 AND selling_rate_per_tonne > 0),
    CONSTRAINT ck_sales_dist   CHECK (distance_km >= 0 AND transport_cost >= 0),
    CONSTRAINT ck_sales_status CHECK (order_status IN ('Delivered','Pending','Cancelled'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- One payment record per sale (the dataset holds one payment summary per transaction).
CREATE TABLE IF NOT EXISTS payments (
    transaction_id      VARCHAR(10)   NOT NULL,
    payment_terms       VARCHAR(15)   NOT NULL,
    amount_paid         DECIMAL(14,2) NOT NULL DEFAULT 0,
    outstanding_amount  DECIMAL(14,2) NOT NULL,
    payment_status      VARCHAR(20)   NOT NULL,
    payment_date        DATE          NULL,            -- NULL = no payment received (legitimate)
    PRIMARY KEY (transaction_id),
    KEY idx_payment_status (payment_status),
    CONSTRAINT fk_payment_sale FOREIGN KEY (transaction_id) REFERENCES sales (transaction_id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT ck_payment_amount CHECK (amount_paid >= 0),
    CONSTRAINT ck_payment_status CHECK (payment_status IN ('Paid','Partially Paid','Pending','Overdue','Cancelled'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Flat view with the ORIGINAL 37 CA 1 column names, so the CA 1 dashboard works unchanged.
CREATE OR REPLACE VIEW v_sales_clean AS
SELECT
    s.transaction_id AS Transaction_ID, s.invoice_no AS Invoice_No, s.invoice_date AS Invoice_Date,
    c.customer_id AS Customer_ID, c.customer_name AS Customer_Name, c.customer_type AS Customer_Type,
    c.city AS Customer_City, c.state AS Customer_State,
    sp.supplier_id AS Supplier_ID, sp.supplier_name AS Supplier_Name, sp.source_location AS Source_Location,
    cp.coal_type AS Coal_Type, cp.coal_grade AS Coal_Grade, cp.gcv AS GCV,
    cp.ash_percent AS Ash_Percent, cp.moisture_percent AS Moisture_Percent, cp.sulphur_percent AS Sulphur_Percent,
    s.quantity_tonnes AS Quantity_Tonnes, s.purchase_rate_per_tonne AS Purchase_Rate_Per_Tonne,
    s.selling_rate_per_tonne AS Selling_Rate_Per_Tonne, s.total_purchase_cost AS Total_Purchase_Cost,
    s.total_sales AS Total_Sales,
    t.transporter_id AS Transporter_ID, t.transporter_name AS Transporter_Name, s.vehicle_no AS Vehicle_No,
    s.distance_km AS Distance_KM, s.transport_cost AS Transport_Cost,
    s.dispatch_date AS Dispatch_Date, s.delivery_date AS Delivery_Date, s.order_status AS Order_Status,
    s.gross_profit AS Gross_Profit, s.profit_margin_percent AS Profit_Margin_Percent,
    p.payment_terms AS Payment_Terms, p.amount_paid AS Amount_Paid, p.outstanding_amount AS Outstanding_Amount,
    p.payment_status AS Payment_Status, p.payment_date AS Payment_Date
FROM sales s
JOIN customers c      ON c.customer_id    = s.customer_id
JOIN suppliers sp     ON sp.supplier_id   = s.supplier_id
JOIN coal_products cp ON cp.coal_id       = s.coal_id
JOIN transporters t   ON t.transporter_id = s.transporter_id
JOIN payments p       ON p.transaction_id = s.transaction_id;
