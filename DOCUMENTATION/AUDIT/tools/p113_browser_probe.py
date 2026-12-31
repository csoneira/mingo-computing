"""P113: actual Chromium DOM qualification, stdlib-only launcher."""
import argparse
import hashlib
from http.cookies import SimpleCookie, CookieError
import json
import os
from pathlib import Path
import shutil
import secrets
import signal
import subprocess
import threading
import time
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs

from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.LIVE_DASHBOARD.server import handler

ROOT=Path(__file__).resolve().parents[3]
DASHBOARD=ROOT/'CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/NOTIFICATIONS/LIVE_DASHBOARD/index.html'
PROBE=Path(__file__).with_name('p113_browser_probe.js')
WORK=Path('/home/mingo/mingo-workspace/development/scratch')
PRODUCTS=('raw','cleaned','calibrated','listed','fitted','selftrigger_raw','fitted_science')
NAMES={0:'mi0015274000000',1:'mi0126350235321'}
STAMP='2026-12-17T13:08:25Z'

def fixture(kind='density',station=1,product='fixture'):
    h=dict(kind='density',edges=[0,1,3],counts=[20,10],n_valid=30,n_inactive=0,n_nonfinite=0,
           mean=1,median=1,normalization='rate_density_v1',bin_widths=[1,2],rate_density=[2,.5],selected_rate_hz=3,ordinate_unit='Hz/ns')
    p='accepted' if product in ('fitted','fitted_science') else 'POS'
    s=dict(normalization='rate_density_v1',param_hashes=[],exposure=dict(exposure_seconds=10,
           exposure_basis='simulated_recorded_timestamp_span' if station==0 else 'task0_parsed_acquisition_span',
           exposure_is_measured_live_time=False,unavailable_reason=None),histograms={'fixture_tot':dict(unit='ns',populations={p:h})})
    if product=='calibrated':
        pre=dict(h,n_total=40,n_inactive=0,n_valid=40,counts=[25,15],rate_density=[2.5,.75],selected_rate_hz=4)
        pos=dict(h,n_total=40,n_inactive=10,n_valid=30,counts=[20,10],rate_density=[2,.5],selected_rate_hz=3)
        rejected=dict(h,n_total=40,n_inactive=30,n_valid=10,counts=[5,5],rate_density=[.5,.25],selected_rate_hz=1)
        for plane in range(1,5):
            for strip in range(1,5):
                for family in ('qsum','qdif','tsum','tdif'):
                    s['histograms'][f'p{plane}_s{strip}_{family}_cal']=dict(
                        unit='ns',populations={'PRE':pre,'POS':pos,'REJECTED':rejected})
    if kind=='missing':
        s['exposure'].update(exposure_seconds=None,unavailable_reason='Fixture missing exposure')
        h.update(rate_density=None,selected_rate_hz=None)
    if kind=='legacy': s['normalization']='legacy'
    if kind=='discrete':
        h.update(kind='discrete',categories=[1,3],category_rate_hz=[2,1],ordinate_unit='Hz')
        s['histograms']['fixture_tot']['unit']='unit'
    if station==0 and product=='selftrigger_raw':
        h.update(edges=[],counts=[],n_valid=0,bin_widths=[],rate_density=[],selected_rate_hz=0,mean=None,median=None)
    return s

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',type=Path,default=WORK/'P113/run_001')
    p.add_argument('--source',type=Path,default=WORK/'P111/run_001')
    p.add_argument('--synthetic',action='store_true')
    p.add_argument('--browser',type=Path,help='Explicit existing browser executable; sandbox remains enabled')
    p.add_argument('--external-browser',action='store_true',help='Use a user-operated browser over an existing SSH tunnel; do not launch a local browser')
    p.add_argument('--port',type=int,default=8876,help='Loopback port for external-browser mode')
    args=p.parse_args()
    if args.external_browser and args.browser is not None:
        p.error('--external-browser and --browser are mutually exclusive')
    if not 1024<=args.port<=65535:
        p.error('Invalid external-browser port')
    os.umask(0o077)
    run=args.run.resolve();run.mkdir(parents=True,exist_ok=False)
    started=time.monotonic()
    with (run/'report.md').open('x',encoding='utf-8') as out:
        def log(s): print(s,file=out,flush=True)
        status=1; http=None; worker=None; browser=None
        try:
            exe=None
            if args.external_browser:
                log('Browser mode: user-operated through loopback/SSH; no local browser launched')
            elif args.browser is not None:
                if not args.browser.is_absolute() or not args.browser.is_file() or not os.access(args.browser,os.X_OK):
                    raise RuntimeError('Explicit browser must be an existing executable at an absolute path')
                exe=str(args.browser)
            else:
                exe=next((x for x in (shutil.which('google-chrome-stable'),shutil.which('google-chrome'),shutil.which('chromium'),shutil.which('chromium-browser')) if x),None)
            if not args.external_browser:
                log('Executable: '+str(exe))
                if not exe: raise RuntimeError('No existing Chromium/Chrome executable; no installation authorized')
                log('Browser: '+subprocess.check_output([exe,'--version'],text=True,timeout=10).strip())
            log('Mode: '+('synthetic-only, no archive qualification' if args.synthetic else 'P111 archived summary replay'))
            index=[]; cache=run/'cache';cache.mkdir();hashes={}
            def add(st,product,name,summary):
                key=f'{st}_{product}'
                (cache/(key+'.json')).write_text(json.dumps(summary,allow_nan=False),encoding='utf-8')
                index.append(dict(key=key,station=st,product=product,acquisition=name,acquisition_time=STAMP,execution_time=STAMP))
            for st in (0,1):
                for product in PRODUCTS:
                    if args.synthetic:
                        summary=fixture(station=st,product=product)
                    else:
                        path=args.source/f'{st}_{product}.json';raw=path.read_bytes()
                        hashes[path]=hashlib.sha256(raw).hexdigest();summary=json.loads(raw)
                        if summary['normalization']!='rate_density_v1': raise RuntimeError('Unexpected P111 normalization')
                    add(st,product,NAMES[st] if not args.synthetic else f'synthetic_{st}',summary)
            for st,kind in enumerate(('density','missing','legacy','discrete'),90):
                add(st,'fixture',kind,fixture(kind))
            snapshot=dict(index=index,updated=STAMP,errors=[],execution=[],calibration=[],simulation=[],parameters=[],built=len(index),reused=0)
            (cache/'index.json').write_text(json.dumps(snapshot,allow_nan=False),encoding='utf-8')
            html=DASHBOARD.read_text(encoding='utf-8')
            if html.count('</body>')!=1: raise RuntimeError('Unexpected dashboard document structure')
            log('Dashboard SHA256: '+hashlib.sha256(DASHBOARD.read_bytes()).hexdigest())
            html=html.replace('</body>','<script src="/probe.js"></script></body>')
            probe=PROBE.read_bytes(); done=threading.Event(); results=[]
            token=secrets.token_urlsafe(32) if args.external_browser else None
            expected_checks=32
            post_lock=threading.Lock()
            def unchanged():
                return all(hashlib.sha256(path.read_bytes()).hexdigest()==h for path,h in hashes.items())
            class Handler(handler(cache)):
                def log_message(self,fmt,*a):
                    with (run/'http.log').open('a',encoding='utf-8') as stream:
                        message=fmt%a
                        print(message.replace(token,'[redacted]') if token else message,file=stream)
                def authorized(self):
                    if token is None: return True
                    if self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}': return False
                    try:
                        cookie=SimpleCookie(self.headers.get('Cookie',''))
                        value=cookie.get('mingo_browser_probe')
                        return value is not None and secrets.compare_digest(value.value.encode(),token.encode())
                    except (CookieError,UnicodeError,ValueError):
                        return False
                def login(self,u):
                    if token is None or u.path!='/' or self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}': return False
                    supplied=parse_qs(u.query).get('token',[])
                    if len(supplied)!=1 or not secrets.compare_digest(supplied[0].encode(),token.encode()): return False
                    self.send_response(303)
                    self.send_header('Location','/')
                    self.send_header('Set-Cookie',f'mingo_browser_probe={token}; HttpOnly; SameSite=Strict; Path=/')
                    self.send_header('Cache-Control','no-store')
                    self.send_header('Referrer-Policy','no-referrer')
                    self.send_header('Content-Length','0')
                    self.end_headers()
                    return True
                def send_probe(self,data,mime):
                    self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)))
                    self.send_header('Cache-Control','no-store');self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
                    self.end_headers();self.wfile.write(data)
                def do_GET(self):
                    u=urlsplit(self.path)
                    if token is not None:
                        if self.login(u): return
                        if not self.authorized(): self.send_error(403);return
                    if u.path=='/': self.send_probe(html.encode(),'text/html; charset=utf-8');return
                    if u.path=='/probe.js': self.send_probe(probe,'application/javascript');return
                    if args.synthetic and u.path=='/api/task-config-list':
                        self.send_probe(json.dumps([{'name':'task_2_settings','file':'TASK_2/config_task_2.yaml','has_draft':False}]).encode(),'application/json');return
                    if args.synthetic and u.path=='/api/task-config':
                        value={'name':'task_2_settings','file':'TASK_2/config_task_2.yaml',
                               'source_sha256':'a'*64,'draft_sha256':None,'draft_text':None,
                               'fields':[{'path':['create_plots'],'label':'create_plots','kind':'boolean','value':False},
                                         {'path':['limits','max'],'label':'limits / max','kind':'integer','value':10}]}
                        self.send_probe(json.dumps(value).encode(),'application/json');return
                    if args.synthetic and u.path=='/api/stage0-timeline':
                        value={'station':2,'snapshot_observed_at':STAMP,'snapshot_observed_at_unix':1765976905,
                               'snapshot_file_count':5,'recognized_files':5,'acquisitions':4,'source_eligible_acquisitions':3,
                               'local_counts':{'completed':1,'fitted_science':1},
                               'selection_source':{'sha256':'b'*64},
                               'selection':{'selection_mode':'date_range','date_start':'2026-11-02',
                                            'date_end':'2026-11-03','stations':[2],'lookback_days':30},
                               'days':[{'day':'2026-11-01','listed_files':2,'acquisitions':2,'source_eligible':1},
                                       {'day':'2026-11-02','listed_files':1,'acquisitions':1,'source_eligible':1},
                                       {'day':'2026-11-03','listed_files':2,'acquisitions':1,'source_eligible':1,
                                        'completed':1,'fitted_science':1}]}
                        self.send_probe(json.dumps(value).encode(),'application/json');return
                    if args.synthetic and u.path=='/api/stage0-inventory':
                        state=parse_qs(u.query).get('state',['all'])[0]
                        value={'matching_acquisitions':1 if state=='completed' else 3 if state=='unseen' else 4,
                               'snapshot_observed_at':STAMP,'snapshot_observed_at_unix':1765976905,
                               'snapshot_file_count':5,'rows':[{'acquisition':'mi0226307011704',
                               'acquisition_time':'2026-11-03T01:17:04Z','backup_path':'archive/mi0226307011704.hld',
                               'variant':'.hld','bytes':50,'backup_mtime_unix':1765976905,
                               'local_state':'completed' if state=='completed' else 'unseen in canonical root'}]}
                        self.send_probe(json.dumps(value).encode(),'application/json');return
                    if args.synthetic and u.path=='/api/acquisition-detail':
                        name='mi0226307011704'
                        value={'station':2,'acquisition':name,'acquisition_time':'2026-11-03T01:17:04Z',
                               'snapshot_observed_at':STAMP,'source_rules':{'minimum_backup_age_hours':24,'max_source_bytes':1000},
                               'remote_variants':[{'path':'archive/'+name+'.hld','variant':'.hld','bytes':50,'mtime_unix':1765976905,'source_eligible':True}],
                               'local_states':[{'state':'completed','status':'present','dat_bytes':40}],
                               'delivery_receipt':{'status':'completed'},'tasks':[],
                               'filter_survival':{'status':'available','matrices':{'qsum':[[{'pre':10,'pos':8,'survival_pct':80.0}]*4 for _ in range(4)]}},
                               'calibrations':{'coincidence':{'status':'present','mode':'make','source':None,'matrices':{'tdif_offset_ns':[[0,1,2,3]]*4}},
                                               'selftrigger':{'status':'absent'}}}
                        for task in range(5):
                            products={'coincidence':{'lake':True,'archive':True},'selftrigger':{'lake':True,'archive':True}}
                            if task==4:
                                products['coincidence']['science_lake']=True;products['selftrigger']['science_lake']=True
                            metadata={'coincidence':{'status':'completed','duration_s':task+1,'retention':.8}}
                            metadata['selftrigger']={'status':'shared Task 0'} if task==0 else {'status':'completed','duration_s':task+.5,'retention':.7}
                            value['tasks'].append({'task':task,'metadata':metadata,'products':products})
                        self.send_probe(json.dumps(value).encode(),'application/json');return
                    if args.synthetic and u.path=='/api/station-locations':
                        self.send_probe(json.dumps({1:{'name':'Madrid','latitude':40.4168,'longitude':-3.7038},
                                                    2:{'name':'Warsaw','latitude':52.2297,'longitude':21.0122},
                                                    3:{'name':'Puebla','latitude':19.0413,'longitude':-98.2062},
                                                    4:{'name':'Monterrey','latitude':25.6866,'longitude':-100.3161}}).encode(),'application/json');return
                    if args.synthetic and u.path=='/api/connectivity':
                        self.send_probe(json.dumps({'observed_at_unix':1765976905,'stations':[{'station':2,'ssh':True,'running':True}]}).encode(),'application/json');return
                    if args.synthetic and u.path=='/api/log-catalog':
                        self.send_probe(json.dumps({'observed_at':STAMP,'logs':[{'key':'MAIN_ANALYSIS/STAGE_1/COPERNICUS/copernicus_bring_2.log',
                            'station':2,'bytes':100,'updated_unix':1765976905,'latest_run':{'time':STAMP,'status':'ok','duration_s':3},'diagnostic_lines_in_tail':1}]}).encode(),'application/json');return
                    if args.synthetic and u.path=='/api/log-detail':
                        self.send_probe(json.dumps({'key':'MAIN_ANALYSIS/STAGE_1/COPERNICUS/copernicus_bring_2.log',
                            'updated_unix':1765976905,'bytes':100,'tail_scope_bytes':100,'matched_lines':1,
                            'lines':['2026-12-31T12:00:00Z [CRON_OUTPUT] ERROR <PATH>'],
                            'runs':[{'time':STAMP,'status':'ok','exit_code':'0','duration_s':3}]}).encode(),'application/json');return
                    if args.synthetic and u.path=='/api/copernicus':
                        station=int(parse_qs(u.query).get('station',['1'])[0])
                        self.send_probe(json.dumps({'station':station,'location':{'name':'Madrid' if station==1 else 'Warsaw'},
                            'status':'available','source':{'updated_unix':1765976905},'rows':2,'invalid_rows':0,
                            'first_time':'2026-12-01T00:00:00','last_time':'2026-12-01T01:00:00','complete_days':0,
                            'days':[{'day':'2026-12-01','hours':2}],'selected_rows':2,'sample_step':1,
                            'points':[{'time':'2026-12-01T00:00:00','temp_ground':1,'temp_100mbar':-60,'height_100mbar':16000},
                                      {'time':'2026-12-01T01:00:00','temp_ground':2,'temp_100mbar':-59,'height_100mbar':16010}]}).encode(),'application/json');return
                    if args.synthetic and u.path=='/api/operations':
                        rows=[{'station':station,'one_click_blockers':['fixture no queue'] if station==2 else [],
                               'database_route_enabled':station in (1,2),'step1_profile_enabled':station==2,
                               'automatic_step1_scheduled':station==2,'task2_modes':{},
                               'kind':'physical','in_database_inventory':True,'database_job_scheduled':station==2,
                               'legacy_event_matrix_enabled':False,'legacy_event_tasks':[],
                               'legacy_selftrigger_matrix_enabled':False,'legacy_selftrigger_tasks':[]}
                              for station in range(5)]
                        self.send_probe(json.dumps({'rows':rows,'sources':{},'database_selection_mode':'random','database_date_range':{}}).encode(),'application/json');return
                    if args.synthetic and u.path=='/api/queue-status':
                        self.send_probe(json.dumps({'status':'idle'}).encode(),'application/json');return
                    super().do_GET()
                def do_POST(self):
                    if args.synthetic and self.path=='/api/task-config-draft' and self.authorized() and self.headers.get('Origin')==f'http://127.0.0.1:{self.server.server_port}':
                        try:
                            n=int(self.headers.get('Content-Length','0'))
                            if not 0<n<=4096: raise ValueError('Invalid draft request length')
                            body=json.loads(self.rfile.read(n))
                            if body!={'name':'task_2_settings','base_sha256':'a'*64,'draft_sha256':None,
                                      'edits':[{'path':['limits','max'],'value':'12'}],'save':False}:
                                raise ValueError('Unexpected field editor request')
                        except (OSError,ValueError,TypeError): self.send_error(400);return
                        self.send_probe(json.dumps({'changed':True,'saved':False,'diff':'Validated field preview','diff_truncated':False}).encode(),'application/json');return
                    if not self.authorized() or self.path!='/result' or self.headers.get('Origin')!=f'http://127.0.0.1:{self.server.server_port}': self.send_error(403);return
                    try:
                        n=int(self.headers.get('Content-Length','0'))
                        if not 0<n<=100000: raise ValueError('Invalid body length')
                        self.connection.settimeout(5)
                        result=json.loads(self.rfile.read(n))
                        if not isinstance(result,dict) or not isinstance(result.get('ok'),bool) or not isinstance(result.get('checks'),list):
                            raise ValueError('Invalid result schema')
                        if not all(isinstance(s,str) and len(s)<=1000 for s in result['checks']):
                            raise ValueError('Invalid check evidence')
                        if result['ok'] and len(result['checks'])!=expected_checks:
                            raise ValueError('Incomplete success evidence')
                    except (OSError,ValueError,TypeError):
                        self.send_error(400);return
                    with post_lock:
                        if done.is_set(): self.send_error(409);return
                        results.append(result)
                        done.set()
                        self.send_probe(b'ok','text/plain')
            http=ThreadingHTTPServer(('127.0.0.1',args.port if args.external_browser else 0),Handler)
            worker=threading.Thread(target=http.serve_forever,daemon=True);worker.start()
            if args.external_browser:
                url=f'http://127.0.0.1:{http.server_port}/?token={token}'
                (run/'browser_url.txt').write_text(url+'\n',encoding='utf-8')
                print('Open the private URL in the user browser through the established SSH tunnel:',flush=True)
                print(url,flush=True)
                if not done.wait(150): raise RuntimeError('No external browser result within 150 seconds')
            else:
                with (run/'chromium.log').open('xb') as err:
                    cmd=[exe,'--headless','--disable-gpu','--disable-background-networking','--disable-component-update','--disable-sync','--no-first-run','--no-default-browser-check','--no-proxy-server',f'--user-data-dir={run / "browser-profile"}',f'http://127.0.0.1:{http.server_port}/']
                    browser=subprocess.Popen(cmd,stdout=err,stderr=err,start_new_session=True)
                    until=time.monotonic()+60
                    while not done.wait(.2):
                        if browser.poll() is not None: raise RuntimeError(f'Chromium exited {browser.returncode}; see private chromium.log')
                        if time.monotonic()>until: raise RuntimeError('Browser result timeout; see private chromium.log and http.log')
            result=results[0];(run/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
            for line in result['checks']: log(line)
            if not result['ok']: raise RuntimeError(result['error'])
            if not unchanged(): raise RuntimeError('P111 evidence changed')
            log('Browser checks passed; '+('synthetic evidence only.' if args.synthetic else '14 archive views and P111 evidence unchanged.'))
            status=0
        except Exception as exc: log('Stop: '+type(exc).__name__+': '+str(exc)[:700])
        finally:
            if browser is not None and browser.poll() is None:
                os.killpg(browser.pid,signal.SIGTERM)
                try: browser.wait(timeout=5)
                except subprocess.TimeoutExpired: os.killpg(browser.pid,signal.SIGKILL);browser.wait(timeout=5)
            if http: http.shutdown();http.server_close()
            if args.external_browser:
                (run/'browser_url.txt').unlink(missing_ok=True)
            if worker: worker.join(timeout=3)
            log(f'Elapsed {time.monotonic()-started:.3f}s. No package install, installed dashboard/cache update, live refresh, cron edit or scientific rerun.')
        return status

if __name__=='__main__': raise SystemExit(main())
