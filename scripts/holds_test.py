"""From root, SHOTS=rest,detail scripts/blender -P scripts/holds_test.py"""
from pathlib import Path
import os,sys,time,json
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from studio import *
import holds,rig
out=root/'qa/holds';out.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
rig.configure(sc)
paint()
t=time.time()
holds.build()
print('Build',round(time.time()-t,2),flush=True)
bpy.context.view_layer.update()
objects=[ob for ob in sc.objects if ob.type=='MESH']
tri=lambda me:len(me.loops)-2*len(me.polygons)
print('Objects',len(sc.objects),'unique triangles',sum(tri(me) for me in {ob.data for ob in objects}),'total triangles',sum(tri(ob.data) for ob in objects),flush=True)
shots={
'rest':((19.784,-.248,4.165),(22.35,.123,3.976),16),
'detail':((20.958,-.566,4.422),(20.42,.769,4.385),23),
'ladder':((20.776,-.344,4.159),(18.533,.134,4.026),16),
'down':((19.274,.015,5.573),(19.067,0,3.199),16),
'lav':((18.316,.11,4.109),(16.457,-.048,3.966),22),
'pod':((20.703,.493,4.46),(19.611,1.101,4.468),21),
}
shots.update({
'cargo':((12.64,-1.167,4.104),(9.592,.56,3.966),17),
'front':((12.587,.028,4.122),(9.728,.026,3.994),18),
'door':((10.42,-.977,4.203),(12.641,1.956,3.79),16),
'pallet':((48.991,-.873,4.332),(45.57,.356,3.913),21),
'throat':((41.179,-.48,4.201),(38.066,.153,3.821),19),
'bulk':((49.72,-.422,4.728),(51.823,.1,4.021),19),
'plan':((20.13,-2.945,12.891),(20.13,0,3.664),34),
'fwd':((11.103,-7.984,13.218),(11.388,0,3.829),38),
'aft':((42.13,-15.689,20.433),(42.14,0,3.829),32),
'under':((10.91,-2.03,1.29),(11.26,-.32,2.964),24),
'tag':((10.647,1.104,4.483),(9.686,1.532,4.381),34)
})
def render():
    (out/'cameras.json').write_text(json.dumps(shots,indent=2)+'\n')
    col=collection('Test views');sc.world=bpy.data.worlds.new('Studio');sc.world.color=(.43,.46,.54)
    bg=sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value=(.74,.81,.9,1.)
    fittings=[]
    if os.getenv('CABIN'):
        import decks,stairs
        before=set(sc.objects)
        decks.build();stairs.build()
        fittings=list(set(sc.objects)-before)
    bulbs=collection('QA softboxes')
    area('Daylight wash',(12,-3,14),(12,0,3),13,2260,bulbs,(1,.92,.79),5)
    area('Daylight fill',(42,-5,14),(42,0,3),19,3260,bulbs,(1,.93,.84),5)
    area('Ceiling bounce',(22,4,10),(19,0,3),5,450,bulbs,(1,.95,.89),3)
    area('Raking light',(10,1,1),(11,0,3),2,46,bulbs,(1,.88,.69))
    for key in os.getenv('SHOTS','ladder,rest,detail').split(','):
        if not key:continue
        cut=key in ('plan','fwd','aft','under')
        for c in bpy.data.collections:
            if 'Roof •' in c.name:c.hide_render=cut
            if 'lighting' in c.name:c.hide_render=cut
        for o in fittings:o.hide_render=cut
        bulbs.hide_render=not cut
        bg.inputs[1].default_value=.79 if cut else .065
        pos,aim,lens=shots[key]
        cam=rig.camera(col,key,pos,aim,lens)
        width=int(os.getenv('WIDTH','840'))
        rig.render(sc,cam,out/(key+'.png'),width,round(width*.65625),int(os.getenv('SAMPLES','8')))
render()
