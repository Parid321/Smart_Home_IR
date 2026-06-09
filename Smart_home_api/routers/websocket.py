from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database import get_db
from models import Command, Device, User
from dependencies import get_current_user
import json
import asyncio

router = APIRouter()

esp32_connection = None
pending_recording: asyncio.Event = asyncio.Event()
recorded_data = None


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    global esp32_connection, recorded_data

    await websocket.accept()
    esp32_connection = websocket
    print("ESP32 connected!")

    try:
        while True:
            data = await websocket.receive_text()
            parsed = json.loads(data)

            if parsed.get("action") == "recorded":
                print("Received recorded IR data from ESP32")
                recorded_data = parsed
                pending_recording.set()
            else:
                print(f"ESP32 says: {data}")

    except WebSocketDisconnect:
        esp32_connection = None
        print("ESP32 disconnected!")
    except Exception as e:
        esp32_connection = None
        print(f"ESP32 disconnected with error: {e}")


@router.get("/devices/{device_id}/record/{command_name}")
async def record_command(device_id: int, command_name: str, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    global recorded_data

    if esp32_connection is None:
        raise HTTPException(status_code=503, detail="ESP32 not connected")

    device = await db.execute(select(Device).where(Device.id == device_id, Device.user_id == current_user.id))
    if not device.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Device not found or access denied")

    pending_recording.clear()
    recorded_data = None

    await esp32_connection.send_text(json.dumps({"action": "record"}))
    print(f"Asked ESP32 to record '{command_name}', waiting...")

    try:
        await asyncio.wait_for(pending_recording.wait(), timeout=10.0)
    except asyncio.TimeoutError:
        raise HTTPException(status_code=408, detail="Timeout — no IR signal received")

    result = await db.execute(
        select(Command).where(
            Command.command_name == command_name,
            Command.device_id == device_id
        )
    )
    existing = result.scalar_one_or_none()

    use_protocol = recorded_data.get("use_protocol", False)

    if existing:
        existing.use_protocol = use_protocol
        existing.protocol_name = recorded_data.get("protocol_name")
        existing.address = recorded_data.get("address")
        existing.command = recorded_data.get("command")
        existing.raw_data = json.dumps(recorded_data.get("raw_data")) if not use_protocol else None
    else:
        db.add(Command(
            command_name=command_name,
            device_id=device_id,
            use_protocol=use_protocol,
            protocol_name=recorded_data.get("protocol_name"),
            address=recorded_data.get("address"),
            command=recorded_data.get("command"),
            raw_data=json.dumps(recorded_data.get("raw_data")) if not use_protocol else None
        ))

    await db.commit()

    raw = recorded_data.get("raw_data")
    return {
        "status": "success",
        "message": f"'{command_name}' recorded and saved",
        "use_protocol": use_protocol,
        "raw_data_length": len(raw) if raw else None,
    }


@router.post("/devices/{device_id}/send/{command_name}")
async def send_command(device_id: int, command_name: str, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if esp32_connection is None:
        raise HTTPException(status_code=503, detail="ESP32 not connected")

    device = await db.execute(select(Device).where(Device.id == device_id, Device.user_id == current_user.id))
    if not device.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Device not found or access denied")

    result = await db.execute(
        select(Command).where(
            Command.command_name == command_name,
            Command.device_id == device_id
        )
    )
    cmd = result.scalar_one_or_none()
    if cmd is None:
        raise HTTPException(status_code=404, detail="Command not found")

    payload = {
        "action": "send",
        "use_protocol": cmd.use_protocol,
        "protocol_name": cmd.protocol_name,
        "address": cmd.address,
        "command": cmd.command,
        "raw_data": json.loads(cmd.raw_data) if cmd.raw_data else None,
    }
    await esp32_connection.send_text(json.dumps(payload))
    return {"status": "success", "message": f"Sent {command_name} to ESP32"}
