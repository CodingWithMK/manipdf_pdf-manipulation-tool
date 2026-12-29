"""Windows comparison runner. See benchmarks/README.md for isolated inputs."""

import ctypes
import gc
import hashlib
import json
import os
import statistics as st
import subprocess
import sys
import time
from pathlib import Path

work = Path("build/comparison").resolve()
root = Path.cwd()
pdf = p = Path("build/perf-phase3/sample.pdf").resolve()
clock = time.perf_counter
os.environ["QT_QPA_PLATFORM"] = "offscreen"


def load(path):
    target = work / "result.pdf"
    small = work / "three.pdf"
    sys.path.insert(0, str(path))
    for k in list(sys.modules):
        if k == "manipdf" or k.startswith("manipdf."):
            del sys.modules[k]
    from manipdf.core import conversions as c
    from manipdf.core import modification as m
    from manipdf.core import organization as o
    from manipdf.core import security as s
    from manipdf.core import utils as u

    assert Path(o.__file__).resolve().is_relative_to(path.resolve())
    return dict(
        count=lambda: u.get_page_count(p),
        preview=lambda: u.preview_window(p, 94, 12),
        extract=lambda: o.extract_pages(p, list(range(100)), target),
        rotate=lambda: o.rotate_pages(p, {0: 90}, target),
        merge=lambda: o.merge_pdfs([p, p], target),
        compress=lambda: m.compress_pdf(p, target),
        numbers=lambda: m.add_page_numbers(p, target),
        encrypt=lambda: s.encrypt_pdf(p, "sample", target),
        render=lambda: c.pdf_to_images(small, work / "img", 144),
        redact=lambda: s.redact_text(small, "ManiPDF", target),
        edit=lambda: m.find_replace_text(small, "ManiPDF", "Example", target),
    )


def memory(handle=-1):
    buf = (ctypes.c_size_t * 10)()
    assert ctypes.windll.psapi.GetProcessMemoryInfo(
        ctypes.c_void_p(handle), ctypes.byref(buf), ctypes.sizeof(buf)
    )
    return buf[1] / 1048576


def desktop(folder, start):
    sys.path.insert(0, str(folder / "src"))
    from PySide6.QtWidgets import QTabWidget

    from manipdf.gui import main

    assert Path(main.__file__).resolve().is_relative_to(folder / "src")
    app = main.QApplication(["manipdf-gui"])
    app.setStyle("Fusion")
    window = main.MainWindow()
    window.show()
    app.processEvents()
    results = {"ready_ms": (clock() - start) * 1000, "ready_peak": memory()}
    assert not window.logo_label.pixmap().isNull()
    tabs = window.content_stack.widget(0).findChild(QTabWidget)
    tab = next(
        tabs.widget(i) for i in range(tabs.count()) if tabs.tabText(i) == "Extract"
    )
    tabs.setCurrentWidget(tab)
    app.processEvents()

    def wait_for(done):
        deadline = clock() + 15
        while not done():
            assert clock() < deadline
            app.processEvents()
            time.sleep(0.001)
        app.processEvents()

    start = clock()
    tab.load_pdf([pdf])
    wait_for(lambda: not tab._is_busy and tab.viewer_layout.count() > 0)
    results["preview_ms"] = (clock() - start) * 1000
    results["preview_count"] = tab.viewer_layout.count()
    assert tab._page_count == 200 and 0 < results["preview_count"] < 20
    bar = tab.scroll_area.horizontalScrollBar()
    assert bar.maximum() > 0
    start = clock()
    bar.setValue(bar.maximum())
    wait_for(lambda: tab._window[1] == 200 and not tab._is_busy)
    results["jump_ms"] = (clock() - start) * 1000
    results["end_peak"] = memory()
    assert tab.viewer_layout.count() < 20
    window.close()
    print(json.dumps(results))


def worker():
    from PIL import Image
    from pypdf import PdfReader

    target = work / "result.pdf"
    operations = load(Path(sys.argv[2]))
    print(json.dumps(list(operations)), flush=True)
    for key in sys.stdin:
        key = key.strip()
        target.unlink(missing_ok=True)
        gc.collect()
        start = clock()
        tick = time.process_time()
        result = operations[key]()
        elapsed = (clock() - start) * 1000
        row = dict(
            ms=elapsed, cpu_ms=(time.process_time() - tick) * 1000, peak_mib=memory()
        )
        if key == "count":
            assert result == 200
        elif key == "preview":
            assert result[0] == 200 and len(result[1]) == 12
        elif key == "render":
            assert len(result) == 3
            for file in result:
                with Image.open(file) as im:
                    im.verify()
        else:
            row["bytes"] = target.stat().st_size
            r = PdfReader(target)
            if key == "encrypt":
                assert r.is_encrypted and r.decrypt("sample")
            assert len(r.pages) == dict(merge=400, extract=100, redact=3, edit=3).get(
                key, 200
            )
            if key == "rotate":
                assert r.pages[0].rotation == 90
            if key == "extract":
                assert "Page 100 of 200" in r.pages[-1].extract_text()
            if key in ("edit", "redact"):
                assert result == 9, result
                for page in r.pages:
                    txt = page.extract_text()
                    assert "ManiPDF" not in txt
                    if key == "edit":
                        assert "Example" in txt
            r.close()

        print(json.dumps(row), flush=True)


def run():
    from contextlib import ExitStack

    from pypdf import PdfWriter

    work.mkdir(exist_ok=True, parents=True)
    if not pdf.exists():
        pdf.parent.mkdir(exist_ok=True, parents=True)
        subprocess.run([sys.executable, __file__, "fixture"], check=True)
    w = PdfWriter()
    w.append(str(pdf), pages=[0, 1, 2])
    w.write(work / "three.pdf")
    folders = [root / "build/oldperf", root / "build/mitbase", root]
    samples = {
        "fixture": hashlib.sha256(pdf.read_bytes()).hexdigest(),
        "core": {},
        "desktop": [[], [], []],
        "frozen": [],
    }

    def save():
        (work / "samples.json").write_text(json.dumps(samples, indent=2))

    def order(i):
        return [(i + j) % 3 for j in range(3)]

    with ExitStack() as stack:
        children = []
        for folder in folders:
            child = stack.enter_context(
                subprocess.Popen(
                    [sys.executable, __file__, "worker", folder / "src"],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    text=True,
                )
            )
            keys = json.loads(child.stdout.readline())
            children.append(child)
        for key in keys:
            runs = [[], [], []]
            for i in range(8):
                for j in order(i):
                    child = children[j]
                    child.stdin.write(key + "\n")
                    child.stdin.flush()
                    row = json.loads(child.stdout.readline())
                    if i:
                        runs[j].append(row)
            samples["core"][key] = runs
            print(
                key,
                [round(st.median(x["ms"] for x in group), 2) for group in runs],
                flush=True,
            )
            save()
    for i in range(8):
        for j in order(i):
            row = json.loads(
                subprocess.check_output(
                    [sys.executable, __file__, "desktop", folders[j], str(clock())],
                    timeout=90,
                )
            )
            if i:
                samples["desktop"][j].append(row)
        print("desktop", i, flush=True)
        save()
    for i in range(8):
        row = {}
        for kind in ["help", "extract", "gui"]:
            row.update(measure(kind, root))
        if i:
            samples["frozen"].append(row)
        print("frozen", i, flush=True)
        save()


def measure(kind, folder):
    from pypdf import PdfReader

    bundle = folder / "dist/ManiPDF"
    cli = bundle / "manipdf.exe"
    out = work / "migration-selection.pdf"
    cmd = {
        "help": [cli, "--help"],
        "gui": [bundle / "manipdf-gui.exe", "--smoke-test"],
        "extract": [cli, "extract", pdf, "--pages", "1-100", "-o", out],
    }[kind]
    if kind == "extract":
        out.unlink(missing_ok=True)
    start = clock()
    with subprocess.Popen(
        cmd, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    ) as p:
        stdout, stderr = p.communicate(timeout=90)
        elapsed = (clock() - start) * 1000
        assert p.returncode == 0, stderr
        peak = memory(int(p._handle))
    if kind == "help":
        assert b"extract" in stdout
    if kind == "extract":
        with PdfReader(out) as reader:
            doc = reader.pages
            assert len(doc) == 100 and "Page 100 of 200" in doc[-1].extract_text()
    return {kind + "_ms": elapsed, kind + "_peak": peak}


if __name__ == "__main__":
    if len(sys.argv) == 1:
        run()
    elif sys.argv[1] == "fixture":
        sys.path.insert(0, str(root / "build/oldperf/src"))
        import fitz

        with fitz.open() as doc:
            for i in range(200):
                page = doc.new_page()
                page.insert_text((60, 80), f"Page {i + 1} of 200")
                page.insert_text((60, 120), "ManiPDF performance sample. " * 3)
            doc.save(pdf)
    elif sys.argv[1] == "worker":
        worker()
    else:
        desktop(Path(sys.argv[2]), float(sys.argv[3]))
