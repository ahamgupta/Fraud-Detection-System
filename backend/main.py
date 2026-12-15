import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
import joblib
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from xgboost import XGBClassifier
from schemas import FEATURES, PredictRequest, PredictResponse
logger = logging.getLogger("fraud-api")
logging.basicConfig(level=logging.INFO)
MODEL_DIR = Path(__file__).parent / "model"
BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
state = {"model": None, "scaler": None, "meta": None}
def load_model():
    """Prefer native XGBoost JSON (version-safe). Fall back to joblib."""
    json_path = MODEL_DIR / "model.json"
    joblib_path = MODEL_DIR / "model.joblib"
    if json_path.exists():
        m = XGBClassifier()
        m.load_model(str(json_path))
        logger.info("Loaded model from model.json")
        return m
    if joblib_path.exists():
        logger.info("model.json not found, loading model.joblib")
        return joblib.load(joblib_path)
    raise FileNotFoundError("Neither model.json nor model.joblib found")
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load model ONCE at startup
    try:
        meta = json.loads((MODEL_DIR / "model_meta.json").read_text(encoding="utf-8"))
        if meta["feature_names"] != FEATURES:
            raise RuntimeError(
                "Feature mismatch! model_meta.json feature_names differ from schemas.FEATURES. "
                "Update FEATURES in backend/schemas.py to match."
            )
        state["model"] = load_model()
        state["scaler"] = joblib.load(MODEL_DIR / "scaler.joblib")
        state["meta"] = meta
        logger.info("Ready: %s | threshold=%.4f", meta["model_name"], meta["threshold"])
    except FileNotFoundError as e:
        logger.warning("Model files missing in %s: %s", MODEL_DIR, e)
    except Exception:
        logger.exception("Model loading FAILED. API will run but /predict will return 503.")
    yield
app = FastAPI(title="Fraud Detection API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # dev only; restrict to your frontend URL in production
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
@app.get("/health")
def health():
    return {"status": "ok", "model_loaded": state["model"] is not None}
@app.get("/meta")
def meta():
    if state["meta"] is None:
        raise HTTPException(status_code=503, detail="Model not loaded. Add model files and restart.")
    return {
        "feature_names": state["meta"]["feature_names"],
        "threshold": state["meta"]["threshold"],
        "model_name": state["meta"]["model_name"],
        "metrics": state["meta"].get("metrics", {}),
    }
@app.post("/predict", response_model=PredictResponse)
def predict(payload: PredictRequest):
    if state["model"] is None:
        raise HTTPException(status_code=503, detail="Model not loaded. Add model files and restart.")
    data = payload.model_dump()
    names = state["meta"]["feature_names"]
    x = np.array([[data[n] for n in names]], dtype=float)   # exact training order
    x_scaled = state["scaler"].transform(x)
    proba = float(state["model"].predict_proba(x_scaled)[0, 1])
    threshold = float(state["meta"]["threshold"])
    is_fraud = proba >= threshold
    return PredictResponse(
        probability=round(proba, 6),
        label="FRAUD" if is_fraud else "SAFE",
        is_fraud=is_fraud,
        threshold=threshold,
        model_name=state["meta"]["model_name"],
    )
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")