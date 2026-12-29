"""Asks for the bigger free Oracle machine about every five minutes. A service on cruixo-routes keeps this running.

The machine signs in as itself, so there is no key here. Oracle ids are looked up at run time.
It asks for one size only, and once Oracle has accepted a request it never asks again.
"""
import base64, datetime as dt, json, os, random, sys, time, urllib.request

STATE_DIR = os.environ.get("A1_STATE", "/var/lib/a1-seek")
PUBLIC = os.environ.get("A1_PUBLIC", "/srv/router/www/a1")
SHAPE, OCPUS, MEMORY_GB, DISK_GB, DISK_LIMIT_GB = "VM.Standard.A1.Flex", 2, 12, 47, 200
NAME, TOPIC = "cruixo-routes-a1", "a1-found"
# One request a try, each time for a different place. Hyderabad has one availability domain with three
# fault domains; None lets Oracle choose among them.
FAULT_DOMAINS = (None, "FAULT-DOMAIN-1", "FAULT-DOMAIN-2", "FAULT-DOMAIN-3")
# Seconds between tries. At 90, Oracle said "too many requests" on 29 Dec 2026 at once, so it is 300, which it has
# accepted. Each further "too many requests" doubles it, and it never comes back down by itself.
GAP, SLOWEST_GAP = 300, 1800
SCRIPT = "#include\nhttps://raw.githubusercontent.com/bandashyamprasad/prepalot-web/main/apps/cruixo-router/cloud-init.yaml\n"


def load():
    try:
        with open(os.path.join(STATE_DIR, "state.json")) as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save(state):
    path = os.path.join(STATE_DIR, "state.json")
    with open(path + ".new", "w") as f:
        json.dump(state, f)
    os.replace(path + ".new", path)


def stamp(now):
    return dt.datetime.fromtimestamp(now, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def report(state, text, now):
    """What anyone may see at /a1: no ids, no address."""
    state["status"] = text
    print(text)
    try:
        with open(PUBLIC, "w") as f:
            json.dump({"status": text, "at": stamp(now), "tries": state.get("tries", 0),
                       "mail_sent": state.get("mail_ok", False), "too_many_requests": state.get("too_many", 0),
                       "seconds_between": max(state.get("gap", GAP), GAP)}, f)
    except OSError as e:
        print("could not write the status:", e)


def send(cloud, state, title, body):
    try:
        cloud.mail(title, body)
        state["mail_ok"] = True
        return True
    except Exception as e:  # a failed mail must never stop the search or repeat a launch
        print("mail failed:", getattr(e, "code", None) or e)
        return False


def finish(state):
    open(os.path.join(STATE_DIR, "done"), "w").close()


def follow(cloud, state, machine, now):
    """A machine exists or was asked for. Wait for it, tell Shyam once, and stop for good."""
    if machine == "RUNNING":
        title, body = "Oracle: the bigger machine is ready", (
            "The 2 core, 12 GB machine now exists and is running. The search has stopped for good. "
            "Nothing uses it yet. Please look at Oracle's cost page tomorrow; it should show 0.00.")
    elif machine in ("TERMINATED", None) and now - state.get("asked_at", 0) > 1800:
        title, body = "Oracle: a machine was asked for but is not there", (
            "Oracle accepted the request, but the machine is not running. The search has stopped, "
            "so that it cannot make a second one. Open the Instances page in Oracle and ask Claude to look.")
    else:
        return report(state, "Oracle accepted the request, waiting for the machine to start", now)
    if send(cloud, state, title, body):
        finish(state)
        report(state, "stopped for good: " + title, now)
    else:
        report(state, title + " (mail not sent yet, trying again)", now)


def step(cloud, state, now):
    if os.path.exists(os.path.join(STATE_DIR, "done")):
        return
    if now < state.get("pause_until", 0):
        return
    state.pop("pause_until", None)

    found = cloud.arm_machines()  # states of every Arm machine in the account
    live = [s for s in found if s != "TERMINATED"]
    if live or state.get("asked_at"):
        machine = "RUNNING" if "RUNNING" in live else live[0] if live else ("TERMINATED" if found else None)
        state.setdefault("asked_at", now)
        return follow(cloud, state, machine, now)

    if not state.get("hello"):
        state["hello"] = send(cloud, state, "Oracle: the search for the bigger machine has started",
                              "This is the test mail. You will get one more when the machine is ready.")

    if not cloud.in_home_region():
        return report(state, "not trying: this is not the home region", now)
    used = cloud.disk_used_gb()
    if used + DISK_GB > DISK_LIMIT_GB:
        return report(state, f"not trying: {used} GB of disk in use, {DISK_GB} more would pass the free {DISK_LIMIT_GB}", now)

    state["tries"] = state.get("tries", 0) + 1
    cloud.launch(FAULT_DOMAINS[state["tries"] % len(FAULT_DOMAINS)])
    state["asked_at"] = now
    save(state)  # written at once, so a crash after this cannot lead to a second request
    follow(cloud, state, "PROVISIONING", now)


def failed(state, e, now):
    """Turns an Oracle error into a status and a pause."""
    status, code, message = getattr(e, "status", None), getattr(e, "code", ""), str(getattr(e, "message", "") or e)
    if status == 429:
        state["too_many"] = state.get("too_many", 0) + 1
        state["gap"] = min(max(state.get("gap", GAP), GAP) * 2, SLOWEST_GAP)
        state["slow"] = min(state.get("slow", 1800) * 2, 6 * 3600)
        state["pause_until"] = now + state["slow"]
        return report(state, f"Oracle said too many requests, pausing {state['slow'] // 60} minutes", now)
    state.pop("slow", None)
    if "capacity" in message.lower():
        return report(state, "no room at Oracle yet", now)
    if code in ("LimitExceeded", "QuotaExceeded"):
        state["pause_until"] = now + 6 * 3600
        return report(state, "Oracle says a limit is reached, pausing 6 hours", now)
    if status in (401, 403, 404):
        state["pause_until"] = now + 240
        step_name = getattr(e, "operation_name", None) or "unknown step"
        return report(state, f"not allowed yet ({step_name}): the permission is missing or still spreading", now)
    state["pause_until"] = now + 900
    report(state, f"error {status or ''} {code or type(e).__name__}, pausing 15 minutes", now)


class Oracle:
    def __init__(self):
        os.environ["OCI_PYTHON_SDK_NO_SERVICE_IMPORTS"] = "1"  # loads only what is used
        import oci.auth.signers, oci.core, oci.identity, oci.ons, oci.pagination, oci.retry
        import oci
        self.oci, self.home, self.where, self.disk = oci, False, None, None
        me = self._metadata("instance/")
        self.me, self.compartment = me["id"], me["compartmentId"]
        self.tenancy = me.get("tenantId") or me["compartmentId"]
        self.ad, self.region = me["availabilityDomain"], me["canonicalRegionName"]
        args = dict(config={"region": self.region},
                    signer=oci.auth.signers.InstancePrincipalsSecurityTokenSigner(),
                    retry_strategy=oci.retry.NoneRetryStrategy(), timeout=(10, 120))
        self.compute = oci.core.ComputeClient(**args)
        self.disks = oci.core.BlockstorageClient(**args)
        self.identity = oci.identity.IdentityClient(**args)
        self.topics = oci.ons.NotificationControlPlaneClient(**args)
        self.post = oci.ons.NotificationDataPlaneClient(**args)

    @staticmethod
    def _metadata(path):
        r = urllib.request.Request("http://169.254.169.254/opc/v2/" + path, headers={"Authorization": "Bearer Oracle"})
        with urllib.request.urlopen(r, timeout=10) as f:
            return json.load(f)

    def _all(self, call, *a, **k):
        return self.oci.pagination.list_call_get_all_results(call, *a, **k).data

    def arm_machines(self):
        return [i.lifecycle_state for i in self._all(self.compute.list_instances, self.compartment)
                if i.shape.startswith(("VM.Standard.A", "BM.Standard.A"))]

    def in_home_region(self):
        if self.home:
            return True
        subs = self.identity.list_region_subscriptions(self.tenancy).data
        self.home = any(s.is_home_region and s.region_name == self.region for s in subs)
        return self.home

    def disk_used_gb(self):
        if self.disk and time.time() - self.disk[0] < 600:  # asked every 10 minutes, to keep requests few
            return self.disk[1]
        disks = self._all(self.disks.list_boot_volumes, availability_domain=self.ad, compartment_id=self.compartment)
        disks += self._all(self.disks.list_volumes, compartment_id=self.compartment)
        used = sum(d.size_in_gbs for d in disks if d.lifecycle_state != "TERMINATED")
        self.disk = (time.time(), used)
        return used

    def launch(self, fault_domain):
        m = self.oci.core.models
        self.where = self.where or self._where()
        subnet, image = self.where
        # No disk size is given, so Oracle uses the image's own 47 GB, the smallest there is.
        self.compute.launch_instance(m.LaunchInstanceDetails(
            display_name=NAME, compartment_id=self.compartment, availability_domain=self.ad, shape=SHAPE,
            fault_domain=fault_domain,
            shape_config=m.LaunchInstanceShapeConfigDetails(ocpus=OCPUS, memory_in_gbs=MEMORY_GB),
            source_details=m.InstanceSourceViaImageDetails(image_id=image),
            create_vnic_details=m.CreateVnicDetails(subnet_id=subnet, assign_public_ip=True),
            instance_options=m.InstanceOptions(are_legacy_imds_endpoints_disabled=True),
            metadata={"user_data": base64.b64encode(SCRIPT.encode()).decode()}))

    def _where(self):
        """The network and system image; they rarely change, so they are asked for once an hour."""
        subnet = self._all(self.compute.list_vnic_attachments, self.compartment, instance_id=self.me)[0].subnet_id
        image = self.compute.list_images(self.compartment, operating_system="Canonical Ubuntu",
                                         operating_system_version="24.04", shape=SHAPE,
                                         sort_by="TIMECREATED", sort_order="DESC").data[0].id
        return subnet, image

    def mail(self, title, body):
        found = self.topics.list_topics(self.compartment, name=TOPIC).data
        if not found:
            raise RuntimeError("no topic " + TOPIC)
        subs = self._all(self.post.list_subscriptions, self.compartment, topic_id=found[0].topic_id)
        if not any(s.lifecycle_state == "ACTIVE" for s in subs):
            raise RuntimeError("the mail address has not been confirmed yet")
        self.post.publish_message(found[0].topic_id, self.oci.ons.models.MessageDetails(title=title, body=body))


def pause(state, now):
    """Seconds until the next try: the gap, a little irregular, or the rest of a longer pause."""
    return max(state.get("pause_until", 0) - now, state.get("gap", GAP), GAP) + random.uniform(-10, 40)


def main():
    cloud, born = None, 0
    while not os.path.exists(os.path.join(STATE_DIR, "done")):
        state, now = load(), time.time()
        if now >= state.get("pause_until", 0):
            try:
                if not cloud or now - born > 3600:
                    cloud, born = Oracle(), now
                step(cloud, state, now)
            except Exception as e:
                if getattr(e, "status", None) != 500:  # "no room" is a 500; anything else starts afresh
                    cloud = None
                failed(state, e, now)
            save(state)
        if os.path.exists(os.path.join(STATE_DIR, "done")):
            break
        sys.stdout.flush()
        time.sleep(pause(state, time.time()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
