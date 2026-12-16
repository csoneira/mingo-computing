"""Focused numerical and HTTP smoke tests for the cache-first dashboard."""
import json
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.request import urlopen

import numpy as np
import pandas as pd

from ..refresh import histogram, columns_for, cache_directory, write_json, summarize, summary_key
from ..server import handler
from http.server import ThreadingHTTPServer


class DashboardTests(unittest.TestCase):
    def test_quantile_reference_and_conservation(self):
        v=np.array([0,1,2,3,4,10,50,100,np.nan,np.inf,999.])
        active=np.array([True]*10+[False])
        h=histogram(v,active,4)
        self.assertEqual(h["edges"],[0,1.75,3.5,20,100])
        self.assertEqual(h["counts"],[2,2,2,2])
        self.assertEqual((h["n_valid"],h["n_nonfinite"],h["n_inactive"]),(8,2,1))
        density=np.array(h["counts"])/(h["n_valid"]*np.diff(h["edges"]))
        self.assertAlmostEqual(float(np.dot(density,np.diff(h["edges"]))),1.)

    def test_constant_empty_discrete_and_rejection(self):
        h=histogram([0,0,0],[True,True,False])
        self.assertEqual(h["counts"],[2])
        self.assertEqual(h["edges"],[-.5,.5])
        self.assertEqual(histogram([0],[False])["n_valid"],0)
        self.assertEqual(histogram([1,1,2],[True]*3,discrete=True)["counts"],[2,1])
        pre=np.array([True,True,True]); pos=np.array([True,False,True])
        self.assertEqual(histogram([1,2,3],pre&~pos)["median"],2)

    def test_signature_addressed_keys(self):
        a={"version":1,"bins":100,"signatures":{"raw":[1,2,3,4,5]}}
        b={"bins":100,"signatures":{"raw":[1,2,3,4,5]},"version":1}
        k=summary_key(1,"raw","mi0126317171353",a,immutable=True)
        self.assertEqual(k,summary_key(1,"raw","mi0126317171353",b,immutable=True))
        b["signatures"]["raw"][4]=6
        self.assertNotEqual(k,summary_key(1,"raw","mi0126317171353",b,immutable=True))
        self.assertTrue(k.replace("_","").isalnum())

    def test_mask_order(self):
        raw=columns_for("raw")
        clean=columns_for("cleaned")
        self.assertEqual(len(raw),64)
        self.assertEqual([x[1] for x in clean],[i//2 for i in range(64)])
        self.assertEqual(columns_for("calibrated")[-1][:2],("p4_s4_tdif_cal",15))
        self.assertEqual(columns_for("listed")[-1][:2],("p4_qsum",3))

    def test_science_sidecar_exact_schema_and_shuffled_ids(self):
        # Scientific companion intentionally lacks all identity fields except event_id.
        # Accepted primary event 10 must select residual 7, not the first stored row.
        from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_columns import science_columns
        primary=pd.DataFrame(dict(event_id=[10,20],datetime=pd.to_datetime(["2025-01-01","2025-01-01"]),
            acquisition_type=["simulation","simulation"],param_hash=["reference","reference"],
            activity_1bit_pre=np.array([1,1],dtype=np.uint8),
            activity_1bit_filter=np.array([1,0],dtype=np.uint8),
            activity_1bit_pos=np.array([1,0],dtype=np.uint8),
            track_fit_accepted=[True,False]))
        science=pd.DataFrame({"event_id":[20,10],**{c:[99.,7.] for c in science_columns()[1:]}})
        self.assertEqual(tuple(science.columns),science_columns())
        class View:
            def read(self,product,columns):
                frame=primary if product=="fitted" else science
                return frame.loc[:,list(dict.fromkeys(("event_id",*columns)))].copy()
            def verify_unchanged(self):
                pass
        summary=summarize(View(),"fitted_science",100)
        self.assertEqual(summary["param_hashes"],["reference"])
        self.assertEqual(summary["n_rows"],2)
        self.assertEqual(len(summary["histograms"]),24)
        for record in summary["histograms"].values():
            h=record["populations"]["accepted"]
            self.assertEqual((h["n_valid"],h["n_inactive"],h["median"]),(1,1,7.))
        science.loc[0,"event_id"]=30
        with self.assertRaisesRegex(ValueError,"Event population mismatch"):
            summarize(View(),"fitted_science",100)

    def test_cache_disjoint_and_http(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"source"; root.mkdir()
            with self.assertRaises(ValueError):
                cache_directory(root/"cache",[root])
            cache=cache_directory(Path(d)/"cache",[root])
            write_json(cache/"index.json",{"index":[{"key":"0_raw_mi0000001000000"}]})
            write_json(cache/"0_raw_mi0000001000000.json",{"histograms":{}})
            with ThreadingHTTPServer(("127.0.0.1",0),handler(cache)) as http:
                t=threading.Thread(target=http.serve_forever,daemon=True);t.start()
                try:
                    url=f"http://127.0.0.1:{http.server_port}"
                    with urlopen(url+"/",timeout=3) as r:
                        self.assertIn(b"MINGO Live Dashboard",r.read())
                    with urlopen(url+"/api/index",timeout=3) as r:
                        self.assertEqual(len(json.load(r)["index"]),1)
                    with urlopen(url+"/api/summary?key=0_raw_mi0000001000000",timeout=3) as r:
                        self.assertEqual(json.load(r),{"histograms":{}})
                    from urllib.error import HTTPError
                    with self.assertRaises(HTTPError) as exc:
                        urlopen(url+"/api/summary?key=../index",timeout=3)
                    self.assertEqual(exc.exception.code,404)
                finally:
                    http.shutdown();t.join(timeout=3)


if __name__=="__main__":
    unittest.main()
