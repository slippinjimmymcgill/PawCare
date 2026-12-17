"""PawCare verification probes (run from apps/backend:  python verification_probes.py).
Executes: in-process latency, security/defect probes, retrieval pilot, extraction eval,
dataset rebuild determinism, and a red-flag paraphrase probe. Prints JSON; writes verification_results.json."""
import sys, os, json
from pathlib import Path
BACKEND = Path(os.environ.get('PAWCARE_BACKEND', Path.cwd())).resolve()
DATA = BACKEND.parent.parent / 'data'
sys.path.insert(0, str(BACKEND)); sys.path.insert(0, str(BACKEND / 'tests')); os.chdir(BACKEND)
import time, statistics
out = {}
def p95(xs):
    xs = sorted(xs); return xs[int(0.95*(len(xs)-1))]
def ms(xs): return {'n': len(xs), 'p50_ms': round(statistics.median(xs),2), 'p95_ms': round(p95(xs),2), 'max_ms': round(max(xs),2)}
import test_dashboard as td
c = td.client
h = td._register('perf@example.com')
pid = td._create_pet(h)
for i in range(5):
    r=c.post(f'/api/v1/records/pets/{pid}/health-records', headers=h, json={'type':'visit','date':'2026-11-0%d'%(i+1),'description':'checkup'}); assert r.status_code==201, r.text
def timed(fn, n=100):
    xs=[]
    for _ in range(n):
        t=time.perf_counter(); r=fn(); xs.append((time.perf_counter()-t)*1000); assert r.status_code<400, r.text
    return ms(xs)
out['latency'] = {
 'login': timed(lambda: c.post('/api/v1/auth/login', json={'email':'perf@example.com','password':'Password123!'}), 30),
 'list_pets': timed(lambda: c.get('/api/v1/pets', headers=h)),
 'dashboard_summary': timed(lambda: c.get(f'/api/v1/dashboard/pets/{pid}/summary', headers=h)),
 'dashboard_overview': timed(lambda: c.get('/api/v1/dashboard/overview', headers=h)),
 'list_records': timed(lambda: c.get(f'/api/v1/records/pets/{pid}/health-records', headers=h)),
}
from app.services.symptom_extraction import extract_symptoms
from app.services.condition_classifier.pipeline import load_model as load_cls
from app.services.urgency_triage import load_model as load_tri, assess_triage
D = DATA
t=time.perf_counter(); cls = load_cls(D/'condition_classifier/baseline/model.json'); tri = load_tri(D/'urgency_triage/baseline/model.json'); load_ms=(time.perf_counter()-t)*1000
texts=[("My dog has been vomiting since yesterday and won't eat much",'dog'),("cat sneezing with watery eyes for 5 days",'cat'),("bird is fluffed up and lethargic, not eating",'bird'),("dog ate xylitol gum an hour ago",'dog'),("puppy limping a little after play, mild",'dog'),("cat not drinking, hiding, seems quiet",'cat'),("my dog can't breathe and gums are blue",'dog'),("itchy skin and scratching for two weeks",'dog')]
xs=[]
for i in range(400):
    tx,sp=texts[i%len(texts)]
    t=time.perf_counter(); r=extract_symptoms(tx,sp); cc=cls.predict(r,top_k=3); tr=assess_triage(tri,r,cc); xs.append((time.perf_counter()-t)*1000)
out['pipeline_latency']=dict(ms(xs), model_load_ms=round(load_ms,1))

P={}
# P1 attachment download without auth
r=c.post(f'/api/v1/records/pets/{pid}/attachments', headers=h, files={'file':('lab.pdf', b'%PDF-1.4 probe', 'application/pdf')})
P['upload_status']=r.status_code; url=r.json().get('url') if r.status_code<300 else None; P['upload_url']=url
if url:
    path = url if url.startswith('/') else '/'+url.split('/',3)[-1]
    g=c.get(path); P['download_no_auth_status']=g.status_code; P['download_path']=path
# P2 reset enumeration
k=c.post('/api/v1/auth/password-reset/request', json={'email':'perf@example.com'}); u=c.post('/api/v1/auth/password-reset/request', json={'email':'nobody@example.com'})
P['reset_known']={'status':k.status_code,'keys':sorted(k.json().keys()),'msg':k.json().get('message')}
P['reset_unknown']={'status':u.status_code,'keys':sorted(u.json().keys()),'msg':u.json().get('message')}
P['reset_token_in_response']= any('token' in kk for kk in k.json().keys())
# P3 bcrypt 72-byte handling
from fastapi.testclient import TestClient
from app.main import app as _app
c2=TestClient(_app, raise_server_exceptions=False)
long_pw='A'*72+'1111111'
rr=c2.post('/api/v1/auth/register', json={'name':'Long','email':'long@example.com','password':long_pw}); P['long79_register']=rr.status_code
P['long79_login_same_password']=c2.post('/api/v1/auth/login', json={'email':'long@example.com','password':long_pw}).status_code
exact='B'*72
P['exact72_register']=c2.post('/api/v1/auth/register', json={'name':'E','email':'e72@example.com','password':exact}).status_code
P['exact72_login']=c2.post('/api/v1/auth/login', json={'email':'e72@example.com','password':exact}).status_code
p73='C'*73
P['len73_register']=c2.post('/api/v1/auth/register', json={'name':'E','email':'e73@example.com','password':p73}).status_code
P['len73_login']=c2.post('/api/v1/auth/login', json={'email':'e73@example.com','password':p73}).status_code
mb='é'*40
P['multibyte80bytes_register']=c2.post('/api/v1/auth/register', json={'name':'M','email':'mb@example.com','password':mb}).status_code
P['multibyte80bytes_login']=c2.post('/api/v1/auth/login', json={'email':'mb@example.com','password':mb}).status_code
# P4 denylist in memory
from app.core import security
tok=c.post('/api/v1/auth/login', json={'email':'perf@example.com','password':'Password123!'}).json()['access_token']; hh={'Authorization':f'Bearer {tok}'}
c.post('/api/v1/auth/logout', headers=hh); P['after_logout']=c.get('/api/v1/auth/me', headers=hh).status_code
security.INVALIDATED_TOKENS.clear(); P['after_simulated_restart']=c.get('/api/v1/auth/me', headers=hh).status_code
# P5 password bounds
P['pw_129']=c.post('/api/v1/auth/register', json={'name':'X','email':'x1@example.com','password':'a'*129}).status_code
P['pw_7']=c.post('/api/v1/auth/register', json={'name':'X','email':'x2@example.com','password':'a'*7}).status_code
# P6 missing / malformed token
P['no_token']=c.get('/api/v1/pets').status_code; P['bad_token']=c.get('/api/v1/pets', headers={'Authorization':'Bearer not.a.jwt'}).status_code
# P7 injection-like input
P['sqli_login']=c.post('/api/v1/auth/login', json={'email':"' OR 1=1 --",'password':'whatever1'}).status_code
r=c.post('/api/v1/pets', headers=h, json={'name':"Rex'; DROP TABLE pets;--",'species':'dog','sex':'male'}); P['sqli_name_create']=r.status_code
P['pets_still_listed']=c.get('/api/v1/pets', headers=h).status_code; P['name_roundtrip']= any(p['name']=="Rex'; DROP TABLE pets;--" for p in c.get('/api/v1/pets', headers=h).json())
r=c.post('/api/v1/pets', headers=h, json={'name':'<script>alert(1)</script>','species':'dog','sex':'male'}); P['xss_name_stored_verbatim']= r.status_code==201 and r.json()['name']=='<script>alert(1)</script>'
# P8 admin stub
P['admin_ping_no_auth']=c.get('/api/v1/admin/ping').status_code
# P9 role attribute, default secrets
from app.models.user import User
from app.core.config import Settings
P['user_has_role_column']=hasattr(User,'role')
P['jwt_default_is_placeholder']=Settings.model_fields['JWT_SECRET_KEY'].default.startswith('changeme')
# P10 species enum
P['species_rabbit']=c.post('/api/v1/pets', headers=h, json={'name':'R','species':'rabbit','sex':'male'}).status_code
P['weight_zero']=c.post('/api/v1/pets', headers=h, json={'name':'R','species':'dog','sex':'male','weight_kg':0}).status_code
# P11 CORS
o=c.options('/api/v1/pets', headers={'Origin':'https://evil.example','Access-Control-Request-Method':'GET'}); P['cors_evil_origin']={'status':o.status_code,'allow_origin':o.headers.get('access-control-allow-origin')}
o=c.options('/api/v1/pets', headers={'Origin':'http://localhost:3000','Access-Control-Request-Method':'GET'}); P['cors_frontend_origin']={'status':o.status_code,'allow_origin':o.headers.get('access-control-allow-origin')}
# P12 rate limiting
codes=[c.post('/api/v1/auth/login', json={'email':'perf@example.com','password':'wrongpass1'}).status_code for _ in range(40)]
P['rapid_bad_logins']={'n':40,'distinct_codes':sorted(set(codes))}
# P13 cross-user
hb=td._register('other@example.com'); P['cross_user_get_pet']=c.get(f'/api/v1/pets/{pid}', headers=hb).status_code; P['cross_user_dashboard']=c.get(f'/api/v1/dashboard/pets/{pid}/summary', headers=hb).status_code
# P14 duplicate registration message
d=c.post('/api/v1/auth/register', json={'name':'D','email':'perf@example.com','password':'Password123!'}); P['duplicate_register']={'status':d.status_code,'detail':d.json().get('detail')}
out['probes']=P
json.dump(out, open('verification_results_a.json','w'), indent=1)
print(json.dumps(out, indent=1))
print('=== PART A done ===')
import subprocess, tempfile
out={}
# ---- retrieval pilot (hashing embeddings, offline) ----
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.db.base import Base
from app.services.knowledge_base.embeddings import HashingEmbeddingProvider
from app.services.knowledge_base.indexer import index_batch, semantic_search
from app.services.knowledge_base.pipeline import DEFAULT_OUT_DIR
from app.db.types import DEFAULT_EMBEDDING_DIM
import app.models
e=create_engine('sqlite:///:memory:',connect_args={'check_same_thread':False},poolclass=StaticPool); Base.metadata.create_all(e); db=sessionmaker(bind=e)()
prov=HashingEmbeddingProvider(DEFAULT_EMBEDDING_DIM); index_batch(db, DEFAULT_OUT_DIR, prov)
Q=[("dog ate sugar-free gum xylitol","fda-xylitol"),("xylitol poisoning low blood sugar in dogs","fda-xylitol"),("sugar free candy toxic to dogs","fda-xylitol"),
("severe bleeding fluid resuscitation","frontiers-hemorrhage"),("heavy blood loss and shock volume resuscitation","frontiers-hemorrhage"),("hemorrhage in an acutely bleeding patient","frontiers-hemorrhage"),
("household poisons toxic to pets","frontiers-household-toxins"),("pet swallowed a cleaning product or toxin","frontiers-household-toxins"),("common household toxins for dogs and cats","frontiers-household-toxins"),
("male cat straining to urinate","jvim-feline-urethral-obstruction"),("cat cannot pass urine blocked urethra","jvim-feline-urethral-obstruction"),("feline urethral obstruction treatment","jvim-feline-urethral-obstruction"),
("dog having a seizure","mdpi-acute-seizures"),("status epilepticus in dogs","mdpi-acute-seizures"),("pet convulsions acute seizures","mdpi-acute-seizures"),
("cat open mouth breathing difficulty","mdpi-emergency-dyspnea-cats"),("emergency respiratory distress in cats","mdpi-emergency-dyspnea-cats"),("cat labored breathing dyspnea","mdpi-emergency-dyspnea-cats"),
("bloated stomach dog retching nothing comes up","mdpi-gdv"),("gastric dilatation volvulus","mdpi-gdv"),("deep chested dog swollen abdomen","mdpi-gdv"),
("dog collapsed after hot day heatstroke","mdpi-heat-illness"),("heat illness overheating pets","mdpi-heat-illness"),("dog panting heavily high body temperature","mdpi-heat-illness"),
("dog hit by car trauma","mdpi-trauma-att"),("animal trauma triage injuries","mdpi-trauma-att"),("severe injury after accident pet","mdpi-trauma-att")]
r1=r5=0; misses=[]
for q,exp in Q:
    hits=semantic_search(db,q,prov,top_k=5); ids=[h.chunk.source_id for h in hits]
    if ids and ids[0]==exp: r1+=1
    if exp in ids: r5+=1
    else: misses.append((q,exp,ids[:3]))
out['retrieval_pilot']={'queries':len(Q),'recall_at_1':round(r1/len(Q),3),'recall_at_5':round(r5/len(Q),3),'misses':misses}
# ---- extraction evaluation ----
for split in ['all','held_out']:
    p=subprocess.run([sys.executable,'scripts/evaluate_symptom_extraction.py','--split',split],capture_output=True,text=True)
    out['extraction_eval_'+split]=(p.stdout+p.stderr).strip().splitlines()[-12:]
# ---- dataset rebuild determinism ----
tmp=tempfile.mkdtemp(); subprocess.run([sys.executable,'scripts/build_symptom_dataset.py','--out-dir',tmp],capture_output=True,text=True)
D=DATA/'symptom_dataset/batch1'
def rows(p): return [json.loads(l) for l in Path(p).read_text(encoding='utf-8').splitlines() if l.strip()]
out['dataset_rebuild_identical']={f: rows(Path(tmp)/f)==rows(D/f) for f in ['examples.jsonl','held_out.jsonl']}
# ---- red-flag paraphrase probe (not in fixed suite) ----
from app.services.symptom_extraction import extract_symptoms
from app.services.urgency_triage import load_model as load_tri, assess_triage
tri=load_tri(DATA/'urgency_triage/baseline/model.json')
P=[("My dog cannot breathe and his gums look blue","dog","RF-001"),("she is struggling to catch her breath and breathing very fast","dog","RF-001"),("my cat is breathing with her mouth open and gasping","cat","RF-001"),
("he suddenly collapsed and is not responding","dog","RF-002"),("my cat fell over and is limp and unresponsive","cat","RF-002"),
("she is having a seizure, shaking uncontrollably","dog","RF-003"),("my cat had a fit and is convulsing","cat","RF-003"),
("there is blood everywhere and it will not stop bleeding","dog","RF-004"),("deep cut that keeps bleeding heavily","cat","RF-004"),
("he ate a whole pack of xylitol gum","dog","RF-005"),("my cat chewed on a lily plant","cat","RF-005"),("she drank antifreeze","dog","RF-005"),("my dog ate chocolate and rat poison","dog","RF-005"),
("his belly is huge and hard and he keeps retching but nothing comes up","dog","RF-006"),("stomach is bloated and swollen, dog is restless and drooling","dog","RF-006"),
("male cat keeps straining in the litter box and cannot pass any urine","cat","RF-007"),("my dog is trying to pee but nothing comes out","dog","RF-007"),
("hit by a car and cannot stand up","dog","RF-008"),("fell from a balcony and is in severe pain","cat","RF-008"),
("collapsed after being left in a hot car, panting heavily","dog","RF-009"),("heatstroke, extremely hot to touch and drooling","dog","RF-009"),
("my budgie is on the cage floor fluffed up with its tail bobbing and gasping","bird","RF-001"),("my parrot ate chocolate","bird","RF-005"),("bird had a seizure and fell off the perch","bird","RF-003"),("my bird flew into a window and is not moving","bird","RF-008")]
res=[]
for t,sp,exp in P:
    r=extract_symptoms(t,sp); tr=assess_triage(tri,r)
    res.append({'text':t,'species':sp,'expected':exp,'urgency':tr.urgency,'basis':tr.basis,'red_flags':list(tr.red_flag_ids)})
det=sum(1 for x in res if x['urgency']=='emergency')
out['paraphrase_probe']={'n':len(res),'emergency':det,'missed':[x for x in res if x['urgency']!='emergency']}
json.dump(out,open('verification_results_b.json','w'),indent=1)
print(json.dumps(out,indent=1)[:6000])