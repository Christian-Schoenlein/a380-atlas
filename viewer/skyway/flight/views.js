// Pane indices follow the two 101-position strips of the flight model.
export const wingSeat=66
export const panesPerSide=101
export const paneCount=2*panesPerSide
export const validPane=n=>Number.isInteger(n)&&n>=0&&n<paneCount
export const modes=['flight','window','cutaway','assembly']
export const airborne=view=>modes.includes(view)
export const still=()=>matchMedia('(prefers-reduced-motion: reduce)').matches
