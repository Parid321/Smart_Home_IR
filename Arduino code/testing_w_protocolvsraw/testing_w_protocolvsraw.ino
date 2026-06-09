#include <Arduino.h>
#include <IRremote.hpp>

#define IR_RECEIVE_PIN  15
#define IR_SEND_PIN     4
#define SEND_DELAY_MS   5000

// ── State ─────────────────────────────────────────────────────────────────────
struct PendingSignal {
    bool     ready       = false;
    bool     hasProtocol = false;
    uint32_t address     = 0;
    uint32_t command     = 0;
    decode_type_t protocol = UNKNOWN;

    uint16_t rawData[300];
    uint16_t rawLen  = 0;

    unsigned long capturedAt = 0;
};

PendingSignal pending;

// ── Capture ───────────────────────────────────────────────────────────────────
void captureSignal() {
    if (!IrReceiver.decode()) return;

    IRData& d = IrReceiver.decodedIRData;
    if (d.rawlen < 16) {
    IrReceiver.resume();
    return;
    }   
    pending.hasProtocol = (d.protocol != UNKNOWN && d.protocol != PULSE_WIDTH && d.protocol != PULSE_DISTANCE);
    pending.capturedAt  = millis();
    pending.ready       = true;

    if (pending.hasProtocol) {
        pending.protocol = d.protocol;
        pending.address  = d.address;
        pending.command  = d.command;

        Serial.printf("Captured [%s]  addr=0x%X  cmd=0x%X\n",
            getProtocolString(d.protocol), d.address, d.command);
    } else {
        // Skip index 0 (leading gap), convert ticks → microseconds
        pending.rawLen = d.rawlen - 1;
        for (int i = 0; i < pending.rawLen; i++) {
            pending.rawData[i] = IrReceiver.irparams.rawbuf[i + 1] * MICROS_PER_TICK;
        }

        Serial.printf("Captured [RAW]  %d pulses\n", pending.rawLen);
    }

    // Stop receiving while we wait to send — prevents capturing own TX
    IrReceiver.stop();
}

// ── Send ──────────────────────────────────────────────────────────────────────
void replaySignal() {
    if (!pending.ready) return;
    if (millis() - pending.capturedAt < SEND_DELAY_MS) return;

    Serial.println("Replaying signal...");

    if (pending.hasProtocol) {
        IrSender.write(pending.protocol, pending.address, pending.command, 0);
        Serial.printf("Sent [%s]  addr=0x%X  cmd=0x%X\n",
            getProtocolString(pending.protocol), pending.address, pending.command);
    } else {
        IrSender.sendRaw(pending.rawData, pending.rawLen, 38);
        Serial.printf("Sent [RAW]  %d pulses\n", pending.rawLen);
    }

    // ── Reset: one-shot, then go back to listening ────────────────────────────
    pending.ready = false;
    IrReceiver.start();
    Serial.println("Listening...");
}

// ── Entry points ──────────────────────────────────────────────────────────────
void setup() {
    Serial.begin(115200);
    IrReceiver.begin(IR_RECEIVE_PIN, ENABLE_LED_FEEDBACK);
    IrSender.begin(IR_SEND_PIN);
    Serial.println("Listening...");
}

void loop() {
    if (!pending.ready) {
        captureSignal();
        if (pending.ready) IrReceiver.resume(); // flush buffer after decode
    } else {
        replaySignal();
    }
}