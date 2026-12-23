def read_co2_values(filename):
    """讀取 CSV 第一欄，回傳 CO₂ 讀值清單。"""
    values = []
    with open(filename, "r", encoding="utf-8-sig") as file:
        for line in file:
            try:
                co2, temp, rh = line.strip().split(",")
                values.append(float(co2))
            except ValueError:
                print("略過一筆格式不正確的資料。")
    return values


def main():
    try:
        values = read_co2_values("co2_log.csv")
    except OSError as error:
        print(f"無法讀取 co2_log.csv：{error}")
        return

    if not values:
        print("CSV 裡沒有有效資料。")
        return

    while True:
        try:
            threshold = int(input("輸入 CO₂ 提醒門檻（ppm，例如 1000）："))
            if threshold > 0:
                break
        except ValueError:
            pass
        print("請輸入大於 0 的整數。")

    count = 0
    for co2 in values:
        if co2 >= threshold:
            count += 1

    average = sum(values) / len(values)
    print(f"共讀取 {len(values)} 筆，平均 CO₂ 為 {average:.1f} ppm。")
    print(f"達到 {threshold} ppm 的讀值有 {count} 筆。")


if __name__ == "__main__":
    main()