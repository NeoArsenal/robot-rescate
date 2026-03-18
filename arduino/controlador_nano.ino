/*
 * CÓDIGO COMBINADO PARA ROBOT DE RESCATE
 * ---------------------------------------------
 * 1. RECIBE comandos de motor ('W','S','L','R','B') desde la Pi.
 * 2. LEE los sensores (Servo, DHT, MQ2, Ultrasonido).
 * 3. ENVÍA los datos de sensores de vuelta a la Pi.
 */

// --- Librerías ---
#include <Servo.h>
#include <DHT.h>
#include <NewPing.h>

// --- Pines de Sensores (¡REVISA ESTOS!) ---
#define PIN_SERVO 9     // Servo (Pin PWM ~)
#define PIN_DHT 4       // Sensor Temp/Humedad (DHT22)
#define PIN_MQ2 A0      // Sensor de Gas (Pin Analógico)
#define PIN_TRIG 5      // Sensor Ultrasonido (Trigger) <-- ¡MOVIDO!
#define PIN_ECHO 6      // Sensor Ultrasonido (Echo)    <-- ¡MOVIDO!

// --- Pines del Motor Izquierdo (A) ---
const int ENA = 10;     // Pin PWM (velocidad). Debe ser un pin ~
const int IN1 = 7;
const int IN2 = 8;

// --- Pines del Motor Derecho (B) ---
const int ENB = 11;     // Pin PWM (velocidad). Debe ser un pin ~
const int IN3 = 12;
const int IN4 = 13;

// --- Objetos de Sensores ---
Servo miServo;
DHT dht(PIN_DHT, DHT22);
NewPing sonar(PIN_TRIG, PIN_ECHO, 200); // Máx. 200 cm

// --- Constantes de Control ---
const int VEL_AVANCE = 200;
const int VEL_GIRO = 180;

// --- Variables Globales ---
char ultimoComando = 'S';
unsigned long tiempoUltimoComando = 0;
unsigned long tiempoUltimoReporte = 0;
const long TIMEOUT_COMANDO = 1000;    // 1 segundo de failsafe para motores
const long INTERVALO_REPORTE = 2000;  // 2 segundos para reportar sensores

void setup() {
  // Configurar pines de motor como SALIDA
  pinMode(ENA, OUTPUT);
  pinMode(IN1, OUTPUT);
  pinMode(IN2, OUTPUT);
  pinMode(ENB, OUTPUT);
  pinMode(IN3, OUTPUT);
  pinMode(IN4, OUTPUT);

  // Iniciar Serial
  Serial.begin(9600); // Coincide con el script de Python

  // Iniciar Sensores
  dht.begin();
  miServo.attach(PIN_SERVO);
  miServo.write(90); // Centrar el servo al iniciar

  // Iniciar con motores detenidos
  detener();
  Serial.println("Controlador Nano (Motores+Sensores) listo.");

  // Inicializar temporizadores
  tiempoUltimoComando = millis();
  tiempoUltimoReporte = millis();
}

void loop() {

  // --- TAREA 1: Controlar Motores (Recibir de la Pi) ---
  if (Serial.available() > 0) {
    char comando = Serial.read();
    ultimoComando = comando; // Guardar el último comando válido
    tiempoUltimoComando = millis(); // Registrar la hora del comando

    // Ejecutar el comando de movimiento
    switch (comando) {
      case 'W': avanzar(); break;
      case 'B': retroceder(); break;
      case 'L': girar_izquierda(); break;
      case 'R': girar_derecha(); break;
      case 'S': detener(); break;
    }
  }

  // --- TAREA 2: Failsafe de Motores ---
  if (millis() - tiempoUltimoComando > TIMEOUT_COMANDO) {
    if (ultimoComando != 'S') { // Solo detener si no estábamos ya detenidos
      detener();
      ultimoComando = 'S'; // Marcar como detenidos
      Serial.println("FAILSAFE: Timeout, motores detenidos.");
    }
  }

  // --- TAREA 3: Leer Sensores y Reportar (Enviar a la Pi) ---
  if (millis() - tiempoUltimoReporte > INTERVALO_REPORTE) {
    tiempoUltimoReporte = millis(); // Reiniciar temporizador de reporte

    // Leer todos los sensores
    float temp = dht.readTemperature();
    float hum = dht.readHumidity();
    int gas = analogRead(PIN_MQ2);
    int dist = sonar.ping_cm();
    if (dist == 0) { dist = 200; } // Poner 200cm si está fuera de rango

    // Validar lectura de DHT (a veces falla)
    if (isnan(temp) || isnan(hum)) {
      Serial.println("WARN: Error leyendo DHT22");
      return; // Saltar este reporte
    }

    // Enviar datos a la Pi en formato CSV
    // Tu script de Python ya sabe cómo leer "DATA,..."
    Serial.print("DATA,");
    Serial.print(temp);
    Serial.print(",");
    Serial.print(hum);
    Serial.print(",");
    Serial.print(gas);
    Serial.print(",");
    Serial.print(dist);
    Serial.println();
  }
}

// --- Funciones de Movimiento ---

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