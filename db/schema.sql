-- Applied by db/bootstrap.py inside the database named by DB_NAME.
CREATE TABLE IF NOT EXISTS kpi_monthly (
    month            DATE          NOT NULL,
    region           VARCHAR(20)   NOT NULL,
    revenue          DECIMAL(12,2) NOT NULL,
    orders           INT           NOT NULL,
    new_customers    INT           NOT NULL,
    active_customers INT           NOT NULL,
    churned_customers INT          NOT NULL,
    marketing_spend  DECIMAL(12,2) NOT NULL,
    refunds          DECIMAL(12,2) NOT NULL,
    PRIMARY KEY (month, region),
    CONSTRAINT kpi_monthly_first_of_month CHECK (DAYOFMONTH(month) = 1)
);
