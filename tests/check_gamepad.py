"""Exercise the native reader with an Apple GameController virtual snapshot."""
import ctypes as C
from bl_ext.user_default.u_crane.gamepad import Pad, pressed, BUTTONS, DIRECTIONS
api = Pad()
dev = api.send(api.controller,"controllerWithExtendedGamepad")
profile = api.send(dev,"extendedGamepad")
assert profile
def set_xy(stick,x,y):
    api.send(stick,"setValueForXAxis:yAxis:",None,(C.c_float,C.c_float),(x,y))
def set_button(element,value):
    api.send(element,"setValue:",None,(C.c_float,),(value,))
for prefix,side in (("l","left"),("r","right")):
    stick=api.send(profile,side+"Thumbstick")
    set_xy(stick,-.5,.75)
    for axis,value in (('x',-.5),('y',.75)):
        assert abs(api.read_profile(profile)[prefix+axis]-value)<.001
    trigger=api.send(profile,side+"Trigger")
    for value in (0.,.25,.75,1.):
        set_button(trigger,value)
        assert abs(api.read_profile(profile)[prefix+'2']-value)<.001
for key,selector in BUTTONS.items():
    element=api.send(profile,selector)
    set_button(element,1.)
    assert pressed(api.read_profile(profile))=={key}
    set_button(element,0.)
for key,xy in zip(DIRECTIONS,[(0,1),(0,-1),(-1,0),(1,0)]):
    set_xy(api.send(profile,"dpad"),*xy)
    assert pressed(api.read_profile(profile))=={key}
print("PASS: native virtual gamepad sticks, graduated triggers, face buttons, shoulders, D-pad")
