"""Alerts Router - real alerts backed by Firestore.

Endpoints:
- GET /alerts/homes/{home_id}
- GET /alerts/homes/{home_id}/summary
- PATCH /alerts/{alert_id}
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, status

from app.dependencies import CurrentUser, DatabaseSession
from app.services.home_service import HomeService
from app.repositories.alert_repository import AlertRepository
from app.schemas.alert import AlertsListResponse, AlertsSummaryResponse, AlertResponse, AlertUpdateRequest

router = APIRouter(prefix="/alerts", tags=["Alerts"])


@router.get("/homes/{home_id}", response_model=AlertsListResponse)
async def list_alerts(
    home_id: int,
    current_user: CurrentUser,
    db: DatabaseSession,
    status_filter: str | None = Query(None, alias="status", description="active|resolved"),
    limit: int = Query(50, ge=1, le=200),
):
    from app.services.home_access_control import verify_home_access

    await verify_home_access(home_id, current_user.id, db)

    repo = AlertRepository(db)
    rows = await repo.list_by_home(home_id, status=status_filter, limit=limit)

    alerts = [AlertResponse(**r) for r in rows]
    return AlertsListResponse(alerts=alerts, total=len(alerts))


@router.get("/homes/{home_id}/summary", response_model=AlertsSummaryResponse)
async def alerts_summary(
    home_id: int,
    current_user: CurrentUser,
    db: DatabaseSession,
):
    from app.services.home_access_control import verify_home_access

    await verify_home_access(home_id, current_user.id, db)

    repo = AlertRepository(db)
    rows = await repo.list_by_home(home_id, status="active", limit=200)

    unread = sum(1 for r in rows if not r.get("is_read"))
    active = len(rows)
    by_sev: dict = {}
    for r in rows:
        sev = r.get("severity")
        if sev:
            by_sev[sev] = by_sev.get(sev, 0) + 1

    return AlertsSummaryResponse(unread_count=unread, active_count=active, by_severity=by_sev)


@router.patch("/{alert_id}", response_model=AlertResponse)
async def update_alert(
    alert_id: str,
    patch: AlertUpdateRequest,
    current_user: CurrentUser,
    db: DatabaseSession,
):
    repo = AlertRepository(db)
    existing = await repo.get(alert_id)
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")

    # Authorization: ensure the user owns the home
    home_service = HomeService(db)
    await home_service.verify_ownership(existing.get("home_id"), current_user.id)

    updated = await repo.update(alert_id, patch.model_dump(exclude_none=True))
    return AlertResponse(**updated)

