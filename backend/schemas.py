from pydantic import BaseModel, ConfigDict, Field, create_model
# Must match "feature_names" in model_meta.json (same names, same order).
FEATURES = ["Time"] + [f"V{i}" for i in range(1, 29)] + ["Amount"]
def _field_def(name: str):
    if name in ("Time", "Amount"):
        return (float, Field(..., ge=0, description=f"{name} (>= 0)"))
    return (float, Field(..., description=f"Feature {name}"))
PredictRequest = create_model(
    "PredictRequest",
    __config__=ConfigDict(extra="forbid"),
    **{name: _field_def(name) for name in FEATURES},
)
class PredictResponse(BaseModel):
    probability: float
    label: str
    is_fraud: bool
    threshold: float
    model_name: str