"""Visual clearance envelope measured on the combined D-AIMK model.

Records are (high lift at first restriction, high lift at maximum
restriction, remaining fraction of panel travel). This is a geometric
constraint for posing the model, not an actual aircraft system.
"""
LIMITS={'Body gear doors':(.635,.795,.115)}
for j in (1,4):
    LIMITS[f'E{j} fan doors']=(.625,1.,.740)
    LIMITS[f'E{j} aft cowls']=(.590,1.,.575)
for j in (2,3):
    LIMITS[f'E{j} aft cowls']=(.880,1.,.930)

def cap(name,lift):
    if name not in LIMITS:return 1.
    start,end,minimum=LIMITS[name]
    return 1.-(1.-minimum)*min(1.,max(0.,(lift-start)/(end-start)))

def expression(name):
    if name not in LIMITS:return '1'
    start,end,minimum=LIMITS[name]
    return f'1-{1.-minimum:.6f}*min(1,max(0,(c+d*k-{start:.6f})/{end-start:.6f}))'
