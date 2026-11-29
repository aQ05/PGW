'use strict';
const $=id=>document.getElementById(id);
const usd=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
const money=value=>value==null || value===''?'—':usd.format(Number(value));
let session={user:null,mode:'secured',csrf:''},busy=false,currentId='',paidId='';
function notice(text,error=false){$('notice').textContent=text;$('notice').classList.toggle('error',error);$('notice').hidden=!text;}
async function api(path,options={}){
  const start=performance.now();const headers={'Content-Type':'application/json'};
  if(options.method && options.method!=='GET')headers['X-CSRF-Token']=session.csrf;
  const response=await fetch(path,{...options,headers,credentials:'same-origin',cache:'no-store'});
  const data=await response.json(),elapsed=Math.round(performance.now()-start);
  if(!response.ok){const error=new Error(`HTTP ${response.status} · ${data.error || 'Yêu cầu không thành công'}`);error.code=response.status;error.elapsed=elapsed;throw error;}
  return {data,elapsed,code:response.status};
}
async function action(work){
  if(busy)return;busy=true;
  document.querySelectorAll('button').forEach(x=>{x.disabled=true;});$('mode').disabled=true;
  try{await work();}catch(error){notice(error.message || 'Lỗi kết nối. Đối chiếu lịch sử trước khi gửi lại.',true);}
  finally{busy=false;document.querySelectorAll('button').forEach(x=>{x.disabled=false;});$('mode').disabled=false;}
}
function view(name){for(const key of ['payment','history']){$(key+'-panel').hidden=key!==name;$('nav-'+key).classList.toggle('active',key===name);}}
function renderSession(){$('login-screen').hidden=!!session.user;$('workspace').hidden=!session.user;$('merchant-name').textContent=session.user || '';$('mode').value=session.mode;}
function reset(){
  currentId='';paidId='';$('payment-result').hidden=true;$('detail-panel').hidden=true;$('transactions').replaceChildren();$('lookup-id').value='';
  $('result-title').textContent='Chưa có giao dịch';$('result-note').textContent='Nhập thông tin để gửi yêu cầu thanh toán.';
  $('card-number').value='';$('cvv').value='';notice('');
}
function fields(target,data,keys,grouped=false){
  target.replaceChildren();for(const [key,title] of keys){const dt=document.createElement('dt');dt.textContent=title;const dd=document.createElement('dd');
    dd.textContent=key==='amount'?money(data[key]):data[key]==null || data[key]===''?'—':String(data[key]);
    if(grouped){const box=document.createElement('div');box.append(dt,dd);target.append(box);}else target.append(dt,dd);
  }
}
const detailKeys=[['id','Mã giao dịch'],['merchant','Merchant'],['amount','Số tiền (USD)'],['status','Trạng thái'],['masked_pan','PAN đã che'],['token','Token'],['created','Thời điểm tạo']];
async function history(announce=true){
  const {data,code,elapsed}=await api('/api/transactions');if(!Array.isArray(data))throw new Error('Danh sách không hợp lệ.');
  $('transactions').replaceChildren();for(const row of data){const tr=document.createElement('tr');
    for(const key of ['id','amount','status','masked_pan','merchant']){const td=document.createElement('td');
      if(key==='status'){const chip=document.createElement('span');chip.className='status-chip';chip.dataset.status=row.status;chip.textContent=row.status;td.append(chip);}
      else td.textContent=key==='amount'?money(row[key]):row[key] || '—';tr.append(td);
    }
    const cell=document.createElement('td'),button=document.createElement('button');button.type='button';button.textContent='Chi tiết';button.addEventListener('click',()=>action(()=>detail(row.id)));cell.append(button);tr.append(cell);$('transactions').append(tr);
  }
  $('list-note').textContent=`${data.length} giao dịch gần nhất`;if(announce)notice(`Đã tải danh sách · HTTP ${code} · ${elapsed} ms`);
}
async function detail(id){
  currentId='';$('detail-panel').hidden=true;const {data,code,elapsed}=await api('/api/transactions/'+encodeURIComponent(id));
  currentId=data.id;$('lookup-id').value=data.id;fields($('detail'),data,detailKeys,true);$('detail-panel').hidden=false;notice(`Tra cứu thành công · HTTP ${code} · ${elapsed} ms`);
}
$('login-form').addEventListener('submit',event=>{event.preventDefault();action(async()=>{
  $('login-message').textContent='';try{session=(await api('/api/login',{method:'POST',body:JSON.stringify({username:$('username').value,password:$('password').value})})).data;
    $('password').value='';reset();renderSession();view('payment');
  }catch(error){$('login-message').textContent=error.message;}
});});
$('logout').addEventListener('click',()=>action(async()=>{await api('/api/logout',{method:'POST',body:'{}'});session=(await api('/api/session')).data;reset();$('payment-form').reset();renderSession();}));
$('mode').addEventListener('change',()=>action(async()=>{try{session.mode=(await api('/api/mode',{method:'POST',body:JSON.stringify({mode:$('mode').value})})).data.mode;reset();notice(`Đã chọn ${session.mode==='secured'?'Secured':'Baseline'}.`);}finally{$('mode').value=session.mode;}}));
$('health').addEventListener('click',()=>action(async()=>{const {data}=await api('/api/gateway-health');notice(`Gateway ${data.mode} · ${data.status} · storage = ${data.storage}`);}));
$('payment-form').addEventListener('submit',event=>{event.preventDefault();action(async()=>{
  paidId='';$('payment-result').hidden=true;$('result-title').textContent='Đang xử lý';$('result-note').textContent='Đang chờ Gateway phản hồi.';notice('');
  const body={amount:Number($('amount').value),cardNumber:$('card-number').value.replace(/\s/g,''),cvv:$('cvv').value,expiryMonth:$('expiry-month').value,expiryYear:$('expiry-year').value};
  try{const {data,code,elapsed}=await api('/api/pay',{method:'POST',body:JSON.stringify(body)});paidId=data.transactionId || '';
    $('result-title').textContent=data.status==='approved'?'Thanh toán được chấp nhận':'Đã nhận phản hồi';$('result-note').textContent=`${session.mode==='secured'?'Secured':'Baseline'} · HTTP ${code} · ${elapsed} ms`;
    fields($('payment-receipt'),data,[['transactionId','Mã giao dịch'],['amount','Số tiền (USD)'],['status','Trạng thái'],['masked_pan','PAN đã che'],['token','Token']]);$('payment-result').hidden=false;
    $('view-transaction').hidden=!/^[0-9a-f]{32}$/.test(paidId);
  }catch(error){$('result-title').textContent=error.code>=400 && error.code<500?'Yêu cầu bị từ chối':'Chưa xác nhận thanh toán';$('result-note').textContent=error.code?`HTTP ${error.code} · ${error.elapsed} ms`:'Đối chiếu lịch sử trước khi gửi lại.';throw error;}
  finally{body.cardNumber='';body.cvv='';$('card-number').value='';$('cvv').value='';}
});});
$('nav-payment').addEventListener('click',()=>view('payment'));
$('nav-history').addEventListener('click',()=>{view('history');action(()=>history(false));});
$('refresh').addEventListener('click',()=>action(()=>history()));
$('lookup-form').addEventListener('submit',event=>{event.preventDefault();action(()=>detail($('lookup-id').value.trim()));});
$('view-transaction').addEventListener('click',()=>action(async()=>{view('history');await detail(paidId);await history(false);}));
$('refund').addEventListener('click',()=>action(async()=>{if(!currentId || !window.confirm('Xác nhận hoàn tiền toàn phần giao dịch này?'))return;
  const {data,code,elapsed}=await api('/api/refund/'+currentId,{method:'POST',body:'{}'});fields($('detail'),data,detailKeys,true);notice(`Đã hoàn tiền · HTTP ${code} · ${elapsed} ms`);
  try{await history(false);}catch(error){notice('Đã hoàn tiền. Tải lại danh sách để cập nhật trạng thái.');}
}));
api('/api/session').then(async({data})=>{session=data;renderSession();if(session.user){view('payment');}}).catch(()=>{$('login-message').textContent='Chưa mở được phiên. Kiểm tra chứng thư và dịch vụ rồi tải lại trang.';});
