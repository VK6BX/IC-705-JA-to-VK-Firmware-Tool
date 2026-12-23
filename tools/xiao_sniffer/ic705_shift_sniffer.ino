// IC-705 MC74HC4094 Shift-Register & TX Control Sniffer for Seeeduino XIAO (3.3V)
// Wiring: D0=MCK (EP62), D1=MDAT (EP60), D2=RFSTB (EP59), D3=PASTB (EP64), D4=VTXS (EP56), D5=UTXS (EP54)

constexpr uint8_t PIN_MCK   = D0;
constexpr uint8_t PIN_MDAT  = D1;
constexpr uint8_t PIN_RFSTB = D2;
constexpr uint8_t PIN_PASTB = D3;
constexpr uint8_t PIN_VTXS  = D4;
constexpr uint8_t PIN_UTXS  = D5;

volatile uint64_t shiftReg = 0;
volatile uint8_t  bitCount = 0;

volatile bool     rfReady  = false;
volatile uint64_t rfWord   = 0;
volatile uint8_t  rfBits   = 0;

volatile bool     paReady  = false;
volatile uint64_t paWord   = 0;
volatile uint8_t  paBits   = 0;

const char* RF_BIT_NAMES[40] = {
  // Byte 4 (IC152, Q1..Q8 -> LSB..MSB of 40-bit word)
  "TXF3S", "HF_75S", "UTXFS", "VTXFS", "HFTXFS", "HFRXFS", "HSSOE", "HSS0S",
  // Byte 3 (IC153, Q1..Q8)
  "HSS1S", "HSS2S", "B0S", "B1_6S", "B0_6S", "B7S", "B8S", "B7_8S",
  // Byte 2 (IC154, Q1..Q8)
  "NHSS0S", "NHSS1S", "NHSS2S", "HPREOFS", "HPREONS", "HPRE1S", "HPRE2S", "HATONS",
  // Byte 1 (IC155, Q1..Q8)
  "VUF1S", "VUF2S", "VUF3S", "LOF1S", "LOF2S", "LOF3S", "RXIFS", "TXIFS",
  // Byte 0 (IC156, Q1..Q8 -> MSB of 40-bit word)
  "HIFS", "VURXFS", "VUTXFS", "TRAPS", "DIRCTS", "TRAPV", "TXS", "VUTXS"
};

const char* PA_BIT_NAMES[24] = {
  // IC601 (Q1..Q8)
  "L1SS", "L1RS", "L2SS", "L2RS", "L3SS", "L3RS", "L4SS", "L4RS",
  // IC602 (Q1..Q8)
  "L5SS", "L5RS", "L6SS", "L6RS", "L7SS", "L7RS", "HTXSS", "HTXRS",
  // IC603 (Q1..Q8)
  "HF_VUSS", "HF_VURS", "VUF1S", "VUF2S", "VUF3S", "VPRES", "UPRES", "PA_NC"
};

void onMckRise() {
  shiftReg = (shiftReg << 1) | (digitalRead(PIN_MDAT) ? 1ULL : 0ULL);
  if (bitCount < 64) bitCount++;
}

void onRfStrobeRise() {
  rfWord   = shiftReg;
  rfBits   = bitCount;
  rfReady  = true;
  bitCount = 0;
  shiftReg = 0;
}

void onPaStrobeRise() {
  paWord   = shiftReg;
  paBits   = bitCount;
  paReady  = true;
  bitCount = 0;
  shiftReg = 0;
}

void printDecoded(const char* label, uint64_t word, uint8_t bits, const char** names, uint8_t maxNames) {
  Serial.print(label);
  Serial.print(" (");
  Serial.print(bits);
  Serial.print(" bits) HEX: 0x");
  for (int b = (bits + 7) / 8 - 1; b >= 0; b--) {
    uint8_t byteVal = (word >> (b * 8)) & 0xFF;
    if (byteVal < 0x10) Serial.print('0');
    Serial.print(byteVal, HEX);
  }
  Serial.print(" | VTXS=");
  Serial.print(digitalRead(PIN_VTXS));
  Serial.print(" UTXS=");
  Serial.print(digitalRead(PIN_UTXS));
  Serial.print(" | ACTIVE: ");

  uint8_t n = (bits < maxNames) ? bits : maxNames;
  for (int i = n - 1; i >= 0; i--) {
    if ((word >> i) & 1ULL) {
      Serial.print(names[i]);
      Serial.print(' ');
    }
  }
  Serial.println();
}

void setup() {
  pinMode(PIN_MCK,   INPUT);
  pinMode(PIN_MDAT,  INPUT);
  pinMode(PIN_RFSTB, INPUT);
  pinMode(PIN_PASTB, INPUT);
  pinMode(PIN_VTXS,  INPUT);
  pinMode(PIN_UTXS,  INPUT);

  Serial.begin(115200);
  while (!Serial && millis() < 3000) {}
  Serial.println("IC-705 Shift-Register Logic Sniffer Ready (115200 baud)");

  attachInterrupt(digitalPinToInterrupt(PIN_MCK),   onMckRise,      RISING);
  attachInterrupt(digitalPinToInterrupt(PIN_RFSTB), onRfStrobeRise, RISING);
  attachInterrupt(digitalPinToInterrupt(PIN_PASTB), onPaStrobeRise, RISING);
}

void loop() {
  if (rfReady) {
    noInterrupts();
    uint64_t w = rfWord;
    uint8_t  b = rfBits;
    rfReady = false;
    interrupts();
    printDecoded("[RFSTB]", w, b, RF_BIT_NAMES, 40);
  }

  if (paReady) {
    noInterrupts();
    uint64_t w = paWord;
    uint8_t  b = paBits;
    paReady = false;
    interrupts();
    printDecoded("[PASTB]", w, b, PA_BIT_NAMES, 24);
  }
}
