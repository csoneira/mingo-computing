"""P116: read-only audit of existing localhost dashboard; no server or cache changes."""
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler

RUN=Path('/home/mingo/mingo-workspace/development/scratch/P116/run_001')
ROOT=Path(__file__).resolve().parents[3]
HTML=ROOT/'CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/NOTIFICATIONS/LIVE_DASHBOARD/index.html'
PRODUCTS=('raw','cleaned','calibrated','listed','fitted','selftrigger_raw','fitted_science')
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None
opener=build_opener(ProxyHandler({}),NoRedirect())
def get(path,limit):
    with opener.open('http://127.0.0.1:8765'+path,timeout=4) as response:
        data=response.read(limit+1)
        if len(data)>limit: raise ValueError('Response exceeds audit size limit')
        return data

def main():
    RUN.mkdir(parents=True,exist_ok=False,mode=0o700)
    status=1
    with (RUN/'report.md').open('x',encoding='utf-8') as out:
        def log(s): print(s,file=out,flush=True)
        try:
            html=get('/',1024*1024)
            log('Existing localhost:8765 HTML HTTP success')
            log('Served HTML SHA256: '+hashlib.sha256(html).hexdigest())
            log('Candidate HTML SHA256: '+hashlib.sha256(HTML.read_bytes()).hexdigest())
            log('Exact HTML equality: '+str(html==HTML.read_bytes())+' (deployment labels can alter hash)')
            log('Served rate-renderer markers: '+str(all(x in html for x in (b'rate_density_v1',b'Rates use original recorded exposure',b'category_rate_hz'))))
            snapshot=json.loads(get('/api/index',16*1024*1024))
            rows=snapshot['index']
            if not isinstance(rows,list): raise ValueError('Unexpected index schema')
            updated=str(snapshot.get('updated','unknown'))
            if not re.fullmatch(r'[0-9T:.Z+ -]{1,40}',updated): updated='unknown or unexpected format'
            log('Snapshot timestamp: '+updated)
            log('Index rows: '+str(len(rows)))
            log('Index station IDs: '+str(sorted({r['station'] for r in rows if type(r.get('station')) is int})))
            log('Error entries: '+str(len(snapshot.get('errors',[]))))
            for product in PRODUCTS:
                matching=[r for r in rows if r.get('product')==product]
                if not matching:
                    log(product+': no indexed summary');continue
                entry=max(matching,key=lambda r:str(r.get('acquisition_time','')))
                key=entry['key']
                if not isinstance(key,str) or not re.fullmatch(r'[A-Za-z0-9_]{1,200}',key):
                    raise ValueError('Unexpected summary key format')
                summary=json.loads(get('/api/summary?'+urlencode({'key':key}),16*1024*1024))
                norm=summary.get('normalization')
                exposure=summary.get('exposure') or {}
                basis=exposure.get('exposure_basis')
                if basis not in ('task0_parsed_acquisition_span','simulated_recorded_timestamp_span'):
                    basis='absent/other'
                log(f'{product}: {len(matching)} indexed; sampled one; rate_density_v1={norm=="rate_density_v1"}; exposure_basis={basis}')
            log('Read-only audit complete. No new server, browser, refresh, deployment or scheduler changes.')
            status=0
        except Exception as exc:
            log('Stop: '+type(exc).__name__+' (inspect private service status if needed)')
    return status
if __name__=='__main__': raise SystemExit(main())
