# D1546971_aita_esp32_scd41
# 讀書空間 CO₂ 監測與通風提醒

115-1 基礎程式設計（一）期末專題

D1546971_楊舒棋

這個裝置用 SCD41 量測室內 CO₂。濃度達到 1,000 ppm 時，ESP32 亮紅燈並短嗶兩聲，提醒我考慮開窗通風。Node-RED 網頁顯示即時濃度與趨勢，板端匯出的 CSV 則可在電腦上計算平均濃度與達到門檻的筆數。

GitHub 專案

## 使用情境

身為長時間在室內讀書的學生，我希望看到 CO₂ 的即時濃度與變化，並在濃度升高時收到提醒，這樣就能早一點決定要不要開窗通風。

本次先做單一監測點，保留現場燈號、網頁顯示與 CSV 統計。板端告警使用即時讀值，電腦端的統計門檻可在執行時另外輸入。

| CO₂ 濃度 | 燈色 | 提醒設計 |
| --- | --- | --- |
| 低於 800 ppm | 綠 | 顯示目前濃度區間 |
| 800～999 ppm | 黃 | 提前提醒 |
| 1,000 ppm 以上 | 紅 | 進入此區間短嗶兩聲 |
| 從紅燈區回到 1,000 ppm 以下 | 依讀值轉黃或綠 | 恢復時短嗶一聲 |

## 硬體清單與接線

| 元件 | 數量 | 用途 |
| --- | --- | --- |
| ESP32-WROOM-32E 開發板 | 1 | 讀取、告警、資料記錄與上傳 |
| SCD41 感測器 | 1 | 量測 CO₂、溫度與相對濕度 |
| 共陰 RGB LED | 1 | 顯示三種濃度區間 |
| MH-FMD 無源蜂鳴器模組 | 1 | PWM 聲音提示 |
| 220 Ω 電阻 | 3 | RGB 每個色腳串接一顆 |
| 麵包板、杜邦線 | 1 塊、數條 | 配線與固定 |
| USB 線 | 1 | ESP32 供電 |

| 元件 | 元件腳位 | ESP32 腳位 | 電壓／備註 |
| --- | --- | --- | --- |
| SCD41 | VCC、GND | 3V3、GND | 3.3 V 供電 |
| SCD41 | SCL、SDA | GPIO32、GPIO33 | I²C，3.3 V 訊號 |
| RGB LED | R、G、B | GPIO23、GPIO22、GPIO21 | 每色串接一顆 220 Ω |
| RGB LED | 共用陰極 | GND | 共地 |
| 蜂鳴器 | VCC、GND、I/O | 3V3、GND、GPIO25 | 3.3 V，PWM 控制 |

## 裝置爆炸圖

圖 1　CO₂ 感測節點分解示意。麵包板與杜邦線承接訊號和供電，所有元件共地。

```mermaid
flowchart TB
    USB["USB 供電 ×1"] --- ESP["ESP32-WROOM-32E ×1"]
    SCD["SCD41 ×1"] ---|"SCL GPIO32、SDA GPIO33"| ESP
    ESP ---|"GPIO23、22、21"| RGB["共陰 RGB ×1，每色 220 Ω"]
    ESP ---|"GPIO25 PWM"| BUZ["MH-FMD 蜂鳴器 ×1"]
    ESP --- W["麵包板 ×1、杜邦線數條"]
```

## 系統與網路架構

圖 2　板端負責量測和提醒，Node-RED 顯示資料。CSV 從板端匯出後可用電腦端 Python 離線分析。

```mermaid
flowchart TB
    S["SCD41"] -->E["ESP32"]
    E --> A["RGB 與蜂鳴器"]
    E -->|"Wi-Fi"| W["基地台或熱點"]
    W -->|"MQTT／TCP 1883"| B["MQTT Broker"]
    B --> N["Node-RED"]
    N -->|"瀏覽器／1880"| D["Dashboard 儀表與趨勢圖"]
    E --> L["板端 CSV"]
    L -->|"匯出"| C["電腦 co2_log.csv"]
    C --> P["Python 平均值與達門檻筆數"]
```

## MQTT Topic 規劃

Broker 為 `mqtt.clearsky.idv.tw`，Port 為 `1883`。

| Topic | 方向 | QoS | Retain | 用途 |
| --- | --- | --- | --- | --- |
| `D1546971/aita/esp32/scd41` | ESP32 → Broker | 0 | 否 | 發布 CO₂、溫度、濕度 |
| `D1546971/aita/esp32/scd41` | Broker → Node-RED | 已存舊版 Flow 的訂閱上限為 2，此發布以 0 傳送 | 發布端未保留 | 取出 CO₂，給儀表與趨勢圖 |

實測資料格式如下。溫度與相對濕度四捨五入後列為範例。

```json
{"co2": 1785, "temp": 20.72, "hum": 72.04}
```

週期性資料用 QoS 0，單筆漏收時可以等下一筆。Retain 關閉，避免新訂閱時把先前的資料當成現況。

## 安裝與執行

### ESP32 板端

1. 在 Thonny 選 MicroPython（ESP32），並選對連接埠。
2. 在自己電腦打開**專案根目錄的 `main.py`**，把 Wi-Fi 名稱與密碼的佔位文字換成自己的資料，沿用程式裡原本的變數名稱。若使用的 Broker 不同，再改 Broker 設定。
3. 把修改後的 `main.py` 和 `sensor.py` 存到 ESP32，重新啟動。用 Thonny 看感測器讀值與連線訊息。
4. GitHub 和繳交 ZIP 裡的程式保留佔位文字。`wifi_config.example.py` 用作設定格式範例，`.gitignore` 排除本機的 `wifi_config.py`。如果直接在本機 `main.py` 填了真實帳密，上傳前須把這兩行換回佔位文字。

### Windows 電腦端 CSV 統計

在專案根目錄開 PowerShell，執行：

```powershell
cd source
uv sync
uv run main.py
```

`source/` 裡有電腦端的 `main.py`、`co2_log.csv`、`pyproject.toml` 和 `uv.lock`。程式從目前資料夾讀 CSV，因此先進入 `source/`。執行後輸入一個大於 0 的整數門檻，例如 `1000`，就會印出平均濃度與達到門檻的筆數。

螢幕擷取畫面 2026-12-23 110356.png

### Node-RED Dashboard

1. 啟動 Node-RED，在執行 Node-RED 的電腦開啟 `http://127.0.0.1:1880/`。
2. 透過右上角選單匯入本次匯出的 `flow.json`，確認 MQTT Broker 與 Topic。若 UI 節點顯示缺少模組，先安裝匯出流程所用的 Dashboard 模組。
3. 部署後，先在 Debug 看原始資料及取出的 CO₂ 數字，再開 Dashboard 看儀表和趨勢圖。使用經典 Dashboard 時，預設路徑為 `http://127.0.0.1:1880/ui`。

## 測試紀錄與已知問題

- SCD41 曾掃到 I²C 位址 `0x62`，並讀出 1,241 ppm。
- Node-RED Debug 曾取出 1,785 ppm，前一次 Dashboard 另有 1,479 ppm 的儀表紀錄。
- 前次 CSV 測試共 10 筆，平均為 1,805.3 ppm，以 1,000 ppm 為門檻時共有 10 筆達到門檻。
- 若瀏覽器提示與伺服器斷線，先檢查本機 Node-RED 是否仍在執行。若只剩 MQTT 節點顯示斷線，再檢查 Broker 連線。
- 完整的 Wi-Fi／Broker 斷線恢復和蜂鳴器跨門檻結果，需以實機測試或錄影補驗。未來可延長紀錄時間，加入斷線狀態與跨日比較。

## 參考資料與 AI 使用聲明

- 參考老師提供的 SCD41、RGB、PWM、MQTT、Node-RED 範例與課堂講義。
- ChatGPT 協助參考範例撰寫及修改部分程式與除錯，包含程式縮排、蜂鳴器與 MQTT 資料解析，也協助整理圖、README 和簡報。
- 我完成實體接線，撰寫程式、修正 I²C 腳位和 RGB 共地，在 Thonny 核對讀值，部署 Node-RED 後用 Debug 和 Dashboard 確認資料，再匯出 Flow 並錄製 Demo。
