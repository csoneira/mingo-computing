"""Focused numerical and HTTP smoke tests for the cache-first dashboard."""
import json
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.request import urlopen

import numpy as np

from ..refresh import histogram, columns_for, cache_directory, write_json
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

    def test_mask_order(self):
        raw=columns_for("raw")
        clean=columns_for("cleaned")
        self.assertEqual(len(raw),64)
        self.assertEqual([x[1] for x in clean],[i//2 for i in range(64)])
        self.assertEqual(columns_for("calibrated")[-1][:2],("p4_s4_tdif_cal",15))
        self.assertEqual(columns_for("listed")[-1][:2],("p4_qsum",3))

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
