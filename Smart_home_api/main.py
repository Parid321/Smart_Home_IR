from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
import psycopg2
import json

app = FastAPI()

# Database connection
conn = psycopg2.connect(
    host="localhost",
    database="postgres",
    user="postgres",
    password="1234"
)
cursor = conn.cursor()

# Store the ESP32 websocket connection
esp32_connection = None

# Data model
class Command(BaseModel):
    command_name: str
    raw_data: list

# ESP32 connects here and stays connected
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    global esp32_connection
    await websocket.accept(headers=[(b"ping-interval", b"0")])
    esp32_connection = websocket
    print("ESP32 connected!")
    try:
        while True:
            data = await websocket.receive_text()
            print(f"ESP32 says: {data}")
    except WebSocketDisconnect:
        esp32_connection = None
        print("ESP32 disconnected!")
    except Exception as e:
        esp32_connection = None
        print(f"ESP32 disconnected with error: {e}")

# Browser triggers this → FastAPI fetches from DB → pushes to ESP32
@app.post("/send/{command_name}")
async def send_command(command_name: str):
    if esp32_connection is None:
        return {"status": "error", "message": "ESP32 not connected"}

    cursor.execute(
        "SELECT raw_data FROM commands WHERE command_name = %s",
        (command_name,)
    )
    row = cursor.fetchone()
    if row is None:
        return {"status": "error", "message": "Command not found"}

    # Push to ESP32 via WebSocket
    await esp32_connection.send_text(json.dumps({
        "command_name": command_name,
        "raw_data": row[0]
    }))

    return {"status": "success", "message": f"Sent {command_name} to ESP32"}

# Save a new command
@app.get("/commands")
def get_commands():
    cursor.execute("SELECT * FROM commands")
    rows = cursor.fetchall()
    return {"commands": rows}

@app.post("/commands")
def add_command(command: Command):
    cursor.execute(
        "INSERT INTO commands (command_name, raw_data) VALUES (%s, %s)",
        (command.command_name, json.dumps(command.raw_data))
    )
    conn.commit()
    return {"status": "success", "command_name": command.command_name}