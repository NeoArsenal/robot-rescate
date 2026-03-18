# 🚙 Sistema Autónomo de Rescate con Visión Computacional

<div align="center">
  <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/OpenCV-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white" alt="OpenCV" />
  <img src="https://img.shields.io/badge/C++-00599C?style=for-the-badge&logo=c%2B%2B&logoColor=white" alt="C++" />
  <img src="https://img.shields.io/badge/Arduino-00979D?style=for-the-badge&logo=arduino&logoColor=white" alt="Arduino" />
  <img src="https://img.shields.io/badge/Raspberry%20Pi-A22846?style=for-the-badge&logo=raspberry-pi&logoColor=white" alt="Raspberry Pi" />
</div>

<br>

> **🏆 Proyecto ganador del 1er puesto en la Categoría de Innovación - EXPOINGENIERÍA 2025-2**
> 
> Un vehículo robótico híbrido diseñado para entornos de rescate, capaz de detectar rostros humanos en tiempo real y navegar autónomamente hacia ellos mientras monitorea variables ambientales críticas.

---

## 🚀 Características Principales

* **👁️ Visión Computacional en Tiempo Real:** Detección facial utilizando un modelo de Deep Learning (ResNet SSD) ejecutado asíncronamente en Raspberry Pi.
* **🧠 Navegación Autónoma:** Toma de decisiones centralizada basada en la posición espacial del objetivo (bounding boxes) para controlar la dirección y distancia.
* **⚙️ Arquitectura Híbrida Desacoplada:** La carga computacional pesada (IA) corre en la Raspberry Pi, mientras que el control de bajo nivel (motores y sensores) es gestionado eficientemente por un Arduino Nano.
* **🌡️ Telemetría Ambiental:** Monitoreo continuo de gases nocivos (MQ2), temperatura/humedad (DHT22) y prevención de colisiones (HC-SR04).

## 🏗️ Arquitectura del Sistema

El proyecto se divide en dos nodos principales comunicados vía Serial (UART):

```mermaid
graph LR
    A[Cámara Pi] -->|Video| B(Raspberry Pi: Python + OpenCV)
    B -->|Comandos: W, S, L, R| C(Arduino Nano: C++)
    C -->|Sensores: DATA, temp, gas| B
    C --> D[Driver L298N / Motores]
    C --> E[Sensores: DHT22, MQ2, Ultrasonido]
