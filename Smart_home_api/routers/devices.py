from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import Device, User
from schemas.device import DeviceCreate
from dependencies import get_current_user

router = APIRouter(prefix="/devices", tags=["devices"])


@router.get("")
async def get_devices(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Device).where(Device.user_id == current_user.id))
    devices = result.scalars().all()
    return {"devices": [
        {"id": d.id, "name": d.name, "user_id": d.user_id}
        for d in devices
    ]}


@router.post("")
async def create_device(device: DeviceCreate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    new_device = Device(name=device.name, user_id=current_user.id)
    db.add(new_device)
    await db.commit()
    await db.refresh(new_device)
    return {"id": new_device.id, "name": new_device.name, "user_id": new_device.user_id}


@router.patch("/{device_id}")
async def rename_device(device_id: int, device: DeviceCreate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Device).where(Device.id == device_id, Device.user_id == current_user.id))
    existing = result.scalar_one_or_none()
    if not existing:
        raise HTTPException(status_code=404, detail="Device not found or access denied")

    existing.name = device.name
    await db.commit()
    return {"id": existing.id, "name": existing.name, "user_id": existing.user_id}


@router.delete("/{device_id}", status_code=204)
async def delete_device(device_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Device).where(Device.id == device_id, Device.user_id == current_user.id))
    existing = result.scalar_one_or_none()
    if not existing:
        raise HTTPException(status_code=404, detail="Device not found or access denied")

    await db.delete(existing)
    await db.commit()
