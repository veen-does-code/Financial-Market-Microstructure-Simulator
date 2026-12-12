"""Order REST routes. Exchange behaviour lives behind the runtime interface."""

from fastapi import APIRouter, HTTPException, Request, status

from app.models.schemas import OrderRequest, OrderView


router = APIRouter(prefix="/api/v1/orders", tags=["orders"])


@router.post("", response_model=OrderView, status_code=status.HTTP_201_CREATED)
async def submit_order(order: OrderRequest, request: Request) -> OrderView:
    return request.app.state.runtime.submit(order)


@router.get("/{order_id}", response_model=OrderView)
async def get_order(order_id: str, request: Request) -> OrderView:
    order = request.app.state.runtime.get_order(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.delete("/{order_id}", response_model=OrderView)
async def cancel_order(order_id: str, request: Request) -> OrderView:
    try:
        order = request.app.state.runtime.cancel(order_id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order
