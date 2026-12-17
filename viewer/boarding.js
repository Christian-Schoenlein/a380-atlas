// The forward threshold exposes the stepped floor beams and a section
// of shell framing. These parts see the opening from within the aircraft.
export function boardingSurface(item){
  return item.path[0]==='19 • Open doors'||
    item.path[0]==='Forward electronics & radome'&&
    (/^EQ • flight floor crossmembers|^EQ (LH|RH) • (rolled frames|frame fasteners)/).test(item.name)
}
