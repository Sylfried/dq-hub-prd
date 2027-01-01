"""Long tasks of the hub (patch, downloads, phone), run in a thread: the page starts one, then reads its state.

A task function receives a Job: job.log(text), job.progress(fraction or None, text, files: how many are done out of how many, step: which one it is out of how many), job.cancelled (an Event), and
returns its result (shown by the page). An exception ends the task with its message.
"""
import itertools, threading, time, traceback


class Cancelled(Exception):
    pass


class Job:
    def __init__(self, title, lasting=False):
        self.title, self.state, self.lines, self.fraction, self.text, self.files, self.step = title, "running", [], None, "", None, None
        self.result, self.error, self.started = None, None, time.time()
        self.cancelled = threading.Event()
        self.lasting = lasting                  # (a game being launched: it goes on when the hub closes)

    def log(self, text, level="info"):
        for line in str(text).splitlines() or [""]:
            self.lines.append({"text": line, "level": level})
        if self.cancelled.is_set():
            raise Cancelled()

    def progress(self, fraction=None, text="", files=None, step=None):
        self.fraction, self.text, self.files, self.step = fraction, text, files, step
        if self.cancelled.is_set():
            raise Cancelled()

    def view(self, since=0):
        return {"title": self.title, "state": self.state, "lines": self.lines[since:], "count": len(self.lines),
                "fraction": self.fraction, "text": self.text, "files": self.files, "step": self.step, "result": self.result, "error": self.error}


_JOBS, _COUNT, _LOCK = {}, itertools.count(1), threading.Lock()


def start(title, fn, *args, lasting=False, **kwargs):
    """Starts fn(job, *args, **kwargs) in a thread. -> the id of the task"""
    job = Job(title, lasting)
    with _LOCK:
        jid = str(next(_COUNT))
        _JOBS[jid] = job

    def run():
        try:
            job.result = fn(job, *args, **kwargs)
            job.state = "done"
        except Cancelled:
            job.state, job.error = "cancelled", "cancelled"
        except Exception as e:
            job.lines.append({"text": traceback.format_exc(limit=3), "level": "debug"})
            job.state, job.error = "error", str(e) or type(e).__name__
        finally:
            job.fraction, job.text, job.files, job.step = None, "", None, None
    threading.Thread(target=run, daemon=True).start()
    return jid


def status(jid, since=0):
    return _JOBS[jid].view(since)


def cancel(jid):
    _JOBS[jid].cancelled.set()
    return True


def running():
    return [jid for jid, j in _JOBS.items() if j.state == "running"]


def busy():
    """The titles of the tasks running that closing the hub would stop."""
    return [j.title for j in list(_JOBS.values()) if j.state == "running" and not j.lasting]


def stop_all(wait=5.0):
    """The hub closing (closed cleanly, whatever closes it): every task asked to stop, then a few
    seconds for them to tidy their files; a game being launched goes on."""
    jobs = [j for j in list(_JOBS.values()) if j.state == "running" and not j.lasting]
    for j in jobs:
        j.cancelled.set()
    end = time.time() + wait
    while any(j.state == "running" for j in jobs) and time.time() < end:
        time.sleep(0.1)
