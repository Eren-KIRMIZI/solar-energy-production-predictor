import httpx
import logging
from datetime import datetime
from typing import Optional, Tuple, List
from core.config import settings

logger = logging.getLogger(__name__)

# Türkiye şehirlerinin koordinatları (fallback)
KNOWN_CITIES = {
    "konya":      (37.87, 32.48), "ankara":    (39.93, 32.86),
    "istanbul":   (41.01, 28.97), "izmir":     (38.42, 27.14),
    "antalya":    (36.90, 30.71), "bursa":     (40.19, 29.06),
    "adana":      (37.00, 35.32), "gaziantep": (37.07, 37.38),
    "kayseri":    (38.72, 35.49), "mersin":    (36.81, 34.64),
    "diyarbakir": (37.91, 40.22), "şanlıurfa": (37.16, 38.80),
    "sanlıurfa":  (37.16, 38.80), "sanliurfa": (37.16, 38.80),
    "samsun":     (41.29, 36.33), "trabzon":   (41.00, 39.72),
    "erzurum":    (39.91, 41.27), "van":       (38.50, 43.38),
    "malatya":    (38.35, 38.32), "eskişehir": (39.77, 30.52),
    "eskisehir":  (39.77, 30.52), "denizli":   (37.77, 29.09),
    "mugla":      (37.22, 28.36), "muğla":     (37.22, 28.36),
}

# Referans güneş verileri (NASA POWER fallback)
REFERENCE_SOLAR_DATA = {
    "şanlıurfa": {"radiation": 5.45, "sunshine": 9.8, "cloud": 18, "temp": 20.5, "score": 97, "region": "Güneydoğu Anadolu"},
    "antalya":   {"radiation": 5.38, "sunshine": 9.5, "cloud": 22, "temp": 19.8, "score": 95, "region": "Akdeniz"},
    "mersin":    {"radiation": 5.30, "sunshine": 9.3, "cloud": 23, "temp": 19.5, "score": 93, "region": "Akdeniz"},
    "adana":     {"radiation": 5.22, "sunshine": 9.1, "cloud": 25, "temp": 19.0, "score": 91, "region": "Akdeniz"},
    "diyarbakır":{"radiation": 5.18, "sunshine": 9.0, "cloud": 26, "temp": 17.5, "score": 89, "region": "Güneydoğu Anadolu"},
    "konya":     {"radiation": 5.05, "sunshine": 8.7, "cloud": 28, "temp": 12.8, "score": 86, "region": "İç Anadolu"},
    "gaziantep": {"radiation": 5.02, "sunshine": 8.6, "cloud": 29, "temp": 16.8, "score": 85, "region": "Güneydoğu Anadolu"},
    "muğla":     {"radiation": 4.98, "sunshine": 8.5, "cloud": 30, "temp": 17.5, "score": 84, "region": "Ege"},
    "denizli":   {"radiation": 4.92, "sunshine": 8.3, "cloud": 31, "temp": 16.8, "score": 82, "region": "Ege"},
    "malatya":   {"radiation": 4.88, "sunshine": 8.2, "cloud": 32, "temp": 14.2, "score": 80, "region": "Doğu Anadolu"},
    "izmir":     {"radiation": 4.82, "sunshine": 8.0, "cloud": 34, "temp": 17.8, "score": 78, "region": "Ege"},
    "kayseri":   {"radiation": 4.75, "sunshine": 7.8, "cloud": 35, "temp": 10.5, "score": 75, "region": "İç Anadolu"},
    "van":       {"radiation": 4.68, "sunshine": 7.6, "cloud": 36, "temp": 7.8,  "score": 72, "region": "Doğu Anadolu"},
    "eskişehir": {"radiation": 4.52, "sunshine": 7.2, "cloud": 38, "temp": 11.2, "score": 68, "region": "İç Anadolu"},
    "ankara":    {"radiation": 4.45, "sunshine": 7.0, "cloud": 40, "temp": 12.0, "score": 65, "region": "İç Anadolu"},
    "bursa":     {"radiation": 4.22, "sunshine": 6.5, "cloud": 45, "temp": 14.5, "score": 58, "region": "Marmara"},
    "erzurum":   {"radiation": 4.15, "sunshine": 6.3, "cloud": 46, "temp": 5.2,  "score": 55, "region": "Doğu Anadolu"},
    "istanbul":  {"radiation": 3.98, "sunshine": 6.0, "cloud": 52, "temp": 14.0, "score": 48, "region": "Marmara"},
    "samsun":    {"radiation": 3.72, "sunshine": 5.5, "cloud": 60, "temp": 14.2, "score": 38, "region": "Karadeniz"},
    "trabzon":   {"radiation": 3.45, "sunshine": 5.0, "cloud": 68, "temp": 14.0, "score": 28, "region": "Karadeniz"},
}

MONTHLY_FACTORS = [0.55, 0.65, 0.85, 1.05, 1.25, 1.40, 1.45, 1.38, 1.18, 0.90, 0.65, 0.50]


async def geocode_city(city: str) -> Tuple[Optional[float], Optional[float], str]:
    """Şehir adından koordinat al. Önce bilinen listede ara, sonra Nominatim."""
    city_lower = city.lower().strip()

    # Bilinen şehirlerde ara
    for key, (lat, lon) in KNOWN_CITIES.items():
        if key in city_lower or city_lower in key:
            display = city.title()
            for ref_key in REFERENCE_SOLAR_DATA:
                if ref_key in city_lower or city_lower in ref_key:
                    display = ref_key.title()
                    break
            return lat, lon, display

    # Nominatim geocoding
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                f"{settings.NOMINATIM_BASE}/search",
                params={"q": f"{city}, Turkey", "format": "json", "limit": 1},
                headers={"User-Agent": "SolarIQ/1.0"}
            )
            data = resp.json()
            if data:
                lat = float(data[0]["lat"])
                lon = float(data[0]["lon"])
                display_name = data[0]["display_name"].split(",")[0].strip()
                return lat, lon, display_name
    except Exception as e:
        logger.warning(f"Nominatim geocoding başarısız: {e}")

    return None, None, city


async def fetch_nasa_radiation(lat: float, lon: float) -> Tuple[Optional[float], Optional[List[float]]]:
    """NASA POWER API'den aylık güneş radyasyonu çek."""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(
                f"{settings.NASA_API_BASE}/temporal/monthly/point",
                params={
                    "parameters": "ALLSKY_SFC_SW_DWN",
                    "community": "RE",
                    "longitude": round(lon, 4),
                    "latitude": round(lat, 4),
                    "start": "20200101",
                    "end": "20221231",
                    "format": "JSON"
                }
            )
            data = resp.json()
            vals = data.get("properties", {}).get("parameter", {}).get("ALLSKY_SFC_SW_DWN", {})

            if not vals:
                return None, None

            # Aylık ortalamaları hesapla (3 yıl)
            monthly_sums = {i: [] for i in range(1, 13)}
            for key, val in vals.items():
                if not key.endswith("13") and val > 0:
                    month = int(key[4:6])
                    monthly_sums[month].append(val)

            monthly_avg = []
            for m in range(1, 13):
                values = monthly_sums[m]
                avg = sum(values) / len(values) if values else 0
                monthly_avg.append(round(avg, 3))

            if all(v == 0 for v in monthly_avg):
                return None, None

            annual_avg = sum(monthly_avg) / 12
            return round(annual_avg, 3), monthly_avg

    except Exception as e:
        logger.warning(f"NASA API hatası: {e}")
        return None, None


def get_reference_data(city_name: str) -> Optional[dict]:
    """Referans veri setinden şehir verisi al."""
    city_lower = city_name.lower().strip()
    for key, data in REFERENCE_SOLAR_DATA.items():
        if key in city_lower or city_lower in key:
            return data
    return None


def calculate_production(
    radiation: float,
    panel_area: float,
    panel_efficiency: float,
    system_loss: float,
    monthly_radiation: Optional[List[float]] = None
) -> dict:
    """Güneş paneli üretim hesaplama."""
    eff = panel_efficiency / 100
    loss = system_loss / 100

    daily_kwh = radiation * panel_area * eff * (1 - loss)
    monthly_kwh = daily_kwh * 30.5
    annual_kwh = daily_kwh * 365
    annual_savings = annual_kwh * 2.8  # ~2.8 TL/kWh

    # Aylık dağılım
    if monthly_radiation and len(monthly_radiation) == 12:
        monthly_breakdown = [
            round(r * panel_area * eff * (1 - loss) * 30.5, 2)
            for r in monthly_radiation
        ]
    else:
        monthly_breakdown = [
            round(daily_kwh * f * 30.5, 2)
            for f in MONTHLY_FACTORS
        ]

    return {
        "daily_kwh": round(daily_kwh, 3),
        "monthly_kwh": round(monthly_kwh, 2),
        "annual_kwh": round(annual_kwh, 2),
        "annual_savings_tl": round(annual_savings, 2),
        "monthly_breakdown": monthly_breakdown
    }
