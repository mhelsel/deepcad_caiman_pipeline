import subprocess
import os
import queue
import threading

if __package__ == "src":
    from paths import DEEPCAD_PYTHON, CAIMAN_PYTHON
else:
    from ..paths import DEEPCAD_PYTHON, CAIMAN_PYTHON

class PipelineCancelled(Exception):
    pass






def run_pipeline(scripts_to_run, param_file, on_output=None, cancel_event=None):
    def emit(message):
        if on_output is None:
            print(message)
        else:
            on_output(message)

    for script_name in scripts_to_run:
        if cancel_event is not None and cancel_event.is_set():
            raise PipelineCancelled("Pipeline cancelled.")

        if script_name == "DeepCAD-RT":
            command = [DEEPCAD_PYTHON, "-u", "-m", "src.deepcad_step", "--params", param_file]
        elif script_name == "CaImAn":
            command = [CAIMAN_PYTHON, "-u", "-m", "src.caiman_step", "--params", param_file]
        else:
            raise ValueError(f"Unknown pipeline step: {script_name}")

        emit(f"--- Starting {script_name} ---")
        src_dir = os.path.dirname(os.path.abspath(__file__))
        project_dir = os.path.dirname(src_dir)
        environment = os.environ.copy()
        environment["PYTHONUNBUFFERED"] = "1"
        with subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            cwd=project_dir,
            env=environment,
        ) as process:
            if process.stdout is None:
                raise RuntimeError(f"Could not capture output from {script_name}.")
            output_queue = queue.Queue()

            def read_output():
                for line in process.stdout:
                    output_queue.put(line.rstrip("\r\n"))
                output_queue.put(None)

            output_thread = threading.Thread(target=read_output, daemon=True)
            output_thread.start()
            output_closed = False
            cancellation_sent = False
            while not output_closed or process.poll() is None:
                if cancel_event is not None and cancel_event.is_set() and not cancellation_sent:
                    cancellation_sent = True
                    emit(f"--- Cancelling {script_name} ---")
                    if process.poll() is None:
                        if os.name == "nt":
                            try:
                                result = subprocess.run(
                                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                                    stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL,
                                    check=False,
                                )
                                if result.returncode != 0 and process.poll() is None:
                                    process.kill()
                            except OSError:
                                process.kill()
                        else:
                            process.terminate()

                try:
                    line = output_queue.get(timeout=0.1)
                except queue.Empty:
                    continue
                if line is None:
                    output_closed = True
                else:
                    emit(line)

            return_code = process.wait()
            output_thread.join()

        if cancellation_sent or (cancel_event is not None and cancel_event.is_set()):
            raise PipelineCancelled("Pipeline cancelled.")

        if return_code != 0:
            raise subprocess.CalledProcessError(return_code, command)

        emit(f"--- Finished {script_name} ---")
