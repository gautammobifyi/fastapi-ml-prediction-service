from pydantic import BaseModel, Field

class PredictionRequest(BaseModel):
    duration: int = Field(gt=0, lt=300)
    pulse: int = Field(gt=40, lt=200)
    maxpulse: int = Field(gt=60, lt=220)

class PredictionResponse(BaseModel):
    predicted_calories: float