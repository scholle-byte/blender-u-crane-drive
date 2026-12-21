"""Read Apple's public GameController profile on Blender's main thread."""
import ctypes as C
from functools import lru_cache
import sys

AXES = ("lx", "ly", "rx", "ry", "l2", "r2")
BUTTONS = {"l1": "leftShoulder", "r1": "rightShoulder", "x": "buttonA",
           "circle": "buttonB", "square": "buttonX", "triangle": "buttonY"}
DIRECTIONS = ("up", "down", "left", "right")


class Pad:
    def __init__(self):
        if sys.platform != "darwin":
            raise ValueError("Für den Controller wird macOS benötigt.")
        self.framework = C.CDLL("/System/Library/Frameworks/GameController.framework/GameController")
        self.lib = C.CDLL("/usr/lib/libobjc.A.dylib")
        for name in ("sel_registerName", "objc_getClass"):
            fn = getattr(self.lib, name)
            fn.argtypes = [C.c_char_p]
            fn.restype = C.c_void_p
        self.method = lru_cache(maxsize=64)(self.method)
        self.controller = self.lib.objc_getClass(b"GCController")
        self.dualsense = self.lib.objc_getClass(b"GCDualSenseGamepad")
        if not self.controller or not self.dualsense:
            raise ValueError("DualSense-Profil fehlt in GameController.")

    def method(self, selector, result, args):
        proto = C.CFUNCTYPE(result, C.c_void_p, C.c_void_p, *args)
        return proto(("objc_msgSend", self.lib)), self.lib.sel_registerName(selector.encode())

    def send(self, obj, selector, result=C.c_void_p, args=(), values=()):
        fn, sel = self.method(selector, result, args)
        return fn(obj, sel, *values)

    def poll(self):
        devices = self.send(self.controller, "controllers")
        count = self.send(devices, "count", C.c_ulong)
        for i in range(count):
            device = self.send(devices, "objectAtIndex:", args=(C.c_ulong,), values=(i,))
            pad = self.send(device, "extendedGamepad")
            if not self.send(pad, "isKindOfClass:", C.c_bool, (C.c_void_p,), (self.dualsense,)):
                continue
            return self.read_profile(pad), "DualSense verbunden"
        return None, ("Controller ohne DualSense-Profil" if count else "Kein DualSense verbunden")

    def read_profile(self, pad):
        def value(element):
            return self.send(element, "value", C.c_float)
        state = {}
        for side, prefix in (("left", "l"), ("right", "r")):
            stick = self.send(pad, side + "Thumbstick")
            for axis in "xy":
                state[prefix + axis] = value(self.send(stick, axis + "Axis"))
            state[prefix + "2"] = value(self.send(pad, side + "Trigger"))
        for key, name in BUTTONS.items():
            state[key] = self.send(self.send(pad, name), "isPressed", C.c_bool)
        dpad = self.send(pad, "dpad")
        for key in DIRECTIONS:
            state[key] = self.send(self.send(dpad, key), "isPressed", C.c_bool)
        return state


def pressed(state):
    return {key for key in (*BUTTONS, *DIRECTIONS) if state.get(key)}
