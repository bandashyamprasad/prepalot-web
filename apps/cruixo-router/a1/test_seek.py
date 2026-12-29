"""Checks seek.py against a pretend Oracle. Run: python3 apps/cruixo-router/a1/test_seek.py"""
import os, tempfile, unittest
import seek


class Error(Exception):
    def __init__(self, status, code="", message=""):
        self.status, self.code, self.message = status, code, message


class Fake:
    def __init__(self, machines=(), disk=150, launch_error=None, mail_fails=False, home=True):
        self.machines, self.disk, self.launch_error, self.mail_fails, self.home = list(machines), disk, launch_error, mail_fails, home
        self.launches, self.mails, self.places = 0, [], []

    def arm_machines(self): return self.machines
    def in_home_region(self): return self.home
    def disk_used_gb(self): return self.disk

    def launch(self, fault_domain):
        self.places.append(fault_domain)
        self.launches += 1
        if self.launch_error:
            raise self.launch_error

    def mail(self, title, body):
        if self.mail_fails:
            raise RuntimeError("down")
        self.mails.append(title)


class SeekTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        seek.STATE_DIR, seek.PUBLIC = self.dir.name, os.path.join(self.dir.name, "a1")
        self.state, self.now = {}, 1_000_000.0

    def tearDown(self):
        self.dir.cleanup()

    def run_once(self, cloud, after=0):
        self.now += after
        try:
            seek.step(cloud, self.state, self.now)
        except Exception as e:
            seek.failed(self.state, e, self.now)

    def done(self):
        return os.path.exists(os.path.join(self.dir.name, "done"))

    def test_already_have_one(self):
        cloud = Fake(machines=["RUNNING"])
        self.run_once(cloud)
        self.run_once(cloud, 300)
        self.assertEqual((cloud.launches, len(cloud.mails), self.done()), (0, 1, True))

    def test_no_room_then_success_then_never_again(self):
        cloud = Fake(launch_error=Error(500, "InternalError", "Out of host capacity."))
        self.run_once(cloud)
        self.assertEqual(self.state["status"], "no room at Oracle yet")
        cloud.launch_error = None
        self.run_once(cloud, 300)
        cloud.machines = ["PROVISIONING"]
        self.run_once(cloud, 300)
        cloud.machines = ["RUNNING"]
        self.run_once(cloud, 300)
        cloud.machines = []  # even if it is deleted later
        self.run_once(cloud, 300)
        self.assertEqual((cloud.launches, self.done()), (2, True))
        self.assertEqual(cloud.mails[-1], "Oracle: the bigger machine is ready")
        self.assertEqual(len(cloud.mails), 2)  # the test mail and the good news

    def test_accepted_but_gone_does_not_ask_again(self):
        cloud = Fake()
        self.run_once(cloud)
        self.run_once(cloud, 3600)
        self.assertEqual((cloud.launches, self.done()), (1, True))

    def test_mail_down_keeps_trying_the_mail_only(self):
        cloud = Fake(machines=["RUNNING"], mail_fails=True)
        self.run_once(cloud)
        self.assertFalse(self.done())
        cloud.mail_fails = False
        self.run_once(cloud, 300)
        self.assertEqual((cloud.launches, len(cloud.mails), self.done()), (0, 1, True))

    def test_too_many_requests_pauses_longer_each_time(self):
        cloud = Fake(launch_error=Error(429, "TooManyRequests"))
        self.run_once(cloud)
        self.run_once(cloud, 300)
        self.assertEqual(cloud.launches, 1)
        self.run_once(cloud, 3600)
        self.assertEqual(self.state["slow"], 7200)
        self.assertEqual((self.state["gap"], self.state["too_many"]), (1200, 2))

    def test_steady_pace_in_every_fault_domain(self):
        cloud = Fake(launch_error=Error(500, "InternalError", "Out of host capacity."))
        for _ in range(4):
            self.run_once(cloud, 60)
        self.assertEqual(set(cloud.places), set(seek.FAULT_DOMAINS))
        self.assertTrue(290 <= seek.pause(self.state, self.now) <= 340)

    def test_never_past_the_free_disk_or_away_from_home(self):
        for cloud in (Fake(disk=154), Fake(home=False)):
            self.run_once(cloud, 300)
            self.assertEqual(cloud.launches, 0)


if __name__ == "__main__":
    unittest.main(verbosity=1)
