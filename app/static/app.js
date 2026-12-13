/* StockFlow: interfaz sin dependencias externas. Todas las operaciones pasan por la API. */
'use strict';
const state = {csrf:null,user:null,products:[],orders:[],view:'dashboard'};
const $ = selector => document.querySelector(selector);
const $$ = selector => Array.from(document.querySelectorAll(selector));
const esc = value => String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]));
const currency = value => new Intl.NumberFormat('es-CR',{style:'currency',currency:'CRC',maximumFractionDigits:2}).format(Number(value));
const prettyDate = value => value ? new Date(value).toLocaleString('es-CR',{dateStyle:'short',timeStyle:'short'}) : '';
const canStock = () => ['administrador','bodega'].includes(state.user?.role);
const canSales = () => ['administrador','ventas'].includes(state.user?.role);
const isAdmin = () => state.user?.role === 'administrador';
let toastTimer;

function notify(message, isError=false){
  const toast=$('#toast'); toast.textContent=message; toast.classList.toggle('error',isError);toast.classList.add('show');
  clearTimeout(toastTimer); toastTimer=setTimeout(()=>toast.classList.remove('show'),4800);
}
async function api(path, options={}){
  const headers = {...(options.headers || {})};
  if(options.body !== undefined){headers['Content-Type']='application/json';options.body=JSON.stringify(options.body);}
  if(!['GET','HEAD'].includes(options.method || 'GET')) headers['X-CSRF-Token']=state.csrf || '';
  const response=await fetch('/api'+path,{credentials:'same-origin',...options,headers});
  const result=await response.json().catch(()=>({}));
  if(!response.ok) throw new Error(result.error || `Error HTTP ${response.status}`);
  return result;
}
async function start(){
  try{
    const result=await api('/session');state.csrf=result.csrf_token;state.user=result.user;
    $('#login-view').hidden=Boolean(state.user);$('#app-view').hidden=!state.user;
    if(!state.user)return;
    $('#whoami').textContent=state.user.username;
    $('#userrole').textContent=state.user.role;
    $$('.admin-only').forEach(el=>el.hidden=!isAdmin());
    $$('.inventory-editor').forEach(el=>{if(el.id!=='product-form-panel' && el.id!=='adjust-panel')el.hidden=!canStock();});
    $$('.order-creator').forEach(el=>{if(el.id!=='order-form-panel')el.hidden=!canSales();});
    $('#date-now').textContent=new Date().toLocaleDateString('es-CR',{day:'numeric',month:'long',year:'numeric'});
    await refresh();
    openView(state.view);
  }catch(e){notify(e.message,true);}
}
async function refresh(){
  const [products,orders]=await Promise.all([api('/products'),api('/orders')]);
  state.products=products.products;state.orders=orders.orders;
  renderDashboard();renderProducts();renderOrders();
}
function openView(view){
  if(['movements','users'].includes(view) && !isAdmin())return;
  state.view=view;
  $$('.page').forEach(page=>page.hidden=page.id!==view);
  $$('.nav-btn').forEach(btn=>btn.classList.toggle('active',btn.dataset.view===view));
  const names={dashboard:'Resumen',products:'Productos',orders:'Pedidos',movements:'Movimientos',users:'Usuarios'};
  $('#breadcrumb').textContent=names[view] || '';
  if(view==='movements')loadMovements();
  if(view==='users')loadUsers();
  window.scrollTo({top:0,behavior:'instant'});
}
function statusPill(status){return `<span class="pill pill-${esc(status)}">${esc(status)}</span>`;}
function table(headers,rows,empty='Todavía no hay registros.'){
  if(!rows.length)return `<div class="empty">${esc(empty)}</div>`;
  return `<div class="table-wrap"><table><thead><tr>${headers.map(x=>`<th>${esc(x)}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table></div>`;
}
function renderDashboard(){
  const low=state.products.filter(p=>p.active&&p.stock<=5);
  const pending=state.orders.filter(o=>o.status==='pendiente');
  const confirmed=state.orders.filter(o=>o.status==='confirmado');
  const stats=[
    {label:'Productos registrados',value:state.products.length,icon:'▤',note:'En el catálogo central'},
    {label:'Unidades disponibles',value:state.products.reduce((n,p)=>n+p.stock,0),icon:'▦',note:'Suma de existencias'},
    {label:'Pedidos por atender',value:pending.length+confirmed.length,icon:'▣',note:'Pendientes y confirmados'},
    {label:'Existencias bajas',value:low.length,icon:'!',note:'Productos con 5 unidades o menos'},
  ];
  $('#summary-cards').innerHTML=stats.map(s=>`<article class="stat"><div class="stat-top"><span>${esc(s.label)}</span><span class="stat-icon">${esc(s.icon)}</span></div><div class="stat-value">${s.value.toLocaleString('es-CR')}</div><div class="stat-note">${esc(s.note)}</div></article>`).join('');
  $('#recent-orders').innerHTML=table(['Pedido','Estado','Total'],state.orders.slice(0,6).map(o=>`<tr><td><strong>#${o.id}</strong><span class="sub">${esc(prettyDate(o.created_at))}</span></td><td>${statusPill(o.status)}</td><td><strong>${esc(currency(o.total))}</strong></td></tr>`),'Sin pedidos todavía.');
  $('#low-stock').innerHTML=low.length?low.sort((a,b)=>a.stock-b.stock).slice(0,7).map(p=>`<div class="stacked-item"><div><strong>${esc(p.name)}</strong><small>${esc(p.sku)}</small></div><span class="qty">${p.stock} ud.</span></div>`).join(''):'<div class="empty">No hay productos con existencias bajas.</div>';
}
function renderProducts(){
  const q=$('#product-search').value.trim().toLowerCase();
  const rows=state.products.filter(p=>[p.name,p.sku].some(v=>v.toLowerCase().includes(q))).map(p=>`<tr>
    <td><strong>${esc(p.name)}</strong><span class="sub">${esc(p.category||'Sin categoría')}</span></td>
    <td><strong>${esc(p.sku)}</strong></td><td>${esc(currency(p.price))}</td>
    <td><span class="${p.stock<=5?'stock-low':'stock-ok'}">${p.stock} ud.</span></td>
    <td>${p.active?'Activo':'Inactivo'}</td>
    <td>${canStock()?`<button class="btn btn-small btn-outline" data-action="adjust" data-id="${p.id}">Ajustar</button>`:'<span class="muted">Consulta</span>'}</td>
  </tr>`);
  $('#products-table').innerHTML=table(['Producto','Código','Precio','Existencias','Estado','Acción'],rows,'No se encontraron productos.');
}
function lineOptions(){
  return state.products.filter(p=>p.active).map(p=>`<option value="${p.id}">${esc(p.sku)} · ${esc(p.name)} (${p.stock} ud.)</option>`).join('');
}
function addOrderLine(){
  if(!state.products.length){notify('Primero registrá productos.',true);return;}
  const div=document.createElement('div');div.className='order-line';
  div.innerHTML=`<label>Producto<select name="product_id" required>${lineOptions()}</select></label><label>Cantidad<input type="number" min="1" step="1" value="1" name="quantity" required></label><button class="btn btn-ghost" type="button" data-action="remove-line" aria-label="Quitar línea">×</button>`;
  $('#order-lines').appendChild(div);
}
function renderOrders(){
  const rows=state.orders.map(o=>{
    const detail=o.items.map(i=>`${esc(i.name)} × ${i.quantity}`).join(', ');
    const buttons=[];
    if(canSales()&&o.status==='pendiente')buttons.push(`<button class="btn btn-small btn-outline" data-action="confirm" data-id="${o.id}">Confirmar</button>`);
    if(canStock()&&o.status==='confirmado')buttons.push(`<button class="btn btn-small btn-outline" data-action="deliver" data-id="${o.id}">Entregar</button>`);
    if(canStock()&&['pendiente','confirmado'].includes(o.status))buttons.push(`<button class="btn btn-small btn-danger" data-action="cancel" data-id="${o.id}">Cancelar</button>`);
    return `<tr><td><strong>#${o.id}</strong><span class="sub">${esc(prettyDate(o.created_at))}</span></td><td><strong>${esc(o.creator)}</strong></td><td><strong>${detail}</strong></td><td>${statusPill(o.status)}</td><td><strong>${esc(currency(o.total))}</strong></td><td><div class="actions">${buttons.join('')||'<span class="muted">Sin acciones</span>'}</div></td></tr>`;
  });
  $('#orders-table').innerHTML=table(['Pedido','Creado por','Productos','Estado','Total','Acciones'],rows,'Todavía no hay pedidos.');
}
async function loadMovements(){
  try{
    const response=await api('/movements');
    const rows=response.movements.map(m=>`<tr><td><strong>${esc(m.sku)}</strong><span class="sub">${esc(m.name)}</span></td><td class="${m.delta>0?'delta-up':'delta-down'}">${m.delta>0?'+':''}${m.delta}</td><td>${esc(m.reason)}</td><td><strong>${esc(m.actor)}</strong></td><td>${m.order_id?'#'+m.order_id:'Ajuste manual'}</td><td>${esc(prettyDate(m.created_at))}</td></tr>`);
    $('#movements-table').innerHTML=table(['Producto','Variación','Motivo','Responsable','Pedido','Fecha'],rows,'Sin movimientos registrados.');
  }catch(e){notify(e.message,true);}
}
async function loadUsers(){
  try{
    const response=await api('/users');
    $('#users-table').innerHTML=table(['Usuario','Rol','Fecha'],response.users.map(u=>`<tr><td><strong>${esc(u.username)}</strong></td><td>${esc(u.role)}</td><td>${esc(prettyDate(u.created_at))}</td></tr>`));
  }catch(e){notify(e.message,true);}
}
async function perform(path,body=null,shouldRefresh=true){
  try{
    await api(path,{method:'POST',...(body===null?{}:{body})});
    notify('Operación completada correctamente.');
    if(shouldRefresh){await refresh();if(state.view==='movements')loadMovements();if(state.view==='users')loadUsers();}
    return true;
  }catch(e){notify(e.message,true);return false;}
}
$$('.nav-btn').forEach(btn=>btn.addEventListener('click',()=>openView(btn.dataset.view)));
$$('[data-go]').forEach(btn=>btn.addEventListener('click',()=>openView(btn.dataset.go)));
$('#product-search').addEventListener('input',renderProducts);
$('#login-form').addEventListener('submit',async e=>{
  e.preventDefault();const values=Object.fromEntries(new FormData(e.currentTarget));
  const ok=await perform('/auth/login',values,false);
  if(ok){e.currentTarget.reset();await start();}
});
$('#logout').addEventListener('click',async()=>{if(await perform('/auth/logout',null,false)){state.user=null;state.csrf=null;state.view='dashboard';await start();}});
$('#show-add-product').addEventListener('click',()=>{$('#product-form-panel').hidden=false;$('#adjust-panel').hidden=true;});
$('#cancel-product').addEventListener('click',()=>$('#product-form-panel').hidden=true);
$('#cancel-adjust').addEventListener('click',()=>$('#adjust-panel').hidden=true);
$('#product-form').addEventListener('submit',async e=>{
  e.preventDefault();const f=e.currentTarget,values=Object.fromEntries(new FormData(f));
  const done=await perform('/products',{...values,initial_stock:Number(values.initial_stock)});
  if(done){f.reset();$('#product-form-panel').hidden=true;}
});
$('#adjust-form').addEventListener('submit',async e=>{
  e.preventDefault();const values=Object.fromEntries(new FormData(e.currentTarget));
  const done=await perform(`/products/${Number(values.product_id)}/adjustments`,{delta:Number(values.delta),reason:values.reason});
  if(done){e.currentTarget.reset();$('#adjust-panel').hidden=true;}
});
$('#show-add-order').addEventListener('click',()=>{$('#order-form-panel').hidden=false;$('#order-lines').innerHTML='';addOrderLine();});
$('#add-order-line').addEventListener('click',addOrderLine);
$('#cancel-order').addEventListener('click',()=>$('#order-form-panel').hidden=true);
$('#order-form').addEventListener('submit',async e=>{
  e.preventDefault();const lines=$$('.order-line').map(div=>({product_id:Number(div.querySelector('[name="product_id"]').value),quantity:Number(div.querySelector('[name="quantity"]').value)}));
  if(!lines.length){notify('Agregá un producto al pedido.',true);return;}
  const done=await perform('/orders',{items:lines});
  if(done){e.currentTarget.reset();$('#order-form-panel').hidden=true;$('#order-lines').innerHTML='';}
});
$('#user-form').addEventListener('submit',async e=>{
  e.preventDefault();const f=e.currentTarget;
  if(await perform('/users',Object.fromEntries(new FormData(f))))f.reset();
});
document.addEventListener('click',async e=>{
  const btn=e.target.closest('[data-action]');if(!btn)return;
  const action=btn.dataset.action,id=Number(btn.dataset.id);
  if(action==='remove-line'){btn.closest('.order-line').remove();return;}
  if(action==='adjust'){
    const p=state.products.find(p=>p.id===id);if(!p)return;
    $('#adjust-title').textContent=`Ajustar existencias · ${p.name}`;
    $('#adjust-form [name="product_id"]').value=id;
    $('#adjust-panel').hidden=false;$('#product-form-panel').hidden=true;
    $('#adjust-panel').scrollIntoView({behavior:'smooth'});return;
  }
  if(action==='confirm'){
    if(confirm(`¿Confirmar pedido #${id}? Esta operación descontará el inventario.`))await perform(`/orders/${id}/confirm`);
  }else if(action==='cancel'){
    if(confirm(`¿Cancelar pedido #${id}? Si estaba confirmado, las unidades regresarán al inventario.`))await perform(`/orders/${id}/cancel`);
  }else if(action==='deliver'){
    if(confirm(`¿Marcar pedido #${id} como entregado?`))await perform(`/orders/${id}/deliver`);
  }
});
start();
