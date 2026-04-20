"""Simple admin dashboard for viewing and updating orders."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.db import get_session
from app.models import Customer, Order

router = APIRouter(prefix="/admin")
templates = Jinja2Templates(directory="app/templates")


def _require_token(token: str | None) -> None:
    settings = get_settings()
    # Allow empty admin token during local dev ONLY if explicitly blank.
    if settings.admin_token and token != settings.admin_token:
        raise HTTPException(status_code=401, detail="invalid admin token")


@router.get("/orders", response_class=HTMLResponse)
async def list_orders(
    request: Request,
    token: str | None = Query(default=None),
    status: str | None = Query(default=None),
    db: Session = Depends(get_session),
):
    _require_token(token)
    query = db.query(Order).options(joinedload(Order.customer)).order_by(Order.created_at.desc())
    if status:
        query = query.filter(Order.status == status)
    orders = query.limit(200).all()
    settings = get_settings()
    return templates.TemplateResponse(
        "admin.html",
        {
            "request": request,
            "orders": orders,
            "currency": settings.shop_currency,
            "shop_name": settings.shop_name,
            "token": token or "",
            "filter_status": status or "",
        },
    )


@router.post("/orders/{order_id}/status")
async def update_status(
    order_id: int,
    new_status: str = Form(...),
    token: str | None = Form(default=None),
    db: Session = Depends(get_session),
):
    _require_token(token)
    valid = {"pending", "confirmed", "shipped", "delivered", "cancelled"}
    if new_status not in valid:
        raise HTTPException(status_code=400, detail=f"invalid status; use one of {valid}")
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="order not found")
    order.status = new_status
    db.commit()
    return RedirectResponse(url=f"/admin/orders?token={token or ''}", status_code=303)


@router.get("/customers", response_class=HTMLResponse)
async def list_customers(
    token: str | None = Query(default=None),
    db: Session = Depends(get_session),
):
    _require_token(token)
    customers = db.query(Customer).order_by(Customer.created_at.desc()).limit(200).all()
    rows = "".join(
        f"<tr><td>{c.id}</td><td>{c.name or ''}</td><td>{c.phone or ''}</td>"
        f"<td>{c.messenger_id}</td><td>{c.created_at:%Y-%m-%d %H:%M}</td></tr>"
        for c in customers
    )
    return HTMLResponse(
        f"<html><body><h2>Customers</h2><table border=1 cellpadding=6>"
        f"<tr><th>ID</th><th>Name</th><th>Phone</th><th>Messenger ID</th><th>Joined</th></tr>"
        f"{rows}</table></body></html>"
    )
