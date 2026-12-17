import fs from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { validateBytes } from 'gltf-validator'
const project = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
for(const key of (process.argv.length > 2 ? process.argv.slice(2) : ['output/A380-841.glb', 'build/cuts.glb'])) {
  const name=path.basename(key)
  const data = await fs.readFile(path.resolve(project, key))
  const report = await validateBytes(data, { uri: name, maxIssues: 500, writeTimestamp: false })
  const {numErrors,numWarnings,numHints,numInfos,messages,truncated} = report.issues
  const byType={}
  for (const {code} of messages) byType[code]=(byType[code]||0)+1
  const filename=path.join(project,'qa',name+'.report.json')
  await fs.writeFile(filename,JSON.stringify(report,null,2))
  console.log(name,{numErrors,numWarnings,numHints,numInfos,truncated},byType,messages.slice(0,3))
  if(numErrors)process.exitCode=1
}
