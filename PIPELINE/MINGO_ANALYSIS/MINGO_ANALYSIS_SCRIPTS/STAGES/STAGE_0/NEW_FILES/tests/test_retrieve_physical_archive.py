import datetime
import io
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import retrieve_physical_archive as m

class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.name="mi0126350171747.dat"
    def archive(self,names):
        archive=self.root/"data.tar.gz"
        with tarfile.open(archive,"w:gz") as tar:
            for name in names:
                member=tarfile.TarInfo(name);member.size=4
                tar.addfile(member,io.BytesIO(b"abc\n"))
        return archive
    def test_exact_member(self):
        target=self.root/self.name
        digest=m.extract(self.archive([self.name]),target)
        self.assertEqual(target.read_bytes(),b"abc\n")
        self.assertEqual(digest,m.sha(target))
    def test_wrong_member(self):
        with self.assertRaises(RuntimeError):m.extract(self.archive(["../"+self.name]),self.root/self.name)
    def test_multiple_members(self):
        with self.assertRaises(RuntimeError):m.extract(self.archive([self.name,"extra"]),self.root/self.name)
    def test_truncated_gzip(self):
        path=self.archive([self.name]);path.write_bytes(path.read_bytes()[:-5])
        with self.assertRaises((EOFError,OSError)):m.extract(path,self.root/self.name)
    def test_connection_classification(self):
        self.assertEqual(m.failure_category(b"ssh: connect to host: No route to host"),"no route to host")
        self.assertEqual(m.failure_category(b"Permission denied (publickey)."),"authentication denied")
    def test_exclude_newest_history_and_wrong_station(self):
        def parse(name,station):
            if not name.startswith("mi0"+station):raise ValueError()
            return int(name[4:])
        items=[{"name":"mi01"+f"{n:011d}"+".dat.tar.gz"} for n in (1,2,3,4,5)]
        inventory={"newest":"mi0100000000005.dat","archives":items}
        self.assertEqual(m.select(inventory,"1",{4},2,parse,lambda name:True),items[2])
        self.assertIsNone(m.select(inventory,"1",{3,4},2,parse,lambda name:True))

    def test_scoped_raw_retrieval(self):
        repo=self.root
        stage=repo/"PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES"
        script=stage/"STAGE_0/NEW_FILES/bring_data_and_config_files.sh"
        script.parent.mkdir(parents=True)
        script.touch()
        raw=(f"DATAFLOW_ROOT={repo}\nMASTER_STAGE_ROOT={stage}\n"
             "*/15 * * * * /bin/bash $DATAFLOW_ROOT/CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/ORCHESTRATION/CRON_RUN_LOGGED/cron_run_logged.sh "
             "$DATAFLOW_ROOT/CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/CRON_LOGS/MAIN_ANALYSIS/STAGE_0/NEW_FILES/bring_data_and_config_files_1.log -- /bin/bash $MASTER_STAGE_ROOT/STAGE_0/NEW_FILES/bring_data_and_config_files.sh 1\n").encode()
        self.assertEqual(m.legacy_schedule(raw,repo),[{"station":"1","route":"pinned raw-only"}])
        self.assertEqual(m.legacy_schedule(raw.replace(b"_1.log",b"_3.log").replace(b".sh 1",b".sh 3"),repo)[0]["station"],"3")
        with self.assertRaises(RuntimeError):m.legacy_schedule(raw.replace(b".sh 1",b".sh 1; other"),repo)
        with self.assertRaises(RuntimeError):m.legacy_schedule(raw+b"* * * * * /bin/bash /x/guide_raw_to_corrected.sh 1\n",repo)

    def test_rendered_setup_wrappers(self):
        repo=self.root
        stage=repo/"PIPELINE/MINGO_ANALYSIS/MINGO_ANALYSIS_SCRIPTS/STAGES"
        script=stage/"STAGE_0/NEW_FILES/bring_data_and_config_files.sh"
        script.parent.mkdir(parents=True)
        script.touch()
        gate=str(repo/"CONTEXTUAL/CONFIG/SETUP/run-job.sh")
        wrapper=str(repo/"CONTEXTUAL/OPERATIONS/OPERATIONS_SCRIPTS/ORCHESTRATION/CRON_RUN_LOGGED/cron_run_logged.sh")
        log=str(repo/"CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/CRON_LOGS/MAIN_ANALYSIS/STAGE_0/NEW_FILES/bring_data_and_config_files_1.log")
        command="/bin/bash "+str(script)+" 1"
        logger="/bin/bash "+wrapper+" "+log+" -- "
        setup="/bin/bash "+gate+" -- "
        for prefix in (setup+logger,logger+setup,setup,logger):
            raw=("*/15 * * * * "+prefix+command+"\n").encode()
            self.assertEqual(m.legacy_schedule(raw,repo),[{"station":"1","route":"pinned raw-only"}])
        braces="$"+chr(123)+"MASTER_STAGE_ROOT"+chr(125)
        raw=("*/15 * * * * "+setup+logger+command.replace(str(stage),braces)+"\n").encode()
        self.assertEqual(m.legacy_schedule(raw,repo)[0]["station"],"1")
        with self.assertRaises(RuntimeError):
            m.legacy_schedule(("*/15 * * * * "+setup+logger+command+" ; echo unsafe\n").encode(),repo)

if __name__=="__main__":unittest.main()
