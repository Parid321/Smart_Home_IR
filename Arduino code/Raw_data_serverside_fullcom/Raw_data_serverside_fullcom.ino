#include <Arduino.h>
#include <IRremote.hpp>
#include <WiFi.h>
#include <WebSocketsClient.h>
#include <ArduinoJson.h>

const char* ssid = "Digicom-Hermes 2.4GHZ";
const char* password = "hermesparidi";
const char* serverIP = "192.168.1.44";
const int serverPort = 8000;

#define IR_RECEIVE_PIN  15
#define IR_SEND_PIN     4

WebSocketsClient webSocket;
bool isRecording = false;

void onWebSocketEvent(WStype_t type, uint8_t* payload, size_t length) {
    switch(type) {
        case WStype_CONNECTED: {
            Serial.println("Connected to FastAPI!");
            break;
        }

        case WStype_TEXT: {
            DynamicJsonDocument doc(4096);
            deserializeJson(doc, payload, length);

            if (doc["action"] == "record") {
                Serial.println("Recording mode activated! Point remote at receiver...");
                isRecording = true;
            } else if (doc.containsKey("raw_data")) {
                Serial.println("Command received! Sending IR...");
                JsonArray arr = doc["raw_data"].as<JsonArray>();
                uint16_t rawData[arr.size()];
                for (int i = 0; i < arr.size(); i++) {
                    rawData[i] = arr[i];
                }
                IrSender.sendRaw(rawData, arr.size(), 38);
                Serial.println("IR signal sent!");
            }
            break;
        }

        case WStype_DISCONNECTED: {
            Serial.println("Disconnected from FastAPI!");
            break;
        }
    }
}
void setup() {
    Serial.begin(115200);

    IrReceiver.begin(IR_RECEIVE_PIN, ENABLE_LED_FEEDBACK);
    IrSender.begin(IR_SEND_PIN);

    WiFi.begin(ssid, password);
    while (WiFi.status() != WL_CONNECTED) {
        delay(500);
        Serial.print(".");
    }
    Serial.println("\nWiFi connected! IP: " + WiFi.localIP().toString());

    webSocket.begin(serverIP, serverPort, "/ws");
    webSocket.onEvent(onWebSocketEvent);
    webSocket.enableHeartbeat(15000, 3000, 2);
    webSocket.setReconnectInterval(3000);
}
void loop(){
  webSocket.loop();
if (isRecording && IrReceiver.decode()) {
    Serial.println("IR signal captured!");

    uint16_t count = IrReceiver.decodedIRData.rawlen - 1;

    DynamicJsonDocument doc(8192);
    doc["action"] = "recorded";
    JsonArray arr = doc.createNestedArray("raw_data");

    for (int i = 1; i <= count; i++) {
        arr.add(IrReceiver.irparams.rawbuf[i] * MICROS_PER_TICK);
    }

    String json;
    serializeJson(doc, json);
    webSocket.sendTXT(json);

    Serial.println("Raw data sent to FastAPI!");
    isRecording = false;
    IrReceiver.resume();
}
}