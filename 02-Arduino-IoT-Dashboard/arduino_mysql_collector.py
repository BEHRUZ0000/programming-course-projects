
import json
import os
import queue
import threading
import time

import mysql.connector
import paho.mqtt.client as mqtt
from dotenv import load_dotenv

load_dotenv()

# MQTT configuration
MQTT_HOST = "127.0.0.1"
MQTT_PORT = 1883
MQTT_TOPIC = "arduino/#"

# MySQL configuration
MYSQL_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
    "port": int(os.getenv("MYSQL_PORT", "3307")),
    "user": os.getenv("MYSQL_USER", "pythonuser"),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": os.getenv("MYSQL_DATABASE", "python_class"),
}

message_queue = queue.Queue(maxsize=10000)
stop_event = threading.Event()

def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print("Connected to MQTT broker!")
        client.subscribe(MQTT_TOPIC, qos=1)
        print("Subscribed to:", MQTT_TOPIC)
    else:
        print("MQTT connection failed:", reason_code)

def on_message(client, userdata, message):
    try:
        raw = message.payload.decode("utf-8")
        print("RAW MQTT DATA:", repr(raw))
        payload = json.loads(raw)

        if not isinstance(payload, dict):
            print("Invalid JSON format")
            return

        message_queue.put_nowait(
            (message.topic, json.dumps(payload))
        )
        print("Received:", message.topic)

    except queue.Full:
        print("Queue is full!")
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        print("Invalid message:", error)

def database_worker():
    connection = None

    while not stop_event.is_set() or not message_queue.empty():
        try:
            if connection is None or not connection.is_connected():
                connection = mysql.connector.connect(**MYSQL_CONFIG)
                print("Connected to MySQL!")

            try:
                topic, data = message_queue.get(timeout=0.5)
            except queue.Empty:
                continue

            cursor = connection.cursor()

            try:
                sql = """
                    INSERT INTO sensor_readings (topic, sensor_data)
                    VALUES (%s, %s)
                """
                cursor.execute(sql, (topic, data))
                connection.commit()
                print("Saved to MySQL:", topic)

            finally:
                cursor.close()
                message_queue.task_done()

        except mysql.connector.Error as error:
            print("MySQL error:", error)

            if connection is not None:
                try:
                    connection.close()
                except mysql.connector.Error:
                    pass

            connection = None
            time.sleep(2)

    if connection is not None and connection.is_connected():
        connection.close()

def main():
    worker = threading.Thread(target=database_worker)
    worker.start()

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id="arduino-mysql-collector",
        protocol=mqtt.MQTTv311,
    )

    client.on_connect = on_connect
    client.on_message = on_message

    try:
        client.connect(MQTT_HOST, MQTT_PORT, 60)
        client.loop_start()

        print("Arduino MQTT-to-MySQL collector started!")
        print("Press Ctrl+C to stop.")

        while True:
            time.sleep(1)

    except KeyboardInterrupt:
        print("\nStopping collector...")

    finally:
        client.disconnect()
        client.loop_stop()
        stop_event.set()
        worker.join()
        print("Collector stopped.")

if __name__ == "__main__":
    main()
