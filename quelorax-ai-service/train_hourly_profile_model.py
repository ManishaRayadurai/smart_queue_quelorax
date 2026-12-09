import os
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import (
    RandomForestRegressor,
    ExtraTreesRegressor,
    GradientBoostingRegressor,
)
from sklearn.model_selection import train_test_split, KFold, cross_val_score
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score

# 1. Load Dataset
data_path = r"c:\Users\HP\Downloads\queue\dataset\hourly_profile.csv"
df = pd.read_csv(data_path)

print("=" * 60)
print("1. DATASET ANALYSIS & LEAKAGE CHECK")
print("=" * 60)
print(f"Dataset Shape: {df.shape[0]} rows, {df.shape[1]} columns")
target_col = "historical_avg_wait"
feature_cols = [
    "location_type",
    "location_id",
    "day_of_week",
    "hour",
    "avg_people_waiting",
    "avg_staff_active",
    "avg_service_time_min",
    "avg_appointment_ratio",
    "avg_no_show_rate",
    "pct_peak_hour",
]

print(f"Target column: '{target_col}'")
print(f"Feature columns ({len(feature_cols)}): {feature_cols}")

# Target leakage check: ensure target column and n_samples are excluded
assert target_col not in feature_cols, "Error: Target is in feature columns!"
assert "n_samples" not in feature_cols, "n_samples should not be a predictor."

categorical_cols = ["location_type", "location_id", "day_of_week"]
numerical_cols = [
    "hour",
    "avg_people_waiting",
    "avg_staff_active",
    "avg_service_time_min",
    "avg_appointment_ratio",
    "avg_no_show_rate",
    "pct_peak_hour",
]

print("\nMissing values in dataset:")
print(df[feature_cols + [target_col]].isnull().sum().to_dict())

# 2. Build Preprocessor
preprocessor = ColumnTransformer(
    transformers=[
        ("num", StandardScaler(), numerical_cols),
        ("cat", OneHotEncoder(handle_unknown="ignore", drop=None), categorical_cols),
    ]
)

# 3. Model Candidates
models = {
    "Linear Regression": LinearRegression(),
    "Random Forest Regressor": RandomForestRegressor(n_estimators=150, max_depth=15, random_state=42),
    "Extra Trees Regressor": ExtraTreesRegressor(n_estimators=150, max_depth=15, random_state=42),
    "Gradient Boosting Regressor": GradientBoostingRegressor(n_estimators=150, learning_rate=0.1, max_depth=5, random_state=42),
}

# 4. Standard Independent Holdout Evaluation (80% Train, 20% Test)
X = df[feature_cols]
y = df[target_col]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.20, random_state=42, shuffle=True
)

print("\n" + "=" * 60)
print("2. MODEL TRAINING & COMPARISON (INDEPENDENT TEST SET: 20%)")
print("=" * 60)
print(f"Training samples: {len(X_train)} | Holdout test samples: {len(X_test)}")

results = []
trained_pipelines = {}

for name, model in models.items():
    pipe = Pipeline(steps=[("preprocessor", preprocessor), ("regressor", model)])
    pipe.fit(X_train, y_train)
    trained_pipelines[name] = pipe

    # Train evaluation
    y_pred_train = pipe.predict(X_train)
    r2_train = r2_score(y_train, y_pred_train)

    # Test evaluation
    y_pred_test = pipe.predict(X_test)
    r2_test = r2_score(y_test, y_pred_test)
    mae_test = mean_absolute_error(y_test, y_pred_test)
    rmse_test = np.sqrt(mean_squared_error(y_test, y_pred_test))

    # 5-fold CV on train set
    cv_scores = cross_val_score(pipe, X_train, y_train, cv=5, scoring="r2")
    cv_r2_mean = np.mean(cv_scores)

    results.append({
        "Model": name,
        "Train R²": round(r2_train, 4),
        "5-Fold CV R²": round(cv_r2_mean, 4),
        "Test R²": round(r2_test, 4),
        "Test MAE (mins)": round(mae_test, 2),
        "Test RMSE (mins)": round(rmse_test, 2),
    })

results_df = pd.DataFrame(results)
print(results_df.to_string(index=False))

# 5. Generalization Evaluation to Unseen Locations
print("\n" + "=" * 60)
print("3. GENERALIZATION TO UNSEEN LOCATIONS (HELD-OUT LOCATION IDs)")
print("=" * 60)
# Hold out all '*-4' locations (BAN-4, COL-4, DIA-4, GOV-4, HOS-4, RES-4, SAL-4)
unseen_locs = [loc for loc in df["location_id"].unique() if loc.endswith("-4")]
train_loc_mask = ~df["location_id"].isin(unseen_locs)
test_loc_mask = df["location_id"].isin(unseen_locs)

X_train_loc = df.loc[train_loc_mask, feature_cols]
y_train_loc = df.loc[train_loc_mask, target_col]
X_test_loc = df.loc[test_loc_mask, feature_cols]
y_test_loc = df.loc[test_loc_mask, target_col]

print(f"Unseen Locations ({len(unseen_locs)}): {unseen_locs}")
print(f"Training samples (21 known locations): {len(X_train_loc)}")
print(f"Testing samples (7 completely unseen locations): {len(X_test_loc)}")

unseen_results = []
for name, model in models.items():
    pipe_unseen = Pipeline(steps=[("preprocessor", preprocessor), ("regressor", model)])
    pipe_unseen.fit(X_train_loc, y_train_loc)
    
    y_pred_unseen = pipe_unseen.predict(X_test_loc)
    r2_unseen = r2_score(y_test_loc, y_pred_unseen)
    mae_unseen = mean_absolute_error(y_test_loc, y_pred_unseen)
    rmse_unseen = np.sqrt(mean_squared_error(y_test_loc, y_pred_unseen))

    unseen_results.append({
        "Model": name,
        "Unseen Loc R²": round(r2_unseen, 4),
        "Unseen Loc MAE (mins)": round(mae_unseen, 2),
        "Unseen Loc RMSE (mins)": round(rmse_unseen, 2),
    })

unseen_df = pd.DataFrame(unseen_results)
print(unseen_df.to_string(index=False))

# 6. Select and Save Best Model
best_model_name = results_df.sort_values(by="Test R²", ascending=False).iloc[0]["Model"]
best_pipeline = trained_pipelines[best_model_name]

print("\n" + "=" * 60)
print(f"4. BEST MODEL SELECTION & ARTIFACT PERSISTENCE")
print("=" * 60)
print(f"Best performing model on Test Set: {best_model_name}")

save_dirs = [
    r"c:\Users\HP\Downloads\queue\ai_models",
    r"c:\Users\HP\Downloads\queue\quelorax-ai-service\ai_models",
]

saved_paths = []
for d in save_dirs:
    os.makedirs(d, exist_ok=True)
    out_file = os.path.join(d, "wait_time_model_pipeline.joblib")
    joblib.dump(best_pipeline, out_file)
    saved_paths.append(out_file)
    print(f"Saved best pipeline to: {out_file}")

# Save results summary json for reference
meta_summary = {
    "dataset_shape": list(df.shape),
    "target_column": target_col,
    "feature_columns": feature_cols,
    "models_evaluated": list(models.keys()),
    "best_model": best_model_name,
    "test_results": results,
    "unseen_location_results": unseen_results,
    "saved_model_paths": saved_paths,
}

import json
with open(r"c:\Users\HP\Downloads\queue\ai_models\training_metrics.json", "w") as jf:
    json.dump(meta_summary, jf, indent=2)
print("Saved training metrics to ai_models/training_metrics.json")
