async function downloadWorkbook(rows,name){
 const zip=new JSZip(),base='http://schemas.openxmlformats.org/',sheet=base+'spreadsheetml/2006/main',rel=base+'officeDocument/2006/relationships'
 zip.file('[Content_Types].xml',`<Types xmlns="${base}package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>`)
 function link(path,type,target){zip.file(path,`<Relationships xmlns="${base}package/2006/relationships"><Relationship Id="rId1" Type="${rel}/${type}" Target="${target}"/></Relationships>`)}
 link('_rels/.rels','officeDocument','xl/workbook.xml')
 link('xl/_rels/workbook.xml.rels','worksheet','worksheets/sheet1.xml')
 zip.file('xl/workbook.xml',`<workbook xmlns="${sheet}" xmlns:r="${rel}"><sheets><sheet name="VietReceipt" sheetId="1" r:id="rId1"/></sheets></workbook>`)
 const cols=rows[0].map((_,i)=>`<col min="${i+1}" max="${i+1}" width="${i===0?36:22}" customWidth="1"/>`).join('')
 const body=rows.map((row,j)=>`<row r="${j+1}">${row.map((v,i)=>{
 const id=String.fromCharCode(65+i)+(j+1)
 return typeof v==='number'?`<c r="${id}"><v>${v}</v></c>`:`<c r="${id}" t="inlineStr"><is><t>${esc(v).replace(/[\x00-\x08\x0b-\x1f]/g,'')}</t></is></c>`
 }).join('')}</row>`).join('')
 zip.file('xl/worksheets/sheet1.xml',`<worksheet xmlns="${sheet}"><cols>${cols}</cols><sheetData>${body}</sheetData></worksheet>`)
 let a=document.createElement('a');a.href=URL.createObjectURL(await zip.generateAsync({type:'blob'}));a.download=name+'.xlsx';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}

