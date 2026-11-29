"""Regenerate public Postman templates. No secrets or observed results are embedded."""
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[1]

def build():
    cases=json.loads((ROOT/'merchant/cases.json').read_text())
    card=cases[0]['body']
    common="""const mode=pm.environment.get('mode');
if(!['baseline','secured'].includes(mode))throw new Error('Select a PGW environment first');
const actor=pm.environment.get('merchant') || 'M001';
pm.request.headers.upsert({key:'X-Merchant-ID',value:actor});
pm.request.headers.remove('X-API-Key');
if(mode==='secured')pm.request.headers.upsert({key:'X-API-Key',value:pm.environment.get(actor==='M002'?'api_key_m2':'api_key_m1') || ''});
pm.request.headers.upsert({key:'X-Nonce',value:pm.variables.replaceIn('{{$guid}}').replace(/-/g,'')});
pm.request.headers.upsert({key:'X-Timestamp',value:String(Math.floor(Date.now()/1000))});"""
    def actor(user):
        key='api_key_m2' if user=='M002' else 'api_key_m1'
        return "pm.request.headers.upsert({key:'X-Merchant-ID',value:'"+user+"'});\nif(pm.environment.get('mode')==='secured')pm.request.headers.upsert({key:'X-API-Key',value:pm.environment.get('"+key+"') || ''});"
    def item(name,method,path,body=None,expected=None,pre='',post='',description=''):
        out={'name':name,'request':{'method':method,'header':[{'key':'Content-Type','value':'application/json'}],
              'url':'{{base_url}}'+path,'description':description},'event':[]}
        if body is not None:out['request']['body']={'mode':'raw','raw':json.dumps(body,ensure_ascii=False,indent=2),'options':{'raw':{'language':'json'}}}
        if pre:out['event'].append({'listen':'prerequest','script':{'type':'text/javascript','exec':pre.splitlines()}})
        test=[]
        if expected:
            test.extend(['const wanted=pm.environment.get("mode")==="secured"?'+str(expected[1])+':'+str(expected[0])+';',
                         'pm.test("HTTP theo kỳ vọng",()=>pm.response.to.have.status(wanted));'])
        test.append('const data=pm.response.json();')
        if method=='POST' and path=='/pay':
            test.append('if(pm.response.code===200 && data.transactionId)pm.environment.set("transaction_id",data.transactionId);')
        if post:test.extend(post.splitlines())
        out['event'].append({'listen':'test','script':{'type':'text/javascript','exec':test}})
        return out
    save_owner='''if(pm.response.code===200){
 pm.environment.set('owner_transaction_id',data.transactionId);
 pm.test('Merchant M001 có mã giao dịch',()=>pm.expect(data.transactionId).to.match(/^[0-9a-f]{32}$/));
}'''
    owner_guard="if(!pm.environment.get('owner_transaction_id'))throw new Error('Run M001 create in this folder first');"
    folders=[{'name':'01 Đầu vào F01–F15','description':'Run only this folder: 1 iteration. Wait >60s before another folder to isolate the 20/min limit.',
      'item':[item(c['id']+' '+c['title'],'POST','/pay',c['body'],[c['expected_baseline'],c['expected_secured']]) for c in cases]},
      {'name':'02 Thanh toán → tra cứu → hoàn tiền','item':[
        item('B01 M001 tạo giao dịch','POST','/pay',card,[200,200],actor('M001'),save_owner),
        item('B02 M001 danh sách','GET','/transactions',expected=[200,200],pre=actor('M001')),
        item('B03 M001 tra cứu','GET','/transactions/{{owner_transaction_id}}',expected=[200,200],pre=actor('M001')+'\n'+owner_guard,
             post="pm.test('Đúng Merchant',()=>pm.expect(data.merchant).to.eql('M001'));"),
        item('B04 M001 hoàn tiền','POST','/refund/{{owner_transaction_id}}',{},[200,200],actor('M001')+'\n'+owner_guard,
             "pm.test('Đã hoàn tiền',()=>pm.expect(data.status).to.eql('refunded'));"),
        item('B05 Hoàn tiền lặp nonce mới','POST','/refund/{{owner_transaction_id}}',{},[409,409],actor('M001')+'\n'+owner_guard)]},
      {'name':'03 Xác thực','item':[
        item('A01 Thiếu API key','POST','/pay',card,[200,401],"pm.request.headers.remove('X-API-Key');"),
        item('A02 API key sai','POST','/pay',card,[200,401],"pm.request.headers.upsert({key:'X-API-Key',value:'invalid_key_for_local_test'});"),
        item('A03 AUDITOR không thanh toán','POST','/pay',card,[200,403],"pm.request.headers.upsert({key:'X-API-Key',value:pm.environment.get('audit_key') || ''});")]},
      {'name':'04 Truy cập chéo Merchant','description':'Run all 4 requests in order, 1 iteration. Uses explicit M001/M002 identities, independent of environment merchant.',
       'item':[
        item('A00 M001 tạo giao dịch mới','POST','/pay',card,[200,200],actor('M001'),save_owner),
        item('A04 M002 tra cứu giao dịch M001','GET','/transactions/{{owner_transaction_id}}',expected=[200,403],pre=actor('M002')+'\n'+owner_guard),
        item('A05 M002 hoàn tiền giao dịch M001','POST','/refund/{{owner_transaction_id}}',{},[200,403],actor('M002')+'\n'+owner_guard),
        item('A06 M001 kiểm tra trạng thái sau yêu cầu','GET','/transactions/{{owner_transaction_id}}',expected=[200,200],pre=actor('M001')+'\n'+owner_guard,
             post="pm.test('Trạng thái sau truy cập chéo',()=>pm.expect(data.status).to.eql(pm.environment.get('mode')==='secured'?'approved':'refunded'));")]}]
    replay=[]
    for i in range(3):
        pre=actor('M001')+'\n'
        if i==0:
            pre+='''pm.collectionVariables.set('replay_nonce',pm.variables.replaceIn('{{$guid}}').replace(/-/g,''));
pm.collectionVariables.set('replay_timestamp',String(Math.floor(Date.now()/1000)));
pm.collectionVariables.set('replay_ids',JSON.stringify([]));\n'''
        pre+='''if(!pm.collectionVariables.get('replay_nonce'))throw new Error('Run R01.1 first');
pm.request.headers.upsert({key:'X-Nonce',value:pm.collectionVariables.get('replay_nonce')});
pm.request.headers.upsert({key:'X-Timestamp',value:pm.collectionVariables.get('replay_timestamp')});'''
        post="""const ids=JSON.parse(pm.collectionVariables.get('replay_ids') || '[]');
if(pm.response.code===200 && data.transactionId)ids.push(data.transactionId);
pm.collectionVariables.set('replay_ids',JSON.stringify(ids));"""
        if i==2:post+="\npm.test('Số giao dịch mới',()=>pm.expect(new Set(ids).size).to.eql(pm.environment.get('mode')==='secured'?1:3));"
        replay.append(item('R01.'+str(i+1)+' Cùng nonce và timestamp','POST','/pay',card,[200,200 if i==0 else 409],pre,post))
    folders.append({'name':'05 Replay 3 yêu cầu','description':'Run this folder alone: 1 iteration, delay 0. All 3 requests must finish within 300s.', 'item':replay})
    rate_pre=actor('M001')+'''
if(pm.info.iterationCount!==30)throw new Error('Run only folder 06 with exactly 30 iterations');
if(pm.info.iteration===0){
 pm.collectionVariables.set('rate_codes','[]');
 pm.collectionVariables.set('rate_start',String(Date.now()));
}'''
    rate_post='''const codes=JSON.parse(pm.collectionVariables.get('rate_codes') || '[]');
codes.push(pm.response.code);pm.collectionVariables.set('rate_codes',JSON.stringify(codes));
pm.test('HTTP là 200 hoặc 429',()=>pm.expect([200,429]).to.include(pm.response.code));
if(pm.info.iteration===29){
 const elapsed=Date.now()-Number(pm.collectionVariables.get('rate_start'));
 pm.test('Đợt gửi hoàn thành dưới 60 giây',()=>pm.expect(elapsed).to.be.below(60000));
 pm.test('Đủ 30 phản hồi',()=>pm.expect(codes.length).to.eql(30));
 pm.test('Phân bố 200',()=>pm.expect(codes.filter(x=>x===200).length).to.eql(pm.environment.get('mode')==='secured'?20:30));
 pm.test('Phân bố 429',()=>pm.expect(codes.filter(x=>x===429).length).to.eql(pm.environment.get('mode')==='secured'?10:0));
}'''
    folders.append({'name':'06 Rate limiting — chạy riêng 30 iterations','description':'Wait >60s with NO M001 API calls first. Run only this folder: 30 iterations, delay 0. Keep collection pre-request fresh nonce per request. Not a performance benchmark.',
      'item':[item('R02 30 yêu cầu nonce mới','POST','/pay',card,pre=rate_pre,post=rate_post)]})
    auditor="pm.request.headers.upsert({key:'X-API-Key',value:pm.environment.get('audit_key') || ''});"
    folders.append({'name':'07 Audit','description':'Create a payment first. Copy test modifies only an in-memory copy, never the database.', 'item':[
      item('L01 Xác minh chuỗi audit','GET','/audit/verify',expected=[404,200],pre=auditor,
           post="if(pm.environment.get('mode')==='secured')pm.test('Chuỗi hợp lệ',()=>pm.expect(data.valid).to.eql(true));"),
      item('L02 Sửa payload trên bản sao','GET','/audit/verify?copy=1',expected=[404,200],pre=auditor,
           post="""if(pm.environment.get('mode')==='secured'){
 pm.test('Có dữ liệu audit',()=>pm.expect(data.skipped).to.eql(false));
 pm.test('Gốc trước và sau hợp lệ',()=>{pm.expect(data.original.valid).to.eql(true);pm.expect(data.original_after.valid).to.eql(true);});
 pm.test('Phát hiện sửa bản sao',()=>pm.expect(data.modified_copy.valid).to.eql(false));
}""") ]})
    collection={'info':{'name':'PGW Blue — Kiểm thử bằng Postman','schema':'https://schema.getpostman.com/json/collection/v2.1.0/collection.json',
      'description':'Direct requests to Baseline/Secured, same business endpoints as curl. Run each folder separately; wait >60s between folders for rate isolation. Folder06 ONLY:30 iterations; others:1. Expected values only; collect actual Ubuntu results.'},
      'event':[{'listen':'prerequest','script':{'type':'text/javascript','exec':common.splitlines()}}], 'item':folders}
    (ROOT/'postman/PGW_Blue.postman_collection.json').write_text(json.dumps(collection,ensure_ascii=False,indent=2)+'\n')
    for mode,url in [('baseline','http://localhost:8000'),('secured','https://localhost:8443')]:
        env={'name':'PGW Blue '+mode,'values':[{'key':k,'value':v,'enabled':True,'type':'secret' if 'key' in k else 'default'} for k,v in
           dict(base_url=url,mode=mode,merchant='M001',api_key_m1='',api_key_m2='',audit_key='',transaction_id='',owner_transaction_id='').items()]}
        (ROOT/('postman/'+mode+'.postman_environment.json')).write_text(json.dumps(env,ensure_ascii=False,indent=2)+'\n')
    print('Generated 7 Postman folders, 33 requests. API keys remain blank.')

if __name__=='__main__':build()
