"""Trusted local model registry. Restart Studio after editing this file."""
from math import sin, pi

def register(methods,tracks,radios):
    # Example third-party integration. Each entry is an independent callable.
    def dogleg(p,t,total):
        from .experiment import position
        x,y,h,yaw,roll,pitch=position(p,t,total)
        return x,p['cross']*(1-abs(2*t/total-1)),h,yaw,roll,pitch
    def fading(p,pose,d):
        from .experiment import signal
        return signal(p,pose,d)+3*sin(2*pi*pose[0]/25)
    tracks['Dogleg']=dogleg
    radios['Spatial fading']=fading
    # Example: methods['My solver'] = my_solver
