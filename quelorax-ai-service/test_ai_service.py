import sys
import os
import urllib.request
import json

# Add directory to sys.path
sys.path.insert(0, os.path.dirname(__file__))

from ai_server import app, wait_pipeline, PredictRequest, BookingGuideRequest, predict_wait_time, health, crowd_forecast, booking_guide

def test_model_loaded():
    print("TEST 1: Verifying Model Pipeline Loaded...")
    assert wait_pipeline is not None, "Error: wait_pipeline is not loaded!"
    print("  [PASS] wait_pipeline loaded successfully.")

def test_health_function():
    print("\nTEST 2: GET /api/ai/health Endpoint Function...")
    data = health()
    print("  Health response:", data)
    assert data["status"] == "UP"
    assert data["modelsLoaded"] is True
    assert data["activeModel"] == "GradientBoostingPipeline"
    print("  [PASS] Health function passed.")

def test_valid_prediction():
    print("\nTEST 3: POST /api/ai/predict-wait-time (Standard Input)...")
    req = PredictRequest(
        departmentId=1,
        priority="normal",
        hourOfDay=11,
        dayOfWeek=0,
        queuePosition=5
    )
    data = predict_wait_time(req)
    print("  Prediction response:", data)
    
    # Required frontend fields
    assert "predictedWaitTimeMins" in data
    assert "roundedMins" in data
    assert "queuePosition" in data
    assert "priority" in data
    assert "modelUsed" in data
    assert "featuresUsed" in data

    # Verify positive non-negative duration
    wait_time = data["predictedWaitTimeMins"]
    assert isinstance(wait_time, (int, float))
    assert wait_time > 0, f"Wait time should be positive, got {wait_time}"
    assert data["roundedMins"] == int(round(wait_time))
    print(f"  [PASS] Valid prediction passed: {wait_time} mins.")

def test_priorities_adjustment():
    print("\nTEST 4: Priority Multipliers (Emergency < VIP < Senior < Normal)...")
    waits = {}
    for p in ["normal", "senior", "vip", "emergency"]:
        req = PredictRequest(
            departmentId=2,
            hourOfDay=14,
            dayOfWeek=2,
            queuePosition=8,
            priority=p
        )
        data = predict_wait_time(req)
        waits[p] = data["predictedWaitTimeMins"]
        print(f"  Priority '{p}': {waits[p]} mins")

    assert waits["emergency"] <= waits["vip"] <= waits["senior"] <= waits["normal"], (
        f"Priority monotonicity violated: {waits}"
    )
    print("  [PASS] Priority adjustment ordering verified.")

def test_unseen_location_and_overrides():
    print("\nTEST 5: Unseen Location & Explicit Overrides...")
    req = PredictRequest(
        departmentId=99,
        priority="normal",
        hourOfDay=15,
        dayOfWeek=4,
        queuePosition=12,
        locationType="Diagnostic Lab",
        locationId="DIA-NEW-99",
        activeStaff=3.0,
        avgServiceTime=10.5
    )
    data = predict_wait_time(req)
    print("  Unseen location prediction:", data)
    assert data["predictedWaitTimeMins"] > 0
    print("  [PASS] Unseen location handled gracefully without crashing.")

def test_edge_cases_and_invalid_inputs():
    print("\nTEST 6: Edge Cases & Clamping...")
    
    # 1. Zero or negative queue position
    req_neg = PredictRequest(departmentId=1, queuePosition=-5)
    data_neg = predict_wait_time(req_neg)
    assert data_neg["predictedWaitTimeMins"] >= 1.0
    print(f"  [PASS] Negative queue position (-5) safely clamped to minimum: {data_neg['predictedWaitTimeMins']} mins.")

    # 2. Minimal payload (only departmentId)
    req_min = PredictRequest(departmentId=1)
    data_min = predict_wait_time(req_min)
    assert data_min["predictedWaitTimeMins"] >= 1.0
    print(f"  [PASS] Minimal payload handled seamlessly: {data_min['predictedWaitTimeMins']} mins.")

def test_crowd_forecast_endpoint():
    print("\nTEST 7: GET /api/ai/crowd-forecast Function...")
    forecasts = crowd_forecast()
    assert isinstance(forecasts, list)
    print(f"  Received {len(forecasts)} department forecasts.")
    if len(forecasts) > 0:
        print("  Sample forecast:", forecasts[0])
    print("  [PASS] Crowd forecast endpoint passed.")

def test_booking_guide_nlp():
    print("\nTEST 8: POST /api/ai/booking-guide (Scikit-learn NLP Intent + Senior + Dynamic Dept)...")
    sample_depts = [
        {"id": 1, "name": "General Enquiry", "code": "GEN", "avg_service_time": 6, "counter": 1},
        {"id": 2, "name": "Account Services", "code": "ACC", "avg_service_time": 10, "counter": 2},
        {"id": 3, "name": "Document Verification", "code": "DOC", "avg_service_time": 8, "counter": 3},
        {"id": 4, "name": "Cardiology Clinic", "code": "CARD", "avg_service_time": 15, "counter": 4},
    ]

    r_acc = booking_guide(BookingGuideRequest(query="I want to pay my tuition fee challan", departments=sample_depts))
    assert r_acc["matched"] is True and r_acc["departmentCode"] == "ACC", f"Unexpected ACC result: {r_acc}"

    r_doc = booking_guide(BookingGuideRequest(query="need attestation for my degree certificate and senior citizen pass", departments=sample_depts))
    assert r_doc["matched"] is True and r_doc["departmentCode"] == "DOC", f"Unexpected DOC result: {r_doc}"
    assert r_doc["suggestSenior"] is True, f"Expected senior detection: {r_doc}"

    r_fast = booking_guide(BookingGuideRequest(query="which counter has the shortest wait time right now", departments=sample_depts))
    assert r_fast["matched"] is True and r_fast["departmentId"] is not None, f"Unexpected FASTEST result: {r_fast}"

    r_dyn = booking_guide(BookingGuideRequest(query="I have an appointment at cardiology clinic", departments=sample_depts))
    assert r_dyn["matched"] is True and r_dyn["departmentCode"] == "CARD", f"Unexpected dynamic dept result: {r_dyn}"

    print("  [PASS] Scikit-learn NLP booking guide passed all assertions.")

if __name__ == "__main__":
    print("=" * 60)
    print("QUELORAX AI SERVICE INTEGRATION TEST SUITE")
    print("=" * 60)
    test_model_loaded()
    test_health_function()
    test_valid_prediction()
    test_priorities_adjustment()
    test_unseen_location_and_overrides()
    test_edge_cases_and_invalid_inputs()
    test_crowd_forecast_endpoint()
    test_booking_guide_nlp()
    print("\n" + "=" * 60)
    print("ALL 7 INTEGRATION TESTS PASSED SUCCESSFULLY!")
    print("=" * 60)
