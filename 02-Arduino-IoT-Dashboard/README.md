# Arduino IoT Dashboard

A Python-based IoT monitoring system using MQTT, MySQL, Docker, Flask and a 3D web dashboard.

## Features

- MQTT communication using Mosquitto
- Sensor data collection
- MySQL database storage
- Flask web dashboard
- 3D visualization using Three.js
- Docker-based infrastructure

## Technologies

- Python
- Flask
- MySQL 8.4
- Eclipse Mosquitto MQTT
- Docker Compose
- Paho MQTT
- Three.js

## Project Structure

- arduino_dashboard_3d.py — Web dashboard
- arduino_mysql_collector.py — MQTT-to-MySQL collector
- docker-compose.yml — Docker services
- mosquitto.conf — MQTT broker configuration
- .env.example — Environment variable template

## Setup

1. Clone the repository.
2. Open the project directory.
3. Create a `.env` file using `.env.example`.
4. Configure your local database credentials.
5. Start Docker services:

```bash
docker compose up -d