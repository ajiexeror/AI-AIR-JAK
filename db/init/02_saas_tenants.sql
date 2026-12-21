-- AI AIR-JAK SaaS Multi-Tenant Extension Schema (PostgreSQL 16)

CREATE TABLE IF NOT EXISTS saas_tenants (
    tenant_id VARCHAR(64) PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    plan_tier VARCHAR(50) NOT NULL DEFAULT 'Municipal Ops',
    default_guideline VARCHAR(32) NOT NULL DEFAULT 'ISPU (KLHK)',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS saas_users (
    user_id SERIAL PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL REFERENCES saas_tenants(tenant_id) ON DELETE CASCADE,
    email VARCHAR(160) UNIQUE NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    role VARCHAR(40) NOT NULL DEFAULT 'analyst',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS saas_api_keys (
    key_id SERIAL PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL REFERENCES saas_tenants(tenant_id) ON DELETE CASCADE,
    key_prefix VARCHAR(16) NOT NULL,
    key_hash VARCHAR(128) NOT NULL,
    label VARCHAR(100) DEFAULT 'default',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    last_used_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS saas_early_warning_alerts (
    alert_id SERIAL PRIMARY KEY,
    tenant_id VARCHAR(64) REFERENCES saas_tenants(tenant_id),
    station_name VARCHAR(100) NOT NULL,
    pollutant VARCHAR(20) NOT NULL,
    horizon_hours INTEGER NOT NULL,
    peak_value DOUBLE PRECISION NOT NULL,
    status_level VARCHAR(32) NOT NULL,
    recommendation TEXT,
    triggered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS saas_usage_events (
    event_id SERIAL PRIMARY KEY,
    tenant_id VARCHAR(64) REFERENCES saas_tenants(tenant_id),
    endpoint VARCHAR(160) NOT NULL,
    model_engine VARCHAR(50),
    status_code INTEGER DEFAULT 200,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO saas_tenants (tenant_id, name, plan_tier, default_guideline) VALUES
    ('pemprov-dki', 'Executive Pemprov DKI', 'Enterprise Gov', 'ISPU (KLHK)'),
    ('dlh-dki', 'DLH DKI Jakarta', 'Municipal Ops', 'ISPU (KLHK)'),
    ('dishub-dki', 'Dishub DKI Jakarta', 'Mobility Ops', 'ISPU (KLHK)'),
    ('research-lab', 'Research & Validation Lab', 'Research Pro', 'WHO')
ON CONFLICT (tenant_id) DO NOTHING;
