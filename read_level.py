# -*- coding: utf-8 -*-
"""读取雷达物位计的主变量（距离）。

协议依据《物位计RS485通讯协议20250214.pdf》：
  RS485, 9600 8N1, 默认从机地址 01, 功能码 03 读保持寄存器,
  距离 = 寄存器 0x0000, float(4 字节, 大端, 占 2 个寄存器)。
  0x180E 输出模式: 0 料高(默认) / 1 空高 / 2 百分比。

自包含（只用 ctypes 调 Windows API，不需要 pyserial 或 usb_serial 模块）。

用法:
  python read_level.py --frame-only          只打印指令帧, 不打开串口
  python read_level.py --port COM3           发指令并解析
  python read_level.py --port COM3 --slave 3 --baud 9600
"""
import argparse
import ctypes
import ctypes.wintypes as wt
import struct
import sys
import time

k32 = ctypes.WinDLL("kernel32", use_last_error=True)


class DCB(ctypes.Structure):
    _fields_ = [("DCBlength", wt.DWORD), ("BaudRate", wt.DWORD), ("flags", wt.DWORD),
                ("wReserved", wt.WORD), ("XonLim", wt.WORD), ("XoffLim", wt.WORD),
                ("ByteSize", wt.BYTE), ("Parity", wt.BYTE), ("StopBits", wt.BYTE),
                ("XonChar", ctypes.c_char), ("XoffChar", ctypes.c_char),
                ("ErrorChar", ctypes.c_char), ("EofChar", ctypes.c_char),
                ("EvtChar", ctypes.c_char), ("wReserved1", wt.WORD)]


class COMMTIMEOUTS(ctypes.Structure):
    _fields_ = [("ReadIntervalTimeout", wt.DWORD), ("ReadTotalTimeoutMultiplier", wt.DWORD),
                ("ReadTotalTimeoutConstant", wt.DWORD),
                ("WriteTotalTimeoutMultiplier", wt.DWORD),
                ("WriteTotalTimeoutConstant", wt.DWORD)]


k32.CreateFileW.restype = wt.HANDLE
k32.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p,
                            wt.DWORD, wt.DWORD, wt.HANDLE]
k32.CloseHandle.argtypes = [wt.HANDLE]
k32.GetCommState.argtypes = [wt.HANDLE, ctypes.POINTER(DCB)]
k32.SetCommState.argtypes = [wt.HANDLE, ctypes.POINTER(DCB)]
k32.SetCommTimeouts.argtypes = [wt.HANDLE, ctypes.POINTER(COMMTIMEOUTS)]
k32.PurgeComm.argtypes = [wt.HANDLE, wt.DWORD]
k32.WriteFile.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.DWORD,
                          ctypes.POINTER(wt.DWORD), ctypes.c_void_p]
k32.ReadFile.argtypes = [wt.HANDLE, ctypes.c_void_p, wt.DWORD,
                         ctypes.POINTER(wt.DWORD), ctypes.c_void_p]


class Serial:
    """极简 RS232/RS485 串口，8N1。"""

    def __init__(self, port="COM3", baud=9600):
        self.name = port
        self.handle = k32.CreateFileW("\\\\.\\%s" % port, 0xC0000000, 0, None, 3, 0x80, None)
        if not self.handle or self.handle == wt.HANDLE(-1).value:
            raise OSError("无法打开 %s (WinError %d)" % (port, ctypes.get_last_error()))
        dcb = DCB()
        dcb.DCBlength = ctypes.sizeof(DCB)
        k32.GetCommState(self.handle, ctypes.byref(dcb))
        dcb.BaudRate = baud
        dcb.ByteSize = 8
        dcb.Parity = 0
        dcb.StopBits = 0
        dcb.flags = 1 | (1 << 7)
        if not k32.SetCommState(self.handle, ctypes.byref(dcb)):
            raise OSError("SetCommState 失败: %d" % ctypes.get_last_error())
        k32.SetCommTimeouts(self.handle, ctypes.byref(COMMTIMEOUTS(0xFFFFFFFF, 0, 0, 0, 0)))

    def purge(self):
        k32.PurgeComm(self.handle, 0x0C)

    def write(self, data):
        buf = ctypes.create_string_buffer(data, len(data))
        n = wt.DWORD(0)
        if not k32.WriteFile(self.handle, buf, len(data), ctypes.byref(n), None):
            raise OSError("WriteFile 失败: %d" % ctypes.get_last_error())
        return n.value

    def read_available(self):
        out = bytearray()
        rb = ctypes.create_string_buffer(256)
        while True:
            got = wt.DWORD(0)
            if not k32.ReadFile(self.handle, rb, 256, ctypes.byref(got), None) or got.value == 0:
                break
            out += rb.raw[:got.value]
        return bytes(out)

    def close(self):
        if self.handle:
            k32.CloseHandle(self.handle)
            self.handle = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def crc16(data: bytes) -> bytes:
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return struct.pack("<H", crc)          # 低字节先发


def build(slave=1, reg=0x0000, count=2) -> bytes:
    body = struct.pack(">BBHH", slave, 0x03, reg, count)
    return body + crc16(body)


def hexs(b: bytes) -> str:
    return " ".join("%02X" % x for x in b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="COM3")
    ap.add_argument("--baud", type=int, default=9600)
    ap.add_argument("--slave", type=lambda s: int(s, 0), default=1)
    ap.add_argument("--timeout", type=float, default=0.8)
    ap.add_argument("--frame-only", action="store_true")
    args = ap.parse_args()

    frame = build(args.slave)
    print("发送指令: %s" % hexs(frame))
    print("C 数组  : { %s }" % ", ".join("0x%02X" % b for b in frame))
    if args.frame_only:
        return 0

    try:
        ser = Serial(args.port, args.baud)
    except OSError as exc:
        print("打开串口失败: %s" % exc)
        print("请确认适配器已插入、端口号正确（设备管理器里看 COM 号）")
        return 2

    try:
        ser.purge()
        ser.write(frame)
        deadline = time.time() + args.timeout
        buf = bytearray()
        while time.time() < deadline and len(buf) < 9:
            chunk = ser.read_available()
            if chunk:
                buf += chunk
            else:
                time.sleep(0.005)
        if not buf:
            print("接收: 无应答（检查地址、波特率、A/B 线序）")
            return 1
        resp = bytes(buf)
        print("接收指令: %s" % hexs(resp))
        if len(resp) != 9 or resp[1] != 0x03:
            print("应答格式不符（期望 9 字节, 功能码 03）")
            return 1
        if crc16(resp[:-2]) != resp[-2:]:
            print("CRC 校验失败")
            return 1
        meters = struct.unpack(">f", resp[3:7])[0]
        print("距离 = %.4f m  (%.1f mm)" % (meters, meters * 1000))
        return 0
    finally:
        ser.close()


if __name__ == "__main__":
    sys.exit(main())
