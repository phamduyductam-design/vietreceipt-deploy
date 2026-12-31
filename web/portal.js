const localVersion=({'http://127.0.0.1:4175':'8.7','http://127.0.0.1:4176':'8.8'})[location.origin]
const $=s=>document.querySelector(s), fmt=n=>Number(n).toLocaleString('vi-VN'), money=n=>n==null||n===''?'—':fmt(n)+' ₫', esc=x=>String(x??'').replace(/[&<>"']/g,c=>`&#${c.charCodeAt(0)};`)
function icon(n){return `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round">${icons[n].map(([t,a])=>`<${t} ${Object.entries(a).map(([k,v])=>`${k}="${v}"`).join(' ')}/>`).join('')}</svg>`}
const nav=['Tổng quan','Nhận diện','Hóa đơn','Cửa hàng','Báo cáo','Cần kiểm tra'], ic=['LayoutDashboard','ScanLine','ReceiptText','Store','ChartColumn','FileWarning']
const groups=['Mua sắm','Ăn uống','Văn phòng','Sức khỏe','Di chuyển','Khác'],colors=['#0aad8c','#4286ef','#faac42','#9067dd','#ec748d','#92a5b4']
const shops=['WinMart','Highlands Coffee','Nhà thuốc Long Châu','Fahasa','Grab','GO!','Phúc Long','An Khang','Xanh SM','Bách Hóa Xanh','Co.opmart','FamilyMart','Guitar Cafe','Văn phòng phẩm An Bình','Nhà sách Kim Đồng']
const sample=Array.from({length:133},(_,i)=>{
 const j=i<15?i:(i*7+Math.floor(i/8))%15,total=[486000,135000,399000,236500,85800][i]||48000+((i*3317)%302)*1000
 return {id:'m'+i,name:shops[j],tax:'01000000'+String(j+1).padStart(2,'0'),group:i>14&&i%19===0?'Khác':groups[[0,1,3,2,4,0,1,3,4,0,0,0,1,2,2][j]],number:'HD'+(1120-i),date:'2026-12-'+String(26-Math.floor(26*Math.pow(i/133,1.32))).padStart(2,'0'),total,vat:Math.round(total*8/108),approved:i%15!==2,items:[]}
})
sample.push(...sample.slice(0,89).map((r,i)=>({...r,id:'prev'+i,date:r.date.replace('2026-12','2026-11'),number:'T11-'+i})))
const today=()=>new Date(Date.now()-new Date().getTimezoneOffset()*60000).toISOString().slice(0,10)
let demo=localStorage.vrMode!=='real'&&!localVersion,page=localVersion?1:0,period=demo?'2026-12':today().slice(0,7),filter='',group='',store='',tab=0,pn=0,report=0,sort=0,token='',api='',current=null,queue=[],pos=0,zoom=1,busy=false,notice='',timer,weekly=false
const storage=()=>demo?'vrDemo1':'vrReal1',load=()=>JSON.parse(localStorage.getItem(storage())||'null')??(demo?sample:[])
let data=load()
const sum=(rows,k)=>rows.reduce((a,r)=>a+(Number(r[k])||0),0),approved=rows=>rows.filter(r=>r.approved),month=()=>data.filter(r=>r.date?.startsWith(period)),uid=r=>(r.tax?.trim()||r.name.trim().toLowerCase()||r.id)+'|'+(r.address||'').toLowerCase().trim()
const button=(a,t,i='',cls='')=>`<button class="${cls}" data-act="${a}" title="${esc(t)}">${i?icon(i):''}<span>${esc(t)}</span></button>`
const options=(arr,v)=>arr.map(t=>`<option ${t===v?'selected':''}>${esc(t)}</option>`).join('')
const empty='<p class="empty">Chưa có hóa đơn phù hợp.</p>'
function toast(s){clearTimeout(timer);$('output').hidden=false;$('output').textContent=s;timer=setTimeout(()=>$('output').hidden=true,4000)}
function go(p){page=p;filter=group=store='';tab=pn=report=0;document.body.classList.remove('mobile');render();scrollTo(0,0)}
function render(){
 let rows=month(),pending=rows.length-approved(rows).length
 $('aside').innerHTML=`<strong><img src="mark.svg" alt=""><span>VietReceipt</span></strong>${button('add','Thêm hóa đơn','Plus','add')}${nav.map((n,i)=>(i===5?'<hr>':'')+button('go'+i,n,ic[i],page===i?'active':'').replace('</button>',i===5?`<em>${pending}</em></button>`:'</button>')).join('')}<div class="scape"><svg viewBox="0 0 300 185"><circle cx="205" cy="68" r="41" fill="#548f82"/><path fill="#205851" d="M0 73Q40 52 122 93T300 46V185H0Z"/><path fill="#0e3736" d="M0 93Q58 71 100 120Q172 148 300 77V134H0Z"/><g fill="#082c2c"><path d="M93 132v-32h110v32h-15v-14a8 8 0 0 0-16 0v14h-16v-14a8 8 0 0 0-16 0v14h-16v-14a8 8 0 0 0-16 0v14zM77 88Q148 112 219 88L201 104H95ZM104 92V72h88v20h-12V81h-12v11h-14V81h-12v11h-14V81h-12v11ZM87 62Q148 85 209 62L190 78H106ZM121 66V49h54v17h-12V56h-9v10h-12V56h-9v10ZM105 40Q148 62 191 40L175 54H121Z"/></g><path stroke="#569689" d="M10 146h40m45 8h65m42-11h43m-60 20h53m-190 7h36"/></svg></div>${button('help','Hướng dẫn','CircleHelp')}${button('collapse','Thu gọn','PanelLeftClose')}`
 $('header').innerHTML=`${button('menu','Menu','Menu','mobileOnly')}<label class="search">${icon('Search')}<input id="quick" placeholder="Tìm hóa đơn, cửa hàng…" aria-label="Tìm hóa đơn"><kbd>Ctrl K</kbd></label><div class="spacer"></div>${button('mode',demo?'Dữ liệu mẫu':'Máy này','','mode')}${button('go5','Thông báo','Bell','tiny')}<strong class="avatar">${demo?'MA':'VR'}</strong><div class="user">${demo?'Minh Anh':'VietReceipt'}<small>${demo?'Kế toán':'Lưu cục bộ'}</small></div>`
 $('main').innerHTML=`<div class="title"><h1>${['Tổng quan','Nhận diện hóa đơn','Quản lý hóa đơn','Cửa hàng','Báo cáo','Cần kiểm tra'][page]}</h1>${page===1?button('manual','Nhập thủ công','PenLine')+button('upload','Tải ảnh lên','Upload','primary')+'<input id="files" type="file" accept="image/png,image/jpeg" multiple hidden>':`<input type="month" id="period" aria-label="Tháng" value="${period}">${button('export','Xuất Excel','Download','primary')}`}</div><div id="view"></div>`
 view()
}
function view(){
 let rows=month()
 $('#view').innerHTML=page===0?dashboard(rows):page===1?editor():page===4?reports(rows):listing(rows)
 if(page===1){check();boxes();$('#view').inert=busy}
}
function badge(r){let j=shops.indexOf(r.name),c=['#c91f39','#903a29','#1864bf','#e3334e','#039953','#d62c52','#126954'][j]||colors[Math.abs(j)%6];return `<b class="badge" style="background:${c}">${esc(r.name?.[0]||'?')}</b><b>${esc(r.name||'Chưa rõ tên')}</b>`}
function table(head,body){return `<div class="scroll"><table><thead><tr>${head.split('|').map(x=>`<th>${x}</th>`).join('')}</tr></thead><tbody>${body}</tbody></table></div>${body?'':empty}`}
function invoices(rows,short=false){return table('Cửa hàng|Mã hóa đơn|Ngày lập|'+(short?'':'Nhóm chi|')+'Tổng tiền|Trạng thái|',rows.map(r=>`<tr data-act="edit:${r.id}"><td>${badge(r)}</td><td>${esc(r.number)}</td><td>${esc(r.date.split('-').reverse().join('/'))}</td>${short?'':`<td>${esc(r.group)}</td>`}<td><b>${money(r.total)}</b></td><td><span class="pill ${r.approved?'':'warn'}">● ${r.approved?'Đã xác nhận':'Cần kiểm tra'}</span></td><td>${button('edit:'+r.id,'Xem chi tiết','Ellipsis','tiny')}</td></tr>`).join(''))}
function breakdown(rows,key){
 let map=new Map()
 for(let r of rows){let k=key(r);if(!map.has(k))map.set(k,[]);map.get(k).push(r)}
 return [...map].map(([k,list])=>{let a=approved(list);return {k,list,n:a.length,total:sum(a,'total'),vat:sum(a,'vat')}}).sort((a,b)=>b.total-a.total)
}
function metrics(rows,summary=false){
 const a=approved(rows),total=sum(a,'total'),vat=sum(a,'vat')
 const values=summary?[money(total),money(total-vat),money(vat),a.length+' / '+rows.length]:[money(total),rows.length,money(vat),rows.length-a.length]
 return `<div class="metrics">${values.map((v,i)=>`<section><div style="--c:${colors[[0,1,3,2][i]]}">${icon(['Wallet','ReceiptText','BadgePercent','Clock'][i])}${['Tổng chi tiêu',summary?'Trước thuế':'Tổng hóa đơn','Thuế GTGT',summary?'Hóa đơn đã duyệt':'Cần kiểm tra'][i]}</div><strong>${v}</strong>${summary?'':trend(rows,i)}</section>`).join('')}</div>`
}
function dot(i){return `<i style="background:${colors[i%6]}"></i>`}
function dashboard(rows){
 let a=approved(rows),total=sum(a,'total'),start=0,parts=breakdown(a,r=>r.group),ranges=parts.map(({total:v},i)=>{let end=start+100*v/(total||1),s=`${colors[i%6]} ${start}% ${end}%`;start=end;return s})
 let days=new Date(+period.slice(0,4),+period.slice(5),0).getDate(),bins=Array.from({length:weekly?Math.ceil(days/7):days},(_,i)=>rows.filter(r=>Math.floor((+r.date.slice(-2)-1)/(weekly?7:1))===i)),vals=bins.map(b=>sum(approved(b),'total')),max=Math.max(1,...vals),n=Math.max(1,...bins.map(b=>b.length)),dx=600/bins.length
 let pts=bins.map((b,i)=>[50+(i+.5)*dx,210-185*b.length/n])
 return metrics(rows)+`<div class="charts"><section><div class="row"><h2>Chi tiêu và số hóa đơn</h2>${button('frequency',weekly?'Theo tuần':'Theo ngày','ChevronDown')}</div><small>${dot(0)} Chi tiêu (triệu đồng)　${dot(2)} Số hóa đơn</small><svg class="plot" viewBox="0 0 685 246">${[0,1,2,3,4].map(j=>`<path d="M50 ${210-j*46.25}h600" stroke="#dde4ea" stroke-dasharray="4 5"/><text x="42" y="${214-j*46.25}">${fmt(+(max*j/4e6).toFixed(2))}</text><text x="680" y="${214-j*46.25}">${fmt(n*j/4)}</text>`).join('')}${vals.map((v,i)=>`<rect x="${pts[i][0]-.3*dx}" y="${210-185*v/max}" width="${.6*dx}" height="${185*v/max}" rx="3" fill="${colors[0]}"><title>${money(v)} · ${bins[i].length} hóa đơn</title></rect>${weekly||i%2===0?`<text x="${pts[i][0]+6}" y="237">${String(i+1).padStart(2,'0')}</text>`:''}`).join('')}<polyline points="${pts.join(' ')}" stroke="#f2963f" stroke-width="2" fill="none"/>${pts.map(([x,y])=>`<circle cx="${x}" cy="${y}" r="3" fill="white" stroke="#f2963f" stroke-width="2"/>`).join('')}</svg></section><section><h2>Chi tiêu theo nhóm</h2><div class="split"><div class="ring" style="background:${total?`conic-gradient(${ranges})`:'#eef3f5'}"><div><strong>${parts.length}</strong><small>Nhóm chi</small></div></div><div>${parts.map(({k,total:v},i)=>`<p>${dot(i)}${esc(k)} <b>${fmt(+(100*v/(total||1)).toFixed(1))}%</b></p>`).join('')}</div></div></section></div><section><div class="row pad"><h2>Hóa đơn gần đây</h2>${button('go2','Xem tất cả','ArrowRight','link')}</div>${invoices(rows.slice(0,5),true)}</section>`
}
function listing(rows){
 const stores=page===3
 return `<section>${stores?'<h2 class="pad">Danh sách cửa hàng</h2>':page===5?'':`<div class="tabs">${['Tất cả','Đã xác nhận','Cần kiểm tra'].map((x,i)=>button('tab'+i,x+'  '+[rows.length,approved(rows).length,rows.length-approved(rows).length][i],'',tab===i?'on':'')).join('')}</div>`}<div class="row pad tools"><label class="search">${icon('Search')}<input id="query" placeholder="Tìm cửa hàng, mã hóa đơn, MST…" value="${esc(filter)}"></label><div class="spacer"></div>${stores?`<select id="order">${options(['Chi tiêu cao nhất','Nhiều hóa đơn nhất'],sort?'Nhiều hóa đơn nhất':'Chi tiêu cao nhất')}</select>`:`<select id="store"><option value="">Tất cả cửa hàng</option>${breakdown(rows,uid).map(({k,list})=>`<option value="${esc(k)}" ${store===k?"selected":""}>${esc(list[0].name)} ${esc(list[0].address)}</option>`).join("")}</select>`}<select id="group"><option value="">Nhóm chi</option>${options(groups,group)}</select></div><div id="list">${listBody()}</div></section>`
}
function filtered(){
 return month().filter(r=>(!store||uid(r)===store)&&(!group||r.group===group)&&[r.name,r.number,r.tax,r.address].join(' ').toLowerCase().includes(filter.trim().toLowerCase())&&(page===5?!r.approved:!tab||r.approved===(tab===1)))
}
function listBody(){
 const rows=filtered(),items=page===3?breakdown(rows,uid):rows
 if(page===3&&sort)items.sort((a,b)=>b.list.length-a.list.length)
 const part=items.slice(pn*10,pn*10+10)
 const body=page!==3?invoices(part):table('Cửa hàng|Mã số thuế|Nhóm chi|Số hóa đơn|Chờ duyệt|Chi tiêu đã xác nhận|',part.map(({list,n,total})=>{
 let r=list[0]
 return `<tr data-act="shop:${r.id}"><td>${badge(r)}<small>${esc(r.address)}</small></td><td>${esc(r.tax||'—')}</td><td>${esc(r.group)}</td><td>${list.length}</td><td>${list.length-n||'—'}</td><td><b>${money(total)}</b><progress value="${total}" max="${Math.max(1,...items.map(x=>x.total))}"></progress></td><td>${button('shop:'+r.id,'Chi tiết','ChevronRight','tiny')}</td></tr>`}).join(''))
 return body+`<div class="row pad">${items.length} ${page===3?'cửa hàng':'hóa đơn'}<div class="spacer"></div>${pn?button('prev','Trước','ChevronLeft','tiny'):''} ${pn+1} / ${Math.max(1,Math.ceil(items.length/10))} ${items.length>(pn+1)*10?button('next','Sau','ChevronRight','tiny'):''}</div>`
}
function slices(rows){return breakdown(rows,[r=>r.group,uid,r=>r.date,r=>r.rate!==''&&r.rate!=null?r.rate+'%':'Chưa rõ'][report]).map(s=>({...s,k:report===1?[s.list[0].name,s.list[0].address].filter(Boolean).join(' · '):s.k}))}
function reports(rows){
 let parts=slices(rows),total=sum(parts,'total'),vat=sum(parts,'vat'),pct=v=>+(100*v/(total||1)).toFixed(1)
 return metrics(rows,true)+`<section><div class="tabs">${['Theo nhóm chi','Theo cửa hàng','Theo thời gian','Theo thuế suất'].map((t,i)=>button('report'+i,t,'',i===report?'on':'')).join('')}</div><div class="pad">${parts.map(({k,total:v},i)=>`<div class="bar">${esc(k)}<progress style="--fill:${colors[i%6]}" value="${pct(v)}" max="100"></progress><b>${fmt(pct(v))}%</b></div>`).join('')}</div>${table(['Nhóm chi','Cửa hàng','Ngày lập','Thuế suất'][report]+'|Đã xác nhận|Cần kiểm tra|Trước thuế|Thuế GTGT|Tổng chi',parts.map(({k,n,list,total:t,vat:v},i)=>`<tr><td>${dot(i)}${esc(k)}</td><td>${n}</td><td>${list.length-n}</td><td>${money(t-v)}</td><td>${money(v)}</td><td><b>${money(t)}</b></td></tr>`).join('')+`<tr class="grand"><td>Tổng cộng</td><td>${approved(rows).length}</td><td>${rows.length-approved(rows).length}</td><td>${money(total-vat)}</td><td>${money(vat)}</td><td>${money(total)}</td></tr>`)}<div class="pad">Chỉ hóa đơn đã xác nhận được tính vào tổng chi và thuế GTGT.</div></section>`
}
const blank=()=>({id:crypto.randomUUID(),name:'',number:'',date:today(),items:[],group:'Khác',total:'',vat:'',approved:false})
function input(k,t,type='text',wide=false){return `<label class="${wide?'wide':''}">${t}<input type="${type}" data-field="${k}" value="${esc(current[k])}" ${type==='number'?'min="0" step="any"':''}></label>`}
function editor(){
 if(!current)current=demo?example():blank()
 const r=current
 return `<div class="editor"><section><div class="row pad">${icon('FileImage')}<b>${esc(r.file||'Ảnh hóa đơn')}</b><div class="spacer"></div>${button('minus','Thu nhỏ','Minus','tiny')}${button('plus','Phóng to','Plus','tiny')}</div><div class="paper">${r.src?`<div id="sheet" style="width:${zoom*100}%"><img id="photo" src="${r.src}" alt="Ảnh gốc"><svg id="boxes"></svg></div>`:`<div class="empty">${r.file?'Ảnh gốc chỉ có trong phiên tải lên.':r.id.startsWith('m')?'Dữ liệu mẫu không kèm ảnh gốc.':'Chọn tối đa 20 ảnh JPG hoặc PNG, mỗi ảnh tối đa 30 MiB.'}<p>${button('upload','Tải ảnh lên','Upload','primary')}</p></div>`}</div><div class="row pad">${dot(1)}Thông tin ${dot(0)}Hàng hóa ${dot(2)}Thanh toán <label><input type="checkbox" id="regions" checked> Hiện vùng</label></div></section><section><div class="row pad"><h2>Kết quả nhận diện</h2><span class="pill ${r.approved?'':'warn'}">${r.approved?'Đã xác nhận':'Cần kiểm tra'}</span></div><div class="pad">
 ${notice?`<p class="alert">${esc(notice)}</p>`:''}${r.warning?`<p class="alert">${esc(r.warning)}</p>`:''}
 ${localVersion&&!notice&&!r.warning?'<p class="alert">Header V'+localVersion+' trên máy · Tải ảnh để thử. Sản phẩm và thanh toán nhập thủ công.</p>':''}<h3>Thông tin hóa đơn</h3><div class="form">${input('name','Đơn vị bán','text',true)+input('tax','Mã số thuế')+input('number','Số hóa đơn')+input('date','Ngày lập','date')+input('address','Địa chỉ','text',true)+input('time','Giờ lập','time')+input('buyerTax','MST bên mua')}${input('buyer','Người mua')+input('cashier','Nhân viên')+input('phone','Điện thoại')+input('email','Email','email',true)+input('template','Mẫu số')}</div>
 <div class="row"><h3>Sản phẩm · ${r.items.length}</h3>${button('line','Thêm dòng','Plus','link')}</div>
 ${table('Tên sản phẩm|ĐVT|SL|Đơn giá|Thành tiền|',r.items.map((a,i)=>`<tr>${['product_name','unit','quantity','unit_price','amount'].map((k,j)=>`<td><input aria-label="${k}" class="item it${j}" data-line="${i}" data-key="${k}" type="${j>1?'number':'text'}" step="any" value="${esc(a[k])}"></td>`).join('')}<td>${button('remove'+i,'Xóa dòng','X','tiny')}</td></tr>`).join(''))}
 <h3>Thanh toán</h3>${r.paymentInfo?'<p>'+esc(r.paymentInfo)+'</p>':''}<div class="form">${input('rate','Thuế suất (%)','number')+input('vat','Thuế GTGT (₫)','number')+input('total','Tổng thanh toán (₫)','number')}</div><p class="grand pad" id="check"></p></div><div class="row pad actions">${queue.length>1?button('back','Ảnh trước','ChevronLeft','tiny')+(pos+1)+'/'+queue.length+button('forward','Ảnh sau','ChevronRight','tiny'):''}<div class="spacer"></div>${button('draft','Lưu nháp','Save')}${button('save','Xác nhận & lưu','Check','primary')}</div></section></div>`
}
function check(){
 if(!$('#check'))return
 const r=current,amt=sum(r.items,'amount'),has=r.items.length&&r.items.every(i=>i.amount!=null&&i.amount!=='')
 if(r.total==null||r.total===''){$('#check').textContent='Chưa có tổng thanh toán · Kiểm tra ảnh gốc hoặc nhập tay';return}
 $('#check').textContent='Tổng thanh toán  '+money(r.total)+(has&&r.total!==''&&r.vat!==''?(amt+Number(r.vat)+Number(r.adjust||0)===Number(r.total)?' · Khớp số tiền':' · Cần đối chiếu tiền hàng, thuế và phụ phí'):' · Chưa đủ dữ liệu đối chiếu')
}
function boxes(){
 let img=$('#photo');if(!img)return
 function draw(){
 let svg=$('#boxes');if(!svg||img!==$('#photo'))return
 svg.setAttribute('viewBox',`0 0 ${img.naturalWidth} ${img.naturalHeight}`)
 svg.innerHTML=(current.regions||[]).map(b=>`<polygon fill="none" stroke="${b.label==='header'?colors[1]:b.label==='footer'?colors[2]:colors[0]}" vector-effect="non-scaling-stroke" points="${(b.original_polygon||[]).map(([x,y])=>`${+x},${+y}`).join(' ')}"/>`).join('')
 }
 img.onload=draw;if(img.complete)draw()
}
async function upload(files){
 if(!files.length||busy)return
 for(const previous of queue)if(previous.src?.startsWith('blob:')&&!data.some(r=>r.src===previous.src))URL.revokeObjectURL(previous.src)
 busy=true;queue=files.map(f=>({...blank(),file:f.name,src:URL.createObjectURL(f),date:''}));pos=0;current=queue[0];zoom=1
 try{
 const cfg=location.protocol==='file:'?{}:await (await fetch('./config.json',{cache:'no-store'})).json()
 const local=cfg.localHeader===true&&cfg.api==='/local-header'&&localVersion
 const preview=!cfg.api&&cfg.previewHost&&location.host===cfg.previewHost&&location.protocol==='https:'
 api=preview?'/preview-ocr':cfg.api
 if(!api){notice='Chưa cấu hình OCR_API_URL. Có thể nhập thủ công hoặc chạy bản build đã kết nối API.';return}
 if(preview)token=''
 if(!local&&!token)token=await accessCode(preview)
 if(!local&&!token){notice='Chưa có mã truy cập. Chọn lại ảnh để nhận diện.';return}
 for(const [i,f] of files.entries()){
 notice=`Đang nhận diện ảnh ${i+1}/${files.length}…`;view()
 let body=new FormData();body.append('file',f)
 try{
 const res=await fetch(api+'/predict',{method:'POST',body:local?f:body,headers:local?{'X-Local-Header':'1'}:{Authorization:'Bearer '+token},signal:AbortSignal.timeout(240000),redirect:'error'})
 if(!res.ok){if(local&&res.status===422)throw Error('Không trích được Header. Thử ảnh rõ phần đầu hóa đơn.');if(res.status===401){token='';notice='Kiểm tra mã truy cập OCR. Chọn lại ảnh để thử lại.';break}throw Error('HTTP '+res.status)}
 const payload=await res.json(),x=payload.receipt??payload,h=x.header||{},t=x.footer||{}
 if(!x.header&&!x.items&&!x.footer)throw Error('Phản hồi không có dữ liệu hóa đơn.')
 const evidence=[['Tiền hàng',t.subtotal],['Khách trả',t.customer_paid??t.cash_paid],['Tiền thừa',t.change]].filter(([,v])=>Number.isFinite(v)).map(([label,v])=>label+' '+money(v))
 const missing=x.footer_status==='NO_FOOTER'||(x.warnings||[]).includes('NO_FOOTER_EVIDENCE')
 if(!local&&t.total_amount==null)evidence.push(missing&&!evidence.length?'Chưa xác định được vùng thanh toán. Thử ảnh rõ toàn bộ phần cuối hóa đơn.':'Chưa đọc được tổng thanh toán đáng tin cậy.')
 Object.assign(queue[i],{paymentInfo:evidence.join(' · '),name:h.seller_name||'',address:h.seller_address,tax:String(h.seller_tax_id??''),phone:h.phone||h.contact_phone,email:h.contact_email,buyer:h.buyer_name,buyerTax:h.buyer_tax_id,cashier:h.cashier_name,template:h.invoice_template_number,number:h.receipt_id||h.invoice_number,symbol:h.invoice_symbol,date:(h.date||h.invoice_date||'').slice(0,10),time:h.time,items:x.items||[],method:t.payment_method,total:t.total_amount??'',vat:t.vat??t.tax_amount??'',rate:t.tax_rate,adjust:(t.service_charge||0)-(t.discount||0),regions:x.regions,warning:[local?'Header V'+localVersion+' ·':'',x.status==='partial'&&!local?'Nhận diện chưa đầy đủ.':'',...(x.warnings||[]),...(x.validation?.warnings||[])].filter(Boolean).join(' ')})
 }catch(e){queue[i].warning='Chưa đọc được ảnh. '+e.message}
 }
 if(token||local)notice=''
 }catch{notice='Không đọc được cấu hình OCR. Có thể nhập thủ công.'}
 finally{busy=false;view()}
}
function switchMode(real){
 for(const r of [...queue,...data])if(r.src?.startsWith('blob:'))URL.revokeObjectURL(r.src)
 demo=!real;localStorage.vrMode=real?'real':'demo';data=load();period=demo?'2026-12':today().slice(0,7);current=null;queue=[];notice='';zoom=1;token=''}
function save(ok){
 const r=current
 if(ok&&[...document.querySelectorAll('.editor input')].some(el=>!el.reportValidity()))return
 if(!r.date||!r.date.match(/^\d{4}-\d{2}-\d{2}$/))return toast('Cần ngày lập để lưu theo tháng.')
 if(ok&&(!r.name.trim()||r.total===''||Number(r.total)<0||Number(r.vat)>Number(r.total)))return toast('Kiểm tra đơn vị bán, tổng tiền và thuế.')
 const copy={...r,approved:ok,total:Number(r.total),vat:r.vat===''?'':Number(r.vat)}
 if(!ok&&r.total==='')copy.total=''
 const next=[copy,...data.filter(x=>x.id!==r.id)].sort((a,b)=>b.date.localeCompare(a.date))
 try{localStorage.setItem(storage(),JSON.stringify(next,(k,v)=>['regions','src'].includes(k)?undefined:v))}catch{return toast('Không thể lưu. Kiểm tra dung lượng trình duyệt.')}
 data=next;r.approved=ok;period=r.date.slice(0,7);toast(ok?'Đã xác nhận và lưu':'Đã lưu nháp')
 const remaining=queue.findIndex(x=>!data.some(y=>y.id===x.id))
 if(remaining!==-1){pos=remaining;current=queue[pos];zoom=1;render()}else{queue=[];current=null;go(2)}
}
function exportSheet(){
 const rows=page===4?[['Phân nhóm','Đã xác nhận','Cần kiểm tra','Trước thuế','Thuế GTGT','Tổng chi'],...slices(month()).map(r=>[r.k,r.n,r.list.length-r.n,r.total-r.vat,r.vat,r.total])]:page===3?[['Cửa hàng','MST','Địa chỉ','Số hóa đơn','Đã duyệt','Chi tiêu đã xác nhận'],...breakdown(filtered(),uid).map(s=>[s.list[0].name,s.list[0].tax,s.list[0].address,s.list.length,s.n,s.total])]:[['Tên cửa hàng','MST','Địa chỉ','Số hóa đơn','Ký hiệu','Ngày','Nhóm chi','Thuế','Tổng tiền','Trạng thái'],...(page===0?month():filtered()).map(r=>[r.name,r.tax,r.address,r.number,r.symbol,r.date,r.group,r.vat,r.total,r.approved?'Đã xác nhận':'Cần kiểm tra'])]
 downloadWorkbook(rows,'VietReceipt-'+(demo?'mau-':'')+period).catch(()=>toast('Không thể xuất file Excel.'))
}
document.onclick=e=>{
 const a=e.target.closest('[data-act]')?.dataset.act;if(!a)return
 if(busy)return toast('Đang nhận diện, vui lòng chờ.')
 if(a.startsWith('go'))return go(+a.slice(2))
 if(a==='mode'){switchMode(demo);go(0)}
 if(a==='add'||a==='manual'||a==='upload'){
 if(a==='upload')return $('#files').click()
 if(demo)switchMode(true)
 current=blank();queue=[];pos=0;zoom=1;notice='';go(1)
 }
 if(a==='help'){$('dialog').innerHTML='<h2>Hướng dẫn</h2><p>Chọn Thêm hóa đơn để chuyển sang dữ liệu thật. Tải ảnh khi có API hoặc nhập thủ công. Đối chiếu và xác nhận trước khi tính vào báo cáo.</p><p>Dữ liệu lưu trong trình duyệt này. Ảnh chỉ hiển thị trong phiên làm việc. Dùng nút trên thanh tìm kiếm để chuyển chế độ.</p><p><a href="./classic.html">Mở giao diện nhận diện cũ</a></p>'+button('close','Đóng','','primary');$('dialog').showModal()}
 if(a==='close')$('dialog').close()
 if(a==='collapse'||a==='menu')document.body.classList.toggle(innerWidth<920?'mobile':'compact')
 if(a==='frequency'){weekly=!weekly;view()}
 if(a==='export')exportSheet()
 if(a.startsWith('tab')){tab=+a.slice(3);pn=0;view()}
 if(a.startsWith('report')){report=+a.slice(6);view()}
 if(a==='prev'||a==='next'){pn+=a==='prev'?-1:1;view()}
 if(a.startsWith('shop:')){go(2);store=uid(data.find(r=>r.id===a.slice(5)));view()}
 if(a.startsWith('edit:')){current=structuredClone(data.find(r=>r.id===a.slice(5)));queue=[];notice='';zoom=1;go(1)}
 if(a==='save'||a==='draft')save(a==='save')
 if(a==='line'){current.items.push({quantity:1});view()}
 if(a.startsWith('remove')){current.items.splice(+a.slice(6),1);view()}
 if(a==='plus'||a==='minus'){zoom=Math.max(.5,Math.min(3,zoom+(a==='plus'?.25:-.25)));if($('#sheet'))$('#sheet').style.width=zoom*100+'%'}
 if(a==='back'||a==='forward'){pos=Math.min(queue.length-1,Math.max(0,pos+(a==='back'?-1:1)));current=queue[pos];zoom=1;view()}
}
document.onchange=e=>{
 let x=e.target
 if(x.id==='period'&&x.value){period=x.value;pn=0;store='';render()}
 if(x.id==='files'&&x.files.length){
  const files=Array.from(x.files)
  x.value=''
  if(busy)return
  if(files.length>20||files.some(f=>!['image/jpeg','image/png'].includes(f.type)||!f.size||f.size>30*1024**2))
   return toast('Chọn tối đa 20 ảnh JPG hoặc PNG, mỗi ảnh tối đa 30 MiB.')
  if(demo)switchMode(true)
  current=blank();render();upload(files)
 }
 if(x.id==='regions'&&$('#boxes'))$('#boxes').style.display=x.checked?'':'none'
 if(x.id==='group'||x.id==='store'||x.id==='order'){if(x.id==='group')group=x.value;else if(x.id==='store')store=x.value;else sort=x.selectedIndex;pn=0;view()}
}
document.oninput=e=>{
 let x=e.target,k=x.dataset.field
 if(x.id==='query'){filter=x.value;pn=0;$('#list').innerHTML=listBody()}
 if(k){current[k]=x.value;check()}
 if(x.dataset.key){let i=current.items[x.dataset.line];i[x.dataset.key]=x.value
 if(['quantity','unit_price'].includes(x.dataset.key)&&i.unit_price!=null&&i.quantity!=null){i.amount=Number(i.quantity)*Number(i.unit_price)-Number(i.discount||0);x.closest('tr').querySelector('.it4').value=i.amount}
 check()}
}
document.onkeydown=e=>{
 if((e.ctrlKey||e.metaKey)&&e.key==='k'){e.preventDefault();$('#quick').focus()}
 if(e.target.id==='quick'&&e.key==='Enter'&&!busy){let q=e.target.value;go(2);filter=q;view()}
}
render()



function example(){
 const items=[['Giấy in A4 80gsm','Ram',2,65000],['Bút bi xanh 0.5mm','Cây',4,12500],['Sổ tay văn phòng A5','Quyển',1,45000]].map(([product_name,unit,quantity,unit_price])=>({product_name,unit,quantity,unit_price,amount:quantity*unit_price}))
 return {...blank(),name:'CÔNG TY TNHH VĂN PHÒNG PHẨM MẪU',tax:'0000000000',buyerTax:'0000000001',buyer:'CÔNG TY THỬ NGHIỆM VIETRECEIPT',address:'Số 12, đường Mẫu, Hà Nội',number:'00001234',symbol:'C26TVR',template:'1/001',date:'2026-12-26',group:'Văn phòng',file:'Hoa-don-GTGT.svg',src:'sample.svg',method:'Chuyển khoản',total:247500,vat:22500,rate:10,items,regions:[['header',192,460],['table',484,624],['footer',648,752]].map(([label,y,b])=>({label,original_polygon:[[38,y],[602,y],[602,b],[38,b]]}))}
}
function accessCode(preview){
 const d=$('dialog')
 d.innerHTML=`<form method="dialog"><h2>Kết nối OCR</h2><p>${preview?'Bản xem trước dùng OCR đang chạy trên Modal của nhóm. Ảnh sẽ được gửi qua Vercel. Kết quả có thể được lưu vào lịch sử chung. Chỉ chọn hóa đơn thử nghiệm được phép chia sẻ.':'Ảnh sẽ được gửi đến '+esc(api)+'.'} Mã truy cập chỉ giữ trong bộ nhớ của trang này.</p><label>Mã truy cập <input id="access" autofocus type="password" autocomplete="off" minlength="13" required></label><p class="row"><button type="button" value="cancel">Hủy</button><button class="primary" value="ok">Nhận diện</button></p></form>`
 d.querySelector('[value=cancel]').onclick=()=>d.close('cancel')
 d.returnValue=''
 d.showModal()
 return new Promise(resolve=>d.addEventListener('close',()=>{let code=d.returnValue==='ok'?$('#access').value.trim():'';d.replaceChildren();resolve(code)},{once:true}))
}

function trend(rows,i){
 const [year,m]=period.split('-').map(Number),prev=m===1?`${year-1}-12`:`${year}-${String(m-1).padStart(2,'0')}`
 const prior=data.filter(r=>r.date.startsWith(prev))
 function metric(rs){
 const a=approved(rs)
 return [sum(a,'total'),rs.length,sum(a,'vat'),rs.length-a.length][i]
 }
 const last=metric(prior),v=metric(rows),diff=last?100*(v-last)/last:null
 const values=Array.from({length:10},(_,j)=>metric(rows.filter(r=>Math.floor((Number(r.date.slice(-2))-1)*10/new Date(year,m,0).getDate())===j)))
 const max=Math.max(1,...values)
 const points=values.map((val,j)=>`${j*8},${25-22*val/max}`).join(' ')
 return `<footer><small>${diff==null?'Chưa có kỳ đối chiếu':`<b>${diff>=0?'↑':'↓'} ${fmt(+Math.abs(diff).toFixed(1))}%</b> so với T${m===1?12:m-1}`}</small><svg viewBox="0 0 72 28" style="color:${['#058b6c','#347ff5','#8954d5','#e6932c'][i]}"><polygon points="0,28 ${points} 72,28" fill="currentColor" opacity=".1"/><polyline points="${points}" stroke="currentColor" stroke-width="1.8" fill="none"/></svg></footer>`
}
