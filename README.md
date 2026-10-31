# Sistema Robótico de Búsqueda, Rescate y Triaje en Espacios Confinados (USAR)

> **Prototipo de Invención Tecnológica y Soporte Médico de Emergencia**  
> *Vehículo terrestre no tripulado (UGV) con percepción acústica polar activa, monitoreo de biomarcadores vitales por visión computacional y motor de triaje START para estructuras colapsadas.*

---

## 1. Descripción del Proyecto

En escenarios de desastre (terremotos, colapsos estructurales, minas y socavones), las víctimas quedan atrapadas en cavidades donde la visibilidad es nula, el polvo y humo saturan el ambiente y la presencia de gases tóxicos o inflamables reduce críticamente la ventana de supervivencia.

Este sistema robótico aborda el problema de la exploración en espacios confinados mediante una arquitectura distribuida de tres capas:
1. **Percepción Acústica Polar Activa (Sonar 2D):** Un servomotor ejecuta un barrido continuo ($30^\circ$ a $150^\circ$) con un transductor ultrasónico HC-SR04, reconstruyendo el contorno de la cavidad mediante integración trigonométrica polar, calculando el área libre ($m^2$) y determinando de forma autónoma el vector angular de escape libre de obstáculos.
2. **Biomarcadores Vitales Ópticos (Visión Computacional No Invasiva):** Algoritmo de visión que detecta sobrevivientes, proyecta una Región de Interés (ROI) torácica-facial y cuantifica micro-movimientos periódicos y variación de luminancia espectral para estimar la **frecuencia respiratoria (RPM)** y el nivel de consciencia/actividad motora sin necesidad de contacto físico ni sensores adheridos.
3. **Motor Matemático de Triaje START y Riesgo Ambiental:** Fusión de la concentración de gas combustible/humo (MQ2), temperatura/humedad (DHT22) y el área de confinamiento acústico para calcular el **Índice de Toxicidad y Riesgo Ambiental (ITRA)** y estimar la **Ventana de Intervención Segura (minutos de atmósfera respirable)**, categorizando la escena según el código internacional de colores (Verde, Amarillo, Rojo, Crítico).

---

## 2. Arquitectura General del Sistema

```
                  ┌────────────────────────────────────────────────────────┐
                  │              ESTACIÓN DE OPERADOR (WEB)                │
                  │   Next.js · React · Canvas Sonar HD · Telemetría       │
                  └───────────────────────────▲────────────────────────────┘
                                              │ HTTP / JSON (350 ms)
                                              ▼
                  ┌────────────────────────────────────────────────────────┐
                  │              PROCESAMIENTO CENTRAL (PYTHON)            │
                  │   Flask API · OpenCV · Motor Triaje · Navegación IA    │
                  └───────────────────────────▲────────────────────────────┘
                                              │ Serial USB (9600 baud)
                                              ▼
                  ┌────────────────────────────────────────────────────────┐
                  │             MICROCONTROLADOR (ARDUINO NANO)            │
                  │   Firmware C++ · Control Motores · Barrido Servo Sonar │
                  └──────┬────────────────────┬────────────────────┬───────┘
                         │                    │                    │
                         ▼                    ▼                    ▼
                 [2x Motores DC]        [Servo + HC-SR04]      [Sensores]
                 (Driver L298N)          (Radar 30°-150°)     (MQ2, DHT22)
```

---

## 3. Especificaciones de Hardware y Pines

### Asignación de Pines (Arduino Nano)

| Módulo / Periférico | Pin Arduino Nano | Tipo de Señal | Función |
| :--- | :--- | :--- | :--- |
| **Servomotor del Sonar** | **`D9`** | PWM Digital | Barrido angular activo de $30^\circ$ a $150^\circ$ (pasos de $15^\circ$) |
| **Ultrasonido (Trigger)** | **`D5`** | Digital OUT | Disparo de pulso acústico |
| **Ultrasonido (Echo)** | **`D6`** | Digital IN | Recepción del eco acústico |
| **Sensor Temp / Hum (DHT22)** | **`D4`** | Digital I/O | Protocolo One-Wire ambiental |
| **Sensor de Gas / Humo (MQ2)**| **`A0`** | Analógico IN | Lectura de voltaje de conductividad química (0 - 1023) |
| **Motor Izquierdo (Velocidad)** | **`D10`** | PWM (ENA) | Control de velocidad por ancho de pulso |
| **Motor Izquierdo (Dirección)** | **`D7`**, **`D8`** | Digital (IN1, IN2) | Puentes de polaridad de tracción izquierda |
| **Motor Derecho (Velocidad)** | **`D11`** | PWM (ENB) | Control de velocidad por ancho de pulso |
| **Motor Derecho (Dirección)** | **`D12`**, **`D13`** | Digital (IN3, IN4) | Puentes de polaridad de tracción derecha |

### Esquema de Alimentación Recomendado

* **Rama Digital (Raspberry Pi + Cámara):** Alimentada mediante Powerbank USB independiente (5V / 2.5A mínimo). El Arduino Nano y los sensores ambientales (DHT22, Ultrasonido, MQ2) toman su alimentación directamente por el cable USB de la Raspberry Pi.
* **Rama de Potencia (Motores y Servomotor):** Dos baterías 18650 en serie (7.4V - 8.4V) conectadas a la entrada `Vin` del driver L298N. La alimentación del servomotor se toma de la bornera `5V OUT` del L298N o mediante un regulador reductor Step-Down (LM2596) a 5V.
* **Masa Común:** Todos los terminales negativos (`GND`) de baterías, Arduino y driver L298N deben estar interconectados.

---

## 4. Estructura del Repositorio

```
robot-rescate/
├── arduino/
│   └── controlador_nano/
│       └── controlador_nano.ino       # Firmware C++ con barrido no bloqueante y anticolisión
├── backend-python/
│   ├── main.py                        # Servidor Flask, visión IA, triaje START y navegación
│   ├── deploy.prototxt                # Arquitectura de la red neuronal de visión
│   └── res10_300x300_ssd_iter_140000_fp16.caffemodel # Pesos pre-entrenados del detector
├── frontend-web/
│   ├── app/
│   │   ├── Dashboard.tsx              # Estación de control táctica (Canvas Sonar + Triaje)
│   │   ├── page.tsx                   # Cargador del dashboard con SSR deshabilitado
│   │   ├── layout.tsx                 # Layout raíz del frontend
│   │   └── globals.css                # Estilos globales y paleta de instrumentación
│   ├── package.json                   # Dependencias de Next.js y React 19
│   └── tsconfig.json                  # Configuración de TypeScript
├── PATENTE_MEMORIA_TECNICA.md         # Documento técnico formal de patentabilidad y reivindicaciones
├── .gitignore                         # Reglas de exclusión para Git
└── README.md                          # Documentación principal del repositorio
```

---

## 5. Algoritmos y Nivel Inventivo

### 1. Reconstrucción Polar de Cavidades (Área Libre y Vector de Escape)
El sensor ultrasónico realiza un barrido angular discreto en 9 puntos fijos: $\theta \in \{30^\circ, 45^\circ, 60^\circ, 75^\circ, 90^\circ, 105^\circ, 120^\circ, 135^\circ, 150^\circ\}$. El área libre de la cavidad se calcula por aproximación triangular contigua:
$$A_{\text{libre}} = \frac{1}{2} \sum_{i=1}^{n-1} r_i \cdot r_{i+1} \cdot \sin(\Delta \theta)$$
Donde $\Delta \theta = 15^\circ$ ($0.2618\text{ rad}$). El algoritmo evalúa una ventana móvil de radios para identificar el sector angular con mayor despeje promedio ($\theta_{\text{opt}}$).

### 2. Índice de Toxicidad y Riesgo Ambiental (ITRA)
El sistema combina el peligro químico, el estrés térmico y el factor de confinamiento volumétrico:
$$\text{ITRA} = 0.55 \cdot R_{\text{gas}} + 0.25 \cdot R_{\text{térmico}} + 0.20 \cdot F_{\text{confinamiento}}$$
* $R_{\text{gas}}$: Concentración normalizada del sensor MQ2.
* $R_{\text{térmico}}$: Índice psicrométrico de calor calculado a partir del sensor DHT22.
* $F_{\text{confinamiento}}$: Inverso volumétrico derivado del área acústica $A_{\text{libre}}$.

### 3. Estimación de la Ventana Segura de Intervención
Estima el tiempo remanente (en minutos) antes de que la concentración de gas o calor alcance niveles letales en una cavidad con volumen limitado:
$$T_{\text{segura}} = \frac{45 \cdot (A_{\text{libre}} / 2.0)}{1.0 + (R_{\text{gas}}/25.0) + (R_{\text{térmico}}/50.0)}$$

---

## 6. Guía de Instalación y Puesta en Marcha

### Prerrequisitos
* Python 3.10 o superior.
* Node.js 18 o superior y npm.
* Arduino IDE con soporte para Arduino Nano y las librerías `Servo`, `DHT sensor library` y `NewPing`.

### Paso 1: Carga del Firmware en el Arduino Nano
1. Conecta el Arduino Nano a tu computadora mediante cable USB.
2. Abre el archivo `arduino/controlador_nano/controlador_nano.ino` en el Arduino IDE.
3. En el menú **Herramientas**:
   * Placa: **Arduino Nano**.
   * Procesador: **ATmega328P** (o *ATmega328P (Old Bootloader)* según la versión de tu chip).
   * Puerto: Selecciona el puerto COM correspondiente (ej. `COM5`).
4. Haz clic en **Subir** (Upload).
5. **Cierra el Monitor Serial de Arduino IDE** antes de iniciar Python.

### Paso 2: Ejecución del Backend en Python
1. Abre una terminal en la raíz del proyecto e ingresa a la carpeta del backend:
   ```powershell
   cd backend-python
   ```
2. Instala las dependencias requeridas:
   ```powershell
   pip install flask flask-cors opencv-python numpy pyserial
   ```
3. Inicia el servidor de telemetría y visión:
   ```powershell
   python main.py
   ```
   *El sistema cuenta con escaneo automático de puertos seriales. Si el Arduino está conectado en `COM5`, se enlazará automáticamente. Si no hay hardware conectado, se activará el Gemelo Digital.*

### Paso 3: Ejecución de la Estación de Operador Web
1. En una segunda terminal, ingresa a la carpeta del frontend:
   ```powershell
   cd frontend-web
   ```
2. Instala las dependencias de Node.js:
   ```powershell
   npm install
   ```
3. Inicia el servidor de desarrollo:
   ```powershell
   npm run dev
   ```
4. Abre tu navegador web en:
   👉 **`http://localhost:3000`**

---

## 7. Controles de Operación

* **Modo Teleoperado:** Usa los botones en pantalla o las teclas **W** (avanzar), **A** (giro izquierdo), **S** (retroceder) y **D** (giro derecho). Al soltar la tecla, el robot frena automáticamente.
* **Failsafe Anticolisión:** Si el robot intenta avanzar hacia un obstáculo a menos de 18 cm, el firmware corta automáticamente la tracción.
* **Parada de Emergencia:** El botón **E-STOP** detiene inmediatamente la marcha y desconecta la actuación de los motores.
* **Pausar Barrido:** El botón de pausa en el Sonar detiene el servomotor y lo centra a $90^\circ$ para mediciones frontales estáticas.

---

## 8. Documentación de Patentes

Para consultar la fundamentación de novedad, nivel inventivo, arte previo y el pliego formal de reivindicaciones técnicas de método y aparato, revisa el archivo:
📄 [PATENTE_MEMORIA_TECNICA.md](./PATENTE_MEMORIA_TECNICA.md)

---

## 9. Licencia

Proyecto desarrollado con fines académicos, de investigación y postulación a certámenes de patentes e innovación tecnológica en robótica de rescate urbano (USAR). Todos los derechos reservados.
