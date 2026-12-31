import importlib
import multiprocessing as mp
import os
import time
from contextlib import redirect_stderr, redirect_stdout


def memory():
    if os.name == "nt":
        import ctypes as c

        buf = (c.c_size_t * 12)()
        if c.windll.psapi.GetProcessMemoryInfo(
            c.c_void_p(-1), c.byref(buf), c.sizeof(buf)
        ):
            return {
                "peak_mib": round(buf[1] / 1048576, 2),
                "resident_mib": round(buf[2] / 1048576, 2),
            }
    else:
        import resource
        import sys

        return {
            "peak_mib": round(
                resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                / (1048576 if sys.platform == "darwin" else 1024),
                2,
            )
        }
    return {}


def worker(conn, suite):
    with open(os.devnull, "w") as sink, redirect_stderr(sink), redirect_stdout(sink):
        adapter = importlib.import_module(f"{__package__}.adapters.{suite}")
        conn.send(True)
        while (job := conn.recv()) is not None:
            try:
                start = time.perf_counter()
                cpu = time.process_time()
                extra = adapter.execute(job) or {}
                row = {"ms": round(1000 * (time.perf_counter() - start), 3), **extra}
                if suite != "cli":
                    row.update(
                        cpu_ms=round(1000 * (time.process_time() - cpu), 3), **memory()
                    )
                conn.send(row)
            except Exception as e:
                conn.send({"error": type(e).__name__})


class Session:
    def __init__(self, suite):
        self.suite = suite
        self.proc = None

    def request(self, job):
        startup = {}
        try:
            if not self.proc:
                ctx = mp.get_context("spawn")
                self.conn, other = ctx.Pipe()
                self.proc = ctx.Process(target=worker, args=(other, self.suite))
                start = time.perf_counter()
                self.proc.start()
                other.close()
                if not self.conn.poll(job.timeout):
                    raise TimeoutError
                self.conn.recv()
                startup["startup_ms"] = round(1000 * (time.perf_counter() - start), 2)
            self.conn.send(job)
            if not self.conn.poll(job.timeout + (2 if self.suite == "cli" else 0)):
                raise TimeoutError
            result = self.conn.recv()
            if "error" in result:
                self.close()
            return {**startup, **result}
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.proc:
            if self.proc.is_alive():
                try:
                    self.conn.send(None)
                except OSError:
                    pass
                self.proc.join(1)
                if self.proc.is_alive():
                    self.proc.kill()
            self.proc.join()
            self.conn.close()
            self.proc.close()
            self.proc = None
