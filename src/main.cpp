#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <Keypad.h>
#include <ESP32Servo.h>

// === PROTOTIPOS DE FUNCIONES ===
void actualizarPantalla();
void procesarTeclado(char t);

LiquidCrystal_I2C lcd(0x27, 16, 2); 

const int ONE_WIRE_BUS = 25; 
OneWire oneWire(ONE_WIRE_BUS);
DallasTemperature sensors(&oneWire);

const int SERVO_PIN = 26;
Servo myServo;
const int THETA_MIN = 20;  
const int THETA_MAX = 180; 

const int RELAY_PELTIER = 27; // IN2 - Celda Peltier
const int RELAY_VENT1 = 14;   // IN3 - Ventilador Disipador Peltier 
const int RELAY_VENT2 = 12;   // IN4 - Ventilador Interno 1 
const int RELAY_VENT3 = 13;   // IN5 - Ventilador Interno 2 

const int LED_ROJO = 16;  // GPIO 16
const int LED_AZUL = 17;  // GPIO 17

const byte FILAS = 4; 
const byte COLUMNAS = 4; 

char keys[FILAS][COLUMNAS] = {
  {'1','2','3','A'},
  {'4','5','6','B'},
  {'7','8','9','C'},
  {'*','0','#','D'}
};

byte pinesFilas[FILAS] = {23, 19, 18, 5};    
byte pinesCols[COLUMNAS] = {4, 33, 15, 32};  

Keypad teclado = Keypad(makeKeymap(keys), pinesFilas, pinesCols, FILAS, COLUMNAS);

float tempActual = 0.0;
float tempAnterior = 0.0;
bool primeraLectura = true;
float T_ref = 35.0;       

float Kp = 20.0;           
float Ki = 1.0;            
float Kd = 5.0;            

float error = 0.0;
float integral = 0.0;
float salidaPID = 0.0;   

bool modoConfig = false;
char tipoConfig = ' ';    
String bufferTeclado = "";

unsigned long tiempoAnteriorPID = 0;
const unsigned long intervaloPID = 1000; 

void setup() {
  Serial.begin(115200);

  // Inicializar Pantalla LCD
  lcd.init();
  lcd.backlight();
  lcd.setCursor(0, 0);
  lcd.print("Iniciando Horno");
  lcd.setCursor(0, 1);
  lcd.print("Control PID");
  delay(1500);
  lcd.clear();

  // Inicializar Sensor DS18B20
  sensors.begin();
  sensors.requestTemperatures();
  float lecturaInicial = sensors.getTempCByIndex(0);
  if (lecturaInicial != DEVICE_DISCONNECTED_C) {
    tempActual = lecturaInicial;
    tempAnterior = lecturaInicial;
    primeraLectura = false;
  }

  // Inicializar Servomotor
  myServo.setPeriodHertz(50);
  myServo.attach(SERVO_PIN, 500, 2400);
  myServo.write(THETA_MIN);

  // Configurar Pines de Actuadores y LEDs como Salida
  pinMode(RELAY_PELTIER, OUTPUT);
  pinMode(RELAY_VENT1, OUTPUT);
  pinMode(RELAY_VENT2, OUTPUT);
  pinMode(RELAY_VENT3, OUTPUT);
  pinMode(LED_ROJO, OUTPUT);
  pinMode(LED_AZUL, OUTPUT);

  // Celda Peltier y ventiladores encendidos permanentemente (LOW)
  digitalWrite(RELAY_PELTIER, LOW); 
  digitalWrite(RELAY_VENT1, LOW);   
  digitalWrite(RELAY_VENT2, LOW);   
  digitalWrite(RELAY_VENT3, LOW);   
  
  digitalWrite(LED_ROJO, LOW);
  digitalWrite(LED_AZUL, HIGH);
  
  actualizarPantalla();
}

void loop() {
  // ==========================================
  // BLOQUE 1: LECTURA DEL TECLADO
  // ==========================================
  char tecla = teclado.getKey();
  if (tecla) {
    procesarTeclado(tecla);
  }

  digitalWrite(RELAY_PELTIER, LOW);
  digitalWrite(RELAY_VENT1, LOW);
  digitalWrite(RELAY_VENT2, LOW); 
  digitalWrite(RELAY_VENT3, LOW); 

  unsigned long tiempoActual = millis();
  
  if (tiempoActual - tiempoAnteriorPID >= intervaloPID) {
    float Ts = (tiempoActual - tiempoAnteriorPID) / 1000.0;
    tiempoAnteriorPID = tiempoActual; 

    sensors.requestTemperatures(); 
    float lectura = sensors.getTempCByIndex(0);

    if (lectura != DEVICE_DISCONNECTED_C) {
      tempActual = lectura;
      if (primeraLectura) {
        tempAnterior = tempActual;
        primeraLectura = false;
      }
    }

    if (!modoConfig) {
      // 1. Error actual: e[k] = Tref - T[k]
      error = T_ref - tempActual;

      // 2. Acción Proporcional: P[k] = Kp * e[k]
      float P = Kp * error;

      // 3. Acción Derivativa sobre la temperatura medida: D[k] = -Kd * (T[k] - T[k-1]) / Ts
      float D = -Kd * (tempActual - tempAnterior) / Ts;

      // 4. Acción Integral
      bool saturadoArriba = (salidaPID >= 100.0 && error > 0);
      bool saturadoAbajo  = (salidaPID <= 0.0 && error < 0);
      
      if (!saturadoArriba && !saturadoAbajo) {
        integral += error * Ts;
      }
      float I = Ki * integral;

      // 5. Suma de acciones PID
      float u = P + I + D;

      // 6. Saturación de salida (0% a 100%)
      if (u > 100.0) u = 100.0;
      else if (u < 0.0) u = 0.0;

      salidaPID = u;
      tempAnterior = tempActual;

      // 7. Conversión de salida (0-100%) a ángulo del servomotor
      int servoAngle = map((int)salidaPID, 0, 100, THETA_MIN, THETA_MAX);
      servoAngle = constrain(servoAngle, THETA_MIN, THETA_MAX);
      myServo.write(servoAngle);

      digitalWrite(LED_ROJO, (salidaPID > 2.0) ? HIGH : LOW);

      actualizarPantalla();
    }
  }
}

void procesarTeclado(char t) {
  if (t == 'A' || t == 'B' || t == 'C' || t == 'D') {
    modoConfig = true;
    tipoConfig = t;
    bufferTeclado = "";
    lcd.clear();
    lcd.setCursor(0, 0);
    if (t == 'A') lcd.print("Set T_ref (SP):");
    if (t == 'B') lcd.print("Set Kp:");
    if (t == 'C') lcd.print("Set Ki:");
    if (t == 'D') lcd.print("Set Kd:");
    lcd.setCursor(0, 1);
    lcd.print("_");
    return;
  }

  if (modoConfig) {
    if ((t >= '0' && t <= '9') || t == '*') {
      if (bufferTeclado.length() < 6) {
        if (t == '*') {
          if (bufferTeclado.indexOf('.') == -1) bufferTeclado += '.';
        } else {
          bufferTeclado += t;
        }
        lcd.setCursor(0, 1);
        lcd.print(bufferTeclado + "   ");
      }
    } 
    else if (t == '#') {
      float valorIngresado = bufferTeclado.toFloat();
      lcd.clear();
      
      if (tipoConfig == 'A') { 
        if (valorIngresado >= 0 && valorIngresado <= 80) {
          T_ref = valorIngresado;
          lcd.print("T_ref Actualiz!");
        } else {
          lcd.print("Error: Rango 0-80");
        }
      } 
      else if (tipoConfig == 'B') { 
        Kp = valorIngresado;
        lcd.print("Kp Actualizado!");
      } 
      else if (tipoConfig == 'C') { 
        Ki = valorIngresado;
        integral = 0.0;
        lcd.print("Ki Actualizado!");
      } 
      else if (tipoConfig == 'D') { 
        Kd = valorIngresado;
        lcd.print("Kd Actualizado!");
      }
      
      delay(1000);
      modoConfig = false;
      actualizarPantalla();
    }
  }
}

// ==========================================
// ACTUALIZACIÓN DE PANTALLA LCD
// ==========================================
void actualizarPantalla() {
  lcd.setCursor(0, 0);
  lcd.print("T:");
  lcd.print(tempActual, 1);
  lcd.print("C SP:");
  lcd.print(T_ref, 1);
  lcd.print("  ");

  lcd.setCursor(0, 1);
  lcd.print("OUT:");
  lcd.print((int)salidaPID);
  lcd.print("% E:");
  lcd.print(error, 1);
  lcd.print("   ");
}