/*
 * SISTEMA ROBÓTICO DE EXPLORACIÓN Y TRIAJE EN ESPACIOS CONFINADOS
 * ---------------------------------------------------------------
 * Firmware de Control y Percepción Activa (Arduino Nano)
 *
 * Funcionalidades:
 * 1. Control diferencial PWM de motores DC con Failsafe de comunicación y anticolisión.
 * 2. Barrido angular activo no bloqueante (30° a 150°) con servomotor + ultrasonido HC-SR04.
 * 3. Telemetría en tiempo real:
 *    - Trama rápida de radar:  "RADAR,<angulo>,<distancia_cm>"
 *    - Trama ambiental/estado: "DATA,<temp>,<hum>,<gas>,<dist_frontal>,<angulo_actual>"
 */

// --- Librerías ---
#include <Servo.h>
#include <DHT.h>
#include <NewPing.h>

// --- Pines de Sensores (Hardware original conservado) ---
#define PIN_SERVO 9     // Servo (Pin PWM ~)
#define PIN_DHT 4       // Sensor Temp/Humedad (DHT22)
#define PIN_MQ2 A0      // Sensor de Gas (Pin Analógico)
#define PIN_TRIG 5      // Sensor Ultrasonido (Trigger)
#define PIN_ECHO 6      // Sensor Ultrasonido (Echo)

// --- Pines del Motor Izquierdo (A) ---
const int ENA = 10;     // Pin PWM (velocidad)
const int IN1 = 7;
const int IN2 = 8;

// --- Pines del Motor Derecho (B) ---
const int ENB = 11;     // Pin PWM (velocidad)
const int IN3 = 12;
const int IN4 = 13;

// --- Objetos de Sensores ---
Servo miServo;
DHT dht(PIN_DHT, DHT22);
NewPing sonar(PIN_TRIG, PIN_ECHO, 200); // Máx. 200 cm

// --- Constantes de Control de Motores ---
const int VEL_AVANCE = 200;
const int VEL_GIRO = 180;
const int DISTANCIA_SEGURIDAD_CM = 18; // Parada preventiva de colisión frontal

// --- Constantes del Barrido de Radar Acústico (30° a 150°) ---
const int ANGULO_MIN = 30;
const int ANGULO_MAX = 150;
const int PASO_ANGULO = 15;
const unsigned long INTERVALO_BARRIDO = 220; // ms entre pasos del servo (no bloqueante)

// --- Variables Globales de Estado ---
char ultimoComando = 'S';
int anguloActual = 90;
int direccionBarrido = 1; // 1 = subiendo hacia 150°, -1 = bajando hacia 30°
int ultimaDistanciaFrontal = 200;
bool barridoActivo = true;

// Cache de sensores ambientales
float ultimaTemp = 24.0;
float ultimaHum = 50.0;
int ultimoGas = 120;

// Temporizadores no bloqueantes
unsigned long tiempoUltimoComando = 0;
unsigned long tiempoUltimoReporte = 0;
unsigned long tiempoUltimoBarrido = 0;

const unsigned long TIMEOUT_COMANDO = 1000;   // 1s de failsafe para motores
const unsigned long INTERVALO_REPORTE = 1800; // 1.8s para lectura de DHT22 y MQ2

void setup() {
  // Configurar pines de motor como SALIDA
  pinMode(ENA, OUTPUT);
  pinMode(IN1, OUTPUT);
  pinMode(IN2, OUTPUT);
  pinMode(ENB, OUTPUT);
  pinMode(IN3, OUTPUT);
  pinMode(IN4, OUTPUT);

  // Iniciar Serial
  Serial.begin(9600);

  // Iniciar Sensores
  dht.begin();
  miServo.attach(PIN_SERVO);
  miServo.write(anguloActual);

  // Iniciar con motores detenidos
  detener();
  Serial.println("INFO,Controlador Nano de Exploracion y Radar Activo listo.");

  // Inicializar temporizadores
  unsigned long ahora = millis();
  tiempoUltimoComando = ahora;
  tiempoUltimoReporte = ahora;
  tiempoUltimoBarrido = ahora;
}

void loop() {
  unsigned long ahora = millis();

  // --- TAREA 1: Recepción de Comandos desde Python/Raspberry Pi ---
  if (Serial.available() > 0) {
    char comando = Serial.read();

    if (comando == 'W' || comando == 'B' || comando == 'L' || comando == 'R' || comando == 'S') {
      ultimoComando = comando;
      tiempoUltimoComando = ahora;
      ejecutarComandoMotor(comando);
    } else if (comando == 'P') {
      // Comando opcional para pausar/reanudar el barrido y centrar a 90°
      barridoActivo = !barridoActivo;
      if (!barridoActivo) {
        anguloActual = 90;
        miServo.write(90);
      }
    }
  }

  // --- TAREA 2: Failsafe de Motores por Timeout ---
  if (ahora - tiempoUltimoComando > TIMEOUT_COMANDO) {
    if (ultimoComando != 'S') {
      detener();
      ultimoComando = 'S';
      Serial.println("WARN,FAILSAFE: Timeout de comunicacion, motores detenidos.");
    }
  }

  // --- TAREA 3: Barrido Angular Activo del Sonar (30° a 150°) ---
  if (ahora - tiempoUltimoBarrido >= INTERVALO_BARRIDO) {
    tiempoUltimoBarrido = ahora;

    // 1. Medir distancia en el ángulo donde ya está posicionado el servo
    int dist = sonar.ping_cm();
    if (dist == 0) {
      dist = 200; // Fuera de rango = espacio despejado (200 cm)
    }

    // Si el ángulo apunta hacia el frente (75° a 105°), actualizar distancia frontal
    if (anguloActual >= 75 && anguloActual <= 105) {
      ultimaDistanciaFrontal = dist;

      // Protección anticolisión en hardware si intenta avanzar contra un muro
      if (ultimoComando == 'W' && dist < DISTANCIA_SEGURIDAD_CM) {
        detener();
        ultimoComando = 'S';
        Serial.println("WARN,ANTICOLISION: Obstaculo critico frontal detectado.");
      }
    }

    // 2. Enviar trama rápida de radar polar: RADAR,<angulo>,<distancia>
    Serial.print("RADAR,");
    Serial.print(anguloActual);
    Serial.print(",");
    Serial.println(dist);

    // 3. Avanzar el servo al siguiente ángulo de barrido
    if (barridoActivo) {
      anguloActual += (PASO_ANGULO * direccionBarrido);
      if (anguloActual >= ANGULO_MAX) {
        anguloActual = ANGULO_MAX;
        direccionBarrido = -1;
      } else if (anguloActual <= ANGULO_MIN) {
        anguloActual = ANGULO_MIN;
        direccionBarrido = 1;
      }
      miServo.write(anguloActual);
    }
  }

  // --- TAREA 4: Lectura Ambiental (DHT22 + MQ2) y Reporte General ---
  if (ahora - tiempoUltimoReporte >= INTERVALO_REPORTE) {
    tiempoUltimoReporte = ahora;

    float temp = dht.readTemperature();
    float hum = dht.readHumidity();
    int gas = analogRead(PIN_MQ2);

    if (!isnan(temp) && !isnan(hum)) {
      ultimaTemp = temp;
      ultimaHum = hum;
    }
    ultimoGas = gas;

    // Formato compatible extendido: DATA,<temp>,<hum>,<gas>,<dist_frontal>,<angulo_actual>
    Serial.print("DATA,");
    Serial.print(ultimaTemp, 1);
    Serial.print(",");
    Serial.print(ultimaHum, 1);
    Serial.print(",");
    Serial.print(ultimoGas);
    Serial.print(",");
    Serial.print(ultimaDistanciaFrontal);
    Serial.print(",");
    Serial.println(anguloActual);
  }
}

// --- Funciones de Actuación Motriz ---

void ejecutarComandoMotor(char comando) {
  switch (comando) {
    case 'W':
      if (ultimaDistanciaFrontal >= DISTANCIA_SEGURIDAD_CM) {
        avanzar();
      } else {
        detener();
      }
      break;
    case 'B': retroceder(); break;
    case 'L': girar_izquierda(); break;
    case 'R': girar_derecha(); break;
    case 'S': detener(); break;
  }
}

void avanzar() {
  digitalWrite(IN1, HIGH);
  digitalWrite(IN2, LOW);
  analogWrite(ENA, VEL_AVANCE);
  digitalWrite(IN3, HIGH);
  digitalWrite(IN4, LOW);
  analogWrite(ENB, VEL_AVANCE);
}

void retroceder() {
  digitalWrite(IN1, LOW);
  digitalWrite(IN2, HIGH);
  analogWrite(ENA, VEL_AVANCE);
  digitalWrite(IN3, LOW);
  digitalWrite(IN4, HIGH);
  analogWrite(ENB, VEL_AVANCE);
}

void girar_izquierda() {
  digitalWrite(IN1, LOW);
  digitalWrite(IN2, HIGH);
  analogWrite(ENA, VEL_GIRO);
  digitalWrite(IN3, HIGH);
  digitalWrite(IN4, LOW);
  analogWrite(ENB, VEL_GIRO);
}

void girar_derecha() {
  digitalWrite(IN1, HIGH);
  digitalWrite(IN2, LOW);
  analogWrite(ENA, VEL_GIRO);
  digitalWrite(IN3, LOW);
  digitalWrite(IN4, HIGH);
  analogWrite(ENB, VEL_GIRO);
}

void detener() {
  digitalWrite(IN1, LOW);
  digitalWrite(IN2, LOW);
  analogWrite(ENA, 0);
  digitalWrite(IN3, LOW);
  digitalWrite(IN4, LOW);
  analogWrite(ENB, 0);
}
