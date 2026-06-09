from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from database import get_db
from models import Device, User, Command
from models.scenario import Scenario, ScenarioAction
from schemas.scenario import ScenarioCreate, ScenarioOut, ScenarioRename
from dependencies import get_current_user
from routers import websocket as ws_module
import asyncio
import json

router = APIRouter(prefix="/scenarios", tags=["scenarios"])


@router.get("", response_model=list[ScenarioOut])
async def get_scenarios(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Scenario).where(Scenario.user_id == current_user.id).options(selectinload(Scenario.actions))
    )
    return result.scalars().all()


@router.post("", response_model=ScenarioOut, status_code=201)
async def create_scenario(data: ScenarioCreate, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    for action in data.actions:
        device = await db.execute(select(Device).where(Device.id == action.device_id, Device.user_id == current_user.id))
        if not device.scalar_one_or_none():
            raise HTTPException(status_code=403, detail=f"Device {action.device_id} not found or access denied")

        cmd = await db.execute(select(Command).where(Command.command_name == action.command_name, Command.device_id == action.device_id))
        if not cmd.scalar_one_or_none():
            raise HTTPException(status_code=404, detail=f"Command '{action.command_name}' not found on device {action.device_id}")

    scenario = Scenario(name=data.name, user_id=current_user.id)
    db.add(scenario)
    await db.flush()

    for i, action in enumerate(data.actions):
        db.add(ScenarioAction(
            scenario_id=scenario.id,
            device_id=action.device_id,
            command_name=action.command_name,
            order=i,
            delay_after_ms=action.delay_after_ms,
        ))

    await db.commit()
    result = await db.execute(
        select(Scenario).where(Scenario.id == scenario.id).options(selectinload(Scenario.actions))
    )
    return result.scalar_one()


@router.patch("/{scenario_id}/rename", response_model=ScenarioOut)
async def rename_scenario(scenario_id: int, data: ScenarioRename, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Scenario).where(Scenario.id == scenario_id, Scenario.user_id == current_user.id).options(selectinload(Scenario.actions))
    )
    scenario = result.scalar_one_or_none()
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")

    scenario.name = data.name
    await db.commit()
    await db.refresh(scenario)
    return scenario


@router.patch("/{scenario_id}/toggle", response_model=ScenarioOut)
async def toggle_scenario(scenario_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Scenario).where(Scenario.id == scenario_id, Scenario.user_id == current_user.id).options(selectinload(Scenario.actions))
    )
    scenario = result.scalar_one_or_none()
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")

    scenario.is_active = not scenario.is_active
    await db.commit()
    await db.refresh(scenario)
    return scenario


@router.delete("/{scenario_id}", status_code=204)
async def delete_scenario(scenario_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Scenario).where(Scenario.id == scenario_id, Scenario.user_id == current_user.id))
    scenario = result.scalar_one_or_none()
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")

    await db.delete(scenario)
    await db.commit()


@router.post("/{scenario_id}/run")
async def run_scenario(scenario_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if ws_module.esp32_connection is None:
        raise HTTPException(status_code=503, detail="ESP32 not connected")

    result = await db.execute(select(Scenario).where(Scenario.id == scenario_id, Scenario.user_id == current_user.id))
    scenario = result.scalar_one_or_none()
    if not scenario:
        raise HTTPException(status_code=404, detail="Scenario not found")
    if not scenario.is_active:
        raise HTTPException(status_code=409, detail="Scenario is disabled")

    actions_result = await db.execute(
        select(ScenarioAction).where(ScenarioAction.scenario_id == scenario_id).order_by(ScenarioAction.order)
    )
    actions = actions_result.scalars().all()

    for i, action in enumerate(actions):
        cmd_result = await db.execute(
            select(Command).where(Command.command_name == action.command_name, Command.device_id == action.device_id)
        )
        cmd = cmd_result.scalar_one_or_none()
        if cmd is None:
            raise HTTPException(status_code=404, detail=f"Command '{action.command_name}' on device {action.device_id} no longer exists")

        payload = {
            "action": "send",
            "use_protocol": cmd.use_protocol,
            "protocol_name": cmd.protocol_name,
            "address": cmd.address,
            "command": cmd.command,
            "raw_data": json.loads(cmd.raw_data) if cmd.raw_data else None,
        }
        await ws_module.esp32_connection.send_text(json.dumps(payload))

        if i < len(actions) - 1:
            await asyncio.sleep(action.delay_after_ms / 1000)

    return {"status": "success", "message": f"Scenario '{scenario.name}' executed", "actions_sent": len(actions)}