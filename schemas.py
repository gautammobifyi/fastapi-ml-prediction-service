from pydantic import BaseModel, Field


class PredictionRequest(BaseModel):
    duration: int = Field(gt=0, lt=300)
    pulse: int = Field(gt=40, lt=200)
    maxpulse: int = Field(gt=60, lt=220)


class PredictionResponse(BaseModel):
    predicted_calories: float


class FareRequest(BaseModel):
    distance_km: float = Field(gt=0, le=500, description="Trip distance in km")
    duration_min: float = Field(ge=0, le=600, description="Trip duration in minutes")
    base_fee: float = Field(gt=0, description="Base fare for vehicle/city")
    city_name: str | None = Field(default=None, description="City name for categorical feature")
    vehicle_type_name: str | None = Field(default=None, description="Vehicle type name for categorical feature")


class FareResponse(BaseModel):
    predicted_fare: float


class EtaRequest(BaseModel):
    distance_km: float = Field(gt=0, le=100, description="Distance from driver to pickup in km")
    hour: int = Field(ge=0, le=23, description="Hour of day (0-23)")
    day_of_week: str = Field(description="Day name e.g. Monday, Tuesday")
    traffic_level: str = Field(description="Traffic level e.g. low, medium, heavy")
    city_name: str = Field(description="City name e.g. Bengaluru")


class EtaResponse(BaseModel):
    eta_minutes: float = Field(description="Predicted minutes for driver to reach pickup")