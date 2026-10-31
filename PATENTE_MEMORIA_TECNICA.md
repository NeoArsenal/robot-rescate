# MEMORIA DESCRIPTIVA Y ESTRATEGIA DE PATENTABILIDAD

## 1. TÍTULO DE LA INVENCIÓN
**"SISTEMA ROBÓTICO Y MÉTODO DE EXPLORACIÓN Y TRIAJE PRELIMINAR EN ESPACIOS CONFINADOS MEDIANTE BARRIDO ACÚSTICO POLAR Y FUSIÓN DE BIOMARCADORES AMBIENTALES Y VISUALES"**

---

## 2. CAMPO TÉCNICO DE LA INVENCIÓN
La presente invención se enmarca en el sector de la robótica móvil de búsqueda y rescate urbano (USAR, *Urban Search and Rescue*), sistemas embebidos de telemetría ambiental y métodos de triaje médico automatizado a distancia en estructuras colapsadas o túneles confinados.

---

## 3. RESUMEN TÉCNICO (ABSTRACT)
Sistema robótico terrestre y método de procesamiento multimodal para la localización de sobrevivientes, reconstrucción geométrica de cavidades colapsadas y clasificación automatizada de prioridad de rescate (Triaje START) utilizando sensores de bajo costo. El sistema comprende una unidad de barrido acústico servo-controlada (30° a 150°) que genera un perfil polar 2D de despeje estructural, a partir del cual se calcula por integración trigonométrica el área libre de confinamiento ($\text{m}^2$) y el vector óptimo de avance libre de obstáculos. Simultáneamente, un módulo de visión artificial detecta víctimas y proyecta una región de interés (ROI) anatómica torácica-facial sobre la cual cuantifica micro-movimientos periódicos asociados a la actividad respiratoria y variación de luminancia en el canal verde (fotopletismografía remota), discriminando entre estados de consciencia activa, respiración pasiva o inmovilidad crítica. Finalmente, un motor de fusión sensorial combina el factor de confinamiento volumétrico con lecturas de gases inflamables/tóxicos (MQ2) e índice psicrométrico de calor (DHT22) para determinar el **Índice de Toxicidad y Riesgo Ambiental (ITRA)** y estimar en minutos la **Ventana de Intervención Segura** antes del colapso atmosférico de la cavidad.

---

## 4. PROBLEMA TÉCNICO RESUELTO Y VENTAJA INVENTIVA
En el estado de la técnica, los robots de rescate de bajo costo se limitan a transmitir video simple y mostrar valores aislados de distancia o gas, dejando toda la carga cognitiva al operador humano y siendo incapaces de distinguir entre una víctima consciente, una víctima inconsciente que aún respira, o un falso positivo estático. Por otro lado, los robots capaces de realizar mapeo espacial y detección de signos vitales emplean sensores LiDAR 3D o radares Doppler de alta frecuencia que incrementan el costo en miles de dólares y el consumo energético.

**Efecto técnico novedoso de la invención:**
1. **Confinamiento Acústico Integrado en el Riesgo Químico:** Una concentración de 500 ppm de gas no representa el mismo peligro en una galería abierta de $4\,\text{m}^2$ que en un bolsillo de escombros de $0.5\,\text{m}^2$. La invención acopla matemáticamente la integral del barrido ultrasónico polar con la tasa de concentración de gas y estrés térmico para estimar el tiempo remanente de atmósfera respirable.
2. **Verificación de Vitalidad sin Contacto Físico:** Mediante análisis diferencial de fotogramas y variación cromática en la sub-región torácica proyectada a partir del rostro, el sistema verifica signos de vida y frecuencia respiratoria aproximada con una cámara RGB convencional.

---

## 5. PLIEGO DE REIVINDICACIONES TÉCNICAS (CLAIMS)

### Reivindicación 1 (Independiente - De Método)
Un método computerizado de exploración y triaje preliminar automatizado para vehículos robóticos en espacios confinados, **caracterizado porque** comprende las etapas secuenciales y concurrentes de:
a) ejecutar un barrido angular discreto no bloqueante mediante un transductor ultrasónico montado sobre un actuador rotacional entre un ángulo mínimo ($\theta_{\min} = 30^\circ$) y un ángulo máximo ($\theta_{\max} = 150^\circ$), generando un vector de tuplas polares $(\theta_i, r_i)$ que definen el contorno físico de la cavidad;
b) calcular en tiempo real el área libre de confinamiento ($A_{\text{libre}}$) mediante la sumatoria de sectores triangulares polares contiguos según la relación:
$$A_{\text{libre}} = \frac{1}{2} \sum_{i=1}^{n-1} r_i \cdot r_{i+1} \cdot \sin(\Delta \theta)$$
y determinar un vector angular de escape ($\theta_{\text{opt}}$) correspondiente a la ventana angular de máximo despeje promedio;
c) capturar una secuencia de fotogramas mediante un sensor óptico RGB, detectar la ubicación de al menos una víctima y proyectar automáticamente una Región de Interés (ROI) secundaria correspondiente a la zona torácica superior, sobre la cual se calcula la energía cinética diferencial inter-fotograma y la frecuencia de oscilación periódica en el canal verde para estimar la tasa respiratoria por minuto (RPM) y el estado de actividad motora de la víctima; y
d) fusionar el factor de confinamiento espacial derivado de $A_{\text{libre}}$ con mediciones de concentración de gases reductores/inflamables y el índice de estrés termohigrométrico para generar un **Índice Compuesto de Toxicidad y Riesgo Ambiental (ITRA)**, una estimación temporal de ventana de supervivencia en minutos y una clasificación cromática de triaje de emergencia (Verde, Amarillo, Rojo o Crítico) que gobierna tanto las alertas del operador como la evasión autónoma de colisiones del vehículo.

### Reivindicación 2 (Dependiente - De Control y Seguridad Cinemática)
El método de exploración y triaje según la Reivindicación 1, **caracterizado porque** durante el desplazamiento del vehículo en modo autónomo o teleoperado, el microcontrolador evalúa de forma prioritaria las lecturas de distancia dentro del cono frontal de seguridad ($75^\circ \le \theta_i \le 105^\circ$), interrumpiendo de manera autónoma la señal de modulación por ancho de pulso (PWM) de avance cuando $r_i$ es inferior a un umbral crítico de colisión preestablecido, y redirigiendo la trayectoria angular del chasis diferencial hacia el vector angular de escape ($\theta_{\text{opt}}$) cuando el sistema opera en modo de aproximación autónoma hacia la víctima.

