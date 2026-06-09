from pydantic import BaseModel
from datetime import datetime


class ScenarioActionCreate(BaseModel):
    device_id: int
    command_name: str
    delay_after_ms: int = 3000


class ScenarioCreate(BaseModel):
    name: str
    actions: list[ScenarioActionCreate]


class ScenarioRename(BaseModel):
    name: str


class ScenarioActionOut(BaseModel):
    id: int
    device_id: int
    command_name: str
    order: int
    delay_after_ms: int

    class Config:
        from_attributes = True


class ScenarioOut(BaseModel):
    id: int
    name: str
    is_active: bool
    created_at: datetime
    actions: list[ScenarioActionOut]

    class Config:
        from_attributes = True