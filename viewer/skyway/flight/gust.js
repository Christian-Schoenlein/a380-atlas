// A slow roll in the oncoming air and a shorter, faster response of the
// outer panels. Metres relative to the already loaded wing in airborne.py.
// The motion is illustrative. The two shapes and both engine stations use
// the same clock, so pausing or seeking never accumulates a position error.
export function gust(target,seconds,side,storm,cloud,shower){
  if(!side)return target.set(0,0,0)
  const t=seconds+side*.093
  const brisk=Math.min(1,storm+.39*cloud+.29*shower)
  const travel=.38+.39*Math.sin(.63*t-.27)+.23*Math.sin(1.13*t+1.52)
  const drive=.157+brisk*(.34+.272*travel)
  const long=.59*Math.sin(1.27*t+.43)+.34*Math.sin(.592*t-.81)+.24*Math.sin(2.24*t+.39)
  const short=.18*Math.sin(4.3*t-.23)+.105*Math.sin(5.82*t-1.6)+.072*Math.sin(7.13*t+.86)
  const ripple=Math.sin(9.39*t+1.01)+.36*Math.sin(11.38*t-.02)
  target.set(drive*(long+short*(.52+.64*brisk)),drive*(.029+.05*travel)*ripple,side)
}
