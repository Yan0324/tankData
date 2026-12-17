# -*- coding: utf-8 -*-
"""Read a handful of documented registers (read-only, FC03)."""
import argparse
import struct
import sys
import time

from usb_serial import Serial


def crc16(data):
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return struct.pack("<H", crc)


def read(ser, slave, reg, count, timeout=0.6):
    body = struct.pack(">BBHH", slave, 0x03, reg, count)
    frame = body + crc16(body)
    ser.purge()
    ser.write(frame)
    end = time.time() + timeout
    buf = bytearray()
    while time.time() < end and len(buf) < 5 + 2 * count:
        chunk = ser.read_available()
        if chunk:
            buf += chunk
        else:
            time.sleep(0.004)
    resp = bytes(buf)
    if not resp:
        return None, "no reply", frame
    if crc16(resp[:-2]) != resp[-2:]:
        return None, "bad crc: " + resp.hex(" "), frame
    if resp[1] == 0x83:
        return None, "exception 0x%02X" % resp[2], frame
    if len(resp) != 5 + 2 * count:
        return None, "short: " + resp.hex(" "), frame
    return resp[3:-2], None, frame


def f(ser, slave, reg):
    p, err, _ = read(ser, slave, reg, 2)
    return (struct.unpack(">f", p)[0] if p else None), err


def u16(ser, slave, reg):
    p, err, _ = read(ser, slave, reg, 1)
    return (struct.unpack(">H", p)[0] if p else None), err


def u32(ser, slave, reg):
    p, err, _ = read(ser, slave, reg, 2)
    return (struct.unpack(">I", p)[0] if p else None), err


MODES = {0: "0 料高(默认)", 1: "1 空高", 2: "2 百分比"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="COM3")
    ap.add_argument("--baud", type=int, default=9600)
    ap.add_argument("--slave", type=lambda s: int(s, 0), default=3)
    args = ap.parse_args()

    with Serial(args.port, args.baud) as ser:
        print("设备 slave=%d @ %s %d 8N1\n" % (args.slave, args.port, args.baud))

        v, e = f(ser, args.slave, 0x0000)
        print("0x0000 主变量(距离)     = %s %s" % (v, e or ""))

        v, e = u16(ser, args.slave, 0x180E)
        print("0x180E 输出模式         = %s %s" % (MODES.get(v, v), e or ""))

        for reg, name in [(0x1807, "量程"), (0x1805, "盲区"),
                          (0x1801, "高校准位置"), (0x1803, "低校准位置"),
                          (0x1813, "距离偏置"), (0x189C, "跟波宽度"),
                          (0x181B, "锁定范围")]:
            v, e = f(ser, args.slave, reg)
            print("0x%04X %-14s = %s %s" % (reg, name, v, e or ""))

        for reg, name in [(0x1811, "仓库尺寸"), (0x10 if False else 0x1810, "故障模式"),
                          (0x180D, "选峰模式"), (0x1873, "跟波设置"),
                          (0x1800, "目标性质"), (0x19FA, "从机地址"),
                          (0x19FB, "波特率档位")]:
            v, e = u16(ser, args.slave, reg)
            print("0x%04X %-14s = %s %s" % (reg, name, v, e or ""))

        v, e = u32(ser, args.slave, 0x189F)
        print("0x189F 帧周期(ms)       = %s %s" % (v, e or ""))
        v, e = u32(ser, args.slave, 0x03FA)
        print("0x03FA 射频板版本       = 0x%08X %s" % (v, e or "") if v is not None else "0x03FA ERR")
        v, e = u32(ser, args.slave, 0x03FC)
        print("0x03FC 基带板版本       = 0x%08X %s" % (v, e or "") if v is not None else "0x03FC ERR")


if __name__ == "__main__":
    main()
