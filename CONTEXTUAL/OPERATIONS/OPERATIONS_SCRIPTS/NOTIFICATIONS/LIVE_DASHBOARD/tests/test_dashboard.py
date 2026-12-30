"""Focused numerical and HTTP smoke tests for the cache-first dashboard."""
import json
import os
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.request import urlopen

import numpy as np
import pandas as pd

from ..refresh import histogram, columns_for, cache_directory, write_json, summarize, summary_key, refresh, PRODUCTS, product_directory, product_paths
from ..refresh import latest_execution, execution, station_coverage, station_queue_state, PublishedProduct
from ..recorded_exposure import parse_recorded_exposure, verified_population_exposure
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.histogram_rates import normalize_histogram
from PIPELINE.MINGO_ANALYSIS.MINGO_ANALYSIS_SCRIPTS.SUPPORT.SHARED_CODE.essential_progress import append_observation, task_progress
from ..server import handler
from .. import server as dashboard_server
from ..live_worker import update_connectivity
from http.server import ThreadingHTTPServer


class DashboardTests(unittest.TestCase):
    def test_execution_duration_pairs_each_attempt_without_inference(self):
        import csv
        name="mi0126317171353"
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"metadata").mkdir()
            with (root/"metadata/task_2.csv").open("w",newline="") as stream:
                writer=csv.writer(stream)
                writer.writerow(("acquisition","execution_date","completion_fraction","active_retention_fraction"))
                writer.writerows([
                    (name,"2026-01-01T00:00:00+00:00",0,""),
                    (name,"2026-01-01T00:00:04+00:00",.4,""),
                    (name,"2026-01-01T00:00:10.500000+00:00",1,.8),
                    (name,"2026-01-01T00:00:30+00:00",0,""),
                    (name,"2026-01-01T00:00:36+00:00",-1,""),
                    ("mi0126317171354","2026-01-01T00:00:40+00:00",1,.9),
                    ("mi0126317171355","2026-01-01T00:00:50+00:00",0,""),
                    ("mi0126317171355","2026-01-01T00:00:50+00:00",1,.9),
                ])
            rows=execution(root,1)
            self.assertEqual([r["duration_s"] for r in rows],[None,None,10.5,None,6.0,None,None,None])

    def test_bounded_diagnostics_only_expose_allowlisted_sanitized_lines(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);summary=root/"operational_summary.txt";summary.write_text("Recent issues\n")
            log=root/dashboard_server.LOGS["database_2"];log.parent.mkdir(parents=True)
            log.write_text("INFO routine\nERROR failed at /private/input.dat\nWARN password=example\n")
            with patch.object(dashboard_server,"SUMMARY",summary),patch.object(dashboard_server,"LOG_ROOT",root):
                self.assertEqual(dashboard_server.diagnostic_summary()["summary"],"Recent issues\n")
                lines=dashboard_server.diagnostic_tail("database_2")["lines"]
                self.assertEqual(lines,["ERROR failed at <PATH>","[sensitive line omitted]"])
                with self.assertRaises(KeyError):
                    dashboard_server.diagnostic_tail("../database_2")

    def test_station_queue_state_preserves_missing_vs_empty(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"station";root.mkdir()
            (root/"working").mkdir();(root/"working"/"acquisition").mkdir()
            (root/"inbox").mkdir()
            rows=station_queue_state({0,1},{1:root})
            self.assertEqual(rows,[{"station":0,"inbox":None,"working":None,"deferred":None},
                                   {"station":1,"inbox":0,"working":1,"deferred":None}])

    def test_connectivity_cache_uses_fixed_stations_and_five_minute_ttl(self):
        with tempfile.TemporaryDirectory() as d:
            cache=Path(d);calls=[];clock=[1000]
            def observe(station):
                calls.append(station)
                return {"station":station,"ssh":"unknown"}
            update_connectivity(cache,now=lambda:clock[0],observe=observe)
            self.assertEqual(calls,[1,2,3,4])
            clock[0]=1100
            update_connectivity(cache,now=lambda:clock[0],observe=observe)
            self.assertEqual(len(calls),4)
            clock[0]=1301
            update_connectivity(cache,now=lambda:clock[0],observe=observe)
            self.assertEqual(len(calls),8)

    def test_station_coverage_distinguishes_unavailable_stale_and_observed(self):
        time="2026-12-14T08:00:00+00:00"
        rows=[dict(station=1,task=4,time=time,completion=1),
              dict(station=1,task=2,time="2026-12-14T09:00:00+00:00",completion=.6)]
        sources=[dict(station=station,task=i,state="ok" if station==1 else "stale")
                 for station in (1,2) for i in range(5)]
        coverage=station_coverage(range(5),{1:Path("/a"),2:Path("/b")},rows,sources,[])
        self.assertEqual([r["station"] for r in coverage],list(range(5)))
        self.assertEqual([r["coverage_state"] for r in coverage],
                         ["root unavailable","metadata observed","source stale","root unavailable","root unavailable"])
        self.assertEqual(coverage[1]["latest_task4_completion"],time)
        self.assertEqual(coverage[1]["latest_execution"],"2026-12-14T09:00:00+00:00")
        self.assertIsNone(coverage[0]["latest_execution"])
        self.assertIsNone(coverage[2]["latest_task4_completion"])

    def test_progress_metadata_is_durable_and_legacy_compatible(self):
        import csv
        from CONTEXTUAL.OPERATIONS.OPERATIONS_SCRIPTS.NOTIFICATIONS.STATUS_GUI.step1_status_timeline_gui import _parse_completion, _completion_label
        name="mi0126317171353"
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"station"; root.mkdir()
            (root/"metadata").mkdir()
            path=root/"metadata"/"task_2.csv"
            append_observation(path,[name],0)
            report=task_progress(path,"1",[Path("cleaned_"+name+".parquet")],2)
            report(0.2)
            report(0.6)
            with self.assertRaises(ValueError):
                report(0.5)
            with self.assertRaises(ValueError):
                report(1)
            rows=execution(root,1)
            self.assertEqual([r["completion"] for r in rows],[0,0.2,0.6])
            self.assertEqual(latest_execution(rows)[0]["completion"],0.6)
            self.assertTrue(all(r["retention"] is None for r in rows))
            with path.open("a",newline="") as stream:
                csv.writer(stream).writerow(("mi0126317171354","2026-01-01T00:00:00+00:00",-1,""))
            self.assertIn(-1,[r["completion"] for r in execution(root,1)])
            append_observation(path,[name],1,.42)
            self.assertEqual(latest_execution(execution(root,1))[-1]["retention"],.42)
            self.assertEqual(_parse_completion("0.6"),.6)
            self.assertEqual(_completion_label(.6),"60%")
            self.assertEqual(_parse_completion("-1"),-1)
            with self.assertRaises(ValueError):
                _parse_completion("1.1")

    def test_latest_execution_distinguishes_start_failure_and_retention(self):
        def row(name,task,time,completion,retention=None,station=1):
            return dict(station=station,acquisition=name,task=task,time=time,
                        completion=completion,retention=retention)
        a="2026-12-16T08:00:00+00:00"
        b="2026-12-16T09:00:00+00:00"
        rows=[row("small",2,a,0),row("small",2,a,-1),
              row("large",2,b,0),row("large",2,b,1,.12),
              row("other",2,b,0),row("retry",1,b,1,.7),
              row("retry",1,a,-1),row("large",2,b,1,.9,2)]
        latest={(r["station"],r["acquisition"],r["task"]):r for r in latest_execution(rows)}
        self.assertEqual(len(latest),5)
        self.assertEqual(latest[(1,"small",2)]["completion"],-1)
        self.assertIsNone(latest[(1,"small",2)]["retention"])
        self.assertEqual(latest[(1,"large",2)]["retention"],.12)
        self.assertEqual(latest[(1,"other",2)]["completion"],0)
        self.assertEqual(latest[(1,"retry",1)]["completion"],1)
        self.assertEqual(latest[(2,"large",2)]["retention"],.9)

    def test_quantile_reference_and_conservation(self):
        v=np.array([0,1,2,3,4,10,50,100,np.nan,np.inf,999.])
        active=np.array([True]*10+[False])
        h=histogram(v,active,4)
        self.assertEqual(h["edges"],[0,1.75,3.5,20,100])
        self.assertEqual(h["counts"],[2,2,2,2])
        self.assertEqual((h["n_valid"],h["n_nonfinite"],h["n_inactive"]),(8,2,1))
        normalized=normalize_histogram(h,20,"ns")
        self.assertAlmostEqual(float(np.dot(normalized["rate_density"],normalized["bin_widths"])),8/20)
        self.assertEqual(normalized["selected_rate_hz"],0.4)

    def test_physical_rate_normalization(self):
        h={"kind":"density","edges":[0,1,3],"counts":[100,100],"n_valid":200}
        a=normalize_histogram(h,100,"fC")
        self.assertEqual(a["rate_density"],[1,.5])
        self.assertEqual(a["selected_rate_hz"],2)
        self.assertEqual(a["ordinate_unit"],"Hz/fC")
        self.assertEqual(normalize_histogram(h,200,"fC")["rate_density"],[.5,.25])
        double=dict(h,counts=[200,200],n_valid=400)
        self.assertEqual(normalize_histogram(double,200,"fC")["rate_density"],a["rate_density"])
        self.assertEqual(normalize_histogram(double,100,"fC")["rate_density"],[2,1])
        self.assertIsNone(normalize_histogram(h,None,"fC")["rate_density"])
        self.assertEqual(normalize_histogram(histogram([1,1,2],[True]*3,discrete=True),2,"unit")["category_rate_hz"],[1,.5])
        self.assertEqual(normalize_histogram(histogram([0],[False]),10,"ns")["selected_rate_hz"],0)
        for exposure in (0,-1,float("nan"),float("inf"),True):
            with self.assertRaises(ValueError):
                normalize_histogram(h,exposure,"fC")
        with self.assertRaises(ValueError):
            normalize_histogram(dict(h,edges=[0,1,1]),100,"fC")

    def test_original_dat_exposure_and_population(self):
        name="mi0126317171353"
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"station";root.mkdir()
            (root/".essential-step1-v3-station-1").touch()
            lake,archive=product_paths(root,"raw",name)
            archive.parent.mkdir(parents=True)
            lake.parent.mkdir(parents=True)
            dat=root/"completed"/name/(name+".dat")
            rows=[]
            for sec,trigger in ((0,3),(2,1),(3,2),(7,1),(9,3)):
                rows.append("2026 1 1 0 0 "+str(sec)+" "+str(trigger)+" "+" ".join(["1"]*64))
            dat.write_text("# fixture\n"+"\n".join(rows)+"\n")
            frame=pd.DataFrame({"event_id":[3,5],"datetime":pd.to_datetime(["2026-01-01T00:00:02","2026-01-01T00:00:07"]),"acquisition_type":[1,1]})
            frame.to_parquet(archive,index=False)
            os.link(archive,lake)
            view=PublishedProduct(root,1,name,"raw")
            actual=view.read("raw",["datetime","acquisition_type"])
            exp=view.exposure(actual,"raw")
            self.assertEqual(exp["exposure_seconds"],10)
            self.assertFalse(exp["exposure_is_measured_live_time"])
            self.assertEqual(exp["trigger_population"],"coincidence")
            self.assertIsNone(view.exposure(actual.iloc[:1],"raw")["exposure_seconds"])
            parsed=parse_recorded_exposure(dat,1)
            st=pd.DataFrame({"event_id":[4],"datetime":pd.to_datetime(["2026-01-01T00:00:03"]),"acquisition_type":[2]})
            self.assertEqual(verified_population_exposure(parsed,st,"selftrigger_raw")["exposure_seconds"],10)
            self.assertIsNone(verified_population_exposure(parsed,st,"raw")["exposure_seconds"])
            dat.write_text(dat.read_text()+"# changed\n")
            with self.assertRaisesRegex(RuntimeError,"Archived DAT"):
                view.verify_unchanged()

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

    def test_independent_publication_and_idle_reuse(self):
        # The guide may have linked one completed Task0 product while a group
        # publication guard still exists. Unrelated files are not prerequisites.
        name="mi0126317171353"
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"station"; root.mkdir()
            (root/".essential-step1-v3-station-1").touch()
            (root/"working").mkdir()
            (root/"working/.publishing").mkdir()
            (root/"metadata").mkdir()
            for product in PRODUCTS:
                product_directory(root,product).mkdir(parents=True,exist_ok=True)
            frame=pd.DataFrame(dict(event_id=[0,1],datetime=pd.to_datetime(["2026-01-01","2026-01-01"]),
                acquisition_type=["real","real"],param_hash=["",""],
                activity_64bit_pre=np.array([1,1],dtype=np.uint64),
                activity_64bit_filter=np.array([1,1],dtype=np.uint64),
                activity_64bit_pos=np.array([1,1],dtype=np.uint64),
                **{c:[1.,2.] for c,_,_ in columns_for("raw")}))
            def publish(product,frame):
                lake,archive=product_paths(root,product,name)
                archive.parent.mkdir(parents=True,exist_ok=True)
                frame.to_parquet(archive,index=False)
                os.link(archive,lake)
            publish("raw",frame)
            # Residuals have a real dependency on fitted; no attempt to read yet.
            publish("fitted_science",pd.DataFrame({"event_id":[0,1]}))
            args=SimpleNamespace(station_root=[f"1={root}"],cache=Path(d)/"cache",
                bins=10,limit=5,max_new=14,calibration_limit=100,parameter_limit=2000,
                sim_days=7,simulation_times=None,registry=None,mesh=None,backfill=True,
                minimum_free_bytes=0,quiet=True,expected_stations=range(5))
            first=refresh(args)
            self.assertEqual((first["built"],first["reused"],first["deferred"]),(1,0,1))
            self.assertEqual(first["errors"],[])
            self.assertEqual(first["execution_latest"],[])
            self.assertEqual([r["coverage_state"] for r in first["station_coverage"]],
                ["root unavailable","metadata incomplete","root unavailable","root unavailable","root unavailable"])
            self.assertEqual([r["state"] for r in first["execution_sources"]],["missing"]*5)
            self.assertEqual([r["product"] for r in first["index"]],["raw"])
            with patch("pandas.read_parquet",side_effect=AssertionError("Unchanged Parquet reread")):
                second=refresh(args)
            self.assertEqual((second["built"],second["reused"],second["deferred"]),(0,1,1))
            self.assertEqual(second["index"],first["index"])
            # New independent file, same acquisition: only the new file is read.
            publish("selftrigger_raw",frame)
            actual=pd.read_parquet
            calls=[]
            def tracked(path,*a,**kw):
                calls.append(Path(path).name)
                return actual(path,*a,**kw)
            with patch("pandas.read_parquet",side_effect=tracked):
                third=refresh(args)
            self.assertEqual((third["built"],third["reused"]),(1,1))
            self.assertEqual(calls,["selftrigger_raw_"+name+".parquet"])
            self.assertEqual(third["errors"],[])
            # A lake file without the producer's archive hard link must not be read.
            lake,_=product_paths(root,"cleaned",name)
            frame.to_parquet(lake,index=False)
            with patch("pandas.read_parquet",side_effect=AssertionError("Orphan product read")):
                fourth=refresh(args)
            self.assertEqual(fourth["built"],0)
            self.assertTrue(any("cleaned" in e for e in fourth["errors"]))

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
            def exposure(self,frame,product):
                return {"exposure_seconds":10}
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
            write_json(cache/"index.json",{"updated":"2026-12-19T00:00:00Z",
                "index":[{"key":"0_raw_mi0000001000000"}],
                "execution":[{"task":2}],"simulation":[{"step":0}],
                "calibration":[
                    {"station":1,"family":"qf_pedestal","coefficient":"","element":"P1s1","value":90},
                    {"station":2,"family":"tsum_offset_ns","coefficient":"","element":"P2s4","value":.2}]})
            write_json(cache/"0_raw_mi0000001000000.json",{"histograms":{}})
            with ThreadingHTTPServer(("127.0.0.1",0),handler(cache)) as http:
                t=threading.Thread(target=http.serve_forever,daemon=True);t.start()
                try:
                    url=f"http://127.0.0.1:{http.server_port}"
                    with urlopen(url+"/",timeout=3) as r:
                        self.assertIn(b"MINGO Live Dashboard",r.read())
                    with urlopen(url+"/api/index",timeout=3) as r:
                        core=json.load(r)
                        self.assertEqual(len(core["index"]),1)
                        self.assertNotIn("calibration",core)
                        self.assertNotIn("simulation",core)
                    with urlopen(url+"/api/view/calibration?station=2&family=tsum_offset_ns&coefficient=",timeout=3) as r:
                        view=json.load(r)
                        self.assertEqual(view["selection"]["station"],"2")
                        self.assertEqual(len(view["calibration"]),1)
                        self.assertEqual(view["calibration"][0]["element"],"P2s4")
                    with urlopen(url+"/api/view/simulation",timeout=3) as r:
                        self.assertEqual(len(json.load(r)["simulation"]),1)
                    with urlopen(url+"/api/connectivity",timeout=3) as r:
                        self.assertEqual(json.load(r)["stations"],[])
                    with patch.object(dashboard_server,"stage0_timeline",return_value={"days":[{"day":"2026-11-03","acquisitions":2}]}):
                        with urlopen(url+"/api/stage0-timeline?station=2",timeout=3) as r:
                            self.assertEqual(json.load(r)["days"][0]["acquisitions"],2)
                    with urlopen(url+"/api/summary?key=0_raw_mi0000001000000",timeout=3) as r:
                        self.assertEqual(json.load(r),{"histograms":{}})
                    from urllib.error import HTTPError
                    with self.assertRaises(HTTPError) as exc:
                        urlopen(url+"/api/summary?key=../index",timeout=3)
                    self.assertEqual(exc.exception.code,404)
                    with self.assertRaises(HTTPError) as exc:
                        urlopen(url+"/api/log-tail?key=../database_2",timeout=3)
                    self.assertEqual(exc.exception.code,404)
                finally:
                    http.shutdown();t.join(timeout=3)

    def test_snapshot_reader_during_atomic_replacements(self):
        with tempfile.TemporaryDirectory() as d:
            cache=Path(d)
            write_json(cache/"index.json",{"updated":"0","index":[],"errors":[]})
            with ThreadingHTTPServer(("127.0.0.1",0),handler(cache)) as http:
                thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start()
                try:
                    def replace():
                        for i in range(1,80):
                            write_json(cache/"index.json",{"updated":str(i),"index":[],"errors":[]})
                    writer=threading.Thread(target=replace);writer.start()
                    for _ in range(80):
                        with urlopen(f"http://127.0.0.1:{http.server_port}/api/index") as response:
                            self.assertIn("updated",json.load(response))
                    writer.join(timeout=5)
                    self.assertFalse(writer.is_alive())
                finally:
                    http.shutdown();thread.join(timeout=3)


if __name__=="__main__":
    unittest.main()
