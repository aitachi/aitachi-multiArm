import os, subprocess, pathlib, time, json, sqlite3
import argparse, sys

parser = argparse.ArgumentParser(
    description="Test service restart after a supervisor stall on Linux with a user systemd manager."
)
parser.add_argument("controller_yaml", type=pathlib.Path)
parser.add_argument("--domain", required=True, type=int)
args = parser.parse_args()
p = pathlib.Path(__file__).resolve().parents[1]
os.environ.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
name = "aitachi-harness-test-" + str(os.getpid())
runtime = pathlib.Path(os.environ["XDG_RUNTIME_DIR"]) / "systemd/user"
runtime.mkdir(exist_ok=True, parents=True)
unit = runtime / (name + ".service")
env = pathlib.Path("/tmp") / (name + ".env")
memory = "/tmp/" + name + ".sqlite"
env.write_text(
    f"HARNESS_REPO={p}\nHARNESS_PYTHON={sys.executable}\nHARNESS_INSTRUCTION=fold\nHARNESS_RUN_ID=boot-check\nHARNESS_MEMORY={memory}\nHARNESS_CONFIG={args.controller_yaml.resolve()}\nROS_DOMAIN_ID={args.domain}\nROS_LOCALHOST_ONLY=1\nMUJOCO_GL=egl\n"
)
unit.write_text(
    (p / "deploy/aitachi-harness.service")
    .read_text()
    .replace("WatchdogSec=120s", "WatchdogSec=2s")
    .replace("%h/.config/aitachi-harness.env", str(env))
)


def ctl(*args):
    return subprocess.check_output(
        ["systemctl", "--user", *args], text=True, timeout=90
    ).strip()


def records():
    with sqlite3.connect(memory + ".attempts.sqlite") as db:
        return [r[0] for r in db.execute("select status from attempts order by number")]


try:
    ctl("daemon-reload")
    ctl("start", "--no-block", name)
    end = time.monotonic() + 25
    while time.monotonic() < end:
        try:
            if records() == ["running"]:
                break
        except sqlite3.OperationalError:
            pass
        time.sleep(0.1)
    else:
        raise RuntimeError("no active job")
    ctl("kill", "--kill-who=main", "--signal=SIGSTOP", name)
    end = time.monotonic() + 90
    while time.monotonic() < end:
        if records() == ["interrupted", "accepted"]:
            break
        time.sleep(0.2)
    else:
        raise RuntimeError((records(), ctl("show", "-p", "Result", name)))
    ctl("start", name)
    assert records() == ["interrupted", "accepted"]
    print(
        json.dumps(
            dict(
                injected_signal="SIGSTOP",
                watchdog_test_seconds=2,
                initial_launch=True,
                automatic_restart=True,
                completed_reactivation_no_replay=True,
                attempts=records(),
            )
        )
    )
finally:
    subprocess.run(["systemctl", "--user", "stop", name], capture_output=True)
    unit.unlink(missing_ok=True)
    env.unlink(missing_ok=True)
    ctl("daemon-reload")
