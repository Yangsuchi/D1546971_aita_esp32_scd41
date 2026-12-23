import time
import network
import json
from machine import Pin, PWM
from umqtt.simple import MQTTClient
from sensor import (
    SCD41_ADDR, init_sensor, stop_periodic_measurement,
    start_periodic_measurement, get_serial_number, data_ready, read_measurement,
)

# ____Setting_____
STUDENT_ID = "D1546971"
WIFI_SSID = "USER_WIFI_SSID"
WIFI_PASS = "USER_WIFI_PASS"

MQTT_BROKER = "mqtt.clearsky.idv.tw"
MQTT_PORT = 1883
MQTT_USER = "aita"
MQTT_PASS = "AITAb109"
CLIENT_ID = STUDENT_ID.encode()
TOPIC = (STUDENT_ID + "/aita/esp32/scd41").encode()

def mqtt_connect():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        wlan.connect(WIFI_SSID, WIFI_PASS)
        for _ in range(20):
            if wlan.isconnected():
                break
            time.sleep(1)
    if not wlan.isconnected():
        raise RuntimeError("Wi-Fi connect failed")

    connection = MQTTClient(
        CLIENT_ID, MQTT_BROKER, port=MQTT_PORT,
        user=MQTT_USER, password=MQTT_PASS, keepalive=60,
    )
    connection.connect()
    print("MQTT connected:", MQTT_BROKER)
    return connection

def mqtt_connect_with_retry(retries_left):
    """連線失敗時，依剩餘次數重試，成功就回傳 MQTT 連線。"""
    try:
        return mqtt_connect()
    except (OSError, RuntimeError):
        if retries_left <= 0:  # 終止條件：沒有剩餘次數
            raise
        print("連線失敗，1 秒後重試")
        time.sleep(1)
        return mqtt_connect_with_retry(retries_left - 1)

def main():
    r = Pin(23, Pin.OUT)
    g = Pin(22, Pin.OUT)
    b = Pin(21, Pin.OUT)

    buzzer = PWM(Pin(25))
    buzzer.freq(1000)
    buzzer.duty(0)
    alarm_on = False

    found = init_sensor()
    print("I2C devices:", [hex(a) for a in found])
    if SCD41_ADDR not in found:
        print("找不到 SCD41 0x62，請檢查接線")
        return

    stop_periodic_measurement() # 軟重啟後感測器可能仍在測量中，先停下來
    print("Serial:0x%012X" % get_serial_number())
    start_periodic_measurement()
    print("開始測量，第一筆約 5 秒後出現...")

    client = None
    saved_count = 0
    while True:
        try:
            if data_ready():
                co2, temp, rh = read_measurement()
                if saved_count < 10:
                    try:
                        with open("co2_log.csv", "a") as file:
                            file.write(f"{co2},{temp:.2f},{rh:.2f}\n")
                        saved_count += 1
                        print(f"已記錄第 {saved_count} 筆")
                    except OSError as error:
                        print("CSV 寫入失敗：", error)
                print("CO2: %4d ppm | Temp: %5.3f °C | RH: %5.3f %%" % (co2, temp, rh))

                if co2 < 800:
                    r.value(0)
                    g.value(1)
                    b.value(0)
                elif co2 < 1000:
                    r.value(1)
                    g.value(1)
                    b.value(0)
                else:
                    r.value(1)
                    g.value(0)
                    b.value(0)
                if co2 >= 1000:
                    if not alarm_on:
                        for beep in range(2):
                            buzzer.duty(512)
                            try:
                                time.sleep_ms(300)
                            finally:
                                buzzer.duty(0)
                            if beep == 0:
                                time.sleep_ms(200)
                        alarm_on = True
                elif alarm_on:
                    buzzer.duty(512)
                    try:
                        time.sleep_ms(300)
                    finally:
                        buzzer.duty(0)
                    alarm_on = False

                try:
                    if client is None:
                        client = mqtt_connect_with_retry(1)
                    payload = json.dumps({"co2": co2, "temp": temp, "hum": rh})
                    client.publish(TOPIC, payload.encode())
                    print("Published:", payload)
                except (OSError, RuntimeError) as error:
                    print("Wi-Fi / MQTT 錯誤:", error)
                    if client is not None:
                        try:
                            client.disconnect()
                        except OSError:
                            pass
                    client = None

        except OSError as e:
            print("讀取錯誤:", e)
            r.value(1)
            g.value(1)
            b.value(1)
        time.sleep(1)


if __name__ == "__main__":
    main()

