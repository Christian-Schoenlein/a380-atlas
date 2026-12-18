import {editor,roster} from './link.js'

// This is the only copy of a received pass outside the ticket UI. Keep it
// available for the ticket button while the visitor stays in that seat.
export function boarding(button,navigate){
  let pass,arrival
  function dismiss(){
    arrival?.controller.abort()
    arrival=null
  }
  function sync(view){
    const [page,id]=view.split('/')
    const atSeat=['sit','bed','seat','row','isolated','view'].includes(page)&&roster().has(id)
    if(pass?.seat!==id||(!atSeat&&page!=='pass')){
      dismiss()
      pass=null
    }
    button.hidden=!atSeat
    button.dataset.seat=atSeat?id:''
    button.toggleAttribute('data-issued',!!pass?.name&&id===pass.seat)
  }
  button.onclick=()=>navigate(editor(pass||{seat:button.dataset.seat}))
  function enter(view,incoming){
    dismiss()
    if(incoming)pass=incoming
    sync(view)
    if(!incoming?.name||!view.startsWith('sit/'))return
    const controller=new AbortController()
    const pending=arrival={controller,ready:false}
    controller.signal.onabort=()=>{if(arrival===pending)arrival=null}
    // A missing decoration must never keep someone out of the seat.
    import('./ticket.js').then(({welcome})=>{
      if(controller.signal.aborted)return
      pending.landed=welcome(incoming,controller)
      if(pending.ready)pending.landed()
    }).catch(()=>controller.abort())
  }
  return {enter,sync,dismiss,
    get draft(){return pass},
    painted(state){
      if(!arrival)return
      if(state==='error')return dismiss()
      if(!arrival.ready&&(state==='ready'||state==='limited')){
        arrival.ready=true
        arrival.landed?.()
      }
    }}
}
