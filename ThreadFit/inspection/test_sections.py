"""Synthetic tests; no garment asset is needed."""
import numpy as np
from sections import measure
def sample(overlap):
    t=np.arange(256)*np.pi/128
    radius=.27+.021*np.cos(8*t)
    a=t+overlap*np.sin(8*t)
    return np.c_[radius*np.cos(a),radius*np.sin(a),t*0]
a,b=sample(0),sample(.18)
assert measure(a)['groups']==0
assert measure(b)['groups']==8
assert measure(b[::-1]+[5,-4,2])['groups']==8
assert measure(a)['perimeter']>2*np.pi*.27
print('PASS radial corrugation versus return pleats, reversed and translated')
