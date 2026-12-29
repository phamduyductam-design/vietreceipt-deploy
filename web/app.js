const $ = id => document.getElementById(id);
const label = {
  seller_name: 'Cửa hàng', seller_address: 'Địa chỉ', seller_tax_id: 'Mã số thuế',
  phone: 'Điện thoại', receipt_id: 'Số hóa đơn', date: 'Ngày', time: 'Giờ', cashier_name: 'Thu ngân',
  total_quantity: 'Tổng số lượng', subtotal: 'Tiền hàng', pre_tax_amount: 'Tiền trước thuế', discount: 'Giảm giá',
  vat: 'Tiền thuế GTGT', service_charge: 'Phụ phí', total_amount: 'Tổng thanh toán',
  customer_paid: 'Khách đưa', change: 'Tiền thừa', payment_method: 'Hình thức',
  paid_amount: 'Đã trả', tax_rate: 'Thuế suất (%)', currency: 'Đơn vị tiền tệ'
};
const paymentMethod = {
  CASH:'Tiền mặt', CARD:'Thẻ', BANK_TRANSFER:'Chuyển khoản', E_WALLET:'Ví điện tử', QR:'Mã QR'
};
const footerNotice = {
  NO_FOOTER:'Không tìm thấy vùng thanh toán trong ảnh. Nếu ảnh bị cắt, hãy chụp lại toàn bộ hóa đơn.',
  NEEDS_REVIEW:'Thông tin thanh toán còn thiếu hoặc chưa nhất quán. Vui lòng đối chiếu với ảnh gốc.',
  UNAVAILABLE:'Bước đọc thông tin thanh toán chưa hoàn tất. Vui lòng thử lại.'
};
let selected = [];
let api, file, previewUrl, ready = false, busy = false;
const urls = [];
const display = value => value == null ? '—' :
  typeof value === 'number' ? value.toLocaleString('vi-VN', {maximumFractionDigits:6}) : String(value);
function el(tag, value, cls) {
  const node = document.createElement(tag);
  if (value !== undefined) node.textContent = display(value);
  if (cls) node.className = cls;
  return node;
}
function message(id, text) {
  $(id).textContent = text;
  $(id).hidden = !text;
}
function controls() {
  $('submit').disabled = !file || !ready || busy;
  for (const id of ['drop','clear','code','status']) $(id).disabled = busy;
  $('pending').hidden = !busy;
  $('empty').hidden = busy || !$('output').hidden;
}
async function check() {
  if (busy) return;
  ready = false;
  controls();
  $('status').disabled = true;
  $('status').classList.remove('ready');
  $('status').textContent = 'Đang kết nối…';
  try {
    const cfg = await fetch('./config.json', {cache:'no-store'}).then(r => r.json());
    api = cfg.api;
    $('privacy').hidden = !api || !new URL(api).hostname.endsWith('.modal.run');
    if (!api) {
      message('notice','Chưa cấu hình máy chủ OCR. Quản trị viên cần đặt OCR_API_URL trên Vercel và triển khai lại.');
      $('status').textContent = 'Chưa cấu hình';
      return;
    }
    const response = await fetch(api+'/health', {signal:AbortSignal.timeout(35000),cache:'no-store',redirect:'error'});
    if (!response.ok || !(await response.json()).ready) throw Error();
    ready = true;
    $('status').textContent = 'Đã kết nối';
    $('status').classList.add('ready');
    message('notice','');
  } catch {
    $('status').textContent = 'Thử kết nối lại';
    message('notice','Máy chủ OCR chưa sẵn sàng. Bấm “Thử kết nối lại” sau ít phút.');
  } finally {controls();}
}
function clearResults() {
  urls.splice(0).forEach(url => URL.revokeObjectURL(url));
  $('output').replaceChildren();
  $('output').hidden = true;
  $('duration').textContent = '';
  message('error','');
}
function select(next) {
  if (busy) return;
  clearResults();
  selected = Array.from(next || []);
  file = null;
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  $('file').value = '';
  if (selected.length) {
    if (selected.length > 20 || selected.some(f => !['image/jpeg','image/png'].includes(f.type) || !f.size || f.size>30*1024**2))
      message('error','Chọn tối đa 20 ảnh JPG hoặc PNG, mỗi ảnh tối đa 30 MiB.');
    else file = selected[0];
  }
  $('preview').hidden = $('clear').hidden = !file;
  $('prompt').hidden = !!file;
  message('filename',file ? (selected.length > 1 ? selected.length + ' ảnh · ' : '') + file.name + ' · Bấm ảnh để đổi' : '');
  if (file) $('preview').src = previewUrl = URL.createObjectURL(file);
  else $('preview').removeAttribute('src');
  controls();
}
$('status').onclick = check;
$('clear').onclick = () => select(null);
$('drop').onclick = () => $('file').click();
$('file').onchange = e => select(e.target.files);
$('preview').onerror = () => { select(null); message('error','Không mở được ảnh này. Hãy chọn ảnh khác.'); };
$('drop').ondragover = e => {e.preventDefault(); $('drop').classList.add('drag');};
$('drop').ondragleave = () => $('drop').classList.remove('drag');
$('drop').ondrop = e => {
  e.preventDefault();
  $('drop').classList.remove('drag');
  select(e.dataTransfer.files);
};

function table(rows, headers) {
  const wrap = el('div', undefined, 'scroll');
  const table = el('table');
  if (headers) {
    table.className = 'products';
    const head = table.createTHead().insertRow();
    headers.forEach(h => head.append(el('th',h)));
  }
  const body = table.createTBody();
  for (const values of rows) {
    const tr = body.insertRow();
    values.forEach(value => tr.append(el('td',value)));
  }
  wrap.append(table);
  return wrap;
}
function link(title, name, blob) {
  const a = el('a',title);
  a.download = name;
  a.href = URL.createObjectURL(blob);
  urls.push(a.href);
  return a;
}
async function markedImage(r, original) {
  const img = await createImageBitmap(original,{imageOrientation:'none'});
  const canvas = el('canvas');
  const scale = Math.min(1,2400/Math.max(img.width,img.height));
  canvas.width = Math.round(img.width*scale);
  canvas.height = Math.round(img.height*scale);
  const ctx = canvas.getContext('2d');
  ctx.scale(scale,scale);
  ctx.drawImage(img,0,0);
  img.close();
  for (const row of [...r.items,...r.regions]) {
    const points = row.original_polygon;
    if (!points?.length) continue;
    ctx.lineWidth = (row.label?4:1.5)/scale;
    ctx.strokeStyle = ({header:'#096dd5',table:'#08735d',footer:'#dd5000'})[row.label] || '#39ac84';
    ctx.beginPath();
    points.forEach(([x,y])=>ctx.lineTo(x,y));
    ctx.closePath();
    ctx.stroke();
    if (row.label) {
      ctx.fillStyle = ctx.strokeStyle;
      ctx.font = 'bold '+(18/scale)+'px sans-serif';
      ctx.fillText(row.label.toUpperCase(),points[0][0],Math.max(20/scale,points[0][1]-6/scale));
    }
  }
  return new Promise(resolve=>canvas.toBlob(resolve,'image/png'));
}
async function render({receipt:r,xlsx}, original) {
  const out = $('output');
  if (selected.length > 1) out.append(el('h3', original.name));
  const currency = r.footer.currency || 'VND';
  const total = r.footer.total_amount;
  const summary = el('div',undefined,'summary');
  summary.append(el('span','Tổng thanh toán'),el('b',total==null?'—':display(total)+' '+currency));
  out.append(summary);
  $('duration').textContent = display((r.total_time_ms/1000).toFixed(2))+' giây';
  if (r.status === 'partial') out.append(el('p',r.errors.length ?
    'Có lỗi ở bước '+r.errors.map(x=>x.module).join(', ')+'. Hãy kiểm tra kết quả.' :
    'Đã dùng nhận diện dự phòng. Vui lòng đối chiếu với ảnh gốc.','warning'));
  function fields(title,obj) {
    const entries = Object.entries(obj).filter(([key,value])=>label[key] && value!=null);
    out.append(el('h3',title),entries.length?table(entries.map(([k,v])=>[label[k],v])):el('p','Chưa đọc được thông tin.'));
  }
  fields('Thông tin hóa đơn',r.header);
  out.append(el('h3','Sản phẩm ('+r.items.length+')'));
  if (r.items.length) out.append(table(r.items.map(i=>[i.product_name,i.quantity,i.unit_price,i.discount,i.amount]),
    ['Tên sản phẩm','SL','Đơn giá','Giảm giá','Thành tiền']));
  else out.append(el('p','Chưa đọc được sản phẩm.'));
  fields('Thanh toán',{...r.footer,payment_method:paymentMethod[r.footer.payment_method] ?? r.footer.payment_method});
  if (footerNotice[r.footer_status]) out.append(el('p',footerNotice[r.footer_status],'warning'));
  const info = el('details');
  info.append(el('summary','Đối soát và thời gian xử lý'));
  for (const w of [...r.warnings,...r.validation.warnings]) info.append(el('p',w));
  info.append(table(Object.entries(r.timings_ms).map(([k,v])=>[k,display(v)+' ms'])));
  out.append(info);
  const downloads = el('div',undefined,'downloads');
  downloads.append(link('Tải JSON','receipt.json',new Blob([JSON.stringify(r,null,2)],{type:'application/json'})),
    link('Tải Excel','receipt.xlsx',new Blob([Uint8Array.from(atob(xlsx), c=>c.charCodeAt(0))],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'})));
  const png = await markedImage(r, original).catch(()=>null);
  if (png) downloads.append(link('Tải ảnh vùng','regions.png',png));
  out.append(downloads);
  out.hidden = false;
}
$('form').onsubmit = async e => {
  e.preventDefault();
  if (!ready || busy || !file) return;
  const token = $('code').value.trim();
  if (!/^[!-~]{13,}$/.test(token)) return message('error','Hãy kiểm tra lại mã truy cập.');
  busy = true;
  clearResults();
  controls();
  let seconds = 0, current = 0;
  $('timer').textContent = 'Đang gửi ảnh';
  const tick = setInterval(()=>{
    seconds++;
    const text = seconds >= 15 ? 'Lần đầu sau khi máy chủ nghỉ có thể lâu hơn. ' : '';
    $('timer').textContent = 'Ảnh '+current+'/'+selected.length+' · '+text+'Đã chờ '+seconds+' giây';
  },1000);
  try {
    for (const original of selected) {
      current++;
      seconds = 0;
      try {
        const body = new FormData();
        body.append('file',original);
        const response = await fetch(api+'/predict',{method:'POST',headers:{Authorization:'Bearer '+token},
          body,signal:AbortSignal.timeout(180000),redirect:'error',cache:'no-store'});
        if (!response.ok) {
          const errors = {
            401:'Mã truy cập chưa đúng.',
            413:'Ảnh vượt giới hạn của máy chủ.',
            422:'Không đọc được ảnh này. Hãy thử ảnh khác.',
            429:'Máy chủ đã đạt giới hạn lượt dùng. Vui lòng thử lại sau.',
            503:'Máy chủ OCR đang bận hoặc tạm ngừng. Hãy thử lại sau.',
            504:'Đã hết thời gian chờ máy chủ OCR. Hãy thử lại.'
          };
          if (response.status === 401) { message('error',errors[401]); break; }
          throw Error(errors[response.status] || 'Lỗi xử lý ảnh. Hãy thử lại.');
        }
        await render(await response.json(), original);
      } catch (error) {
        $('output').append(el('p', original.name+' · '+(error.name==='TimeoutError' ? 'Đã quá thời gian chờ.' : error.message), 'warning'));
        $('output').hidden = false;
      }
    }
    if (innerWidth<=780) document.querySelector('.results').scrollIntoView({behavior:'smooth'});
  } catch (error) {
    message('error',error.name==='TimeoutError'?'Đã quá thời gian chờ. Hãy thử lại.':'Chưa nhận được kết quả. Hãy kiểm tra kết nối và thử lại.');
  } finally {
    clearInterval(tick);
    busy = false;
    controls();
  }
};
check();
