#include <Arduino.h>
#include <IRremote.h>
#include <WiFi.h>
#include <WebSocketsClient.h>
#include <ArduinoJson.h>

const char* ssid = "Digicom-Hermes 2.4GHZ";
const char* password = "hermesparidi";
const char* serverIP = "192.168.1.44";  // your PC's IP
const int serverPort = 8000;

#define IR_SEND_PIN 4

WebSocketsClient webSocket;

void onWebSocketEvent(WStype_t type, uint8_t* payload, size_t length) {
    switch(type) {
        case WStype_CONNECTED:
            Serial.println("Connected to FastAPI!");
            break;

        case WStype_TEXT:{
            Serial.println("Command received!");
            
            // Parse JSON
            DynamicJsonDocument doc(4096);
            deserializeJson(doc, payload, length);
            JsonArray arr = doc["raw_data"].as<JsonArray>();

            // Build raw data array
            uint16_t rawData[arr.size()];
            for (int i = 0; i < arr.size(); i++) {
                rawData[i] = arr[i];
            }

            // Fire IR signal
            IrSender.sendRaw(rawData, arr.size(), 38);
            Serial.println("IR signal sent!");
            break;
        }
        case WStype_DISCONNECTED:
            Serial.println("Disconnected from FastAPI!");
            break;
    }
}

void setup() {
    Serial.begin(115200);
    IrSender.begin(IR_SEND_PIN);

    // Connect to WiFi
    WiFi.begin(ssid, password);
    while (WiFi.status() != WL_CONNECTED) {
        delay(500);
        Serial.print(".");
    }
    Serial.println("WiFi connected!");
    Serial.println(WiFi.localIP());

    // Connect to FastAPI WebSocket
    webSocket.begin(serverIP, serverPort, "/ws");
    webSocket.onEvent(onWebSocketEvent);
    webSocket.enableHeartbeat(15000, 3000, 2);
    webSocket.setReconnectInterval(3000); // reconnect if disconnected
}

void loop() {
    webSocket.loop(); // keep WebSocket alive
}