// Run node build.mjs and install playwright before this test. No live API calls.
const {chromium}=require('playwright'),fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
;(async()=>{
 const browser=await chromium.launch(process.env.BROWSER_PATH?{executablePath:process.env.BROWSER_PATH}:{})
 try{
 const p=await browser.newPage({viewport:{width:1440,height:980},locale:'vi-VN'})
 const errors=[];p.on('pageerror',e=>{errors.push(e.message);console.log(e.message)})
 p.setDefaultTimeout(3500)
 const preview=process.env.TEST_PREVIEW==='1'
 const site=preview?'https://vietreceipt-deploy-git-feature-port-c2ed3b-phamduyductam-design.vercel.app':'https://site.test'
 let requests=0
 await p.route('**/*',async r=>{
 const url=new URL(r.request().url())
 if(url.pathname==='/config.json')return r.fulfill({json:preview?JSON.parse(fs.readFileSync('dist/config.json','utf8')):{api:'https://ocr.test'}})
 if(url.href===(preview?site+'/preview-ocr/predict':'https://ocr.test/predict')){
  assert.equal(r.request().headers().authorization,'Bearer test-only-00000000')
  if(requests>=2&&(!process.env.FIXTURE||requests>=3)){
   const k=requests++-(process.env.FIXTURE?3:2)
   return r.fulfill({json:{receipt:{header:{seller_name:'Test'+k},footer:k===0?{}:k===1?{subtotal:651000}:{total_amount:0},warnings:k===0?['NO_FOOTER_EVIDENCE']:[]}}})
  }
  requests++
  if(requests===3&&process.env.FIXTURE)return r.fulfill({json:JSON.parse(fs.readFileSync(process.env.FIXTURE,'utf8'))})
  if(requests===2)return r.fulfill({status:422,json:{detail:'test'}})
  return r.fulfill({json:{receipt:{header:{seller_name:'Cửa hàng A',seller_tax_id:'0012345678',invoice_number:'00021',date:'2026-12-20',seller_address:'Hà Nội'},items:[{product_name:'Bút',quantity:2,unit_price:10000,amount:20000}],footer:{total_amount:22000,vat:2000},regions:[{label:'header',original_polygon:[[0,0],[1,0],[1,1]]}]},xlsx:''}})
 }
 if(url.origin!==site)return r.abort()
 const file=path.join('dist',path.basename(url.pathname))
 return fs.existsSync(file)?r.fulfill({path:file}):r.fulfill({status:404})
 })
 const act=a=>p.locator('[data-act="'+a+'"]').first().click(),field=k=>p.locator('[data-field="'+k+'"]')
 const shot=async n=>{if(process.env.SHOTS)await p.screenshot({path:path.join(process.env.SHOTS,n+'.png')})}
 await p.goto(site+'/index.html')
 await act('help')
 assert.equal(await p.locator('dialog a').getAttribute('href'),'./classic.html')
 await act('close')
 await shot('home')
 assert.equal(await p.locator('.metrics strong').nth(1).textContent(),'133')
 await act('go2');await act('next');await act('prev');await act('tab2')
 assert.equal(await p.locator('tbody tr').count(),9)
 await act('go3');await p.locator('[data-act^="shop:"]').first().click();assert.ok(await p.locator('#store').inputValue())
 await act('go4');await act('report1');await act('report2');await act('report3');await act('report0')
 await shot('report')
 await act('go1');await p.waitForSelector('#boxes polygon');await shot('sample');await act('add');await field('name').fill('Tên <b>demo</b>');await field('date').fill('2026-12-20');await field('total').fill('30000');await field('vat').fill('1000')
 await act('draft');await act('go0');assert.match(await p.locator('.metrics strong').first().textContent(),/^0 /)
 await act('go5');await p.locator('[data-act^="edit:"]').first().click()
 await act('save');await p.reload();await p.fill('#period','2026-12');await act('go2')
 assert.equal(await p.locator('tbody tr').count(),1)
 await act('go1')
 let file={name:'test.png',mimeType:'image/png',buffer:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRuoAAAAASUVORK5CYII=','base64')}
 await p.locator('#files').setInputFiles({...file,name:'bad.webp',mimeType:'image/webp'})
 assert.match(await p.locator('output').textContent(),/JPG/)
 assert.equal(requests,0)
 await p.locator('#files').setInputFiles([file,{...file,name:'bad.png'}])
 if(preview)assert.match(await p.locator('dialog[open]').textContent(),/lịch sử chung/)
 await p.fill('#access','test-only-00000000');await p.press('#access','Enter');await p.waitForSelector('dialog',{state:'hidden'});assert.doesNotMatch(await p.locator('body').innerText(),/Chưa có mã truy cập/)
 await p.waitForFunction(()=>document.querySelector('[data-field=name]')?.value==='Cửa hàng A')
 assert.equal(await field('number').inputValue(),'00021')
 await shot('edit');await act('forward');assert.match(await p.locator('.alert').textContent(),/422/)
 await act('back');await act('line');await act('remove1');await act('save')
 await act('go0');assert.equal(await p.locator('.metrics strong').first().textContent(),'52.000 ₫')
 const fileReady=p.waitForEvent('download')
 await act('export');let x=await fileReady
 assert.ok((await fs.promises.stat(await x.path())).size>1000)
 if(process.env.SHOTS)await x.saveAs(path.join(process.env.SHOTS,'check.xlsx'))
 if(process.env.FIXTURE){
 await act('go1');await p.locator('#files').setInputFiles(file)
 await p.waitForFunction(()=>document.querySelector('[data-field=name]')?.value==='Co.opFood BD CC Samsora Riverside')
 assert.ok(await field('address').inputValue())
 }
 await act('go1')
 for(let k=0;k<3;k++){
  await p.locator('#files').setInputFiles(file)
  if(preview){await p.fill('#access','test-only-00000000');await p.click('dialog .primary')}
  await p.waitForFunction(k=>document.querySelector('[data-field=name]')?.value==='Test'+k,k)
  assert.equal(await field('total').inputValue(),k===2?'0':'')
  assert.match(await p.locator('#check').textContent(),k===2?/0 ₫/:/Chưa có tổng/)
  if(k<2)assert.match(await p.locator('body').textContent(),k===0?/Chưa xác định được vùng thanh toán/:/Tiền hàng 651.000 ₫/)
 }
 if(preview){
  const before=requests
  await p.locator('#files').setInputFiles(file)
  await p.fill('#access','test-only-00000000')
  await p.click('dialog [value=cancel]')
  await p.getByText(/Chưa có mã truy cập/).waitFor()
  assert.equal(requests,before)
 }
 await act('mode')
 await p.setViewportSize({width:390,height:844})
 for(let j=0;j<6;j++){
 await act('menu');await act('go'+j)
 assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'mobile '+j)
 if(!j)await shot('mobile')
 }
 await p.setViewportSize({width:1440,height:980});await p.unrouteAll({behavior:'wait'})
 await p.goto(require('node:url').pathToFileURL(path.resolve('dist/portal.html')).href)
 await act('go1');await p.waitForSelector('#boxes polygon')
 await p.locator('#files').setInputFiles(file)
 await p.waitForSelector('.alert')
 assert.match(await p.locator('.alert').textContent(),/OCR_API_URL/)
 assert.deepEqual(errors,[]);console.log('Portal checks OK')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
