from pydantic import BaseModel


class CommandCreate(BaseModel):
    command_name: str
    use_protocol: bool = False
    protocol_name: str | None = None
    address: int | None = None
    command: int | None = None
    raw_data: list | None = None
