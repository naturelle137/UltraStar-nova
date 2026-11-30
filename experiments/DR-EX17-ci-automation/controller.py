#!/usr/bin/env python3
# SPDX-License-Identifier: EUPL-1.2
"""Create a uinput gamepad, or observe its button through an SDL fixture."""
import ctypes
import fcntl
import os
from pathlib import Path
import struct
import subprocess
import sys
import time

NAME = b'USN DR-EX17 controller'
EV_KEY, EV_SYN, BTN_SOUTH = 1, 0, 0x130


def fixture(ready):
    sdl = ctypes.CDLL('libSDL2-2.0.so.0')
    sdl.SDL_JoystickNameForIndex.restype = ctypes.c_char_p
    sdl.SDL_JoystickOpen.restype = ctypes.c_void_p
    sdl.SDL_JoystickGetButton.argtypes = [ctypes.c_void_p, ctypes.c_int]
    sdl.SDL_JoystickClose.argtypes = [ctypes.c_void_p]
    if sdl.SDL_Init(0x200 | 0x20) != 0:
        raise RuntimeError('SDL initialization failed')
    sdl.SDL_CreateWindow.restype = ctypes.c_void_p
    if not sdl.SDL_CreateWindow(b'DR-EX17 fixture', 0, 0, 320, 240, 4):
        raise RuntimeError('SDL window creation failed')
    end = time.monotonic() + 20
    while time.monotonic() < end:
        sdl.SDL_JoystickUpdate()
        for index in range(sdl.SDL_NumJoysticks()):
            if sdl.SDL_JoystickNameForIndex(index) == NAME:
                joystick = sdl.SDL_JoystickOpen(index)
                if not joystick:
                    raise RuntimeError('SDL joystick open failed')
                Path(ready).touch()
                while time.monotonic() < end:
                    sdl.SDL_JoystickUpdate()
                    if sdl.SDL_JoystickGetButton(joystick, 0):
                        Path(ready).with_name('fixture-result').write_text('PASS: fixture received BTN_SOUTH\n')
                        print('PASS: fixture received BTN_SOUTH', flush=True)
                        sdl.SDL_JoystickClose(joystick)
                        return
                    time.sleep(0.02)
                raise TimeoutError('fixture did not receive button')
        time.sleep(0.1)
    raise TimeoutError('fixture did not find controller')


def run(ready):
    fd = os.open('/dev/uinput', os.O_WRONLY | os.O_NONBLOCK)
    process = None
    try:
        fcntl.ioctl(fd, 0x40045564, EV_KEY)  # UI_SET_EVBIT
        for button in (0x130, 0x131, 0x133, 0x134, 0x136, 0x137, 0x13a, 0x13b, 0x13c, 0x13d, 0x13e):
            fcntl.ioctl(fd, 0x40045565, button)  # UI_SET_KEYBIT
        fcntl.ioctl(fd, 0x40045564, 3)  # EV_ABS
        for axis in (0, 1, 16, 17):  # ABS_X, ABS_Y, ABS_HAT0X, ABS_HAT0Y
            fcntl.ioctl(fd, 0x40045567, axis)  # UI_SET_ABSBIT
            limit = 32767 if axis < 2 else 1
            fcntl.ioctl(fd, 0x401c5504, struct.pack('H2xiiiiii', axis, 0, -limit, limit, 0, 0, 0))  # UI_ABS_SETUP
        # pid.codes test ID: for known pads SDL replaces the device name, which hides this controller.
        setup = struct.pack('HHHH80sI', 3, 0x1209, 0x0001, 0x0114, NAME, 0)
        fcntl.ioctl(fd, 0x405c5503, setup)  # UI_DEV_SETUP
        fcntl.ioctl(fd, 0x5501)  # UI_DEV_CREATE
        process = subprocess.Popen(['gamescope', '--backend', 'headless', '--',
                                    sys.executable, __file__, 'fixture', ready])
        deadline = time.monotonic() + 20
        while not Path(ready).exists() and process.poll() is None and time.monotonic() < deadline:
            time.sleep(0.1)
        if not Path(ready).exists():
            raise TimeoutError('fixture did not become ready')
        for value in (1, 0):
            os.write(fd, struct.pack('@llHHi', 0, 0, EV_KEY, BTN_SOUTH, value))
            os.write(fd, struct.pack('@llHHi', 0, 0, EV_SYN, 0, 0))
            time.sleep(0.5)
        if process.wait(timeout=10) != 0:
            raise RuntimeError('Gamescope or fixture failed')
    finally:
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        fcntl.ioctl(fd, 0x5502)  # UI_DEV_DESTROY
        os.close(fd)


if __name__ == '__main__':
    if sys.argv[1] == 'fixture':
        fixture(sys.argv[2])
    else:
        run(sys.argv[1])
