import json,sys,subprocess
for key in sys.argv[1:]:
    results=[]
    for mode in ('direct','packed'):
        row=json.loads(subprocess.check_output(['node','--expose-gc','scripts/skyway_transfer/bench.mjs',key,mode]))
        print(json.dumps(row),flush=True)
        results.append(row)
    assert results[0]['sha']==results[1]['sha']
