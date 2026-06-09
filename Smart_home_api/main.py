from contextlib import asynccontextmanager
from fastapi import FastAPI
from routers import auth, commands, devices, websocket, scenarios


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(lifespan=lifespan)

app.include_router(auth.router)
app.include_router(devices.router)
app.include_router(commands.router)
app.include_router(websocket.router)
app.include_router(scenarios.router)
