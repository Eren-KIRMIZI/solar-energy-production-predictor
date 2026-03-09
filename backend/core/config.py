from pydantic_settings import BaseSettings
from typing import List

class Settings(BaseSettings):
    MONGODB_URI: str = "mongodb://localhost:27017"
    DB_NAME: str = "solariq"
    NASA_API_BASE: str = "https://power.larc.nasa.gov/api"
    NOMINATIM_BASE: str = "https://nominatim.openstreetmap.org"
    CACHE_TTL_HOURS: int = 24
    CORS_ORIGINS: str = "*"

    class Config:
        env_file = ".env"

settings = Settings()
