# -*- coding: utf-8 -*-
"""Read-only register dump for the radar level gauge (self-contained, no imports).

Usage: python regdump.py --port COM3 --slave 3 --baud 9600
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


class Port:
    def __init__(self, name, baud):
        self.h = k32.CreateFileW("\\\\.\\%s" % name, 0xC0000000, 0, None, 3, 0x80, None)
        if not self.h or self.h == wt.HANDLE(-1).value:
            raise OSError("cannot open %s (WinError %d)" % (name, ctypes.get_last_error()))
        dcb = DCB()
        dcb.DCBlength = ctypes.sizeof(DCB)
        k32.GetCommState(self.h, ctypes.byref(dcb))
        dcb.BaudRate = baud
        dcb.ByteSize = 8
        dcb.Parity = 0
        dcb.StopBits = 0
        dcb.flags = 1 | (1 << 7)
        k32.SetCommState(self.h, ctypes.byref(dcb))
        k32.SetCommTimeouts(self.h, ctypes.byref(COMMTIMEOUTS(0xFFFFFFFF, 0, 0, 0, 0)))

    def transact(self, frame, expect, timeout=0.6):
        k32.PurgeComm(self.h, 0x0C)
        buf = ctypes.create_string_buffer(frame, len(frame))
        n = wt.DWORD(0)
        k32.WriteFile(self.h, buf, len(frame), ctypes.byref(n), None)
        end = time.time() + timeout
        out = bytearray()
        while time.time() < end and len(out) < expect:
            rb = ctypes.create_string_buffer(256)
            got = wt.DWORD(0)
            k32.ReadFile(self.h, rb, 256, ctypes.byref(got), None)
            if got.value:
                out += rb.raw[:got.value]
            else:
                time.sleep(0.004)
        return bytes(out)

    def close(self):
        if self.h:
            k32.CloseHandle(self.h)
            self.h = None


def crc16(data):
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return struct.pack("<H", crc)


def rd(port, slave, reg, count):
    body = struct.pack(">BBHH", slave, 0x03, reg, count)
    resp = port.transact(body + crc16(body), 5 + 2 * count)
    if not resp:
        return None, "无应答"
    if crc16(resp[:-2]) != resp[-2:]:
        return None, "CRC错: " + resp.hex(" ")
    if resp[1] == 0x83:
        return None, "异常码 0x%02X" % resp[2]
    if len(resp) != 5 + 2 * count:
        return None, "长度异常: " + resp.hex(" ")
    return resp[3:-2], None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="COM3")
    ap.add_argument("--baud", type=int, default=9600)
    ap.add_argument("--slave", type=lambda s: int(s, 0), default=3)
    args = ap.parse_args()

    port = Port(args.port, args.baud)
    try:
        def show_float(reg, name):
            p, e = rd(port, args.slave, reg, 2)
            print("0x%04X %-12s = %s" % (reg, name, (
                "%.4f" % struct.unpack(">f", p)[0]) if p else e))

        def show_u16(reg, name, table=None):
            p, e = rd(port, args.slave, reg, 1)
            if not p:
                print("0x%04X %-12s = %s" % (reg, name, e))
                return
            v = struct.unpack(">H", p)[0]
            extra = ""
            if table and v in table:
                extra = table[v]
            print("0x%04X %-12s = %d  %s" % (reg, name, v, extra))

        def show_u32(reg, name):
            p, e = rd(port, args.slave, reg, 2)
            print("0x%04X %-12s = %s" % (reg, name, (
                struct.unpack(">I", p)[0]) if p else e))

        print("slave %d @ %s %d 8N1" % (args.slave, args.port, args.baud))
        show_float(0x0000, "主变量=距离")
        show_u16(0x180E, "输出模式", {0: "料高(默认)", 1: "空高", 2: "百分比"})
        show_float(0x1807, "量程")
        show_float(0x1805, "盲区")
        show_float(0x1801, "高校准位置")
        show_float(0x1803, "低校准位置")
        show_float(0x1813, "距离偏置")
        show_u16(0x1800, "目标性质", {0: "固体", 1: "液体"})
        show_u16(0x1811, "仓库尺寸")
        show_u16(0x1810, "故障模式", {0: "满量程", 1: "空量程", 2: "保持当前值"})
        show_u16(0x180D, "选峰模式", {0: "首峰", 1: "次首峰", 2: "最大峰"})
        show_u16(0x1873, "跟波设置", {0: "不跟踪", 1: "跟踪"})
        show_u32(0x189F, "帧周期ms")
        show_u16(0x19FA, "从机地址")
        show_u16(0x19FB, "波特率档位")
        show_u32(0x03FA, "射频板版本")
        show_u32(0x03FC, "基带板版本")
    finally:
        port.close()


if __name__ == "__main__":
    main()
