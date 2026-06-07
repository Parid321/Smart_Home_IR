#include <IRremote.hpp>

#define IR_RECEIVE_PIN 15

void setup() {
  Serial.begin(115200);
  delay(1000);
  
  Serial.println("=== IR Receiver Test ===");
  Serial.println("Drejtoje telekomanden dhe shtyp nje buton...");
  Serial.println();
  
  IrReceiver.begin(IR_RECEIVE_PIN, ENABLE_LED_FEEDBACK);
}

void loop() {
  if (IrReceiver.decode()) {
    
    Serial.println("--- Sinjal i ri i marrë ---");
    
    Serial.print("Protokolli : ");
    Serial.println(getProtocolString(IrReceiver.decodedIRData.protocol));
    
    Serial.print("Adresa     : 0x");
    Serial.println(IrReceiver.decodedIRData.address, HEX);
    
    Serial.print("Komanda    : 0x");
    Serial.println(IrReceiver.decodedIRData.command, HEX);
    
    Serial.print("RAW data   : ");
    IrReceiver.printIRResultRawFormatted(&Serial, true);
    
    Serial.println();
    
    IrReceiver.resume();
  }
}