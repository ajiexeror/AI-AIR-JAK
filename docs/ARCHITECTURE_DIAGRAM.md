# JAK-AIR AI — Architecture & Database Diagrams

## 1. System & Docker Architecture

```mermaid
flowchart LR
    User["User / Browser (localhost:8501)"] --> App["Streamlit App (jakair_app)"]
    App --> Engine["TransformerNumpyEngine (src/transformer_numpy.py)"]
    Engine --> Weights["Keras Weights (.h5)"]
    App --> DataSvc["Data Service (src/data_service.py)"]
    DataSvc -->|"DATABASE_URL"| DB["PostgreSQL 16 (jakair_postgres:5432)"]
    DataSvc -->|"Fallback"| CSV["CSV Datasets (data/*.csv)"]
    Seed["db/seed_db.py"] -->|"Initializes & Seeds"| DB
    Schema["db/init/01_schema.sql"] -->|"Auto-init on first boot"| DB
```

## 2. Database Entity-Relationship Diagram (Research Methodology)

```mermaid
erDiagram
    aqms_stations ||--o{ hourly_observations : "has"
    aqms_stations ||--o{ model_predictions : "receives"
    aqms_stations ||--o{ model_evaluation_metrics : "evaluated_at"
    preprocessing_runs ||--o{ model_registry : "feeds"
    model_registry ||--o{ model_predictions : "generates"
    model_registry ||--o{ model_evaluation_splits : "evaluated_on"
    model_registry ||--o{ model_evaluation_metrics : "scored_in"
    model_registry ||--o{ shap_feature_importance : "explained_by"

    aqms_stations {
        int station_id PK
        varchar station_name
        float latitude
        float longitude
        float x_km
        float y_km
        varchar land_use_context
    }

    hourly_observations {
        int id PK
        int station_id FK
        varchar station_name
        timestamp observed_at
        float speed
        float congestion_level
        float temperature
        float humidity
        float wind_speed
        float pm10
        float pm2_5
        float so2
        float co
        float o3
        float no2
    }

    preprocessing_runs {
        int run_id PK
        varchar dataset_name
        int sequence_length
        int feature_count
        varchar normalization_method
    }

    model_registry {
        int model_id PK
        varchar model_name
        varchar architecture_type
        varchar input_shape
        varchar weights_path
        int preprocessing_run_id FK
    }

    model_predictions {
        int prediction_id PK
        int model_id FK
        int station_id FK
        timestamp observed_at
        varchar scenario_type
        float pm10_pred
        float pm2_5_pred
        float no2_pred
    }

    model_evaluation_splits {
        int id PK
        int model_id FK
        varchar split_name
        float rmse
        float mae
        float r2_flattened
    }

    model_evaluation_metrics {
        int id PK
        int model_id FK
        varchar pollutant
        int station_id FK
        float rmse
        float mae
        float r2
    }

    shap_feature_importance {
        int id PK
        int model_id FK
        varchar pollutant
        varchar feature_name
        float mean_abs_shap
    }

    pcmci_causal_summary {
        int id PK
        varchar target_pollutant
        varchar source_feature
        int lag_h
        int stations_significant
        float mean_strength
        float mean_p_value
    }
```
