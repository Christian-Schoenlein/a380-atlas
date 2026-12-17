"""Jamb bearings, moving arms and telescoping links for the motion companion.
Use native Stretch To constraints. Bar sections retain their transverse dimensions.
"""
from studio import *
from outlines import door,CARGO
from section import at_z,half
from kinematics import leaf
import hatch

def build(parent,handles,drive,visibility):
    library={}
    for key,handle in handles.items():
        col=collection('Links • '+key,parent)
        passenger=key[0]!='C'
        def point(name,xyz,flying=False):
            obj=bpy.data.objects.new(key+' • '+name,None)
            obj.empty_display_size=.006
            col.objects.link(obj)
            if flying:
                obj.parent=handle
                obj.location=Vector(xyz)-Vector(leaf(key)['pivot'])
            else:obj.location=xyz
            return obj
        def piece(template,x,name,draw):
            if template not in library:
                b=Batch()
                draw(b)
                ob=b.finish(key+' • '+name,col)
                ob.data.name='Hardware • '+template
                library[template]=ob.data
            else:
                ob=bpy.data.objects.new(key+' • '+name,library[template])
                col.objects.link(ob)
            ob.parent=x
            ob.location=(0,0,0)
            for k in ('hide_render','hide_viewport'):
                drive(ob,k,None,key,'u<.187' if passenger else 'u<.092')
            ob['Carrier']=key
            return ob
        def rod(kind,a,b,size=1.):
            def draw(g):
                if kind=='ram':
                    for r,lo,hi,m in [(.031,0,.604,P.trim),(.018,.58,1.,P.nickel),(.033,.032,.069,P.al),(.033,.518,.55,P.al),(.034,.561,.592,P.satin)]:
                        g.cylinder((0,lo,0),(0,hi,0),r*size,m,18)
                elif kind=='guide':
                    g.box((0,.5,0),(.04*size,1.,.073*size),P.al,.005*size,seg=3)
                    for t in (-1,1):
                        g.box((t*.021*size,.52,0),(.006*size,.722,.029*size),P.trim,.002*size)
                else:
                    g.box((0,.5,0),(.078*size,1.,.137*size),P.white2,.015*size,seg=3)
                    for t in (-1,1):
                        g.box((0,.5,t*.067*size),(.072*size,.938,.014*size),P.sill,.004*size)
                        g.box((t*.039*size,.504,0),(.007*size,.661,.074*size),P.al,.003*size)
            ob=piece(kind+str(size),a,kind.title(),draw)
            con=ob.constraints.new('STRETCH_TO')
            con.target=b
            con.volume='NO_VOLUME'
            con.keep_axis='PLANE_Z' if passenger else 'PLANE_X'
            con.rest_length=1.
        def pin(anchor,size=1.):
            def draw(g):
                axis=Vector((0,0,.082)) if passenger else Vector((.088,0,0))
                for u,v,r,m,n in [(-1.,1.,.051,P.trim,22),(-1.09,-1.,.055,P.al,20),(1.,1.09,.055,P.al,20),(1.09,1.15,.036,P.nickel,8),(-1.15,-1.09,.032,P.nickel,8)]:
                    g.cylinder(axis*(u*size),axis*(v*size),r*size,m,n)
            return piece(('knuckle' if passenger else 'trunnion')+str(size),anchor,'Bearing',draw)
        if passenger:
            s=-1 if key.endswith('L') else 1
            x,z,w,h=door(key[0],int(key[1])-1)
            for level,scale in [(-.264,1.),(.372,.45)]:
                q0=Vector(at_z(x-.134,z+level,s,-.265))
                a0=Vector(at_z(x-w*.476,z+level,s,-.102))
                b0=a0+Vector((.122,.023*s,.04))
                a=point('Sill bearing',a0)
                b=point('Outrigger',b0)
                c=point('Elbow',(b0.x-.091,q0.y-.108*s,q0.z+.024))
                # Carry the elbow normal to the skin while the leaf slides forward.
                for i in [1,2]:
                    delta,lo,top=leaf(key)['travel'][i]
                    drive(c,'location',i,key,f'{c.location[i]:.8f}+{delta:.8f}*min(1.0,max(0.0,(u-{lo})/{top-lo}))')
                k=point('Knuckle',q0+Vector((.272,-.038*s,.009)),True)
                q=point('Leaf support',q0,True)
                for p in (a,b,c,k,q):pin(p,scale)
                for start,end in ((a,b),(b,c),(c,k),(k,q)):rod('arm',start,end,scale)
                if scale==1.:
                    ao=point('Dashpot anchor',a0+Vector((0,0,.096)))
                    co=point('Dashpot end',(0,0,.096));co.parent=c
                    rod('ram',ao,co,.88)
            # Fixed threshold with anti-slip ribs, visible after the door opens.
            def threshold(g):
                floor=7.902 if key[0]=='U' else 5.152
                run=np.linspace(x-.493,x+.493,17)
                g.grid([[(f,s*(half(f,floor)-d),floor+offset) for d,offset in ((.035,.001),(.364,.003),(.367,-.017),(.036,-.018))] for f in run],P.al,True,s=False,rev=s>0,cap=True)
                for a in np.linspace(x-.48,x+.48,18):
                    g.cylinder((a,s*(half(a,floor)-.059),floor+.004),(a,s*(half(a,floor)-.337),floor+.005),.0035,P.ink,8)
            piece('Threshold '+key,point('Threshold station',(0,0,0)),'Sill',threshold)
        elif key=='C3':
            for off in (-.406,.406):
                aa,bb,qq,ff=hatch.pivots(off,Matrix.Identity(4))
                a=point('Fixed pivot',aa)
                b=point('Aft link',bb)
                q=point('Hatch anchor',qq,True)
                f=point('Ram fork',ff,True)
                for p in (a,b,q,f):pin(p,.484)
                rod('guide',a,b,.58);rod('guide',b,q,.58);rod('ram',a,f,.59)
        else:
            x,lo,w,h=CARGO[int(key[-1])-1]
            z=lo+h
            for sign in (-1,1):
                for f in (.373,.124):
                    xx=x+sign*f*w
                    y=half(xx,z)
                    a=point('Jamb', (xx,y-.095,z-.034))
                    q=point('Leaf fitting',(xx,y-.098,z-.054),True)
                    pin(a,.91);pin(q,.91);rod('ram',a,q,1.12)
                    for t in (-1,1):
                        left=point('Root cheek',(t*.075,0,0));left.parent=a
                        right=point('Outer cheek',(t*.075,0,0));right.parent=q
                        rod('guide',left,right,.92)
                xx=x+sign*w*.452
                a=point('Cylinder head',(xx,half(xx,z-.265)-.083,z-.265))
                q=point('Rod end',(xx,half(xx,z-.364)-.176,z-.364),True)
                rod('ram',a,q,1.28);pin(a,.81);pin(q,.81)
