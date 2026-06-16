import time
from collections import deque

import cv2
import numpy as np
import pyvisa

resource_str = "TCPIP::192.168.1.128::INSTR"


def draw_val_curve(values, width=500, height=320):
    if len(values) < 2:
        return np.ones((height, width, 3), dtype=np.uint8) * 255

    img = np.ones((height, width, 3), dtype=np.uint8) * 255
    margin = 36
    plot_w = width - margin * 2
    plot_h = height - margin * 2

    min_v = min(values)
    max_v = max(values)
    span = max_v - min_v if max_v != min_v else 1.0

    cv2.rectangle(
        img,
        (margin, margin),
        (width - margin, height - margin),
        (220, 220, 220),
        1,
    )
    cv2.line(
        img,
        (margin, height - margin),
        (width - margin, height - margin),
        (0, 0, 0),
        1,
    )
    cv2.line(img, (margin, margin), (margin, height - margin), (0, 0, 0), 1)

    points = []
    count = len(values)
    for i, v in enumerate(values):
        x = margin + int(i * (plot_w - 1) / (count - 1))
        y = margin + int((max_v - v) * (plot_h - 1) / span)
        points.append((x, y))

    for i in range(len(points) - 1):
        cv2.line(img, points[i], points[i + 1], (0, 0, 255), 2)

    cv2.putText(
        img,
        f"val max: {max_v:.4f} V",
        (10, 18),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (30, 30, 30),
        1,
    )
    cv2.putText(
        img,
        f"val min: {min_v:.4f} V",
        (10, 38),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (30, 30, 30),
        1,
    )
    cv2.putText(
        img,
        f"samples: {count}",
        (width - 120, 18),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (30, 30, 30),
        1,
    )
    return img


def get_waveform_latest_value(inst, channel=1):
    try:
        # 1. 设定读取来源和格式
        inst.write(f":WAVeform:SOURce CH{channel}")
        inst.write(":WAVeform:FORMat ASCII")
        inst.write(":WAVeform:MODE NORMal")

        # 2. 读取前导信息，获取当前真实的数据点数
        preamble_str = inst.query(":WAVeform:PREamble?")
        preamble_data = preamble_str.split(",")

        if len(preamble_data) < 3:
            return None

        try:
            total_points = int(float(preamble_data[2]))
        except ValueError:
            print(f"等待有效波形，当前前导信息: {preamble_str.strip()}", end="\r")
            return None

        if total_points <= 0:
            return None

        # 3. 只读取最后一个点，确保最新值
        inst.write(f":WAVeform:STARt {total_points}")
        inst.write(f":WAVeform:STOP {total_points}")

        raw_data = inst.query(":WAVeform:DATA?")

        # 4. 解析块数据头
        if raw_data.startswith("#"):
            len_len = int(raw_data[1])
            header_end = 2 + len_len
            actual_data_str = raw_data[header_end:]
        else:
            actual_data_str = raw_data

        cleaned = actual_data_str.replace("\r", "").replace("\n", "").strip()
        tokens = [x.strip() for x in cleaned.split(",") if x.strip()]

        if not tokens:
            return None

        return float(tokens[-1])

    except pyvisa.errors.VisaIOError:
        print("通信超时，正在重试...          ", end="\r")
        return None
    except Exception as e:
        print(f"\n读取波形失败: {e}")
        return None


if __name__ == "__main__":
    inst = None
    val_buffer = deque(maxlen=300)

    try:
        rm = pyvisa.ResourceManager("@py")
        inst = rm.open_resource(resource_str)

        inst.timeout = 2000
        inst.read_termination = "\n"
        inst.write_termination = "\n"

        print(f"成功连接设备: {inst.query('*IDN?').strip()}")
        print("开始实时获取并绘制 val 变化曲线 (按 q 或 Ctrl+C 停止)...\n")

        cv2.namedWindow("val_curve", cv2.WINDOW_NORMAL)
        cv2.resizeWindow("val_curve", 500, 320)

        while True:
            val = get_waveform_latest_value(inst, 1)
            if val is not None:
                val_buffer.append(val)
                print(f"当前最新电压值: {val:.4f} V", flush=True)

            img = draw_val_curve(list(val_buffer), width=500, height=320)
            cv2.imshow("val_curve", img)

            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

            time.sleep(0.01)

    except KeyboardInterrupt:
        print("\n\n已停止获取。")
    finally:
        try:
            if inst is not None:
                inst.close()
                print("连接已安全关闭。")
        except Exception:
            pass
        cv2.destroyAllWindows()
