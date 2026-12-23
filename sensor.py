import time
from machine import Pin, I2C

SCD41_ADDR = 0x62
i2c = None

def init_sensor():
    """設定 I²C 並回傳掃描到的位址。"""
    global i2c
    i2c = I2C(0, scl=Pin(32), sda=Pin(33), freq=100_000)
    time.sleep_ms(1000)
    return i2c.scan()

def crc8(data):
    """接收感測器資料，回傳 CRC 校驗值。"""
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
    """讀取並校驗 n 組感測器資料，回傳整數清單。"""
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
