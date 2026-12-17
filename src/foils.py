"""Supercritical-inspired sections through measured Airbus plan and front outlines."""
from math import sqrt,sin,cos,pi
from functools import lru_cache
from section import Spline,clamp,trans,mix

# Span station, nose X, TE X, low and high silhouette Z. Includes filleted LE,
# break at the inner pylon and the rollover outboard of the last slat.
WING=[
(0,16.9,36.03,1.96,4.63),
(2.6,17.72,36.65,2.25,4.91),
(3.35,18.48,36.86,2.36,5.02),
(3.6,18.914,36.92,2.412,5.042),
(4.35,19.863,37.122,2.675,5.124),
(5,20.395,37.297,2.927,5.2),(6,21.245,37.566,3.266,5.316),
(7.17,22.239,37.881,3.623,5.452),(8,22.944,38.104,3.858,5.548),
(9.3,24.024,38.454,4.207,5.699),(10,24.6,38.642,4.381,5.78),
(11.5,25.835,39.046,4.755,5.954),(12,26.244,39.246,4.869,6.012),
(13,27.064,39.648,5.045,6.127),
(14.8,28.521,40.371,5.327,6.333),(16,29.403,40.853,5.492,6.47),
(17.65,30.617,41.516,5.68,6.631),(19,31.61,42.058,5.834,6.745),
(21.87,33.721,43.211,6.1,6.956),(23.5,34.919,43.865,6.241,7.062),
(25.7,36.543,44.749,6.42,7.197),(27,37.509,45.309,6.527,7.277),
(28,38.249,45.746,6.608,7.337),(30,39.726,46.621,6.771,7.458),
(32,41.198,47.496,6.93,7.576),(34,42.666,48.371,7.084,7.691),
(36,44.13,49.246,7.232,7.805),(37.5,45.227,49.902,7.339,7.891),
(38,45.592,50.12,7.374,7.92),(38.5,45.981,50.34,7.419,7.943),
(39,46.578,50.56,7.475,7.964),(39.4,47.372,50.735,7.554,7.977),
(39.6,47.986,50.821,7.631,7.978),(39.7,48.502,50.866,7.698,7.978),
(39.775,49.087,50.9,7.79,7.971),(39.805,49.531,50.915,7.837,7.95)]
_wc=list(zip(*WING))
_weights=[Spline(_wc[0],v) for v in _wc[1:]]
@lru_cache(maxsize=16384)
def info(y):
    return tuple(s(abs(y)) for s in _weights)
def chord(y):
    a,b,u,v=info(y)
    return a,b-a

# Chordwise fractions / normalized vertical ordinate. Blunt elliptical lip,
# flattening upper shelf, aft loading, concave pressure recovery, finite TE.
_stations=[0,.0007,.0025,.006,.012,.02,.036,.055,.08,.12,.17,.23,.30,.39,.47,.55,.63,.7,.76,.82,.87,.91,.95,.98,1]
_up=Spline([sqrt(s) for s in _stations],[.55,.61,.66,.702,.747,.793,.843,.884,.922,.958,.984,.997,1,.987,.951,.892,.809,.717,.621,.513,.421,.348,.283,.232,.202])
_down=Spline([sqrt(s) for s in _stations],[.55,.498,.45,.401,.355,.318,.266,.221,.176,.129,.090,.055,.026,.004,0,.012,.041,.086,.137,.188,.207,.207,.201,.19,.181])
def foil(t,y,upper=False):
    a,b,lo,hi=info(y)
    t=clamp(t)
    h=(_up if upper else _down)(sqrt(t))
    # Root incidence and outboard washout, measured with respect to the airfoil datum.
    root=1-trans(3.,16.,abs(y));tip=trans(14.,39.8,abs(y))
    h+=root*(.146-.35*t)+tip*(.335*t-.085)
    h=(h+.037*root-.041*tip)/(1+.107*root-.011*tip)
    h=mix(h,.5,trans(39.74,39.825,abs(y))*.6)
    # The upper root tucks beneath the main-deck fire barrier.
    return lo+h*(hi-lo)-.052*trans(3.63,3.225,abs(y))*trans(.44,.301,t) if upper else lo+h*(hi-lo)
def wing(x,y,upper=False):
    a,c=chord(y)
    return foil((x-a)/c,y,upper)
def wpoint(t,y,upper=True,offset=0):
    a,c=chord(y)
    return a+c*t,y,foil(t,y,upper)+offset*(1 if upper else -1)

