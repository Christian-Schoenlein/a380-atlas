"""Compare transport at camera hits offline. These test inputs and captures
never go into the articulated model, lighting assets or delivery."""
from panel_light import bounce,root,Path,os,np,subprocess
from light_diagnostic import exr

reference=root/'validation'
reference.mkdir(parents=True,exist_ok=True)
bounce.tmp=reference
probes=4096
views=['19-05','22-05','22-08','22-09','25-21','01-67','01-69','01-65']
stages=list(dict.fromkeys(k[:2]for k in views))
poses=[bounce.geometry(k) for k in stages]
run=bounce.run
run('clang++','-O3','-Wall','-std=c++20','-fobjc-arc','-framework','Metal','-framework','Foundation',
    'scripts/exterior_bounce.mm','-o',reference/'sample')
np.array([.25,1,1,1,0.,0.,0.],'<f4').tofile(reference/'layout')
sites={}
for k in stages:
    bounce.prepare(k,probes)
    az=np.fromfile(reference/(k+'.rig'),'<f').reshape(-1,4)[0,:3]
    records=[]
    for shot in [v for v in views if v.startswith(k)]:
        tile=exr(shot)
        def sample(key):return tile[key][::6,::6,:3].reshape(-1,3)
        p=sample('Position');n=sample('Normal')
        value=(sample('Diffuse Direct')+sample('Diffuse Indirect'))@np.array([.2126,.7152,.0722])
        # Suppress the direct disc, which is tracked by PCSS in the browser.
        keep=(np.linalg.norm(n,axis=1)>.98)&(value>.004)&(n@az<-.02)&(p[:,2]>.07)
        local=np.zeros((keep.sum(),8),'f')
        local[:,:3]=p[keep]
        local[:,4:7]=n[keep]
        sites[shot]=value[keep]
        records.append(local)
    np.concatenate(records).tofile(reference/(bounce.geometry(k)+'.panels'))
for label,energy,door in [('matte',0,0),('ggx','ggx',0),('lined','ggx',1)]:
    group=stages if not door else ['19']
    env=dict(os.environ,PANEL_ENERGY=str(energy),PANEL_DOORS=str(door))
    subprocess.run(['node','viewer/exterior-bounce-geometry.mjs',reference,*[bounce.geometry(k)for k in group]],env=env,check=True)
    for legs in ([2,5] if not door else [5]):
        for key in group:
            geo=bounce.geometry(key)
            subprocess.run([reference/'sample',reference,geo,str(probes),key],check=True,
                            env=dict(env,PANEL_LEGS=str(legs),ATLAS_PRIMARY='1'))
            z=np.fromfile(reference/(key+'.panellight'),'<f').reshape(-1,4)
            L=z[:,:3]@np.array([.2126,.7152,.0722])
            i=0
            for shot in [v for v in views if v.startswith(key)]:
                ref=sites[shot]
                web=L[i:i+len(ref)]
                i+=len(ref)
                ok=(web>.001)
                web=web[ok];ref=ref[ok]
                print('TEST',label,legs,shot,len(web),'%0.3f -> %.3f  ratio %.3f  error %.3f'%(
                    ref.mean(),web.mean(),np.median(web/ref),np.mean(np.abs(web-ref))))
            assert i==len(z)
