import uuid

from pydantic import BaseModel


class BranchResponse(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    timezone: str
    status: str
