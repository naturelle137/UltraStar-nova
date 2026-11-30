#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Virtual Xbox-360-like gamepad via /dev/uinput; sends a scripted button sequence.

usage: vpad.py START_DELAY_S STEP_DELAY_S ACTION...   (ACTION: down|up = left stick Y; south|east = buttons)
Stays alive until the sequence is sent plus 2 s so the consumer can read the events."""
import ctypes, fcntl, os, struct, sys, time

EV_SYN, EV_KEY, EV_ABS = 0, 1, 3
BTN = {"south": 0x130, "east": 0x131, "north": 0x133, "west": 0x134}
ABS_HAT0X, ABS_HAT0Y = 0x10, 0x11
UI_SET_EVBIT, UI_SET_KEYBIT, UI_SET_ABSBIT = 0x40045564, 0x40045565, 0x40045567
UI_DEV_CREATE, UI_DEV_DESTROY = 0x5501, 0x5502


def emit(fd, t, c, v):
    os.write(fd, struct.pack("llHHi", 0, 0, t, c, v))
    os.write(fd, struct.pack("llHHi", 0, 0, EV_SYN, 0, 0))


def main():
    delay, step, actions = float(sys.argv[1]), float(sys.argv[2]), sys.argv[3:]
    fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
    for ev in (EV_KEY, EV_ABS):
        fcntl.ioctl(fd, UI_SET_EVBIT, ev)
    for code in BTN.values():
        fcntl.ioctl(fd, UI_SET_KEYBIT, code)
    for code in (0x00, 0x01, 0x03, 0x04, ABS_HAT0X, ABS_HAT0Y):
        fcntl.ioctl(fd, UI_SET_ABSBIT, code)
    absmax, absmin = [0] * 64, [0] * 64
    for code in (0x00, 0x01, 0x03, 0x04):
        absmax[code], absmin[code] = 32767, -32768
    for code in (ABS_HAT0X, ABS_HAT0Y):
        absmax[code], absmin[code] = 1, -1
    name = b"usn virtual xbox pad".ljust(80, b"\0")
    dev = name + struct.pack("HHHHi", 3, 0x045E, 0x028E, 0x0110, 0)
    dev += struct.pack("64i", *absmax) + struct.pack("64i", *absmin) + struct.pack("64i", *([0] * 64)) * 2
    os.write(fd, dev)
    fcntl.ioctl(fd, UI_DEV_CREATE)
    print("vpad: created", flush=True)
    time.sleep(delay)
    for a in actions:
        if a in ("up", "down"):  # left stick Y (ABS_Y, up is negative)
            emit(fd, EV_ABS, 0x01, -30000 if a == "up" else 30000)
            time.sleep(0.15)
            emit(fd, EV_ABS, 0x01, 0)
        else:
            emit(fd, EV_KEY, BTN[a], 1)
            time.sleep(0.08)
            emit(fd, EV_KEY, BTN[a], 0)
        print("vpad: sent", a, flush=True)
        time.sleep(step)
    time.sleep(2)
    fcntl.ioctl(fd, UI_DEV_DESTROY)
    os.close(fd)


main()
