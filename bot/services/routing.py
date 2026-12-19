"""Parallel geocoding, road routing (OSRM + tortuosity fallback), and EU EC 561/2006 transit time engine."""

import asyncio
import logging
from dataclasses import dataclass
from math import atan2, ceil, cos, radians, sin, sqrt

from bot.config import (
    EC561_BREAK_AFTER_H,
    EC561_BREAK_DURATION_H,
    EC561_DAILY_DRIVING_H,
    EC561_DAILY_REST_H,
    EQUIPMENT_PROFILES,
    LTL_CONSOLIDATION_EXTRA_H,
    ROUTE_SEPARATORS,
)
from bot.services.http_client import http_manager

logger = logging.getLogger("logistics-bot.routing")


@dataclass(frozen=True)
class GeoPoint:
    query: str
    display_name: str
    lat: float
    lon: float
    country: str
    country_code: str


@dataclass(frozen=True)
class RouteGeometry:
    origin: GeoPoint
    destination: GeoPoint
    distance_km: float
    car_duration_min: float | None
    approx: bool


@dataclass(frozen=True)
class TransitEstimate:
    driving_hours: float
    total_hours: float
    driving_days: int
    transit_days: int
    breaks_count: int
    daily_rests_count: int
    ec561_applied: bool


def parse_route_input(raw: str) -> tuple[str, str] | None:
    """Split 'City A - City B' while preserving hyphenated city names like 'Bielsko-Biała - Berlin'."""
    text = (raw or "").strip()
    separator = next((sep for sep in ROUTE_SEPARATORS if sep in text), None)
    if not separator:
        return None
    origin, destination = [part.strip() for part in text.split(separator, 1)]
    if not origin or not destination:
        return None
    return origin, destination


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return r * 2 * atan2(sqrt(a), sqrt(1 - a))


async def geocode(city: str) -> GeoPoint | None:
    """Resolve city coordinates and country via OpenStreetMap Nominatim (24h cached)."""
    key = f"geo:{city.strip().lower()}"
    cached = http_manager.cache.get(key)
    if cached is not None:
        return cached

    url = "https://nominatim.openstreetmap.org/search"
    params = {
        "q": city.strip(),
        "format": "json",
        "limit": 1,
        "addressdetails": 1,
        "accept-language": "en",
    }
    try:
        session = await http_manager.get_session()
        async with session.get(url, params=params) as resp:
            if resp.status != 200:
                return None
            data = await resp.json()
            if not data:
                return None
            item = data[0]
            address = item.get("address", {})
            country = address.get("country", "default")
            country_code = (address.get("country_code") or "").upper()
            short_name = (
                address.get("city")
                or address.get("town")
                or address.get("village")
                or address.get("municipality")
                or city.strip()
            )
            point = GeoPoint(
                query=city.strip(),
                display_name=short_name,
                lat=float(item["lat"]),
                lon=float(item["lon"]),
                country=country,
                country_code=country_code,
            )
            http_manager.cache.set(key, point, ttl_seconds=86400)
            return point
    except Exception:
        logger.exception("Geocoding failed for city=%r", city)
        return None


async def get_road_route(origin: GeoPoint, destination: GeoPoint) -> tuple[float, float] | None:
    """Driving distance (km) and car duration (min) via OSRM (6h cached)."""
    cache_key = f"osrm:{origin.lat:.3f},{origin.lon:.3f}->{destination.lat:.3f},{destination.lon:.3f}"
    cached = http_manager.cache.get(cache_key)
    if cached is not None:
        return cached

    url = f"https://router.project-osrm.org/route/v1/driving/{origin.lon},{origin.lat};{destination.lon},{destination.lat}"
    try:
        session = await http_manager.get_session()
        async with session.get(url, params={"overview": "false"}) as resp:
            if resp.status != 200:
                return None
            data = await resp.json()
            if data.get("code") != "Ok" or not data.get("routes"):
                return None
            route = data["routes"][0]
            result = (route["distance"] / 1000.0, route["duration"] / 60.0)
            http_manager.cache.set(cache_key, result, ttl_seconds=21600)
            return result
    except Exception:
        logger.exception("OSRM routing request failed")
        return None


async def resolve_route(origin_text: str, destination_text: str) -> RouteGeometry | None:
    """Resolve both endpoints concurrently and calculate driving geometry."""
    origin_geo, dest_geo = await asyncio.gather(geocode(origin_text), geocode(destination_text))
    if not origin_geo or not dest_geo:
        return None

    road = await get_road_route(origin_geo, dest_geo)
    if road:
        distance_km, duration_min = road
        return RouteGeometry(
            origin=origin_geo,
            destination=dest_geo,
            distance_km=max(distance_km, 1.0),
            car_duration_min=duration_min,
            approx=False,
        )

    # Fallback: straight line × 1.22 European road tortuosity factor
    straight_km = haversine_km(origin_geo.lat, origin_geo.lon, dest_geo.lat, dest_geo.lon)
    return RouteGeometry(
        origin=origin_geo,
        destination=dest_geo,
        distance_km=max(straight_km * 1.22, 1.0),
        car_duration_min=None,
        approx=True,
    )


def estimate_truck_transit(distance_km: float, equipment: str = "ftl") -> TransitEstimate:
    """
    Estimate realistic European road freight transit time following
    EU Regulation (EC) No 561/2006 (9h daily driving, 45m break per 4.5h, 11h daily rest).
    """
    profile = EQUIPMENT_PROFILES.get(equipment, EQUIPMENT_PROFILES["ftl"])
    avg_speed = float(profile["avg_speed_kmh"])
    driving_hours = max(distance_km / avg_speed, 0.25)

    # 3.5t Express Vans are exempt from heavy-truck tachograph 9h/11h limits
    if equipment == "express":
        breaks = int(max(0, (driving_hours - 0.01) // EC561_BREAK_AFTER_H))
        total_hours = driving_hours + breaks * 0.5
        return TransitEstimate(
            driving_hours=round(driving_hours, 1),
            total_hours=round(total_hours, 1),
            driving_days=max(1, ceil(driving_hours / 12.0)),
            transit_days=max(1, ceil(total_hours / 24.0)),
            breaks_count=breaks,
            daily_rests_count=0,
            ec561_applied=False,
        )

    daily_rests = int(max(0, (driving_hours - 0.01) // EC561_DAILY_DRIVING_H))
    # One 45-min break for each 4.5h driving block that isn't immediately followed by a daily rest
    total_45_blocks = int(max(0, (driving_hours - 0.01) // EC561_BREAK_AFTER_H))
    breaks = max(0, total_45_blocks - daily_rests)

    total_hours = (
        driving_hours
        + breaks * EC561_BREAK_DURATION_H
        + daily_rests * EC561_DAILY_REST_H
        + (LTL_CONSOLIDATION_EXTRA_H if equipment == "ltl" else 0.0)
    )
    driving_days = max(1, ceil(driving_hours / EC561_DAILY_DRIVING_H))
    transit_days = max(1, ceil(total_hours / 24.0))

    return TransitEstimate(
        driving_hours=round(driving_hours, 1),
        total_hours=round(total_hours, 1),
        driving_days=driving_days,
        transit_days=transit_days,
        breaks_count=breaks,
        daily_rests_count=daily_rests,
        ec561_applied=True,
    )
