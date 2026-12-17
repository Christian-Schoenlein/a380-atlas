"""Warm indirect cabin strips, cool sidewall spill, reading and entry fixtures."""
from cabinkit import *
def build():
    fit()
    for z in [M,U]:
        col=collection(('Main' if z==M else 'Upper')+' • Cabin lighting')
        for s in (-1,1):
            if z==M:
                spans=[(5.77,7.36,1.44,2.1,2.65),(7.36,15.77,1.46,2.215,2.48),
                    (15.77,19.65,1.462,2.194,3.54),(19.65,31.95,1.377,2.23,2.45),
                    (31.95,33.3,1.452,2.204,3.2),(33.30,43.656,1.377,2.23,2.45),
                    (43.656,46.84,1.465,2.19,3.54),(46.84,52.73,1.377,2.23,2.45),(52.73,55.15,1.401,2.134,3.22)]
            else:
                spans=[(11.45,16.9,1.25,2.147,2.93),(16.9,20.346,1.28,2.202,3.67),
                    (20.346,21.32,1.201,2.203,3.43),(21.32,24.27,1.12,2.217,3.43),
                    (24.27,38.56,1.121,2.22,2.51),(38.56,42.367,1.154,2.20,3.35),
                    (42.367,48.55,1.092,2.2,2.48),(48.55,49.70,1.26,2.164,3.46),
                    (49.70,53.174,1.262,2.154,2.54),(53.174,55.005,1.144,2.092,2.87)]
            for j,(a,b,y,h,power) in enumerate(spans):
                xs=samples(a,b,4.4)
                for k,(lo,hi) in enumerate(zip(xs,xs[1:])):
                    x=(lo+hi)*.5
                    soft('%s%s • Cove %02d.%02d'%(label(z),side(s),j,k),(x,y*s,z+h),
                         (x,y*.829*s,z+.31),hi-lo-.042,power*(hi-lo),col,.426,(1.,.844,.677) if z==U and x<17 else (1,.927,.819))
            # Cool spill is cast from below the outboard bins towards the wall
            # from a separately dimmable group, like the real indirect fixtures.
            for j,(a,b) in enumerate([(7.855,15.47),(19.805,31.692),(33.68,43.45),(46.86,52.482)] if z==M else
                                     [(12.25,16.62),(24.345,38.617),(42.47,48.455),(49.87,52.917)]):
                xs=samples(a,b,2.305)
                for k,(lo,hi) in enumerate(zip(xs,xs[1:])):
                    x=(hi+lo)/2;h=1.416 if z==M else 1.382
                    y=min(half(lo,z+h),half(hi,z+h))-(.46 if z==M else .426)
                    soft('%s%s • Side wash %02d.%02d'%(label(z),side(s),j,k),(x,y*s,z+h),
                         (x,(y+.56)*s,z+.773),hi-lo-.039,(hi-lo)*.65,col,.123,(.698,.837,1))

