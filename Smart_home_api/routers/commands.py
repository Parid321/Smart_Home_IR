from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import Command, Device, User
from dependencies import get_current_user
import json

router = APIRouter(prefix="/devices", tags=["commands"])


@router.get("/{device_id}/commands")
async def get_commands(device_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    device = await db.execute(select(Device).where(Device.id == device_id, Device.user_id == current_user.id))
    if not device.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Device not found or access denied")

    result = await db.execute(select(Command).where(Command.device_id == device_id))
    commands = result.scalars().all()
    return {"commands": [
        {
            "id": c.id,
            "command_name": c.command_name,
            "device_id": c.device_id,
            "use_protocol": c.use_protocol,
            "protocol_name": c.protocol_name,
            "address": c.address,
            "command": c.command,
            "raw_data": json.loads(c.raw_data) if c.raw_data else None,
        }
        for c in commands
    ]}


@router.delete("/{device_id}/commands/{command_name}", status_code=204)
async def delete_command(device_id: int, command_name: str, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    device = await db.execute(select(Device).where(Device.id == device_id, Device.user_id == current_user.id))
    if not device.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Device not found or access denied")

    result = await db.execute(select(Command).where(Command.command_name == command_name, Command.device_id == device_id))
    existing = result.scalar_one_or_none()
    if not existing:
        raise HTTPException(status_code=404, detail="Command not found")

    await db.delete(existing)
    await db.commit()
