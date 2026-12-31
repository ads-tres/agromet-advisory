from django.db import connection
from ninja import NinjaAPI, Schema, Status

from dashboard.api import router as reach_router
from geo.api import router as geo_router

api = NinjaAPI(
    title="AgroMet Advisory API",
    version="0.1.0",
    description="Localised agrometeorological advisories for Ethiopian farmers.",
)
api.add_router("", geo_router)
api.add_router("", reach_router)


class HealthOut(Schema):
    status: str
    database: bool
    postgis: str | None


@api.get("/health", response={200: HealthOut, 503: HealthOut}, tags=["system"])
def health(request):
    """Report whether the service and its database are reachable."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT PostGIS_Lib_Version()")
            postgis_version = cursor.fetchone()[0]
        return {"status": "ok", "database": True, "postgis": postgis_version}
    except Exception:
        return Status(503, {"status": "degraded", "database": False, "postgis": None})
