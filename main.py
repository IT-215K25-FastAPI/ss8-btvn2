from datetime import date
from typing import Optional
import re

from fastapi import FastAPI, HTTPException, Query, status
from pydantic import BaseModel, Field, EmailStr

app = FastAPI(title="IT Asset Management API")


# =========================
# Sample Data
# =========================

assets = [
    {
        "id": 1,
        "serial_number": "SN-MAC-01",
        "model": "MacBook Pro M3",
        "stock_available": 5,
        "status": "READY",
    },
    {
        "id": 2,
        "serial_number": "SN-DELL-02",
        "model": "Dell UltraSharp 27",
        "stock_available": 10,
        "status": "READY",
    },
    {
        "id": 3,
        "serial_number": "SN-THINK-03",
        "model": "ThinkPad X1 Carbon",
        "stock_available": 0,
        "status": "REPAIRING",
    },
]

allocations = [
    {
        "id": 1,
        "asset_id": 1,
        "employee_email": "dev.nguyen@company.com",
        "allocated_quantity": 1,
        "start_date": "2026-07-01",
        "duration_months": 12,
    }
]


# =========================
# Schemas
# =========================

class AssetRequest(BaseModel):
    serial_number: str
    model: str = Field(..., min_length=2, max_length=255)
    stock_available: int = Field(..., ge=0)
    status: str

    @classmethod
    def validate_status(cls, value):
        if value not in ["READY", "ALLOCATED", "REPAIRING", "SCRAPPED"]:
            raise ValueError("Invalid status")
        return value


class AllocationRequest(BaseModel):
    asset_id: int
    employee_email: EmailStr
    allocated_quantity: int = Field(..., gt=0)
    start_date: date
    duration_months: int = Field(..., ge=1, le=12)


# =========================
# Helper Functions
# =========================

def find_asset(asset_id: int):
    for asset in assets:
        if asset["id"] == asset_id:
            return asset
    return None


def next_asset_id():
    if not assets:
        return 1
    return max(asset["id"] for asset in assets) + 1


def next_allocation_id():
    if not allocations:
        return 1
    return max(item["id"] for item in allocations) + 1


def serial_exists(serial_number: str, ignore_id=None):
    for asset in assets:
        if asset["serial_number"] == serial_number:
            if ignore_id is None or asset["id"] != ignore_id:
                return True
    return False


# =========================
# Assets APIs
# =========================

@app.post("/assets", status_code=status.HTTP_201_CREATED)
def create_asset(asset: AssetRequest):

    if asset.status not in ["READY", "ALLOCATED", "REPAIRING", "SCRAPPED"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid status"
        )

    if serial_exists(asset.serial_number):
        raise HTTPException(
            status_code=409,
            detail="Serial number already exists"
        )

    new_asset = {
        "id": next_asset_id(),
        **asset.model_dump()
    }

    assets.append(new_asset)

    return new_asset


@app.get("/assets")
def get_assets(
    keyword: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    min_stock: Optional[int] = Query(None),
):

    result = assets

    if keyword:
        result = [
            asset
            for asset in result
            if re.search(keyword, asset["serial_number"], re.IGNORECASE)
            or re.search(keyword, asset["model"], re.IGNORECASE)
        ]

    if status_filter:
        result = [
            asset
            for asset in result
            if asset["status"] == status_filter
        ]

    if min_stock is not None:
        result = [
            asset
            for asset in result
            if asset["stock_available"] >= min_stock
        ]

    return result


@app.get("/assets/{asset_id}")
def get_asset(asset_id: int):

    asset = find_asset(asset_id)

    if asset is None:
        raise HTTPException(
            status_code=404,
            detail="Asset not found"
        )

    return asset


@app.put("/assets/{asset_id}")
def update_asset(asset_id: int, asset_update: AssetRequest):

    asset = find_asset(asset_id)

    if asset is None:
        raise HTTPException(
            status_code=404,
            detail="Asset not found"
        )

    if asset_update.status not in ["READY", "ALLOCATED", "REPAIRING", "SCRAPPED"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid status"
        )

    if serial_exists(asset_update.serial_number, ignore_id=asset_id):
        raise HTTPException(
            status_code=409,
            detail="Serial number already exists"
        )

    asset.update(asset_update.model_dump())

    return asset


@app.delete("/assets/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_asset(asset_id: int):

    asset = find_asset(asset_id)

    if asset is None:
        raise HTTPException(
            status_code=404,
            detail="Asset not found"
        )

    assets.remove(asset)


# =========================
# Allocation APIs
# =========================

@app.post("/allocations", status_code=status.HTTP_201_CREATED)
def create_allocation(allocation: AllocationRequest):

    asset = find_asset(allocation.asset_id)

    if asset is None:
        raise HTTPException(
            status_code=404,
            detail="Asset not found"
        )

    if asset["status"] != "READY":
        raise HTTPException(
            status_code=400,
            detail="Asset is not ready"
        )

    if allocation.allocated_quantity > asset["stock_available"]:
        raise HTTPException(
            status_code=400,
            detail="Insufficient stock available"
        )

    email_pattern = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"

    if not re.fullmatch(email_pattern, allocation.employee_email):
        raise HTTPException(
            status_code=400,
            detail="Invalid email"
        )

    asset["stock_available"] -= allocation.allocated_quantity

    new_allocation = {
        "id": next_allocation_id(),
        **allocation.model_dump(mode="json")
    }

    allocations.append(new_allocation)

    return new_allocation


@app.get("/allocations")
def get_allocations():
    return allocations