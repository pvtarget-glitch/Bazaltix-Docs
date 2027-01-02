'use strict'
const $=id=>document.getElementById(id)
const labels={'doc.number':'Номер','doc.date':'Дата','company.name':'Исполнитель','company.phone':'Телефон исполнителя','company.details':'Реквизиты исполнителя','client.name':'Заказчик','client.phone':'Телефон клиента','client.details':'Реквизиты клиента','order.title':'Услуга или работа','order.number':'ID заказа','order.description':'Описание заказа','order.total':'Стоимость','order.stage':'Статус заказа','terms':'Условия','warranty':'Гарантия','notes':'Примечание'}
let token=sessionStorage.getItem('docs.session')||'',state,template,contactId=0,timer,offset=0
let generation=0, linked='',pending=null,source='',sourceForm='',sourceOffset=0
const inputs=new Map()
const make=(tag,text='')=>{const el=document.createElement(tag);el.textContent=text;return el}
function button(text,action){
  const b=make('button',text);b.type='button';b.onclick=action;return b
}
function notice(text){
  $('toast').textContent=text;$('toast').hidden=false
  clearTimeout(timer);timer=setTimeout(()=>$('toast').hidden=true,4500)
}
window.onunhandledrejection=e=>{notice(e.reason?.message||'Ошибка запроса');e.preventDefault()}
async function api(path,body,blob=false){
  const headers={'Content-Type':'application/json'}
  if(token)headers.Authorization='Bearer '+token
  const res=await fetch('/api/'+path,{method:body?'POST':'GET',headers,body:body?JSON.stringify(body):undefined})
  if(!res.ok){
    if(res.status===401&&token){location.reload();sessionStorage.removeItem('docs.session');token='';$('panel').hidden=true;$('login').hidden=false}
    const data=await res.json().catch(()=>({}))
    throw Error(({401:'Проверьте пароль или войдите снова',429:'Повторите через минуту',413:'Слишком большой файл'})[res.status]||data.detail||'Ошибка запроса')
  }
  return blob?res.blob():res.json()
}
function options(el,items,first){
  el.replaceChildren()
  if(first)el.add(new Option(first,''))
  for(const item of items)el.add(new Option(item.name||item.title,item.id))
}
function theme(light){
  document.documentElement.dataset.theme=light?'light':'dark'
  $('theme').textContent=light?'Тёмная тема':'Светлая тема'
  localStorage.setItem('docs.theme',document.documentElement.dataset.theme)
}
theme(localStorage.getItem('docs.theme')==='light')
$('theme').onclick=()=>theme(document.documentElement.dataset.theme!=='light')
$('logout').onclick=async()=>{
  try{await api('logout',{})}finally{sessionStorage.removeItem('docs.session');location.reload()}
}
$('login').onsubmit=async e=>{
  e.preventDefault()
  const password=$('pass').value
  $('pass').value=''
  token=(await api('login',{password})).token
  sessionStorage.setItem('docs.session',token)
  await load()
}
function tab(id){
  document.querySelectorAll('section').forEach(el=>el.hidden=el.id!==id)
  document.querySelectorAll('nav button').forEach(el=>el.classList.toggle('active',el.dataset.tab===id))
  if(id==='archive')archive(0)
  window.scrollTo(0,0)
}
document.querySelectorAll('nav button').forEach(el=>el.onclick=()=>tab(el.dataset.tab))
function entry(title,sub,buttons){
  const row=make('div'),info=make('div'),actions=make('div')
  row.className='line entry';actions.className='row'
  info.append(make('strong',title),make('small',sub));actions.append(...buttons);row.append(info,actions)
  return row
}
async function load(id){
  state=await api('v1/templates')
  $('version').textContent='v'+state.version
  $('panel').hidden=false;$('login').hidden=true
  options($('template'),state.templates)
  options($('templateId'),state.templates,'Новый шаблон')
  if(id)$('template').value=id
  choose()
  directory()
  const target=location.hash.match(/^#(document|template)=(\d+)$/)
  if(target?.[1]==='template'){
    history.replaceState(null,'','/')
    editTemplate(target[2]);tab('editor')
  }else tab(target?'archive':'make')
}
function choose(){
  clearArtwork()
  generation++;sourceForm=''
  template=state.templates.find(t=>t.id===Number($('template').value))
  $('fields').replaceChildren();inputs.clear()
  $('importer').replaceChildren();$('linked').hidden=true;linked=''
  for(const key of template.keys){
    if(['doc.number','doc.date'].includes(key))continue
    const label=make('label',labels[key]||key)
    const input=make(/details|description|notes|terms/.test(key)?'textarea':'input')
    input.required=true;input.maxLength=4000;input.placeholder=key
    input.oninput=preview
    label.append(input);inputs.set(key,input);$('fields').append(label)
  }
  $('client').value='';$('company').value=''
  editTemplate(template.id)
  preview()
}
$('template').onchange=choose
$('clear').onclick=choose
function preview(){
  const num=template.prefix+'-'+new Date().getFullYear()+'-…'
  const date=new Date().toLocaleDateString('ru-RU')
  $('num').textContent='№ '+num;$('date').textContent=date
  const target=$('preview')
  target.replaceChildren()
  function draw(node,text){
    let pos=0
    for(const m of text.matchAll(/{{\s*([a-zA-Z][a-zA-Z0-9._]*)\s*}}/g)){
      const key=m[1],v=key==='doc.number'?num:key==='doc.date'?date:inputs.get(key)?.value
      node.append(text.slice(pos,m.index),v||make('mark',labels[key]||key));pos=m.index+m[0].length
    }
    node.append(text.slice(pos))
  }
  const lines=template.body.split('\n'),heading=make('strong')
  draw(heading,lines.shift());target.append(heading);draw(target,lines.join('\n'))
}
function fill(values){
  let count=0
  for(const [key,value] of Object.entries(values)){
    if(inputs.has(key)&&value){inputs.get(key).value=value;count++}
  }
  preview()
  return count
}
function editContact(c={}){
  $('contact').reset();contactId=c.id||0
  $('contactTitle').textContent=contactId?'Редактирование':'Новая запись'
  for(const k of ['name','phone','details','category'])if(c[k])$(k).value=c[k]
}
function directory(){
  $('people').replaceChildren()
  for(const kind of ['company','client']){
    const items=state.contacts.filter(c=>c.category===kind)
    options($(kind),items,'Ввести вручную')
    $(kind).onchange=()=>{
      const c=items.find(r=>r.id===Number($(kind).value))
      for(const field of ['name','phone','details']){
        const input=inputs.get(kind+'.'+field)
        if(input)input.value=c?.[field]||''
      }
      preview()
    }
    for(const c of items)$('people').append(entry(c.name,(kind==='client'?'Заказчик':'Исполнитель')+' · '+c.phone,[button('Изменить',()=>editContact(c))]))
  }
  if(!state.contacts.length)$('people').append(make('p','Сохраните реквизиты для повторного заполнения.'))
}
$('newContact').onclick=()=>editContact()
$('contact').onsubmit=async e=>{
  e.preventDefault()
  const body={id:contactId}
  for(const k of ['name','category','phone','details'])body[k]=$(k).value
  await api('v1/contacts',body)
  state.contacts=(await api('v1/templates')).contacts
  editContact();directory();notice('Запись сохранена')
}
function editTemplate(id){
  $('templateForm').reset()
  const t=state.templates.find(r=>r.id===Number(id))
  $('templateId').value=t?.id||''
  $('title').value=t?.title||'';$('prefix').value=t?.prefix||'DOC'
  $('body').value=t?.body||'';$('body').readOnly=!!t?.word
}
$('templateId').onchange=()=>editTemplate($('templateId').value)
$('blank').onclick=$('newTemplate').onclick=()=>{editTemplate();tab('editor')}
for(const [k,v] of Object.entries(labels)){
  $('tokens').append(button('{{'+k+'}}',()=>{
    const area=$('body')
    if(area.readOnly)return notice('Измените документ в Word и загрузите новую версию')
    area.setRangeText('{{'+k+'}}',area.selectionStart,area.selectionEnd,'end');area.focus()
  }))
}
$('templateForm').onsubmit=async e=>{
  e.preventDefault()
  const id=Number($('templateId').value)
  const file=$('word').files[0]
  if(file?.size>3145728)return notice('Выберите DOCX до 3 МиБ')
  let upload=''
  if(file)upload=await new Promise((ok,fail)=>{
    const reader=new FileReader()
    reader.onload=()=>ok(reader.result.split(',')[1]);reader.onerror=fail;reader.readAsDataURL(file)
  })
  const result=await api('v1/templates',{id,rev:state.templates.find(t=>t.id===id)?.rev||0,
    title:$('title').value,prefix:$('prefix').value,body:$('body').value,upload})
  await load(result.id);notice('Шаблон сохранён')
}
function uuid(){
  const a=crypto.getRandomValues(new Uint8Array(16));a[6]=64|(a[6]&15);a[8]=128|(a[8]&63)
  return Array.from(a,(x,i)=>([4,6,8,10].includes(i)?'-':'')+x.toString(16).padStart(2,'0')).join('')
}
$('issue').onsubmit=async e=>{
  e.preventDefault()
  if($('create').disabled)return
  $('create').disabled=true
  try{
    const values=Object.fromEntries([...inputs].map(([k,input])=>[k,input.value]))
    const payload={template:template.id,rev:template.rev,values,images:await artwork()}
    const signature=JSON.stringify(payload)
    if(pending?.signature!==signature)pending={signature,id:uuid()}
    const row=await api('v1/documents',{...payload,request:pending.id})
    pending=null;clearArtwork();$('q').value='';tab('archive')
    notice('Документ '+row.number+' сохранён')
  }finally{$('create').disabled=false}
}
async function download(row,fmt){
  const blob=await api('v1/documents/'+row.id+'/'+fmt,null,true)
  saveFile(blob,row.number+'.'+fmt)
}
function saveFile(blob,name){
  const a=make('a')
  a.href=URL.createObjectURL(blob);a.download=name;a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),30000)
}
async function archive(n){
  const focus=location.hash.match(/^#document=(\d+)$/)?.[1]
  const result=await api('v1/documents?offset='+n+'&q='+encodeURIComponent($('q').value)+(focus?'&focus='+focus:''))
  if(focus)history.replaceState(null,'','/')
  n=result.offset
  offset=n;$('count').textContent=result.count;$('records').replaceChildren()
  for(const row of result.items){
    $('records').append(entry(row.number+' · '+row.title,[row.customer,new Date(row.created).toLocaleString('ru')].filter(Boolean).join(' · '),
      [...['pdf','docx'].map(ext=>button('↓ '+ext.toUpperCase(),()=>download(row,ext))),
       ...(state.converter?[button('↓ PDF · LibreOffice',async e=>{
         const b=e.currentTarget;b.disabled=true
         try{saveFile(await api('v1/convert/'+row.id,null,true),row.number+'-office.pdf')}
         finally{b.disabled=false}
       })]:[])]))
    if(focus===String(row.id)){
      const item=$('records').lastElementChild
      item.tabIndex=-1;item.focus();item.scrollIntoView({block:'center'})
    }
  }
  if(!result.items.length)$('records').append(make('p','Документы не найдены'))
  $('prev').hidden=n===0;$('next').hidden=n+30>=result.count
}
$('prev').onclick=()=>archive(offset-30)
$('next').onclick=()=>archive(offset+30)
$('new').onclick=()=>{choose();tab('make')}
$('filter').onsubmit=e=>{e.preventDefault();archive(0)}
const importer=$('importer')
function resetCustomer(clearExtra=false){
  $('client').value=''
  for(const [key,input] of inputs)if(/^(client|order)\./.test(key)||(clearExtra&&!key.startsWith('company.')))input.value=''
  linked='';$('linked').hidden=true
}
function connect(kind,order=''){
  const step=++generation
  linked='';$('linked').hidden=true
  source=kind
  importer.replaceChildren()
  const address=state.sources[kind]
  if(!address){importer.append(make('p','Укажите '+kind.toUpperCase()+'_URL или '+kind.toUpperCase()+'_NETWORK в .env Docs и перезапустите setup.sh.'));return}
  const login=make('form'),password=make('input'),email=make('input')
  login.append(make('strong',address))
  if(kind==='crm'){email.type='email';email.placeholder='Почта CRM';email.required=true;login.append(email)}
  password.type='password';password.required=true;password.placeholder='Пароль '+kind;password.autocomplete='off'
  login.append(password,make('button',order?'Получить заказ':'Подключиться'))
  login.onsubmit=async e=>{
    e.preventDefault()
    const value=password.value;password.value=''
    await api('connect',{source:kind,email:email.value,password:value})
    if(step!==generation||!login.isConnected)return
    if(order)return loadOrder(order,true)
    const list=await api('source/'+kind)
    if(source!==kind||!login.isConnected)return
    const pick=make('select'),results=make('div')
    options(pick,list,kind==='crm'?'Выберите заказ':'Выберите форму')
    importer.replaceChildren(pick,results)
    pick.onchange=()=>{
      generation++;sourceForm='';results.replaceChildren()
      if(!pick.value)return
      if(kind==='crm')loadOrder(pick.value)
      else {sourceForm=pick.value;responses(results,0)}
    }
  }
  importer.append(login)
}
async function loadOrder(id,related=false){
  const step=++generation
  const values=await api('source/crm?item='+id)
  if(source!=='crm'||step!==generation)return
  resetCustomer(!related)
  if(importer.querySelector('form'))importer.replaceChildren()
  importer.querySelector('p')?.remove()
  const count=fill(values)
  importer.append(make('p','Загружено полей из заказа · '+count+'. Проверьте сумму и реквизиты.'))
}
async function responses(box,n){
  linked='';$('linked').hidden=true
  const id=sourceForm
  const [list,saved]=await Promise.all([api('source/forms?item='+id+'&offset='+n),
    api('v1/mapping?template='+template.id+'&form='+encodeURIComponent(id))])
  if(sourceForm!==id||!box.isConnected)return
  sourceOffset=n;box.replaceChildren()
  const pick=make('select'),mapping=make('div')
  options(pick,list.items.map((row,i)=>({id:i+1,name:new Date(row.name).toLocaleString('ru')+' · '+(row.fields[0]?.value||'').slice(0,35)})),'Выберите ответ')
  box.append(pick,mapping)
  if(n)box.append(button('← Назад',()=>responses(box,sourceOffset-50)))
  if(list.more)box.append(button('Дальше →',()=>responses(box,sourceOffset+50)))
  pick.onchange=()=>{
    linked='';$('linked').hidden=true;mapping.replaceChildren()
    const row=list.items[Number(pick.value)-1]
    if(!row)return
    const selects=[]
    for(const f of row.fields){
      if(!f.value)continue
      const label=make('label',f.label+' · '+f.value.slice(0,50))
      const select=make('select')
      options(select,[...inputs.keys()].map(k=>({id:k,name:labels[k]||k})),'Пропустить')
      const target=/телефон|phone/i.test(f.label)?'client.phone':/имя|фио|name/i.test(f.label)?'client.name':f.key
      if(Object.hasOwn(saved,f.key))select.value=inputs.has(saved[f.key])?saved[f.key]:''
      else if(inputs.has(target))select.value=target
      label.append(select);mapping.append(label);selects.push([select,f])
    }
    const remember=make('input');remember.type='checkbox'
    const choice=make('label','Запомнить для этой формы и шаблона')
    choice.className='row';choice.prepend(remember)
    mapping.append(choice,button('Подставить ответы',async()=>{
      const snapshot=++generation
      const values=Object.fromEntries(selects.filter(([el])=>el.value).map(([el,f])=>[el.value,f.value]))
      if(!Object.keys(values).length)return notice('Выберите поля для импорта')
      if(Object.keys(values).length!==selects.filter(([el])=>el.value).length)return notice('Выберите разные поля шаблона')
      if(remember.checked){
        const fields=Object.fromEntries(selects.map(([el,f])=>[f.key,el.value]))
        await api('v1/mapping',{form:id,template:template.id,rev:template.rev,fields:{...saved,...fields}})
        Object.assign(saved,fields)
      }
      if(snapshot!==generation||!choice.isConnected)return
      resetCustomer(true)
      const count=fill(values)
      linked=row.order;$('linked').hidden=!linked
      notice('Заполнено полей · '+count)
    }))
  }
}
$('loadOrder').onclick=()=>connect('crm',linked)
$('fromCRM').onclick=()=>connect('crm')
$('fromForms').onclick=()=>connect('forms')
const originOrder=location.hash.match(/^#order=([a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})$/i)?.[1]
if(originOrder){
  $('crmLink').hidden=false
  $('crmId').textContent=originOrder
  $('linkedImport').onclick=()=>{$('sourcePanel').open=true;connect('crm',originOrder)}
}

let batch=null, revision=0
function resetBatch(){
  revision++;batch=null;$('issueBatch').hidden=true;$('batchReview').replaceChildren()
}
function clearArtwork(){
  resetBatch()
  $('sheet').value=''
  for(const picker of $('pictures').querySelectorAll('input')){
    picker.value=''
    picker.nextElementSibling.removeAttribute('src')
  }
}
$('clearArt').onclick=clearArtwork
$('sheet').onchange=resetBatch
for(const [key,name] of Object.entries({logo:'Логотип',signature:'Подпись',stamp:'Печать'})){
  const label=make('label',name),picker=make('input'),img=make('img')
  picker.type='file';picker.accept='image/png,image/jpeg';picker.id=key
  picker.onchange=()=>{
    resetBatch();img.removeAttribute('src')
    const file=picker.files[0]
    if(!file)return
    if(file.size>786432){picker.value='';return notice('Максимальный размер 768 КиБ')}
    const url=URL.createObjectURL(file)
    img.onload=img.onerror=()=>URL.revokeObjectURL(url)
    img.src=url
  }
  label.append(picker,img);$('pictures').append(label)
}
function encode(file){
  return new Promise((ok,fail)=>{
    const reader=new FileReader()
    reader.onload=()=>ok(reader.result.split(',')[1]);reader.onerror=fail;reader.readAsDataURL(file)
  })
}
async function artwork(){
  const images={}
  for(const key of ['logo','signature','stamp']){
    const file=$(key).files[0]
    if(file)images[key]=await encode(file)
  }
  return images
}
$('sample').onclick=async()=>{
  saveFile(await api('v1/sample?template='+template.id+'&rev='+template.rev,null,true),'Docs.xlsx')
}
$('checkSheet').onclick=async()=>{
  resetBatch()
  const file=$('sheet').files[0],step=revision
  if(!file||file.size>2000000)return notice('Выберите XLSX до 2 МБ')
  const payload={template:template.id,rev:template.rev,request:uuid(),upload:await encode(file),images:await artwork()}
  const info=await api('v1/batch',payload)
  if(step!==revision)return
  batch=payload
  const review=$('batchReview')
  review.append(make('p','Строк проверено · '+info.count+' / 50'))
  for(const [label,row] of [['Первая строка',info.first],['Последняя строка',info.last]]){
    review.append(make('strong',label))
    for(const [k,v] of Object.entries(row))review.append(make('p',(labels[k]||k)+' · '+v))
    if(info.count===1)break
  }
  $('issueBatch').hidden=false
  $('issueBatch').textContent='Выпустить и скачать ZIP · '+info.count
}
$('issueBatch').onclick=async()=>{
  if(!batch)return
  $('issueBatch').disabled=true
  try{
    const blob=await api('v1/batch',{...batch,confirm:true},true)
    saveFile(blob,'Bazaltix-Docs.zip')
    clearArtwork();$('q').value='';tab('archive');notice('Документы сохранены в архиве')
  }finally{$('issueBatch').disabled=false}
}
if(token)load()
else $('login').hidden=false
