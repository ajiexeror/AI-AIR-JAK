-- AI AIR-JAK Traffic Sources & Combined Nearest-Timeframe Schema
-- Supports Dishub DKI Sensor LIDAR (SPLL Murata25) + TomTom Area Analysis GeoJSON

CREATE TABLE IF NOT EXISTS dishub_lidar_hourly (
    id SERIAL PRIMARY KEY,
    location_code VARCHAR(64) NOT NULL,
    observed_at TIMESTAMP NOT NULL,
    ts1h_utc VARCHAR(40),
    kecepatan DOUBLE PRECISION,
    vol_knd INTEGER,
    vol_mobil INTEGER,
    vol_motor INTEGER,
    vol_bustruk INTEGER,
    vol_smp DOUBLE PRECISION,
    source_file VARCHAR(255),
    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (location_code, observed_at)
);

CREATE INDEX IF NOT EXISTS idx_dishub_lidar_time
    ON dishub_lidar_hourly (observed_at);

CREATE TABLE IF NOT EXISTS tomtom_traffic_hourly (
    id SERIAL PRIMARY KEY,
    station_id INTEGER REFERENCES aqms_stations(station_id) ON DELETE CASCADE,
    station_name VARCHAR(100) NOT NULL,
    spku_name VARCHAR(120),
    observed_at TIMESTAMP NOT NULL,
    speed DOUBLE PRECISION,
    free_flow_speed DOUBLE PRECISION,
    congestion_level DOUBLE PRECISION,
    travel_time DOUBLE PRECISION,
    distance_driven_km DOUBLE PRECISION,
    network_length_km DOUBLE PRECISION,
    buffer_km DOUBLE PRECISION DEFAULT 2.0,
    source_file VARCHAR(255),
    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (station_name, observed_at)
);

CREATE INDEX IF NOT EXISTS idx_tomtom_traffic_station_time
    ON tomtom_traffic_hourly (station_name, observed_at);

CREATE TABLE IF NOT EXISTS combined_traffic_hourly (
    id SERIAL PRIMARY KEY,
    station_id INTEGER REFERENCES aqms_stations(station_id) ON DELETE CASCADE,
    station_name VARCHAR(100) NOT NULL,
    observed_at TIMESTAMP NOT NULL,
    dishub_matched_at TIMESTAMP,
    time_diff_minutes DOUBLE PRECISION,
    -- TomTom 2 km AQMS catchment metrics
    tomtom_speed_kmh DOUBLE PRECISION,
    tomtom_free_flow_kmh DOUBLE PRECISION,
    tomtom_congestion_pct DOUBLE PRECISION,
    tomtom_travel_time DOUBLE PRECISION,
    tomtom_distance_driven_km DOUBLE PRECISION,
    tomtom_network_length_km DOUBLE PRECISION,
    -- Dishub DKI LIDAR citywide hourly aggregate (nearest timeframe)
    dishub_sensor_count INTEGER,
    dishub_avg_speed_kmh DOUBLE PRECISION,
    dishub_total_vol_knd INTEGER,
    dishub_avg_vol_knd DOUBLE PRECISION,
    dishub_avg_vol_mobil DOUBLE PRECISION,
    dishub_avg_vol_motor DOUBLE PRECISION,
    dishub_avg_vol_bustruk DOUBLE PRECISION,
    dishub_avg_vol_smp DOUBLE PRECISION,
    -- Cross-source diagnostic
    speed_delta_tomtom_vs_dishub DOUBLE PRECISION,
    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (station_name, observed_at)
);

CREATE INDEX IF NOT EXISTS idx_combined_traffic_station_time
    ON combined_traffic_hourly (station_name, observed_at);
