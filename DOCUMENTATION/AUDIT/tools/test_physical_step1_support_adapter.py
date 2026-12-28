import unittest
import physical_step1_support_adapter as m

class SupportTests(unittest.TestCase):
    def test_exact_support(self):
        for count in (2,9,10,16,100):
            self.assertEqual(m.support_failure([f"ValueError: Tsum calibration has {count} disconnected strip groups"]),"disconnected_timing_graph")
        self.assertIsNone(m.support_failure(["ValueError: Tsum calibration has 1 disconnected strip groups"]))
        self.assertIsNone(m.support_failure(["FileNotFoundError: calibration missing"]))
        self.assertEqual(m.support_failure(["ValueError: Empty coincidence acquisition has no reconstructible calibration population"]),"empty_coincidence")
        reference="Insufficient calibration reference: No compatible original Task 2 calibration within 48 hours for mi0126361011701"
        self.assertEqual(m.support_failure([reference],77),"missing_calibration_reference")
        self.assertIsNone(m.support_failure([reference],1))
    def test_prior_failure_identity(self):
        log="2026-12-17T08:32:14Z [CRON_RUN] command=guide\n2026-12-17T08:32:17Z [CRON_OUTPUT] ValueError: Tsum calibration has 16 disconnected strip groups\n2026-12-17T08:32:17Z [CRON_OUTPUT] subprocess.CalledProcessError: script_2_clean_to_cal.py mi0126351001747\n2026-12-17T08:32:17Z [CRON_RUN] status=failed\n"
        self.assertEqual(m.prior_failure(log,"mi0126351001747"),"disconnected_timing_graph")
        self.assertIsNone(m.prior_failure(log,"mi0126351001748"))
        self.assertIsNone(m.prior_failure(log.replace("status=failed","status=ok"),"mi0126351001747"))

if __name__=="__main__":unittest.main()
