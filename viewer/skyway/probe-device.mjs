// Add shader diagnostics to an isolated copy for Mobile Safari. The
// production exporter never uses this file or the resulting HTML.
import fs from 'node:fs/promises'
import path from 'node:path'
import {trace} from './pacing-trace.mjs'

const [source,dest,salt,options='{}']=process.argv.slice(2)
if(!source||!dest||!path.resolve(dest).includes('/qa/'))throw Error('Use an output under qa/')
const file=await fs.readFile(path.join(source,'model.html'),'utf8')
const opts=JSON.stringify(JSON.parse(options))
const instrument='<script>window.LIGHT_TUNE='+opts+';('+trace+')({salt:'+Number(salt)+',light:true})</script>'
await fs.writeFile(dest,file.replace('<head>','<head>'+instrument))
