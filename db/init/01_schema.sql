-- JAK-AIR AI PostgreSQL Schema
-- Aligned with: Research methodology | Transformer

-- ==========================================
-- 01. DATA COLLECTION
-- ==========================================
CREATE TABLE IF NOT EXISTS aqms_stations (
    station_id INTEGER PRIMARY KEY,
    station_name VARCHAR(100) UNIQUE NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    x_km DOUBLE PRECISION NOT NULL,
    y_km DOUBLE PRECISION NOT NULL,
    land_use_context VARCHAR(100) DEFAULT 'Urban',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS hourly_observations (
    id SERIAL PRIMARY KEY,
    station_id INTEGER REFERENCES aqms_stations(station_id) ON DELETE CASCADE,
    station_name VARCHAR(100) NOT NULL,
    observed_at TIMESTAMP NOT NULL,
    obs_date DATE,
    obs_time VARCHAR(16),
    -- Traffic
    speed DOUBLE PRECISION,
    congestion_level DOUBLE PRECISION,
    vehicle_number INTEGER,
    -- Meteorology
    temperature DOUBLE PRECISION,
    dew_point DOUBLE PRECISION,
    humidity DOUBLE PRECISION,
    wind_speed DOUBLE PRECISION,
    wind_direction DOUBLE PRECISION,
    pressure DOUBLE PRECISION,
    precipitation DOUBLE PRECISION,
    cloud_cover DOUBLE PRECISION,
    boundary_layer_height DOUBLE PRECISION,
    solar_radiation DOUBLE PRECISION,
    -- Spatial & Temporal
    x_km DOUBLE PRECISION,
    y_km DOUBLE PRECISION,
    hour INTEGER,
    dayofweek INTEGER,
    -- Historical Air Pollutants
    pm10 DOUBLE PRECISION,
    pm2_5 DOUBLE PRECISION,
    so2 DOUBLE PRECISION,
    co DOUBLE PRECISION,
    o3 DOUBLE PRECISION,
    no2 DOUBLE PRECISION,
    -- Lagged Features (t-1)
    pm10_lag_1 DOUBLE PRECISION,
    pm2_5_lag_1 DOUBLE PRECISION,
    so2_lag_1 DOUBLE PRECISION,
    co_lag_1 DOUBLE PRECISION,
    o3_lag_1 DOUBLE PRECISION,
    no2_lag_1 DOUBLE PRECISION,
    temperature_lag_1 DOUBLE PRECISION,
    dew_point_lag_1 DOUBLE PRECISION,
    humidity_lag_1 DOUBLE PRECISION,
    wind_speed_lag_1 DOUBLE PRECISION,
    pressure_lag_1 DOUBLE PRECISION,
    speed_lag_1 DOUBLE PRECISION,
    congestion_level_lag_1 DOUBLE PRECISION,
    UNIQUE (station_name, observed_at)
);

CREATE INDEX IF NOT EXISTS idx_hourly_obs_station_time
    ON hourly_observations (station_name, observed_at);

-- ==========================================
-- 02. DATA PREPROCESSING
-- ==========================================
CREATE TABLE IF NOT EXISTS preprocessing_runs (
    run_id SERIAL PRIMARY KEY,
    dataset_name VARCHAR(100) NOT NULL,
    sequence_length INTEGER NOT NULL DEFAULT 1,
    feature_count INTEGER NOT NULL DEFAULT 22,
    cleaning_strategy VARCHAR(100) DEFAULT 'lag_dropna_chronological',
    normalization_method VARCHAR(100) DEFAULT 'training_fitted_scaler',
    train_ratio DOUBLE PRECISION DEFAULT 0.7,
    val_ratio DOUBLE PRECISION DEFAULT 0.15,
    test_ratio DOUBLE PRECISION DEFAULT 0.15,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ==========================================
-- 03. MODEL DEVELOPMENT
-- ==========================================
CREATE TABLE IF NOT EXISTS model_registry (
    model_id SERIAL PRIMARY KEY,
    model_name VARCHAR(100) UNIQUE NOT NULL,
    architecture_type VARCHAR(100) NOT NULL DEFAULT 'Transformer',
    input_shape VARCHAR(50) NOT NULL DEFAULT '(N, 1, 22)',
    weights_path VARCHAR(255) NOT NULL,
    preprocessing_run_id INTEGER REFERENCES preprocessing_runs(run_id),
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS model_predictions (
    prediction_id SERIAL PRIMARY KEY,
    model_id INTEGER REFERENCES model_registry(model_id),
    station_id INTEGER REFERENCES aqms_stations(station_id),
    observed_at TIMESTAMP NOT NULL,
    scenario_type VARCHAR(50) NOT NULL DEFAULT 'baseline',
    pm10_pred DOUBLE PRECISION,
    pm2_5_pred DOUBLE PRECISION,
    so2_pred DOUBLE PRECISION,
    co_pred DOUBLE PRECISION,
    o3_pred DOUBLE PRECISION,
    no2_pred DOUBLE PRECISION,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ==========================================
-- 04. MODEL EVALUATION
-- ==========================================
CREATE TABLE IF NOT EXISTS model_evaluation_splits (
    id SERIAL PRIMARY KEY,
    model_id INTEGER REFERENCES model_registry(model_id),
    split_name VARCHAR(50) NOT NULL,
    rmse DOUBLE PRECISION,
    mae DOUBLE PRECISION,
    r2_flattened DOUBLE PRECISION,
    smape DOUBLE PRECISION,
    evaluated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS model_evaluation_metrics (
    id SERIAL PRIMARY KEY,
    model_id INTEGER REFERENCES model_registry(model_id),
    pollutant VARCHAR(20) NOT NULL,
    station_id INTEGER REFERENCES aqms_stations(station_id),
    rmse DOUBLE PRECISION,
    mae DOUBLE PRECISION,
    r2 DOUBLE PRECISION,
    smape DOUBLE PRECISION,
    evaluated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ==========================================
-- 05. MODEL INTERPRETATION
-- ==========================================
CREATE TABLE IF NOT EXISTS shap_feature_importance (
    id SERIAL PRIMARY KEY,
    model_id INTEGER REFERENCES model_registry(model_id),
    pollutant VARCHAR(20) NOT NULL,
    feature_name VARCHAR(100) NOT NULL,
    mean_abs_shap DOUBLE PRECISION NOT NULL,
    UNIQUE (model_id, pollutant, feature_name)
);

CREATE TABLE IF NOT EXISTS pcmci_causal_summary (
    id SERIAL PRIMARY KEY,
    target_pollutant VARCHAR(20) NOT NULL,
    source_feature VARCHAR(100) NOT NULL,
    lag_h INTEGER NOT NULL,
    stations_significant INTEGER,
    mean_strength DOUBLE PRECISION,
    median_strength DOUBLE PRECISION,
    mean_p_value DOUBLE PRECISION,
    UNIQUE (target_pollutant, source_feature, lag_h)
);
