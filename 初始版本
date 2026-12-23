import time
import network
import json
from machine import Pin, I2C, PWM
from umqtt.simple import MQTTClient

# ____Setting_____
STUDENT_ID = "D1546971"
WIFI_SSID = "YOUR_WIFI_SSID"
WIFI_PASS = "YOUR_WIFI_PASS"

MQTT_BROKER = "mqtt.clearsky.idv.tw"
MQTT_PORT = 1883
MQTT_USER = "aita"
MQTT_PASS = "AITAb109"
CLIENT_ID = STUDENT_ID.encode()
TOPIC = (STUDENT_ID + "/aita/esp32/scd41").encode()

r = Pin(23, Pin.OUT)
g = Pin(22, Pin.OUT)
b = Pin(21, Pin.OUT)

buzzer = PWM(Pin(25))
buzzer.freq(1000)
buzzer.duty(0)
alarm_on = False

SCD41_ADDR = 0x62
i2c = I2C(0,scl=Pin(32), sda=Pin(33), freq=100_000)

def crc8(data):
    crc = 0xFF
    for b in data:
        crc ^=b
        for _ in range(8):
            if crc & 0x80:
                crc = ((crc << 1 ) ^ 0x31 ) &0xFF
            else:
                crc = (crc << 1) & 0xFF
    return crc

def send_cmd (cmd, delay_ms=1):
    i2c.writeto(SCD41_ADDR, bytes((cmd >> 8, cmd & 0xFF)))
    time.sleep_ms(delay_ms)

def send_cmd_arg(cmd, arg, delay_ms=1):
    a = bytes((arg >> 8, arg & 0xFF))
    i2c.writeto(SCD41_ADDR, bytes((cmd >> 8, cmd & 0xFF)) + a + bytes((crc8(a),)))
    time.sleep_ms(delay_ms)

def read_words(n):
    buf = i2c.readfrom(SCD41_ADDR, n * 3)
    words = []
    for i in range(n):
        chunk = buf[i * 3:i * 3 + 2]
        if crc8(chunk) != buf[i * 3 + 2]:
            raise OSError("SCD41 CRC error")
        words.append((chunk[0] << 8) | chunk[1])
    return words

def start_periodic_measurement():
    send_cmd(0x21B1) #每5秒一筆

def stop_periodic_measurement():
    send_cmd(0x3F86, 500) # 停止後需等待 500 ms

def data_ready():
    send_cmd(0xE4B8)
    return (read_words(1)[0] & 0x07FF) != 0

def read_measurement():
    '''回傳 C02 ppm, 溫度 °C, 相對溼度%)'''
    send_cmd(0xEC05)
    co2, t_raw, rh_raw = read_words(3)
    temp = -45 + 175 * t_raw / 65535
    rh = 100 * rh_raw / 65535
    return co2 ,temp, rh

def get_serial_number():
    send_cmd(0x3682)
    w = read_words(3)
    return (w[0] << 32) | (w[1] << 16) | w[2]

def set_temperature_offset(offset_c):
    send_cmd_arg(0x241D, int(offset_c * 65535 / 175))

def set_altitude(meters):
    send_cmd_arg(0x2427, int(meters))

def forced_recalibration(target_ppm=420):
    '''在戶外或通風良好處測 3 分鐘以上、停止量測後再呼叫'''
    send_cmd_arg(0x362F, int(target_ppm), 400)
    corr = read_words(1)[0]
    if corr == 0xFFFF:
        raise OSError("FRC failed")
    return corr - 0x8000

def persist_settings():
    send_cmd(0x3615, 800) #寫入 EEPROM ，勿頻繁呼叫

time.sleep_ms(1000) # 通電後等待感測器就緒
found = i2c.scan()
print("I2C Idecives:", [hex(a) for a in found])
if SCD41_ADDR not in found:
    raise SystemExit("找不到 SCD41 0x62，請檢查接線")

stop_periodic_measurement() # 軟重啟後感測器可能仍在測量中，先停下來
print("Serial:0x%012X" % get_serial_number())
# set_altitude(100)		# 依所在地海拔設定 (公尺) ，可提升準卻度
start_periodic_measurement()
print("開始測量，第一筆約 5 秒後出現...")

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


client = None
while True:
    try:
        if data_ready():
            co2, temp, rh = read_measurement()
            print("CO2: %4d ppm | Temp: %5.3f °C | RH: %5.3f %%" % (co2, temp, rh))

            if co2 < 800:
                r.value(0)
                g.value(1)
                b.value(0)
            elif co2 < 1200:
                r.value(1)
                g.value(1)
                b.value(0)
            else:
                r.value(1)
                g.value(0)
                b.value(0)
            if co2 >= 1200:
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
                # 剛從紅燈區降到 1000 ppm 以下，短嗶一次
                buzzer.duty(512)
                try:
                    time.sleep_ms(300)
                finally:
                    buzzer.duty(0)
                alarm_on = False

            try:
                if client is None:
                    client = mqtt_connect()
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
