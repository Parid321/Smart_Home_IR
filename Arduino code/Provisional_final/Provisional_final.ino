#include <Arduino.h>
#include <IRremote.hpp>
#include <WiFi.h>
#include <WebSocketsClient.h>
#include <ArduinoJson.h>

//configuration variables for connecting to wifi
const char* SSID        = "Digicom-Hermes 2.4GHZ";
const char* PASSWORD    = "hermesparidi";
const char* SERVER_IP   = "192.168.1.44";
const int   SERVER_PORT = 8000;

//pins for receiver (15) and transmitter
#define IR_RECEIVE_PIN  15
#define IR_SEND_PIN      4

//Defining a Signal structure, every signal that is captured or sent is saved as a structure first
struct Signal {
    bool     use_protocol;
    String   protocol_name;
    uint32_t address;
    uint32_t command;
    uint16_t rawData[300];
    uint16_t rawLen;
};

//global variable webSocket (the object that is responsible for accessing any changes in the websocket with server-side)
WebSocketsClient webSocket;
bool isRecording = false;

//function that makes possible connecting to wifi
void wifi_connect() {
    WiFi.begin(SSID, PASSWORD);
    Serial.print("Connecting to WiFi");
    while (WiFi.status() != WL_CONNECTED) {
        delay(500);
        Serial.print(".");
    }
    Serial.println("\nWiFi connected! IP: " + WiFi.localIP().toString());
}

//function that received the JsonDocument (created here in the node after receiving info from server-side) and stores it as a Signal structure
Signal parse_signal(JsonDocument& doc) {
    Signal s;

    s.use_protocol  = doc["use_protocol"].as<bool>();
    s.protocol_name = doc["protocol_name"].as<String>();
    s.address       = doc["address"].as<long>();
    s.command       = doc["command"].as<long>();
    s.rawLen        = 0;

    if (!s.use_protocol && doc.containsKey("raw_data")) {
        JsonArray arr = doc["raw_data"].as<JsonArray>();
        s.rawLen = arr.size();
        for (int i = 0; i < s.rawLen; i++) {
            s.rawData[i] = arr[i];
        }
    }

    return s;
}
decode_type_t protocol_from_string(const String& name) {
    String n = name;
    n.toLowerCase();
    if (n == "nec")       return NEC;
    if (n == "nec2")      return NEC2;
    if (n == "samsung")   return SAMSUNG;
    if (n == "samsung48") return SAMSUNG48;
    if (n == "sony")      return SONY;
    if (n == "rc5")       return RC5;
    if (n == "rc6")       return RC6;
    if (n == "lg")        return LG;
    if (n == "panasonic") return PANASONIC;
    if (n == "kaseikyo")  return KASEIKYO;
    if (n == "denon")     return DENON;
    if (n == "sharp")     return SHARP;
    if (n == "jvc")       return JVC;
    if (n == "whynter")   return WHYNTER;
    return UNKNOWN;
}

//Implementation of using structure: Signal for ease of data transporting and keeping code clean
void transmit_signal(Signal& s) {
    IrReceiver.stop();

    if (s.use_protocol) {
        decode_type_t protocol = protocol_from_string(s.protocol_name);

        Serial.printf("use_protocol: %d\n", s.use_protocol);
        Serial.printf("address: %lu\n", s.address);
        Serial.printf("command: %lu\n", s.command);
        Serial.printf("protocol enum: %d\n", (int)protocol);

        if (protocol == SAMSUNG) {
            IrSender.sendSamsung(s.address, s.command, 0);
        } else if (protocol == NEC) {
            IrSender.sendNEC(s.address, s.command, 0);
        } else if (protocol == SONY) {
            IrSender.sendSony(s.address, s.command, 12);
        } else if (protocol == LG) {
            IrSender.sendLG(s.address, s.command, 0);
        } else {
            IrSender.write(protocol, s.address, s.command, 0);
        }

        Serial.printf("Sent [%s]  addr=0x%X  cmd=0x%X\n",
            s.protocol_name.c_str(), s.address, s.command);
    } else {
        IrSender.sendRaw(s.rawData, s.rawLen, 38);
        Serial.printf("Sent [RAW]  %d pulses\n", s.rawLen);
    }

    IrReceiver.start();
    /*
    IrReceiver.stop();
    if (s.use_protocol) {
        decode_type_t protocol = protocol_from_string(s.protocol_name.c_str());
        Serial.printf("use_protocol: %d\n", s.use_protocol);
        Serial.printf("address: %lu\n", s.address);
        Serial.printf("command: %lu\n", s.command);
        Serial.printf("protocol enum: %d\n", (int)protocol);
        IrSender.write(protocol, s.address, s.command, 0);
        Serial.println("Protocol enum: " + String((int)protocol));
        Serial.println("Protocol name: " + String(getProtocolString(protocol)));
        Serial.printf("Sent [%s]  addr=0x%X  cmd=0x%X\n",
            protocol, s.address, s.command);
    } else {
        IrSender.sendRaw(s.rawData, s.rawLen, 38);
        Serial.printf("Sent [RAW]  %d pulses\n", s.rawLen);
    }
    IrReceiver.start();*/
}

// ── Capture IR signal and send to server ─────────────────────────────────────
void capture_and_send() {
    if (!isRecording || !IrReceiver.decode()) return;

    if (IrReceiver.decodedIRData.rawlen < 25) {
        IrReceiver.resume();
        return;
    }
    Serial.println("IR signal captured!");
    IRData& d = IrReceiver.decodedIRData;

    DynamicJsonDocument doc(8192);
    doc["action"] = "recorded";

    bool hasProtocol = (d.protocol != UNKNOWN && d.protocol != PULSE_DISTANCE && d.protocol != PULSE_WIDTH);

    if (hasProtocol) {
        doc["use_protocol"]  = true;
        doc["protocol_name"] = getProtocolString(d.protocol);
        doc["address"]       = d.address;
        doc["command"]       = d.command;
        doc["raw_data"]      = nullptr;
    } else {
        uint16_t count = d.rawlen - 1;
        doc["use_protocol"]  = false;
        doc["protocol_name"] = nullptr;
        doc["address"]       = nullptr;
        doc["command"]       = nullptr;
        JsonArray arr = doc.createNestedArray("raw_data");
        for (int i = 1; i <= count; i++) {
            arr.add(IrReceiver.irparams.rawbuf[i] * MICROS_PER_TICK);
        }
    }

    String json;
    serializeJson(doc, json);
    webSocket.sendTXT(json);
    Serial.println("Signal sent to server!");

    isRecording = false;
    IrReceiver.resume();
}

// ── WebSocket event handler ───────────────────────────────────────────────────
void onWebSocketEvent(WStype_t type, uint8_t* payload, size_t length) {
    switch (type) {
        case WStype_CONNECTED:
            Serial.println("Connected to FastAPI!");
            break;

        case WStype_DISCONNECTED:
            Serial.println("Disconnected from FastAPI!");
            break;

        case WStype_TEXT: {
            DynamicJsonDocument doc(4096);
            deserializeJson(doc, payload, length);

            if (doc["action"] == "record") {
                Serial.println("Recording mode activated! Point remote at receiver...");
                isRecording = true;
            } else if (doc["action"] == "send") {
                Signal s = parse_signal(doc);
                transmit_signal(s);
            }
            break;
        }

        default:
            break;
    }
}

// ── Arduino entry points ──────────────────────────────────────────────────────
void setup() {
    Serial.begin(115200);

    IrReceiver.begin(IR_RECEIVE_PIN, ENABLE_LED_FEEDBACK);
    IrSender.begin(IR_SEND_PIN);

    wifi_connect();

    webSocket.begin(SERVER_IP, SERVER_PORT, "/ws");
    webSocket.onEvent(onWebSocketEvent);
    webSocket.enableHeartbeat(15000, 3000, 2);
    webSocket.setReconnectInterval(3000);
}

void loop() {
    webSocket.loop();
    capture_and_send();
}