# 🌡️ Controlador PID de Temperatura con ESP32, Keypad 4×4, LCD I2C, DS18B20 y Servomotor

---

## 📋 Descripción

En esta práctica se desarrolla un sistema embebido de **control PID (Proporcional–Integral–Derivativo)** de temperatura en lazo cerrado basado en **ESP32**, diseñado para regular con alta precisión la temperatura de un horno o cámara térmica mediante el posicionamiento continuo de una compuerta o válvula accionada por un **servomotor** (`20°` a `180°`).

A diferencia del control puramente proporcional ($P$) —que presenta error en estado estable (*offset*)—, este controlador incorpora **acción integral ($I$) con protección *anti-windup*** para eliminar el error permanente y **acción derivativa ($D$) calculada sobre la variable medida** para amortiguar sobreimpulsos (*overshoot*) sin generar picos bruscos al cambiar el *Setpoint*. El usuario puede sintonizar en tiempo real tanto la temperatura de referencia (`T_ref`) como las tres ganancias del controlador (`Kp`, `Ki`, `Kd`) con soporte para decimales mediante un **teclado matricial 4×4**.

La práctica integra:
- 🌡️ Adquisición digital de temperatura mediante sensor **DS18B20** (*OneWire* en `GPIO 25`).
- 📐 Algoritmo **PID discreto** ($T_s \approx 1.0\text{ s}$) con derivada sobre la medición (*Derivative on Measurement*) y *anti-windup* condicional.
- ⚙️ Actuación continua mediante **Servomotor** (`PWM` a `50 Hz`, rango `20°`–`180°` en `GPIO 26`).
- ⌨️ Parametrización completa mediante **Keypad matricial 4×4** (`A`: `T_ref`, `B`: `Kp`, `C`: `Ki`, `D`: `Kd`, `*`: punto decimal, `#`: confirmar).
- 🔌 Control de potencia mediante **4 módulos de relevadores** (*Active-Low*) para celda Peltier y ventiladores de disipación/recirculación.
- 💡 Señalización visual mediante **LED Rojo** (salida PID $> 2\%$) y **LED Azul** (sistema de enfriamiento activo).
- 📟 Telemetría en tiempo real (`T`, `SP`, `OUT%`, `E`) en **LCD 16×2 I2C**.
- 🧪 Simulación mediante **Wokwi**.

---

## 🎯 Objetivo

Implementar un lazo de control PID discreto de temperatura utilizando un **ESP32**, un sensor **DS18B20**, un **servomotor**, un **teclado matricial 4×4**, una pantalla **LCD 16×2 I2C** y un banco de relevadores, comprendiendo el efecto individual y combinado de las acciones $P$, $I$ y $D$ en un proceso térmico.

Al finalizar la práctica, el estudiante será capaz de:
1. Programar un controlador **PID discreto** calculando el periodo de muestreo real $T_s$ mediante `millis()`.
2. Implementar técnicas de control avanzado: **derivada sobre la variable de proceso** ($-K_d \frac{\Delta T}{T_s}$) para evitar el *derivative kick* y **integración condicional (*anti-windup*)** ante saturación del actuador (`0%–100%`).
3. Traducir la señal de control porcentual hacia el ángulo de apertura de un **servomotor** (`20°` a `180°`).
4. Diseñar una interfaz de captura decimal en **Keypad 4×4** y **LCD 16×2 I2C** para sintonizar `T_ref`, `Kp`, `Ki` y `Kd` en línea.
5. Operar de forma coordinada una celda Peltier y ventiladores mediante relevadores con lógica activa en bajo (*Active-Low*).

---

## 🧰 Material requerido

### Hardware

| Componente | Especificación | Cantidad |
| :--- | :--- | :---: |
| **ESP32 DevKit** | Módulo ESP32-WROOM-32 (38 pines) | 1 |
| **Sensor de Temperatura** | DS18B20 digital (Protocolo OneWire) | 1 |
| **Resistencia Pull-Up** | 4.7 kΩ (4700 Ω) para línea de datos `DQ` del DS18B20 | 1 |
| **Servomotor** | Estándar / Micro servo SG90 / MG996R (`50 Hz`, `500–2400 µs`) | 1 |
| **Teclado Matricial** | Keypad de membrana 4×4 (`0–9`, `A–D`, `*`, `#`) | 1 |
| **Pantalla LCD 16×2** | Con módulo adaptador I2C (Dirección `0x27`) | 1 |
| **Módulos de Relevador** | 1 canal / banco de 4 canales (5 V, disparo *Active-Low*) | 4 |
| **Actuadores Térmicos / Aire** | 1 Celda Peltier (12 V) + 3 Ventiladores (1 disipador + 2 internos) | 4 |
| **LEDs Indicadores** | 1 LED Rojo (`OUT > 2%`) y 1 LED Azul (Enfriamiento activo) | 2 |
| **Resistencias Limitadoras** | 1 kΩ (1000 Ω) para protección de los LEDs | 2 |
| **Protoboard** | Tablero de pruebas | 2 |
| **Cables Dupont** | Macho-Macho / Macho-Hembra | Varios |

---

## 🔌 Diagrama de conexión

### 🌡️ Sensor DS18B20 y ⚙️ Servomotor

El sensor **DS18B20** se conecta al **GPIO 25** con una resistencia *pull-up* de **4.7 kΩ** hacia **3.3 V**, mientras que el **servomotor** recibe su señal PWM desde el **GPIO 26**:

| Componente | Pin | Conexión | Observación |
| :--- | :---: | :--- | :--- |
| **DS18B20** | `VCC` | **3.3 V** | Alimentación del sensor |
| **DS18B20** | `DQ` | **GPIO 25** | Bus OneWire con resistencia *pull-up* de **4.7 kΩ** a 3.3 V |
| **DS18B20** | `GND` | **GND** | Tierra común |
| **Servomotor** | `PWM` | **GPIO 26** | Señal PWM `50 Hz` (`20°` a `180°`) |
| **Servomotor** | `V+` | **5 V** | Alimentación positiva |
| **Servomotor** | `GND` | **GND** | Referencia de tierra |

### ⌨️ Teclado Matricial 4×4 (`Keypad`)

Todas las teclas de función (`A`, `B`, `C`, `D`, `*`, `#`) participan activamente en la sintonización del controlador PID:

| Pin Keypad | Tipo | Conexión ESP32 | Teclas asociadas |
| :--- | :---: | :---: | :--- |
| **R1** | Fila 1 | **GPIO 23** | `1`, `2`, `3`, `A` (Configurar `T_ref` / *Setpoint*) |
| **R2** | Fila 2 | **GPIO 19** | `4`, `5`, `6`, `B` (Configurar ganancia `Kp`) |
| **R3** | Fila 3 | **GPIO 18** | `7`, `8`, `9`, `C` (Configurar ganancia `Ki` y reiniciar integral) |
| **R4** | Fila 4 | **GPIO 5** | `*` (Punto decimal `.`), `0`, `#` (Confirmar), `D` (Configurar `Kd`) |
| **C1** | Columna 1 | **GPIO 4** | `1`, `4`, `7`, `*` |
| **C2** | Columna 2 | **GPIO 33** | `2`, `5`, `8`, `0` |
| **C3** | Columna 3 | **GPIO 15** | `3`, `6`, `9`, `#` |
| **C4** | Columna 4 | **GPIO 32** | `A`, `B`, `C`, `D` |

### 📟 Pantalla LCD 16×2 I2C, 🔌 Relevadores y 💡 LEDs

| Componente / Módulo | Pin ESP32 | Función / Carga | Lógica |
| :--- | :---: | :--- | :--- |
| **LCD I2C (`SDA` / `SCL`)** | **GPIO 21 / 22** | Bus I2C (`VCC` a 5 V, `GND` a GND) | Dirección `0x27` |
| **Relé 2 (`RELAY_PELTIER`)** | **GPIO 27** | Celda Peltier | `LOW` = Encendido permanente |
| **Relé 3 (`RELAY_VENT1`)** | **GPIO 14** | Ventilador Disipador Peltier | `LOW` = Encendido permanente |
| **Relé 4 (`RELAY_VENT2`)** | **GPIO 12** | Ventilador Interno 1 | `LOW` = Encendido permanente |
| **Relé 5 (`RELAY_VENT3`)** | **GPIO 13** | Ventilador Interno 2 | `LOW` = Encendido permanente |
| **LED_ROJO** | **GPIO 16** | LED Rojo + R **1 kΩ** a GND | `HIGH` cuando `salidaPID > 2.0%` |
| **LED_AZUL** | **GPIO 17** | LED Azul + R **1 kΩ** a GND | `HIGH` (Enfriamiento activo) |

---

## 🔗 Conexión completa

```text
                                      ESP32
                             ┌─────────────────────┐
                             │                     │
  DS18B20 DQ ───[4.7kΩ]─────►┤ GPIO 25             │
                             │                     │
  Keypad R1..R4 ────────────►┤ GPIO 23, 19, 18, 5  │
  Keypad C1..C4 ────────────►┤ GPIO 4, 33, 15, 32  │
                             │                     │
  LED Rojo (OUT>2%) ◄─[1kΩ]──┤ GPIO 16     GPIO 21 ├────────► LCD SDA
  LED Azul (Cool)   ◄─[1kΩ]──┤ GPIO 17     GPIO 22 ├────────► LCD SCL
                             │                     │
  Servomotor (PWM) ◄─────────┤ GPIO 26             │
  Relé Peltier ◄─────────────┤ GPIO 27             │
  Relé Vent Disipador ◄──────┤ GPIO 14             │
  Relé Vent Interno 1 ◄──────┤ GPIO 12             │
  Relé Vent Interno 2 ◄──────┤ GPIO 13             │
                             │                     │
  3.3V (Sensor) ◄────────────┤ 3V3             GND ├────────► Tierra Común
                             └─────────────────────┘
```

---

## 📚 Librerías

### PlatformIO (`platformio.ini`)

```ini
[env:esp32dev]
platform = espressif32
board = esp32dev
framework = arduino
monitor_speed = 115200
lib_deps =
    paulstoffregen/OneWire
    milesburton/DallasTemperature
    marcoschwartz/LiquidCrystal_I2C
    chris--a/Keypad
    madhephaestus/ESP32Servo
```

---

## 💻 Código

Archivo: `src/main.cpp`

```cpp
#include <Arduino.h>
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

      // 4. Acción Integral con Anti-Windup condicional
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
```

---

## 🖥️ Resultado esperado

### Pantalla LCD 16×2

**1. Operación en Régimen PID:**
En la primera línea se muestra la temperatura actual (`T`) y el punto de referencia (`SP`); en la segunda línea se despliega el porcentaje de salida del controlador (`OUT%`) y el error instantáneo (`E`):

```text
┌────────────────┐
│T:34.8C SP:35.0 │
│OUT:18% E:0.2   │
└────────────────┘
```

**2. Sintonización de Parámetros por Teclado Matricial:**

| Tecla | Parámetro Configurado | Rango / Comportamiento |
| :---: | :--- | :--- |
| **`A`** | `T_ref` (*Setpoint*) | Valida valores decimales entre `0.0` y `80.0 °C` |
| **`B`** | `Kp` (Ganancia Proporcional) | Actualiza la respuesta inmediata al error (por defecto `20.0`) |
| **`C`** | `Ki` (Ganancia Integral) | Actualiza `Ki` (por defecto `1.0`) y reinicia el acumulador `integral = 0.0` |
| **`D`** | `Kd` (Ganancia Derivativa) | Actualiza el amortiguamiento predictivo (por defecto `5.0`) |
| **`*`** | Punto decimal (`.`) | Permite ingresar valores fraccionarios (ej. `0.5`, `1.25`) |
| **`#`** | Confirmar (`Enter`) | Guarda el parámetro y retorna a la pantalla de telemetría |

---

## 🧪 Simulación en Wokwi

La práctica puede simularse utilizando los siguientes componentes en Wokwi:
- `board-esp32-devkit-c-v4`
- `wokwi-servo`
- `wokwi-membrane-keypad`
- `wokwi-ds18b20`
- `wokwi-lcd1602` (`pins: "i2c"`)
- `wokwi-relay-module` (x4)
- `wokwi-led` (x2: rojo y azul)
- `wokwi-resistor` (x3: 4700 Ω para DS18B20, 1000 Ω x2 para LEDs)
- `wokwi-breadboard` (x2)

### Estructura de archivos recomendada

```text
controlador-pid-temperatura-esp32/
│
├── include/
├── lib/
├── src/
│   └── main.cpp
├── diagram.json
├── platformio.ini
└── README.md
```

### Archivo `diagram.json` (Wokwi)

```json
{
  "version": 1,
  "author": "Uri Shaked",
  "editor": "wokwi",
  "parts": [
    {
      "type": "wokwi-breadboard",
      "id": "bb1",
      "top": -145.8,
      "left": -53.2,
      "rotate": 270,
      "attrs": {}
    },
    {
      "type": "wokwi-breadboard",
      "id": "bb2",
      "top": -145.8,
      "left": -254.8,
      "rotate": 270,
      "attrs": {}
    },
    { "type": "board-esp32-devkit-c-v4", "id": "esp", "top": 57.6, "left": 120.04, "attrs": {} },
    {
      "type": "wokwi-resistor",
      "id": "r1",
      "top": -24.85,
      "left": 38.4,
      "attrs": { "value": "1000" }
    },
    {
      "type": "wokwi-resistor",
      "id": "r2",
      "top": -44.05,
      "left": 38.4,
      "attrs": { "value": "1000" }
    },
    {
      "type": "wokwi-lcd1602",
      "id": "lcd1",
      "top": -118.4,
      "left": 399.2,
      "attrs": { "pins": "i2c" }
    },
    {
      "type": "wokwi-relay-module",
      "id": "relay2",
      "top": 447.8,
      "left": -83.6,
      "rotate": 90,
      "attrs": {}
    },
    {
      "type": "wokwi-relay-module",
      "id": "relay3",
      "top": 447.8,
      "left": -150.8,
      "rotate": 90,
      "attrs": {}
    },
    {
      "type": "wokwi-relay-module",
      "id": "relay4",
      "top": 447.8,
      "left": -218,
      "rotate": 90,
      "attrs": {}
    },
    {
      "type": "wokwi-relay-module",
      "id": "relay5",
      "top": 447.8,
      "left": -285.2,
      "rotate": 90,
      "attrs": {}
    },
    { "type": "wokwi-gnd", "id": "gnd2", "top": 0, "left": -135, "attrs": {} },
    {
      "type": "wokwi-ds18b20",
      "id": "temp1",
      "top": 162.07,
      "left": 455.28,
      "attrs": { "temperature": "82.8" }
    },
    {
      "type": "wokwi-resistor",
      "id": "r3",
      "top": 157.55,
      "left": 38.4,
      "attrs": { "value": "4700" }
    },
    {
      "type": "wokwi-led",
      "id": "led1",
      "top": -90,
      "left": -101.4,
      "attrs": { "color": "red", "flip": "" }
    },
    {
      "type": "wokwi-led",
      "id": "led2",
      "top": -42,
      "left": -91.8,
      "attrs": { "color": "blue", "flip": "" }
    },
    { "type": "wokwi-membrane-keypad", "id": "keypad1", "top": 36.4, "left": 495.2, "attrs": {} },
    { "type": "wokwi-servo", "id": "servo1", "top": 526, "left": 172.8, "attrs": {} }
  ],
  "connections": [
    [ "esp:TX", "$serialMonitor:RX", "", [] ],
    [ "esp:RX", "$serialMonitor:TX", "", [] ],
    [ "esp:5V", "bb2:tp.1", "red", [ "h-143.85" ] ],
    [ "relay2:VCC", "bb2:tp.4", "red", [ "v-105.6", "h-67.2", "v-96", "h9.6" ] ],
    [ "relay2:GND", "bb2:tn.5", "black", [ "v-96", "h-66.8", "v-115.2" ] ],
    [ "relay3:VCC", "bb2:tp.6", "red", [ "v-86.4", "h-19.2", "v-134.4" ] ],
    [ "relay3:GND", "bb2:tn.7", "black", [ "v-76.8", "h-18.8", "v-163.2" ] ],
    [ "relay4:VCC", "bb2:tp.8", "red", [ "v0" ] ],
    [ "relay4:GND", "bb2:tn.9", "black", [ "v-259.2", "h0.4" ] ],
    [ "relay5:VCC", "bb2:tp.10", "red", [ "v0" ] ],
    [ "relay5:GND", "bb2:tn.11", "black", [ "v-288", "h0.4" ] ],
    [ "relay2:IN", "bb2:9b.h", "blue", [ "v-86.4", "h134.6" ] ],
    [ "relay3:IN", "bb2:8b.g", "green", [ "v-67.2", "h192.2", "v-9.6" ] ],
    [ "relay4:IN", "bb2:7b.f", "gold", [ "v-57.6", "h230.6", "v-153.6" ] ],
    [ "relay5:IN", "bb2:5b.f", "orange", [ "v-48", "h307.4" ] ],
    [ "lcd1:GND", "bb2:tn.30", "black", [ "v0" ] ],
    [ "esp:GND.1", "bb2:tn.1", "black", [ "h-124.65", "v28.8" ] ],
    [ "led2:A", "bb2:30t.a", "green", [ "v0", "h28.4", "v-19.2" ] ],
    [ "led1:A", "bb2:32t.b", "green", [ "v9.6", "h28.4" ] ],
    [ "led1:C", "gnd2:GND", "green", [ "v0", "h-38.4" ] ],
    [ "led2:C", "gnd2:GND", "green", [ "v0" ] ],
    [ "lcd1:SDA", "bb1:14t.e", "green", [ "h-67.2", "v0.2" ] ],
    [ "lcd1:SCL", "bb1:17t.e", "green", [ "h-124.8", "v0.3" ] ],
    [ "esp:3V3", "bb1:bp.17", "red", [ "h-9.45", "v-29.6" ] ],
    [ "esp:GND.3", "bb1:bn.10", "black", [ "h0" ] ],
    [ "temp1:GND", "bb1:bn.2", "black", [ "v0" ] ],
    [ "temp1:VCC", "bb1:bp.1", "red", [ "v38.4", "h-124.8" ] ],
    [ "temp1:DQ", "bb2:11b.h", "orange", [ "v-163.2", "h-19.2" ] ],
    [ "r3:1", "bb1:bp.19", "red", [ "v0" ] ],
    [ "keypad1:R1", "bb1:18t.e", "green", [ "v9.6", "h-278.4", "v-288", "h76.8" ] ],
    [ "keypad1:R2", "bb1:12t.e", "green", [ "v19.2", "h-298", "v-240", "h-28.8" ] ],
    [ "keypad1:R3", "bb1:11t.e", "green", [ "v28.8", "h-317.1", "v-9.6" ] ],
    [ "keypad1:R4", "bb1:10t.e", "green", [ "v38.4", "h-336.2", "v-9.6" ] ],
    [ "keypad1:C1", "bb1:7t.e", "green", [ "v48", "h-355.3", "v-9.6" ] ],
    [ "keypad1:C2", "bb1:5t.e", "green", [ "v57.6", "h-374.4", "v-211.2" ] ],
    [ "keypad1:C3", "bb1:4t.e", "green", [ "v67.2", "h-0.15" ] ],
    [
      "keypad1:C4",
      "bb2:13b.f",
      "green",
      [ "v76.8", "h-451.5", "v-115.2", "h0", "v-307.2", "h-134.4", "v115.2" ]
    ],
    [ "bb2:30b.j", "bb1:8t.b", "green", [ "h0" ] ],
    [ "bb2:32b.j", "bb1:9t.c", "green", [ "h0" ] ],
    [ "lcd1:VCC", "bb2:tp.29", "red", [ "h0" ] ],
    [ "esp:0", "bb1:6t.a", "", [ "$bb" ] ],
    [ "esp:2", "bb1:5t.a", "", [ "$bb" ] ],
    [ "esp:4", "bb1:7t.a", "", [ "$bb" ] ],
    [ "esp:5", "bb1:10t.a", "", [ "$bb" ] ],
    [ "esp:15", "bb1:4t.a", "", [ "$bb" ] ],
    [ "esp:16", "bb1:8t.a", "", [ "$bb" ] ],
    [ "esp:17", "bb1:9t.a", "", [ "$bb" ] ],
    [ "esp:18", "bb1:11t.a", "", [ "$bb" ] ],
    [ "esp:19", "bb1:12t.a", "", [ "$bb" ] ],
    [ "esp:21", "bb1:14t.a", "", [ "$bb" ] ],
    [ "esp:22", "bb1:17t.a", "", [ "$bb" ] ],
    [ "esp:23", "bb1:18t.a", "", [ "$bb" ] ],
    [ "esp:GND.2", "bb1:19t.a", "", [ "$bb" ] ],
    [ "esp:TX", "bb1:16t.a", "", [ "$bb" ] ],
    [ "esp:RX", "bb1:15t.a", "", [ "$bb" ] ],
    [ "esp:GND.3", "bb1:13t.a", "", [ "$bb" ] ],
    [ "esp:D1", "bb1:3t.a", "", [ "$bb" ] ],
    [ "esp:D0", "bb1:2t.a", "", [ "$bb" ] ],
    [ "esp:CLK", "bb1:1t.a", "", [ "$bb" ] ],
    [ "esp:12", "bb2:7b.j", "", [ "$bb" ] ],
    [ "esp:13", "bb2:5b.j", "", [ "$bb" ] ],
    [ "esp:14", "bb2:8b.j", "", [ "$bb" ] ],
    [ "esp:25", "bb2:11b.j", "", [ "$bb" ] ],
    [ "esp:26", "bb2:10b.j", "", [ "$bb" ] ],
    [ "esp:27", "bb2:9b.j", "", [ "$bb" ] ],
    [ "esp:32", "bb2:13b.j", "", [ "$bb" ] ],
    [ "esp:33", "bb2:12b.j", "", [ "$bb" ] ],
    [ "esp:34", "bb2:15b.j", "", [ "$bb" ] ],
    [ "esp:35", "bb2:14b.j", "", [ "$bb" ] ],
    [ "esp:3V3", "bb2:19b.j", "", [ "$bb" ] ],
    [ "esp:EN", "bb2:18b.j", "", [ "$bb" ] ],
    [ "esp:VP", "bb2:17b.j", "", [ "$bb" ] ],
    [ "esp:VN", "bb2:16b.j", "", [ "$bb" ] ],
    [ "esp:GND.1", "bb2:6b.j", "", [ "$bb" ] ],
    [ "esp:D2", "bb2:4b.j", "", [ "$bb" ] ],
    [ "esp:D3", "bb2:3b.j", "", [ "$bb" ] ],
    [ "esp:CMD", "bb2:2b.j", "", [ "$bb" ] ],
    [ "esp:5V", "bb2:1b.j", "", [ "$bb" ] ],
    [ "r1:1", "bb2:30t.c", "", [ "$bb" ] ],
    [ "r1:2", "bb2:30b.g", "", [ "$bb" ] ],
    [ "r2:1", "bb2:32t.c", "", [ "$bb" ] ],
    [ "r2:2", "bb2:32b.g", "", [ "$bb" ] ],
    [ "r3:1", "bb2:11t.c", "", [ "$bb" ] ],
    [ "r3:2", "bb2:11b.g", "", [ "$bb" ] ],
    [ "bb2:10b.i", "servo1:PWM", "violet", [ "h0", "v422.4" ] ],
    [
      "servo1:V+",
      "bb2:tp.2",
      "red",
      [ "h-67.2", "v-211.1", "h-76.8", "v-86.4", "h-67.2", "v-67.2" ]
    ],
    [
      "bb2:tn.3",
      "servo1:GND",
      "black",
      [ "h-48.1", "v77.6", "h76.8", "v86.4", "h76.8", "v192" ]
    ]
  ],
  "dependencies": {}
}
```

---

## ⚠️ Problemas frecuentes

| Problema | Causa probable | Posible solución |
| :--- | :--- | :--- |
| **El servomotor oscila rápidamente alrededor de `T_ref`** | Ganancia `Kp` o `Kd` excesiva frente a la resolución de `0.0625 °C` del DS18B20 | Reducir `Kd` (`B`/`D`) o filtrar la lectura del sensor para evitar que los saltos de cuantización amplifiquen la derivada. |
| **Respuesta lenta al cambiar de temperatura tras estar saturado** | Acumulación excesiva del término integral (si se desactiva el *anti-windup*) | Verificar que `Ki` se actualice con la tecla **`C`** (lo que reinicia `integral = 0.0`) y mantener activo el bloqueo condicional. |
| **Salto brusco del servomotor al modificar `T_ref` (`A`)** | Derivada aplicada sobre el error en lugar de la medición | Este código ya implementa **derivada sobre la variable medida** ($-K_d \frac{\Delta T}{T_s}$), eliminando el *derivative kick*. |
| **Desajuste entre código y cableado de columna `C2` en Wokwi** | Código asignado a `GPIO 33` mientras `diagram.json` conecta `keypad1:C2` a `bb1:5t.e` (`GPIO 2`) | En el montaje físico asegurar que la columna `C2` del teclado vaya al **GPIO 33** tal como define `pinesCols`. |
| **Caída de voltaje al mover el servomotor con los 4 relés encendidos** | Consumo simultáneo elevado en la línea `5 V` | Alimentar el servomotor y el banco de relevadores desde una fuente externa regulada de **5 V / 2 A** compartiendo `GND`. |

---

## 🧠 Conceptos aprendidos

### 1. Ecuación del Controlador PID Discreto
En cada periodo de muestreo $T_s$ (`1.0 s`), el controlador calcula las tres acciones de control a partir del error $e[k] = T_{\text{ref}} - T[k]$:

$$u[k] = \underbrace{K_p \cdot e[k]}_{P[k]} + \underbrace{K_i \sum_{j=0}^{k} e[j]\,T_s}_{I[k]} - \underbrace{K_d \cdot \frac{T[k] - T[k-1]}{T_s}}_{D[k]}$$

- **Término Proporcional ($P[k]$):** Reacciona instantáneamente a la magnitud del error actual.
- **Término Integral ($I[k]$):** Acumula el error histórico para llevar el error en estado estable ($e_{\text{ss}}$) a cero.
- **Término Derivativo ($D[k]$):** Predice la tendencia de la temperatura a partir de su velocidad de cambio, frenando la acción antes de sobrepasar $T_{\text{ref}}$.

### 2. Protección *Anti-Windup* y Derivada sobre la Medición
- **Anti-Windup Condicional:** Cuando la salida `salidaPID` alcanza el límite físico del actuador (`100%` o `0%`) y el error sigue empujando en esa misma dirección, el integrador congela su acumulación (`integral += error * Ts` se detiene), evitando sobreimpulsos prolongados al retornar a la zona lineal.
- **Derivada sobre $T[k]$:** Al derivar $-T[k]$ en vez de $e[k]$, un cambio escalón en $T_{\text{ref}}$ desde el teclado no provoca un pico infinito en el término derivativo.

---

## 📊 Flujo del programa

```text
               INICIO
                 │
                 ▼
  Inicializar Serial, LCD I2C y DS18B20 (Lectura inicial)
                 │
                 ▼
  Inicializar Servo (GPIO 26 en 20°) y Activar 4 Relés
                 │
                 ▼
  ┌──────► Leer Teclado Matricial (teclado.getKey())
  │              │
  │         ¿Tecla pulsada? ── SÍ ──► A(SP) / B(Kp) / C(Ki) / D(Kd) / *(.) / #
  │              │                    (Activa modoConfig y guarda parámetro)
  │             NO
  │              │
  │              ▼
  │     ¿Pasaron 1000 ms (millis)? ── NO ──┐
  │              │                         │
  │             SÍ                         │
  │              │                         │
  │              ▼                         │
  │    Calcular Ts y Leer DS18B20          │
  │              │                         │
  │              ▼                         │
  │     ¿modoConfig == false? ─────── NO ──┤
  │              │                         │
  │             SÍ                         │
  │              │                         │
  │              ▼                         │
  │    Calcular P, I (Anti-Windup) y D     │
  │    Saturar u = P + I + D en [0..100%]  │
  │              │                         │
  │              ▼                         │
  │    Mapear y Mover Servo (20° a 180°)   │
  │    Actualizar LED Rojo (OUT > 2.0%)    │
  │              │                         │
  │              ▼                         │
  │     Actualizar Pantalla LCD            │
  │              │                         │
  └──────────────┴─────────────────────────┘
```

---

## 📝 Actividad para el estudiante

Modifique el programa y el circuito para analizar experimentalmente el desempeño de cada término del controlador PID:

### Nivel 1 — Básico
1. Enviar por el **Monitor Serial** cada segundo los valores individuales de cada acción en formato CSV (`Tiempo_s,T_ref,T_actual,P,I,D,Salida_PID,Angulo_Servo`) para visualizar la respuesta transitoria en el *Serial Plotter*.
2. Agregar un **filtro exponencial de primer orden (EMA)** sobre la lectura del DS18B20 ($T_f[k] = \alpha T[k] + (1-\alpha)T_f[k-1]$) para suavizar el ruido de cuantización en el término derivativo $D[k]$.

### Nivel 2 — Intermedio
1. Implementar **persistencia en memoria flash** mediante la librería `Preferences.h` para guardar automáticamente `T_ref`, `Kp`, `Ki` y `Kd` cada vez que se confirmen con `#`, recuperándolos al reiniciar el ESP32.
2. Agregar una opción de **cancelación rápida** (por ejemplo, manteniendo presionada la tecla `*` por 1 segundo o usando doble pulsación) para salir de `modoConfig` sin guardar cambios.

### Nivel 3 — Integración
1. Implementar una rutina de **autosintonía (*Auto-Tuning*) por relé (método de Åström–Hägglund)** activable desde el teclado, que induzca una oscilación controlada alrededor de $T_{\text{ref}}$ para calcular automáticamente la ganancia crítica $K_u$ y el periodo crítico $T_u$ (reglas de Ziegler–Nichols).
2. Integrar telemetría vía **Wi-Fi (MQTT / WebSockets)** para graficar en tiempo real la curva de temperatura frente al *Setpoint* y ajustar las constantes PID desde una interfaz web.

---

## 📈 Extensión: Lazos de control industrial y sintonización avanzada

A partir de esta arquitectura de control PID discreto con interfaz local de sintonización, el sistema representa un controlador industrial completo aplicable a hornos, incubadoras, reactores químicos y sistemas HVAC:

```text
  Keypad 4×4 (SP, Kp, Ki, Kd) ──► [ Sumador ] ──► Controlador PID ──► Servomotor (20°–180°) ──► Planta Térmica
                                      ▲           (P + I_aw + D_pv)                                  │
                                      └─────────────────────── Sensor DS18B20 (OneWire) ◄────────────┘
```

---

## 📌 Competencias desarrolladas

- Diseño e implementación de algoritmos de **Control PID discreto** en microcontroladores ESP32.
- Aplicación de técnicas industriales de control: **protección *anti-windup*** y **derivada sobre la variable medida**.
- Sintonización en tiempo real de parámetros de control (`T_ref`, `Kp`, `Ki`, `Kd`) con soporte decimal mediante **Keypad 4×4** y **LCD 16×2 I2C**.
- Mapeo de salidas de control continuo hacia actuadores angulares (**Servomotores PWM**).
- Adquisición digital de temperatura mediante **OneWire** (`DS18B20`) y ejecución determinista con `millis()`.

---

## 👨‍💻 Autores

**Ángel de Jesús Alaniz Guerrero**  
**Astrid Atzin Vargas Torres**  
**Edgar Antonio Ramirez Torres**  

Sistemas Embebidos — ESP32  
Práctica orientada al desarrollo de sistemas embebidos para instrumentación, control automático y sintonización de procesos térmicos.
