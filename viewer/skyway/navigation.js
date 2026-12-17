// The directory is a place in browser history. The URL still describes
// the aircraft view beneath it, so sharing never shares an open dialog.
export const kinds={
  flight:new Set(['home','tour','flight','cutaway','assembly']),
  drawing:new Set(['scan','profile','front','plan','decks','seat','stations']),
  plate:new Set(['plate']),
  media:new Set(['gallery','films']),
  info:new Set(['about']),
  inspect:new Set(['model','part','row','isolated','sit','bed','rest','view','walk','motion','pano','compare','photo','find','controls'])
}
export function normalize(raw){
  const value=String(raw||'').replace(/^#+/,'').replace(/\/+$/,'')
  if(value.length>128||!/^[-a-zA-Z0-9._/,]*$/.test(value)||value.includes('..'))return 'home'
  if(/^\d\d-\d\d$/.test(value))return 'model/'+value
  if(/^atlas(\/|$)/.test(value))return value.replace(/^atlas/,'plate')
  const [chapter]=value.split('/')
  if(kinds.flight.has(chapter)||chapter==='about')return chapter
  for(const set of Object.values(kinds))if(set.has(chapter))return value
  return 'home'
}
export function group(view){
  const root=view.split('/')[0]
  return Object.keys(kinds).find(key=>kinds[key].has(root))||'flight'
}
export function book({update,directory}){
  let view=normalize(location.hash)
  let modal=false,rendered=view
  const url=v=>location.pathname+location.search+(v==='home'?'':'#'+v)
  const write=(mode,v,depth,menu='',parent='',wall)=>history[mode+'State']({sky:1,depth,menu,parent,wall},'',url(v))
  const depth=()=>history.state?.sky===1?history.state.depth:0
  if(history.state?.sky!==1)write('replace',view,0)
  function display(next,options){
    const old=rendered
    rendered=next
    if(!options.silent)update(next,old,options)
  }
  function openMenu(page='highlights'){
    if(!modal)write('push',view,depth()+1,page,view)
    modal=true
    directory(page)
  }
  function dismiss(){
    if(modal)history.back()
  }
  function to(dest,options={}){
    const value=normalize(dest)
    const previous=view
    if(modal&&previous===value&&!options.replay&&!options.retry)return dismiss()
    // Keep the exact shelf, including the selected search result. Commands
    // like Home and Replay are exits, not destinations within the collection.
    const retain=modal&&value!=='home'&&value!=='tour'&&!options.replace
    if(retain)history.replaceState({...history.state,shelf:options.shelf},'')
    view=value
    if(modal){directory(null);modal=false}
    const stored=history.state||{}
    const replace=options.replace||(!retain&&!!stored.menu)||previous===value
    write(replace?'replace':'push',view,depth()+(replace?0:1),'',
      retain?'directory':stored.menu?previous:replace?stored.parent:previous,options.wall)
    display(view,options)
  }
  function sync(hash,wall){
    if(modal)return
    const value=normalize(hash)
    if(group(view)==='media'&&value!==view){
      const [grid,detail]=view.split('/')
      // Entering an item from the grid is a page change. Stepping
      // through images or seeking within a film stays on that page.
      if(!detail&&value.startsWith(grid+'/')){
        history.replaceState({...history.state,wall},'')
        return to(value,{silent:true,wall})
      }
      if(value===grid&&history.state?.parent===grid&&depth()>0)return history.back()
      return to(value,{replace:true,silent:true,wall:history.state?.wall})
    }
    if(value!==view)to(value,{replace:true,silent:true})
  }
  function back(){
    if(modal)return dismiss()
    const [page,detail]=view.split('/')
    if((page==='gallery'||page==='films')&&detail&&!depth())
      return to(page,{replace:true})
    if(depth()>0)history.back()
    else to('home',{replace:true})
  }
  function pop(){
    const next=normalize(location.hash)
    const menu=history.state?.menu
    if(modal&&!menu)directory(null)
    modal=!!menu
    view=next
    // Do not download the previous aircraft or tear down its renderer just
    // to paint a backdrop. Wait for a choice or for the directory to close.
    if(menu)directory(menu,history.state.shelf)
    else if(rendered!==view)display(view,{history:true})
  }
  addEventListener('popstate',pop)
  addEventListener('hashchange',()=>{if(normalize(location.hash)!==view)pop()})
  return {
    begin(){
      if(history.state?.menu){
        modal=true
        rendered=null
        directory(history.state.menu,history.state.shelf)
      }else update(view,null,{initial:true})
    },openMenu,dismiss,to,sync,back,
    get view(){return view},get modal(){return modal},
    get link(){return new URL(url(view),location.href).href}
  }
}
