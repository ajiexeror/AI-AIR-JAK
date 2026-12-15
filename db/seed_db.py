import os
from pathlib import Path
import pandas as pd
from sqlalchemy import create_engine, text

BASE = Path(__file__).resolve().parent.parent
DATA_DIR = BASE / "data"


def get_database_url() -> str:
    return os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg2://jakair:jakair_secret@localhost:5432/jakair_db",
    )


def seed_all():
    engine = create_engine(get_database_url())

    with engine.begin() as conn:
        # 1. Seed aqms_stations
        stations_df = pd.read_csv(DATA_DIR / "stations.csv")
        for _, row in stations_df.iterrows():
            conn.execute(
                text(
                    """
                    INSERT INTO aqms_stations (station_id, station_name, latitude, longitude, x_km, y_km)
                    VALUES (:station_id, :station_name, :latitude, :longitude, :x_km, :y_km)
                    ON CONFLICT (station_id) DO UPDATE SET
                        station_name = EXCLUDED.station_name,
                        latitude = EXCLUDED.latitude,
                        longitude = EXCLUDED.longitude,
                        x_km = EXCLUDED.x_km,
                        y_km = EXCLUDED.y_km
                    """
                ),
                {
                    "station_id": int(row["Station_ID"]),
                    "station_name": str(row["Station_Name"]),
                    "latitude": float(row["Latitude"]),
                    "longitude": float(row["Longitude"]),
                    "x_km": float(row["x_km"]),
                    "y_km": float(row["y_km"]),
                },
            )

        # 2. Seed preprocessing_runs & model_registry
        conn.execute(
            text(
                """
                INSERT INTO preprocessing_runs (run_id, dataset_name, sequence_length, feature_count)
                VALUES (1, 'AQI_Jakarta_2024_operational.csv', 1, 22)
                ON CONFLICT DO NOTHING
                """
            )
        )
        conn.execute(
            text(
                """
                INSERT INTO model_registry (model_id, model_name, architecture_type, input_shape, weights_path, preprocessing_run_id, notes)
                VALUES (
                    1,
                    'JAK-AIR-Transformer-v0.6',
                    'Transformer',
                    '(N, 1, 22)',
                    'model/best_model_Transformer.weights.h5',
                    1,
                    'One-timestep pathway reproducing trained Keras weights'
                )
                ON CONFLICT (model_name) DO NOTHING
                """
            )
        )

        # 3. Seed hourly_observations (skip if already populated)
        obs_count = conn.execute(text("SELECT COUNT(*) FROM hourly_observations")).scalar()
        if obs_count == 0:
            obs_df = pd.read_csv(DATA_DIR / "AQI_Jakarta_2024_operational.csv")
            obs_df["datetime"] = pd.to_datetime(obs_df["datetime"], errors="coerce")
            obs_df = obs_df.dropna(subset=["datetime"])
            obs_df = obs_df.rename(
                columns={
                    "Station_ID": "station_id",
                    "Station_Name": "station_name",
                    "Date": "obs_date",
                    "Waktu": "obs_time",
                    "datetime": "observed_at",
                    "Speed": "speed",
                    "Congestion Level": "congestion_level",
                    "Temperature": "temperature",
                    "Dew Point": "dew_point",
                    "Humidity": "humidity",
                    "Wind Speed": "wind_speed",
                    "Pressure": "pressure",
                    "PM10": "pm10",
                    "PM2.5": "pm2_5",
                    "SO2": "so2",
                    "CO": "co",
                    "O3": "o3",
                    "NO2": "no2",
                    "PM10_lag_1": "pm10_lag_1",
                    "PM2.5_lag_1": "pm2_5_lag_1",
                    "SO2_lag_1": "so2_lag_1",
                    "CO_lag_1": "co_lag_1",
                    "O3_lag_1": "o3_lag_1",
                    "NO2_lag_1": "no2_lag_1",
                    "Temperature_lag_1": "temperature_lag_1",
                    "Dew Point_lag_1": "dew_point_lag_1",
                    "Humidity_lag_1": "humidity_lag_1",
                    "Wind Speed_lag_1": "wind_speed_lag_1",
                    "Pressure_lag_1": "pressure_lag_1",
                    "Speed_lag_1": "speed_lag_1",
                    "Congestion Level_lag_1": "congestion_level_lag_1",
                }
            )
            obs_df["station_id"] = obs_df["station_id"].astype(int)
            cols = [
                "station_id", "station_name", "observed_at", "obs_date", "obs_time",
                "speed", "congestion_level", "temperature", "dew_point", "humidity",
                "wind_speed", "pressure", "x_km", "y_km", "hour", "dayofweek",
                "pm10", "pm2_5", "so2", "co", "o3", "no2",
                "pm10_lag_1", "pm2_5_lag_1", "so2_lag_1", "co_lag_1", "o3_lag_1", "no2_lag_1",
                "temperature_lag_1", "dew_point_lag_1", "humidity_lag_1",
                "wind_speed_lag_1", "pressure_lag_1", "speed_lag_1", "congestion_level_lag_1",
            ]
            obs_df[cols].to_sql("hourly_observations", conn, if_exists="append", index=False, chunksize=1000)

        # 4. Seed model_evaluation_splits
        splits_count = conn.execute(text("SELECT COUNT(*) FROM model_evaluation_splits")).scalar()
        if splits_count == 0:
            splits_df = pd.read_csv(DATA_DIR / "runtime_validation_summary.csv")
            for _, row in splits_df.iterrows():
                conn.execute(
                    text(
                        """
                        INSERT INTO model_evaluation_splits (model_id, split_name, rmse, mae, r2_flattened)
                        VALUES (1, :split_name, :rmse, :mae, :r2_flattened)
                        """
                    ),
                    {
                        "split_name": str(row["Split"]),
                        "rmse": float(row["RMSE"]),
                        "mae": float(row["MAE"]),
                        "r2_flattened": float(row["R2_flattened"]),
                    },
                )

        # 5. Seed model_evaluation_metrics
        metrics_count = conn.execute(text("SELECT COUNT(*) FROM model_evaluation_metrics")).scalar()
        if metrics_count == 0:
            metrics_df = pd.read_csv(DATA_DIR / "runtime_test_metrics_per_pollutant.csv")
            for _, row in metrics_df.iterrows():
                conn.execute(
                    text(
                        """
                        INSERT INTO model_evaluation_metrics (model_id, pollutant, rmse, mae, r2)
                        VALUES (1, :pollutant, :rmse, :mae, :r2)
                        """
                    ),
                    {
                        "pollutant": str(row["Pollutant"]),
                        "rmse": float(row["RMSE"]),
                        "mae": float(row["MAE"]),
                        "r2": float(row["R2"]),
                    },
                )

        # 6. Seed shap_feature_importance
        shap_files = {
            "PM10": "shap_importance_PM10.csv",
            "PM2.5": "shap_importance_PM2_5.csv",
            "SO2": "shap_importance_SO2.csv",
            "CO": "shap_importance_CO.csv",
            "O3": "shap_importance_O3.csv",
            "NO2": "shap_importance_NO2.csv",
        }
        for pollutant, fname in shap_files.items():
            fpath = DATA_DIR / fname
            if fpath.exists():
                sdf = pd.read_csv(fpath)
                for _, row in sdf.iterrows():
                    conn.execute(
                        text(
                            """
                            INSERT INTO shap_feature_importance (model_id, pollutant, feature_name, mean_abs_shap)
                            VALUES (1, :pollutant, :feature_name, :mean_abs_shap)
                            ON CONFLICT (model_id, pollutant, feature_name) DO UPDATE SET
                                mean_abs_shap = EXCLUDED.mean_abs_shap
                            """
                        ),
                        {
                            "pollutant": pollutant,
                            "feature_name": str(row["Feature"]),
                            "mean_abs_shap": float(row["Mean_Abs_SHAP"]),
                        },
                    )

        # 7. Seed pcmci_causal_summary
        pcmci_path = DATA_DIR / "PCMCI_AQI_Jakarta_2024_Global_Summary.csv"
        if pcmci_path.exists():
            pdf = pd.read_csv(pcmci_path)
            for _, row in pdf.iterrows():
                conn.execute(
                    text(
                        """
                        INSERT INTO pcmci_causal_summary (
                            target_pollutant, source_feature, lag_h,
                            stations_significant, mean_strength, median_strength, mean_p_value
                        )
                        VALUES (
                            :target_pollutant, :source_feature, :lag_h,
                            :stations_significant, :mean_strength, :median_strength, :mean_p_value
                        )
                        ON CONFLICT (target_pollutant, source_feature, lag_h) DO UPDATE SET
                            stations_significant = EXCLUDED.stations_significant,
                            mean_strength = EXCLUDED.mean_strength,
                            median_strength = EXCLUDED.median_strength,
                            mean_p_value = EXCLUDED.mean_p_value
                        """
                    ),
                    {
                        "target_pollutant": str(row["Target"]),
                        "source_feature": str(row["Source"]),
                        "lag_h": int(row["Lag_h"]),
                        "stations_significant": int(row["Stations_Significant"]),
                        "mean_strength": float(row["Mean_Strength"]),
                        "median_strength": float(row["Median_Strength"]),
                        "mean_p_value": float(row["Mean_p_value"]),
                    },
                )

    print("Database seeding completed successfully.")


if __name__ == "__main__":
    seed_all()
