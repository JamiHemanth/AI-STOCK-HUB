import uuid

from pydantic import BaseModel


class LocationResponse(BaseModel):
    id: uuid.UUID
    warehouse_id: uuid.UUID
    code: str
    name: str
    location_type: str


class WarehouseResponse(BaseModel):
    id: uuid.UUID
    branch_id: uuid.UUID
    code: str
    name: str
    is_default: bool
    locations: list[LocationResponse]
