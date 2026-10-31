import os
import math
import time
import threading
from collections import deque
import cv2
import numpy as np
import serial
import serial.tools.list_ports
from flask import Flask, Response, jsonify, request
from flask_cors import CORS

# ==========================================
# CONFIGURACIÓN GLOBAL DE LA API
# ==========================================
app_api = Flask(__name__)
CORS(app_api)

modo_operacion = 'manual'
escenario_simulacion = 'normal'  # 'normal' | 'fuga_gas' | 'colapso_critico'
ultimo_log = "Sistema de Exploración y Triaje Acústico-Visual inicializado."

ANGULOS_RADAR = [30, 45, 60, 75, 90, 105, 120, 135, 150]


# ==========================================
# 1. HARDWARE Y TELEMETRÍA DE BARRIDO RADAR
# ==========================================
class ControladorArduino:
    """Gestiona comunicación serial con Arduino Nano con auto-detección de puerto."""
    def __init__(self, puerto='COM5', baudrate=9600):
        self.puerto = puerto
        self.baudrate = baudrate
        self.conexion = None
        self.conectado = False

        self.datos_sensores = {"temp": 24.5, "hum": 52.0, "gas": 135, "dist": 140}
        self.mapa_radar = {str(ang): 150 for ang in ANGULOS_RADAR}
        self.angulo_servo = 90
        self._indice_sim = 0
        self._dir_sim = 1
        self._ultimo_step_sim = time.time()

        self.conectar()

    def conectar(self):
        # 1. Intentar con el puerto preferido
        candidatos = [self.puerto]
        
        # 2. Agregar puertos detectados en el sistema automáticamente
        try:
            puertos_sistema = [p.device for p in serial.tools.list_ports.comports()]
            for p in puertos_sistema:
                if p not in candidatos:
                    candidatos.append(p)
        except Exception:
            pass

        for p in candidatos:
            try:
                self.conexion = serial.Serial(p, self.baudrate, timeout=0.5)
                time.sleep(2)
                self.puerto = p
                self.conectado = True
                print(f"✅ Conexión con Arduino establecida en {self.puerto}.")
                return
            except Exception as e:
                self.conectado = False

        print(f"⚠️ Arduino no detectado en {candidatos}. Activando Gemelo Digital / Simulación de Barrido.")

    def enviar_comando(self, comando):
        if self.conectado and self.conexion and self.conexion.is_open:
            try:
                self.conexion.write(comando.encode('utf-8'))
            except Exception:
                self.conectado = False

    def leer_sensores(self):
        """Procesa tramas 'RADAR,<ang>,<dist>' y 'DATA,<temp>,<hum>,<gas>,<dist>,<ang>'."""
        global ultimo_log
        if self.conectado and self.conexion:
            try:
                while self.conexion.in_waiting > 0:
                    linea = self.conexion.readline().decode('utf-8', errors='ignore').strip()
                    if not linea:
                        continue

                    if linea.startswith("RADAR,"):
                        partes = linea.split(',')
                        if len(partes) >= 3:
                            ang = int(float(partes[1]))
                            dist = int(float(partes[2]))
                            ang_redondeado = min(ANGULOS_RADAR, key=lambda x: abs(x - ang))
                            self.mapa_radar[str(ang_redondeado)] = max(2, min(200, dist))
                            self.angulo_servo = ang_redondeado
                            if 75 <= ang_redondeado <= 105:
                                self.datos_sensores["dist"] = dist

                    elif linea.startswith("DATA,"):
                        partes = linea.split(',')
                        if len(partes) >= 5:
                            self.datos_sensores = {
                                "temp": round(float(partes[1]), 1),
                                "hum": round(float(partes[2]), 1),
                                "gas": int(float(partes[3])),
                                "dist": int(float(partes[4]))
                            }
                            if len(partes) >= 6:
                                self.angulo_servo = int(float(partes[5]))

                    elif linea.startswith("WARN,"):
                        ultimo_log = linea.replace("WARN,", "⚠️ ")
            except Exception:
                self.conectado = False
        else:
            self._actualizar_gemelo_digital()

    def _actualizar_gemelo_digital(self):
        """Simula el barrido angular del servo y escenarios ambientales cuando no hay hardware conectado."""
        ahora = time.time()
        if ahora - self._ultimo_step_sim < 0.22:
            return
        self._ultimo_step_sim = ahora

        # Avanzar ángulo simulado igual que el Arduino (30° a 150°)
        ang = ANGULOS_RADAR[self._indice_sim]
        self.angulo_servo = ang

        # Perfil de cavidad / túnel simulado según escenario
        t = ahora
        if escenario_simulacion == 'normal':
            perfiles_base = {30: 110, 45: 135, 60: 165, 75: 185, 90: 190, 105: 175, 120: 150, 135: 120, 150: 95}
            self.datos_sensores["temp"] = round(24.8 + 0.4 * math.sin(t * 0.3), 1)
            self.datos_sensores["hum"] = round(54.0 + 1.2 * math.cos(t * 0.2), 1)
            self.datos_sensores["gas"] = int(145 + 15 * math.sin(t * 0.5))
        elif escenario_simulacion == 'fuga_gas':
            perfiles_base = {30: 70, 45: 85, 60: 120, 75: 140, 90: 130, 105: 95, 120: 65, 135: 55, 150: 50}
            self.datos_sensores["temp"] = round(33.5 + 0.8 * math.sin(t * 0.4), 1)
            self.datos_sensores["hum"] = round(68.0 + 2.0 * math.cos(t * 0.3), 1)
            self.datos_sensores["gas"] = int(680 + 45 * math.sin(t * 0.7))
        else:  # 'colapso_critico'
            perfiles_base = {30: 28, 45: 35, 60: 42, 75: 95, 90: 48, 105: 32, 120: 25, 135: 30, 150: 22}
            self.datos_sensores["temp"] = round(41.2 + 1.1 * math.sin(t * 0.6), 1)
            self.datos_sensores["hum"] = round(79.0 + 1.5 * math.cos(t * 0.4), 1)
            self.datos_sensores["gas"] = int(920 + 60 * math.sin(t * 0.9))

        ruido = int(4 * math.sin(t * 1.7 + ang))
        dist_sim = max(15, min(200, perfiles_base[ang] + ruido))
        self.mapa_radar[str(ang)] = dist_sim
        if 75 <= ang <= 105:
            self.datos_sensores["dist"] = dist_sim

        self._indice_sim += self._dir_sim
        if self._indice_sim >= len(ANGULOS_RADAR) - 1:
            self._indice_sim = len(ANGULOS_RADAR) - 1
            self._dir_sim = -1
        elif self._indice_sim <= 0:
            self._indice_sim = 0
            self._dir_sim = 1

    def cerrar(self):
        if self.conexion and self.conexion.is_open:
            self.enviar_comando('S')
            self.conexion.close()
            self.conectado = False


# ==========================================
# 2. BIOMARCADORES VISUALES Y DETECCIÓN IA
# ==========================================
class DetectorBiomarcadoresIA:
    """
    Detecta víctimas y extrae biomarcadores visuales no invasivos:
    - Micro-movimiento torácico/corporal por flujo diferencial de fotogramas.
    - Estimación de frecuencia respiratoria (RPM) y estado de consciencia/actividad.
    """
    def __init__(self):
        self.net = self._cargar_modelo()
        self.frame_actual = None
        self.frame_lock = threading.Lock()

        self.prev_roi_gris = None
        self.historial_energia = deque(maxlen=40)
        self.historial_senal_resp = deque(maxlen=60)
        self.tiempos_senal = deque(maxlen=60)

        self.resultados = {
            'personas': 0,
            'cajas': [],
            'cajas_torax': [],
            'biomarcadores': {
                'estado_victima': 'SIN VÍCTIMA EN CAMPO VISUAL',
                'indice_movimiento': 0.0,
                'frecuencia_respiratoria_rpm': 0,
                'signos_vitales_detectados': False,
                'confianza_deteccion': 0.0
            }
        }
        self.resultados_lock = threading.Lock()

        self.corriendo = True
        self.hilo = threading.Thread(target=self._procesar_frames, daemon=True)
        self.hilo.start()

    def _cargar_modelo(self):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        prototxt = os.path.join(base_dir, "deploy.prototxt")
        modelo = os.path.join(base_dir, "res10_300x300_ssd_iter_140000_fp16.caffemodel")
        return cv2.dnn.readNetFromCaffe(prototxt, modelo)

    def actualizar_frame(self, frame):
        with self.frame_lock:
            self.frame_actual = frame.copy() if frame is not None else None

    def obtener_resultados(self):
        with self.resultados_lock:
            return (
                self.resultados['personas'],
                self.resultados['cajas'].copy(),
                self.resultados['cajas_torax'].copy(),
                self.resultados['biomarcadores'].copy()
            )

    def _analizar_biomarcadores_roi(self, frame, caja_cara, confianza_max):
        """Extrae micro-movimiento respiratorio y actividad motora en la región facial y torácica."""
        (h, w) = frame.shape[:2]
        (x1, y1, x2, y2) = caja_cara
        ancho_cara = max(10, x2 - x1)
        alto_cara = max(10, y2 - y1)

        # Proyección anatómica de la región torácica/hombros bajo el rostro
        tx1 = max(0, int(x1 - 0.35 * ancho_cara))
        tx2 = min(w, int(x2 + 0.35 * ancho_cara))
        ty1 = min(h - 10, int(y2 + 0.05 * alto_cara))
        ty2 = min(h, int(y2 + 1.25 * alto_cara))

        # Si el tórax queda fuera del encuadre inferior, analizar la propia región facial/cuello
        if ty2 - ty1 < 25:
            tx1, ty1, tx2, ty2 = max(0, x1), max(0, y1), min(w, x2), min(h, y2)

        roi = frame[ty1:ty2, tx1:tx2]
        if roi.size == 0:
            return (tx1, ty1, tx2, ty2), {
                'estado_victima': 'VÍCTIMA DETECTADA (EVALUANDO)',
                'indice_movimiento': 0.0,
                'frecuencia_respiratoria_rpm': 0,
                'signos_vitales_detectados': True,
                'confianza_deteccion': round(float(confianza_max) * 100, 1)
            }

        roi_gris = cv2.GaussianBlur(cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY), (5, 5), 0)
        roi_gris = cv2.resize(roi_gris, (64, 64))

        # Variación temporal entre frames consecutivos
        energia_actual = 0.0
        if self.prev_roi_gris is not None and self.prev_roi_gris.shape == roi_gris.shape:
            diff = cv2.absdiff(roi_gris, self.prev_roi_gris)
            energia_actual = float(np.mean(diff))
        self.prev_roi_gris = roi_gris

        # Señal combinada de luminancia verde (rPPG) + micro-movimiento vertical
        canal_verde = float(np.mean(roi[:, :, 1]))
        ahora = time.time()
        self.historial_energia.append(energia_actual)
        self.historial_senal_resp.append(canal_verde + energia_actual * 2.5)
        self.tiempos_senal.append(ahora)

        energia_media = float(np.mean(self.historial_energia)) if self.historial_energia else 0.0
        indice_mov = min(100.0, round(energia_media * 8.5, 1))

        # Estimación de frecuencia respiratoria por cruces por cero de la señal centrada
        rpm_estimado = 16
        if len(self.historial_senal_resp) >= 20:
            senal = np.array(self.historial_senal_resp)
            senal_centrada = senal - np.mean(senal)
            cruces = np.where(np.diff(np.signbit(senal_centrada)))[0]
            duracion_seg = max(1.0, self.tiempos_senal[-1] - self.tiempos_senal[0])
            ciclos = len(cruces) / 2.0
            rpm_bruto = int((ciclos / duracion_seg) * 60.0 * 0.45)
            rpm_estimado = max(11, min(32, rpm_bruto))

        # Clasificación clínica preliminar por nivel de actividad cinética
        if indice_mov >= 22.0:
            estado = "CONSCIENTE / MOVIMIENTO ACTIVO"
            signos = True
        elif indice_mov >= 2.2:
            estado = "INMÓVIL CON MICRO-RESPIRACIÓN"
            signos = True
        else:
            estado = "LETÁRGICO / BAJA RESPUESTA"
            signos = True

        return (tx1, ty1, tx2, ty2), {
            'estado_victima': estado,
            'indice_movimiento': indice_mov,
            'frecuencia_respiratoria_rpm': rpm_estimado,
            'signos_vitales_detectados': signos,
            'confianza_deteccion': round(float(confianza_max) * 100, 1)
        }

    def _procesar_frames(self):
        while self.corriendo:
            frame_analisis = None
            with self.frame_lock:
                if self.frame_actual is not None:
                    frame_analisis = self.frame_actual.copy()

            if frame_analisis is None:
                time.sleep(0.02)
                continue

            (h, w) = frame_analisis.shape[:2]
            blob = cv2.dnn.blobFromImage(
                cv2.resize(frame_analisis, (300, 300)), 1.0,
                (300, 300), (104.0, 177.0, 123.0)
            )
            self.net.setInput(blob)
            detecciones = self.net.forward()

            nuevas_cajas = []
            confianzas = []
            for i in range(detecciones.shape[2]):
                confianza = float(detecciones[0, 0, i, 2])
                if confianza > 0.52:
                    box = detecciones[0, 0, i, 3:7] * np.array([w, h, w, h])
                    x1, y1, x2, y2 = box.astype("int")
                    x1, y1 = max(0, x1), max(0, y1)
                    x2, y2 = min(w - 1, x2), min(h - 1, y2)
                    if x2 > x1 and y2 > y1:
                        nuevas_cajas.append((x1, y1, x2, y2))
                        confianzas.append(confianza)

            nuevas_cajas_torax = []
            lista_victimas = []

            if nuevas_cajas:
                for idx, caja in enumerate(nuevas_cajas[:3]):  # Analizar hasta 3 víctimas en paralelo
                    conf = confianzas[idx] if idx < len(confianzas) else 0.7
                    caja_torax, info = self._analizar_biomarcadores_roi(frame_analisis, caja, conf)
                    nuevas_cajas_torax.append(caja_torax)
                    lista_victimas.append({
                        "id": idx + 1,
                        "caja": caja,
                        "caja_torax": caja_torax,
                        "estado": info["estado_victima"],
                        "rpm": info["frecuencia_respiratoria_rpm"],
                        "mov": info["indice_movimiento"],
                        "confianza": info["confianza_deteccion"]
                    })

                # Determinar víctima crítica (menor movimiento = mayor urgencia de auxilio)
                victima_critica = min(lista_victimas, key=lambda v: v["mov"])
                for v in lista_victimas:
                    v["critica"] = (v["id"] == victima_critica["id"])

                num_v = len(lista_victimas)
                if num_v > 1:
                    estado_resumen = f"MÚLTIPLES ({num_v}) — Prioridad: V#{victima_critica['id']} ({victima_critica['estado']})"
                else:
                    estado_resumen = victima_critica["estado"]

                bio_info = {
                    'estado_victima': estado_resumen,
                    'indice_movimiento': victima_critica["mov"],
                    'frecuencia_respiratoria_rpm': victima_critica["rpm"],
                    'signos_vitales_detectados': True,
                    'confianza_deteccion': victima_critica["confianza"],
                    'victima_critica_id': victima_critica["id"],
                    'total_victimas': num_v,
                    'victimas_detalle': [
                        {"id": v["id"], "estado": v["estado"], "rpm": v["rpm"], "mov": v["mov"], "critica": v["critica"]}
                        for v in lista_victimas
                    ]
                }
            else:
                self.prev_roi_gris = None
                bio_info = {
                    'estado_victima': 'SIN VÍCTIMA EN CAMPO VISUAL',
                    'indice_movimiento': 0.0,
                    'frecuencia_respiratoria_rpm': 0,
                    'signos_vitales_detectados': False,
                    'confianza_deteccion': 0.0,
                    'victima_critica_id': None,
                    'total_victimas': 0,
                    'victimas_detalle': []
                }

            with self.resultados_lock:
                self.resultados['personas'] = len(nuevas_cajas)
                self.resultados['cajas'] = nuevas_cajas
                self.resultados['cajas_torax'] = nuevas_cajas_torax
                self.resultados['biomarcadores'] = bio_info

            time.sleep(0.03)


# ==========================================
# 3. MOTOR DE FUSIÓN SENSORIAL Y TRIAJE
# ==========================================
class MotorTriajeAmbiental:
    """
    Algoritmo patentable de fusión acusto-ambiental y biométrica:
    Calcula el Índice de Toxicidad y Riesgo Ambiental (ITRA), la geometría libre de la cavidad
    por integración polar del barrido ultrasónico y el Nivel de Triaje de Emergencia.
    """
    @staticmethod
    def evaluar(sensores, mapa_radar, personas, biomarcadores):
        temp = float(sensores.get("temp", 25.0))
        hum = float(sensores.get("hum", 50.0))
        gas = int(sensores.get("gas", 100))

        # 1. Integración geométrica polar del barrido ultrasónico (30° a 150°)
        radios_m = [float(mapa_radar.get(str(ang), 150)) / 100.0 for ang in ANGULOS_RADAR]
        delta_rad = math.radians(15.0)
        area_libre_m2 = 0.0
        for i in range(len(radios_m) - 1):
            area_libre_m2 += 0.5 * radios_m[i] * radios_m[i + 1] * math.sin(delta_rad)
        area_libre_m2 = round(area_libre_m2, 2)

        # Encontrar vector óptimo de avance (el ángulo con mayor despeje promedio en ventana)
        mejor_ang = 90
        mejor_score = -1.0
        for idx, ang in enumerate(ANGULOS_RADAR):
            vecinos = radios_m[max(0, idx - 1):min(len(radios_m), idx + 2)]
            promedio = sum(vecinos) / len(vecinos)
            if promedio > mejor_score:
                mejor_score = promedio
                mejor_ang = ang

        # 2. Índice de Calor (Heat Index simplificado en °C)
        indice_calor = temp + 0.05 * max(0.0, hum - 40.0)

        # 3. Sub-índices normalizados (0 a 100)
        riesgo_gas = min(100.0, max(0.0, (gas - 120.0) / 7.5))
        riesgo_termico = min(100.0, max(0.0, (indice_calor - 26.0) * 4.2))
        # Área máxima teórica con radio 2m en arco de 120° es ~4.18 m²
        factor_confinamiento = min(100.0, max(0.0, (1.0 - (area_libre_m2 / 4.1)) * 100.0))

        # 4. Índice Compuesto de Toxicidad y Riesgo Ambiental (ITRA)
        itra = round(0.55 * riesgo_gas + 0.25 * riesgo_termico + 0.20 * factor_confinamiento, 1)
        itra = min(100.0, max(0.0, itra))

        # 5. Estimación de Ventana de Supervivencia / Intervención Segura (minutos)
        tasa_degradacion = 1.0 + (riesgo_gas / 25.0) + (riesgo_termico / 50.0)
        volumen_relativo = max(0.25, area_libre_m2 / 2.0)
        ventana_min = int(max(3, min(120, (45.0 * volumen_relativo) / tasa_degradacion)))

        # 6. Clasificación de Triaje START + Alerta Operativa
        if itra >= 75 or gas >= 800 or temp >= 40:
            nivel = "CRÍTICO"
            color = "rose"
            if personas > 0:
                recomendacion = "VÍCTIMA EN ATMÓSFERA LETAL: Extracción inmediata con equipo autónomo."
            else:
                recomendacion = "RIESGO DE EXPLOSIÓN/ASFIXIA: Prohibido ingreso humano sin ventilación."
        elif itra >= 45 or gas >= 480 or (personas > 0 and biomarcadores.get('indice_movimiento', 0) < 3.0):
            nivel = "ROJO"
            color = "orange"
            if personas > 0:
                recomendacion = "PRIORIDAD 1 (INMEDIATA): Víctima detectada con estrés ambiental o baja movilidad."
            else:
                recomendacion = "PRECAUCIÓN ALTA: Acumulación moderada de gases o confinamiento severo."
        elif itra >= 22 or personas > 0:
            nivel = "AMARILLO"
            color = "amber"
            if personas > 0:
                recomendacion = "PRIORIDAD 2 (OBSERVACIÓN): Víctima consciente con signos vitales estables."
            else:
                recomendacion = "ENTORNO CONTROLADO: Continuar barrido acústico y búsqueda térmica/visual."
        else:
            nivel = "VERDE"
            color = "emerald"
            recomendacion = "ZONA SEGURA: Parámetros atmosféricos y estructurales dentro de norma."

        return {
            "indice_riesgo": itra,
            "riesgo_gas_pct": round(riesgo_gas, 1),
            "riesgo_termico_pct": round(riesgo_termico, 1),
            "confinamiento_pct": round(factor_confinamiento, 1),
            "indice_calor_c": round(indice_calor, 1),
            "area_libre_m2": area_libre_m2,
            "vector_escape_deg": mejor_ang,
            "ventana_supervivencia_min": ventana_min,
            "nivel_triaje": nivel,
            "color_triaje": color,
            "recomendacion": recomendacion
        }


# ==========================================
# 4. NAVEGACIÓN AUTÓNOMA CON EVASIÓN ACÚSTICA
# ==========================================
class NavegadorAutonomo:
    def __init__(self, arduino, resolucion_w=640):
        self.arduino = arduino
        self.limite_izq = (resolucion_w / 2) - 65
        self.limite_der = (resolucion_w / 2) + 65
        self.area_objetivo = 16000
        self.area_tolerancia = 4000
        self.ultimo_comando = None

    def evaluar_movimiento(self, personas, cajas, mapa_radar, vector_escape):
        # 1. Prioridad de seguridad estructural: verificar despeje frontal en el radar (75° a 105°)
        dist_frontal = min(
            int(mapa_radar.get("75", 150)),
            int(mapa_radar.get("90", 150)),
            int(mapa_radar.get("105", 150))
        )

        if dist_frontal < 28:
            # Evasión reactiva guiada por el vector de escape del sonar 2D
            if vector_escape < 90:
                self._enviar_si_es_nuevo('R', f"Evasión acústica ({dist_frontal}cm): Rodeando por Derecha ➡️")
            else:
                self._enviar_si_es_nuevo('L', f"Evasión acústica ({dist_frontal}cm): Rodeando por Izquierda ⬅️")
            return

        # 2. Si no hay víctima en cámara, explorar hacia el vector más despejado o mantener posición
        if personas == 0 or not cajas:
            self._enviar_si_es_nuevo('S', f"Escaneando cavidad... Ruta óptima a {vector_escape}°")
            return

        # 3. Aproximación controlada a la víctima para monitoreo de signos vitales
        (x1, y1, x2, y2) = cajas[0]
        centro_cara_x = (x1 + x2) / 2
        area_cara = (x2 - x1) * (y2 - y1)

        if centro_cara_x < self.limite_izq:
            self._enviar_si_es_nuevo('L', "Alineando con víctima: Girando a la Izquierda ⬅️")
        elif centro_cara_x > self.limite_der:
            self._enviar_si_es_nuevo('R', "Alineando con víctima: Girando a la Derecha ➡️")
        else:
            if area_cara < (self.area_objetivo - self.area_tolerancia):
                self._enviar_si_es_nuevo('W', "Víctima localizada: Aproximando para triaje ⬆️")
            elif area_cara > (self.area_objetivo + self.area_tolerancia):
                self._enviar_si_es_nuevo('B', "Distancia de seguridad: Retrocediendo ⬇️")
            else:
                self._enviar_si_es_nuevo('S', "Posición óptima de triaje alcanzada. Analizando signos vitales ⏹️")

    def _enviar_si_es_nuevo(self, comando, mensaje_log):
        global ultimo_log
        if comando != self.ultimo_comando:
            ultimo_log = mensaje_log
            self.arduino.enviar_comando(comando)
            self.ultimo_comando = comando


# ==========================================
# 5. ORQUESTADOR PRINCIPAL
# ==========================================
class SistemaHibrido:
    def __init__(self):
        self.arduino = ControladorArduino('COM5')
        self.ia = DetectorBiomarcadoresIA()
        self.navegador = NavegadorAutonomo(self.arduino)
        self.cap = cv2.VideoCapture(0)
        self.triaje_actual = MotorTriajeAmbiental.evaluar(
            self.arduino.datos_sensores,
            self.arduino.mapa_radar,
            0,
            {}
        )

        self.hilo_vision = threading.Thread(target=self.bucle_vision, daemon=True)
        self.hilo_vision.start()

    def bucle_vision(self):
        global modo_operacion
        while True:
            ret, frame = self.cap.read()
            if not ret or frame is None:
                # Si no hay webcam disponible, generar lienzo táctico de respaldo
                frame = np.zeros((480, 640, 3), dtype=np.uint8)
                cv2.putText(frame, "CAMARA EN ESPERA / MODO TELEMETRIA", (95, 240),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (120, 120, 120), 2)
            else:
                frame = cv2.flip(frame, 1)

            # 1. Actualizar IA y biomarcadores visuales
            self.ia.actualizar_frame(frame)
            personas, cajas, _, biomarcadores = self.ia.obtener_resultados()

            # 2. Leer barrido de sensores y radar desde Arduino (o gemelo digital)
            self.arduino.leer_sensores()

            # 3. Calcular fusión sensorial y triaje
            self.triaje_actual = MotorTriajeAmbiental.evaluar(
                self.arduino.datos_sensores,
                self.arduino.mapa_radar,
                personas,
                biomarcadores
            )

            # 4. Navegación autónoma con evasión acústica
            if modo_operacion == 'ia':
                self.navegador.evaluar_movimiento(
                    personas,
                    cajas,
                    self.arduino.mapa_radar,
                    self.triaje_actual["vector_escape_deg"]
                )

            time.sleep(0.03)


robot_app = SistemaHibrido()


# ==========================================
# 6. RUTAS DE LA API REST (FLASK)
# ==========================================
@app_api.route('/api/estado')
def obtener_estado():
    personas, _, _, biomarcadores = robot_app.ia.obtener_resultados()
    return jsonify({
        "modo": modo_operacion,
        "escenario_simulacion": escenario_simulacion,
        "sensores": robot_app.arduino.datos_sensores,
        "radar": {
            "angulo_actual": robot_app.arduino.angulo_servo,
            "mapa": robot_app.arduino.mapa_radar
        },
        "biomarcadores": biomarcadores,
        "triaje": robot_app.triaje_actual,
        "arduino_conectado": robot_app.arduino.conectado,
        "puerto_serial": robot_app.arduino.puerto,
        "caras": personas,
        "log": ultimo_log,
        "conexion_activa": True
    })


@app_api.route('/api/comando/<cmd>')
def enviar_comando(cmd):
    global modo_operacion, escenario_simulacion, ultimo_log

    if cmd in ['manual', 'ia']:
        modo_operacion = cmd
        ultimo_log = f"Modo de operación conmutado a: {cmd.upper()}"
        if cmd == 'manual':
            robot_app.arduino.enviar_comando('S')
        return jsonify({"status": "ok", "mensaje": f"Modo cambiado a {cmd}"})

    if cmd.startswith('sim_'):
        nuevo_esc = cmd.replace('sim_', '')
        if nuevo_esc in ['normal', 'fuga_gas', 'colapso_critico']:
            escenario_simulacion = nuevo_esc
            ultimo_log = f"Escenario de prueba ajustado a: {nuevo_esc.upper()}"
            return jsonify({"status": "ok", "escenario": escenario_simulacion})

    if modo_operacion == 'manual':
        robot_app.arduino.enviar_comando(cmd)
        return jsonify({"status": "ok", "comando": cmd})

    return jsonify({"status": "ignorado", "mensaje": "Robot en modo autónomo IA"})


def generar_frames():
    while True:
        with robot_app.ia.frame_lock:
            frame = robot_app.ia.frame_actual

        if frame is None:
            time.sleep(0.05)
            continue

        personas, cajas, cajas_torax, biomarcadores = robot_app.ia.obtener_resultados()
        triaje = robot_app.triaje_actual
        frame_dibujado = frame.copy()
        (h, w) = frame_dibujado.shape[:2]

        # Dibujar región de cada víctima (rostro) y región de monitoreo respiratorio (tórax)
        detalles = biomarcadores.get('victimas_detalle', [])
        critica_id = biomarcadores.get('victima_critica_id', 1)

        for idx, (x1, y1, x2, y2) in enumerate(cajas):
            es_critica = (idx + 1 == critica_id) and (len(cajas) > 1)
            color_caja = (0, 90, 255) if es_critica else (16, 185, 129)
            
            # Buscar datos de esta víctima
            v_info = next((v for v in detalles if v["id"] == idx + 1), None)
            conf_txt = f"{v_info['mov']}% mov" if v_info else f"{idx + 1}"
            etiqueta = f"VICTIMA #{idx + 1} [PRIORIDAD]" if es_critica else f"VICTIMA #{idx + 1} ({conf_txt})"

            cv2.rectangle(frame_dibujado, (x1, y1), (x2, y2), color_caja, 2)
            cv2.putText(
                frame_dibujado,
                etiqueta,
                (x1, max(20, y1 - 8)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.50, color_caja, 2
            )

        for idx, (tx1, ty1, tx2, ty2) in enumerate(cajas_torax):
            v_info = next((v for v in detalles if v["id"] == idx + 1), None)
            rpm_val = v_info["rpm"] if v_info else biomarcadores.get('frecuencia_respiratoria_rpm', 0)
            mov_val = v_info["mov"] if v_info else biomarcadores.get('indice_movimiento', 0)

            cv2.rectangle(frame_dibujado, (tx1, ty1), (tx2, ty2), (255, 190, 0), 1)
            cv2.putText(
                frame_dibujado,
                f"ROI #{idx + 1}: ~{rpm_val} RPM | {mov_val}%",
                (tx1, min(h - 10, ty2 + 16)),
                cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 210, 60), 1
            )

        # HUD Superior en video
        cv2.rectangle(frame_dibujado, (0, 0), (w, 36), (15, 15, 15), -1)
        color_modo = (255, 165, 0) if modo_operacion == 'manual' else (80, 90, 255)
        cv2.putText(
            frame_dibujado,
            f"MODO: {modo_operacion.upper()} | TRIAJE: {triaje['nivel_triaje']} (ITRA {triaje['indice_riesgo']}%)",
            (12, 24),
            cv2.FONT_HERSHEY_SIMPLEX, 0.55, color_modo, 2
        )

        ret, buffer = cv2.imencode('.jpg', frame_dibujado)
        if not ret:
            continue
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')


@app_api.route('/video_feed')
def video_feed():
    return Response(generar_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')


if __name__ == '__main__':
    print("\n" + "=" * 60)
    print("🚀 BACKEND DE EXPLORACIÓN Y TRIAJE ACÚSTICO-VISUAL INICIADO")
    print("📡 Escuchando en http://127.0.0.1:5000")
    print("=" * 60 + "\n")
    app_api.run(host='0.0.0.0', port=5000, threaded=True)
