import os 

import cv2 

import numpy as np 

import time 

import threading 

import serial # <-- (1) NUEVO: Importar librería Serial (en lugar de RPi.GPIO) 

from picamera2 import Picamera2 



# ---- Configuración de la Cámara ---- 

RESOLUTION_W = 640 

RESOLUTION_H = 480 



# --- Variables Globales y Locks --- 

frame_lock = threading.Lock() 

latest_frame = None 

results_lock = threading.Lock() 

personas = 0 

deteccion_boxes = [] 

stop_thread = False 



# ---- (2) ELIMINADO ---- 

# Ya no necesitamos la clase MotorControl 

# El Arduino Nano se encarga de esto. 





# --- FUNCIÓN DEL HILO DE TRABAJO (LA IA) --- 

# (Esta función no cambia, es exactamente la misma) 

def detectar_caras(net): 

  global latest_frame, personas, deteccion_boxes, stop_thread 

  print(f"Iniciando hilo de IA...") 



  while not stop_thread: 

    frame_para_analizar = None 



    with frame_lock: 

      if latest_frame is not None: 

        frame_para_analizar = latest_frame.copy() 



    if frame_para_analizar is None: 

      time.sleep(0.001) 

      continue 



    (h, w) = frame_para_analizar.shape[:2] 

    blob = cv2.dnn.blobFromImage(cv2.resize(frame_para_analizar, (300, 300)), 1.0, 

                   (300, 300), (104.0, 177.0, 123.0)) 



    net.setInput(blob) 

    detecciones = net.forward() 



    nuevas_cajas = [] 

    nuevas_personas = 0 



    for i in range(detecciones.shape[2]): 

      confianza = detecciones[0, 0, i, 2] 



      if confianza > 0.6: 

        nuevas_personas += 1 

        box = detecciones[0, 0, i, 3:7] * np.array([w, h, w, h]) 

        nuevas_cajas.append(box.astype("int")) 



    with results_lock: 

      personas = nuevas_personas 

      deteccion_boxes = nuevas_cajas 





# --- FUNCIÓN PRINCIPAL (LA CÁMARA Y VIDEO) --- 

def main(): 

  global latest_frame, stop_thread, personas, deteccion_boxes 



  # ---- (3) Carga del Modelo (Sin cambios) ---- 

  print("Cargando modelo de detección facial...") 

  BASE_DIR = os.path.dirname(os.path.abspath(__file__)) 

  prototxt = os.path.join(BASE_DIR, "deploy.prototxt") 

  modelo = os.path.join(BASE_DIR, "res10_300x300_ssd_iter_140000_fp16.caffemodel") 



  if not os.path.exists(prototxt) or not os.path.exists(modelo): 

    print(f"⚠️ ¡Error! No se encontraron los archivos del modelo...") 

    exit() 



  try: 

    net = cv2.dnn.readNetFromCaffe(prototxt, modelo) 

    if net.empty(): 

      print("Error: La red se cargó PERO ESTÁ VACÍA.") 

      exit() 

  except cv2.error as e: 

    print(f"Error FATAL al cargar el modelo: {e}") 

    exit() 



  print("✅ Red neuronal cargada exitosamente.") 



  # ---- (4) Inicialización de Cámara (Sin cambios) ---- 

  print("Iniciando cámara con Picamera2...") 

  picam2 = Picamera2() 

  config = picam2.create_preview_configuration( 

    main={"size": (RESOLUTION_W, RESOLUTION_H), "format": "BGR888"} 

  ) 

  picam2.configure(config) 

  picam2.start() 

  time.sleep(1.0) 

  print("✅ Cámara iniciada.") 



  # ---- (5) Hilo de IA (Sin cambios) ---- 

  detection_thread = threading.Thread(target=detectar_caras, args=(net,), daemon=True) 

  detection_thread.start() 



  # ---- (6) NUEVO: Conexión con Arduino Nano ---- 

  try: 

    # Verifica tu puerto. Puede ser /dev/ttyUSB0 o /dev/ttyACM0 

    ser = serial.Serial('/dev/ttyUSB0', 9600, timeout=1) 

    time.sleep(2) # Esperar a que la conexión se establezca 

    print("✅ Conexión con Arduino Nano establecida.") 

  except Exception as e: 

    print(f"⚠️ Error al conectar con Arduino: {e}") 

    print("Saliendo. ¿Está el Nano conectado por USB?") 

    picam2.stop() 

    stop_thread = True 

    detection_thread.join() 

    return # Salir del programa 



  # --- (7) NUEVO: Constantes de Control de IA --- 

  CENTRO_PANTALLA_X = RESOLUTION_W / 2 

  ZONA_TOLERANCIA = 50 

  LIMITE_IZQUIERDO = CENTRO_PANTALLA_X - ZONA_TOLERANCIA 

  LIMITE_DERECHO = CENTRO_PANTALLA_X + ZONA_TOLERANCIA 

  AREA_OBJETIVO = 8000 # Experimenta con este valor 

  AREA_TOLERANCIA = 2000 



  print("🚗 Sistema de IA autónomo iniciado. Presiona ESC para salir.") 



  try: 

    while True: 

      # Captura de frame (Sin cambios) 

      frame_rgb = picam2.capture_array() 

      frame_bgr = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR) 



      with frame_lock: 

        latest_frame = frame_bgr 



      with results_lock: 

        current_boxes = deteccion_boxes.copy() 

        current_personas = personas 



      # Dibujado de cajas (Sin cambios) 

      for (x1, y1, x2, y2) in current_boxes: 

        cv2.rectangle(frame_bgr, (x1, y1), (x2, y2), (0, 255, 0), 2) 



      cv2.putText(frame_bgr, f"Caras detectadas: {current_personas}", (10, 30), 

            cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2) 



      # ---- (8) MODIFICADO: Lógica de Control Autónoma ---- 



      if current_personas > 0: 

        # Si hay personas, nos enfocamos en la PRIMERA detectada 

        (x1, y1, x2, y2) = current_boxes[0] 



        # 1. Calcular el centro de la cara 

        centro_cara_x = (x1 + x2) / 2 



        # 2. Calcular el área de la cara (para saber la distancia) 

        area_cara = (x2 - x1) * (y2 - y1) 



        # 3. TOMAR DECISIONES (Control de GIRO) 



        if centro_cara_x < LIMITE_IZQUIERDO: 

          # La cara está a la IZQUIERDA 

          print("Decisión: Girar Izquierda") 

          ser.write(b'L') # Enviar comando 'L' al Nano 



        elif centro_cara_x > LIMITE_DERECHO: 

          # La cara está a la DERECHA 

          print("Decisión: Girar Derecha") 

          ser.write(b'R') # Enviar comando 'R' al Nano 



        else: 

          # La cara está CENTRADA. Ahora controlamos la DISTANCIA. 



          if area_cara < (AREA_OBJETIVO - AREA_TOLERANCIA): 

            # La cara está lejos -> AVANZAR 

            print("Decisión: Avanzar") 

            ser.write(b'W') # Enviar comando 'W' al Nano 



          elif area_cara > (AREA_OBJETIVO + AREA_TOLERANCIA): 

            # La cara está muy cerca -> RETROCEDER 

            print("Decisión: Retroceder") 

            ser.write(b'B') # Enviar comando 'B' al Nano 



          else: 

            # Distancia perfecta -> DETENER 

            print("Decisión: Centrado y Distancia OK") 

            ser.write(b'S') # Enviar comando 'S' al Nano 



      else: 

        # No se detectan caras -> DETENER 

        print("Decisión: No hay caras, Detener") 

        ser.write(b'S') # Enviar comando 'S' al Nano 



      # Mostrar la ventana de cv2.imshow 

      cv2.imshow("Sensor Carrito Rescate", frame_bgr) 



      # (Opcional: Leer datos de sensores del Nano) 

      if ser.in_waiting > 0: 

        linea_datos = ser.readline().decode('utf-8', errors='ignore').rstrip() 

        if linea_datos.startswith("DATA"): 

          print(f"Datos del Nano: {linea_datos}") 



      # Comprobar tecla ESC para salir 

      key = cv2.waitKey(1) & 0xFF 

      if key == 27: # Tecla ESC 

        print("Cerrando por solicitud (ESC)...") 

        ser.write(b'S') # Detener motores antes de salir 

        break 



  except KeyboardInterrupt: 

    print("\n🛑 Programa interrumpido por el usuario") 

    if 'ser' in locals() and ser.is_open: 

      ser.write(b'S') 



  finally: 

    print("Limpiando y apagando...") 

    stop_thread = True 

    detection_thread.join() 

    picam2.stop() 

    cv2.destroyAllWindows() 



    # ---- (9) MODIFICADO: Limpieza de Serial ---- 

    if 'ser' in locals() and ser.is_open: 

      ser.write(b'S') # Comando final de DETENER 

      ser.close()   # Cerrar conexión serial 

      print("Conexión serial cerrada.") 



    print("Prueba finalizada.") 





if __name__ == "__main__": 

  main()