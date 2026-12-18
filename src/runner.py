import argparse
from datetime import date, datetime
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from concatenate import PART_RE, concat_stack
import subprocess
import os
import queue
import signal
import sys
import threading
from xml.etree import ElementTree
import yaml

PIPELINE_STEPS = ("concatenation", "deepcad-rt", "caiman")
PARAMETER_SECTIONS = {"concatenation": "concatenation", "deepcad-rt": "deepcad", "caiman": "caiman"}
CANCEL_REQUEST = ".cancel-requested"
# Match the top-level order in examples/manifest.json and include current_step for saved runs.
MANIFEST_KEY_ORDER = (
    "run_id", "run_date", "mouse_id", "acquisition_date", "base_dir",
    "concatenation_folder", "folder_order", "steps", "input_files", "channel",
    "environments", "results_folder", "raw_tiff_inputs", "input_from",
    "parameters_file", "results_subfolders", "status", "current_step", "error_msg",
)

class PipelineCancelled(Exception):
    pass

def load_manifest(manifest_path):
    with manifest_path.open("r", encoding="utf-8") as manifest_file:
        return json.load(manifest_file)


def request_cancellation(saved_manifest):
    manifest = load_manifest(saved_manifest)
    if manifest.get("status") != "running":
        raise ValueError(f"Run {manifest.get('run_id')} is {manifest.get('status')}; expected running.")
    saved_manifest.with_name(CANCEL_REQUEST).touch()
    print(f"Cancellation requested for {manifest['run_id']}.")


def check_cancellation(cancel_path):
    if cancel_path is not None and cancel_path.is_file():
        raise PipelineCancelled

def validate_manifest(manifest):
    if not isinstance(manifest, dict):
        raise ValueError("The manifest must contain a JSON object.")

    for field in ("mouse_id", "run_id"):
        require_folder_name(manifest.get(field), field)

    steps = manifest.get("steps")
    if not isinstance(steps, list) or not steps:
        raise ValueError("steps must be a nonempty list.")

    input_from = manifest.get("input_from", {})
    if not isinstance(input_from, dict):
        raise ValueError("input_from must be a JSON object.")

    allowed_sources = {
        "deepcad-rt": ("concatenation",),
        "caiman": ("concatenation", "deepcad-rt"),
    }
    earlier_steps = []

    for step in steps:
        if step not in PIPELINE_STEPS:
            raise ValueError(f"Unknown step: {step!r}.")
        if step in earlier_steps:
            raise ValueError(f"Step {step!r} appears more than once.")

        if not earlier_steps and "concatenation" not in steps:
            if step in input_from:
                raise ValueError(f"List existing TIFFs in input_files and remove input_from.{step}.")
        elif step in allowed_sources:
            source = input_from.get(step)
            if source not in allowed_sources[step]:
                choices = " or ".join(allowed_sources[step])
                raise ValueError(f"input_from[{step!r}] must name {choices}.")
            if source not in earlier_steps:
                raise ValueError(f"{source!r} must appear before {step!r} in steps.")

        earlier_steps.append(step)

def require_folder_name(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a nonempty string.")
    if value in (".", "..") or any(separator in value for separator in ("/", "\\", ":")):
        raise ValueError(f"{field} must be a single folder name.")
    return value


def require_path(value, field, parent):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a nonempty path.")
    return parent / value


def resolve_input_files(manifest, manifest_path):
    input_files = manifest.get("input_files")
    if not isinstance(input_files, list) or not input_files:
        raise ValueError("A run without concatenation requires a nonempty input_files list.")

    manifest_dir = manifest_path.resolve().parent
    movie_paths = []
    for index, filename in enumerate(input_files):
        path = require_path(filename, f"input_files[{index}]", manifest_dir).resolve()
        if path.suffix.lower() not in (".tif", ".tiff"):
            raise ValueError(f"Input must be a TIFF file: {path}")
        if not path.is_file():
            raise FileNotFoundError(f"Input file not found: {path}")
        movie_paths.append(path)

    if manifest["steps"][0] == "deepcad-rt":
        # DeepCAD opens every file in the input folder.
        folder = movie_paths[0].parent
        folder_files = {path for path in folder.iterdir() if not path.is_dir()}
        if folder_files != set(movie_paths) or len(folder_files) != len(movie_paths):
            raise ValueError(f"DeepCAD input_files must list every file in one TIFF-only folder: {folder}")

    return movie_paths


def environment_date(folder):
    env_path = folder / f"{folder.name}.env"
    if not env_path.is_file():
        candidates = [path for path in folder.glob("*.env") if path.is_file()]
        if len(candidates) != 1:
            return None
        env_path = candidates[0]

    try:
        root = ElementTree.parse(env_path).getroot()
    except (OSError, ElementTree.ParseError):
        return None
    if root.tag.rsplit("}", 1)[-1].lower() != "environment":
        return None

    date_text = re.split(r"[T\s]", root.get("date", "").strip(), maxsplit=1)[0]
    for date_format in ("%m/%d/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(date_text, date_format).date().isoformat()
        except ValueError:
            continue
    return None


def existing_tiff_environment_date(movie):
    folder = movie.parent
    if any(folder.glob("*.env")):
        return environment_date(folder)

    # Concatenated movies can be in a folder beside their original sessions.
    match = re.fullmatch(r"(?P<session>.+)_Cycle\d+_Ch\d+_concat\.tiff?", movie.name, re.IGNORECASE)
    if match is not None:
        session = folder.parent / match["session"]
        if session.is_dir():
            return environment_date(session)
    # DeepCAD input folders must contain only TIFFs.
    return environment_date(folder.parent)


def resolve_acquisition_date(manifest, manifest_path, supplied_date=None, *, metadata_only=False):
    concatenate = "concatenation" in manifest["steps"]
    if not concatenate and not metadata_only:
        value = manifest.get("acquisition_date")
        if value not in (None, ""):
            return require_folder_name(value, "acquisition_date")
        print("No acquisition date was provided in the manifest.")
    else:
        dates = set()
        missing = []
        if concatenate:
            _, sessions = concatenation_inputs(manifest, manifest_path)
            inputs = dict.fromkeys(path.parent.resolve() for session in sessions for path in session)
            read_date = environment_date
        else:
            manifest_dir = manifest_path.resolve().parent
            inputs = dict.fromkeys((manifest_dir / filename).resolve() for filename in manifest["input_files"])
            read_date = existing_tiff_environment_date
        for path in inputs:
            recorded_date = read_date(path)
            if recorded_date is None:
                missing.append(str(path))
            else:
                dates.add(recorded_date)

        if not missing and len(dates) == 1:
            return next(iter(dates))
        if metadata_only:
            if missing:
                raise ValueError(f"No readable acquisition date in the .env files for: {', '.join(missing)}")
            raise ValueError(f"Selected TIFF folders have different acquisition dates: {', '.join(sorted(dates))}")
        if missing:
            print("No readable acquisition date in the .env metadata for:")
            for folder in missing:
                print(f"  {folder}")
        if len(dates) > 1:
            print(f"Selected TIFF folders have different acquisition dates: {', '.join(sorted(dates))}")

    if supplied_date is not None:
        return supplied_date.isoformat()

    while True:
        try:
            entered_date = input("Enter acquisition date (YYYY-MM-DD): ").strip()
        except EOFError:
            raise ValueError("An acquisition date is required. Use --acquisition-date or enter it in a terminal.") from None
        try:
            return date.fromisoformat(entered_date).isoformat()
        except ValueError:
            print("Enter a valid date in YYYY-MM-DD format.")


def run_results_directory(manifest, manifest_path):
    results_root = require_path(
        manifest.get("results_folder"), "results_folder", manifest_path.resolve().parent
    )
    return results_root / manifest["acquisition_date"] / manifest["mouse_id"] / manifest["run_id"]


def reserve_run_directory(manifest, manifest_path, *, validate_only=False):
    mouse_results = run_results_directory(manifest, manifest_path).parent
    check_output_directory(mouse_results, "mouse results directory")

    run_id = manifest["run_id"]
    suffix = re.search(r"[0-9]+$", run_id)
    if suffix:
        prefix = run_id[:suffix.start()]
        number = int(suffix.group())
        width = len(suffix.group())
    else:
        prefix = f"{run_id}_"
        number = 1
        width = 3

    run_pattern = re.compile(re.escape(prefix) + r"([0-9]+)", re.IGNORECASE)
    if mouse_results.is_dir():
        for entry in mouse_results.iterdir():
            match = run_pattern.fullmatch(entry.name)
            if match:
                number = max(number, int(match[1]) + 1)

    while True:
        manifest["run_id"] = f"{prefix}{number:0{width}d}"
        run_dir = mouse_results / manifest["run_id"]
        validate_paths(manifest, manifest_path)
        if validate_only:
            return run_dir
        try:
            run_dir.mkdir(parents=True)
        except FileExistsError:
            number += 1
        else:
            return run_dir


def parameters_path(manifest, manifest_path):
    path = require_path(
        manifest.get("parameters_file"), "parameters_file", manifest_path.resolve().parent
    )
    if not path.is_file():
        raise FileNotFoundError(f"Parameters file not found: {path}")
    return path


def load_run_parameters(manifest, config_path):
    with config_path.open(encoding="utf-8") as config_file:
        settings = yaml.safe_load(config_file)
    if not isinstance(settings, dict):
        raise ValueError(f"Parameters file must contain a YAML mapping: {config_path}")
    for step in manifest["steps"]:
        section = PARAMETER_SECTIONS[step]
        if step == "concatenation" and section not in settings:
            continue
        if not isinstance(settings.get(section), dict):
            raise ValueError(f"Parameters file requires a {section!r} mapping for {step}.")
    return settings


def write_parameter_snapshot(path, settings):
    temporary_path = path.with_suffix(".yaml.tmp")
    try:
        with temporary_path.open("w", encoding="utf-8") as parameters_file:
            yaml.safe_dump(settings, parameters_file, sort_keys=False, allow_unicode=True)
        temporary_path.replace(path)
    finally:
        temporary_path.unlink(missing_ok=True)


def save_run_configuration(manifest, manifest_path):
    settings = load_run_parameters(manifest, parameters_path(manifest, manifest_path))
    run_dir = reserve_run_directory(manifest, manifest_path)
    manifest["run_date"] = date.today().isoformat()
    saved_parameters = run_dir / "parameters.yaml"
    snapshot = {}
    for step in manifest["steps"]:
        section = PARAMETER_SECTIONS[step]
        values = settings.get(section, {}).copy()
        if step == "concatenation":
            base_dir = (manifest_path.resolve().parent / manifest["base_dir"]).resolve()
            values["parent"] = str(base_dir)
            values["output_dir"] = str((base_dir / manifest["concatenation_folder"]).resolve())
            if "channel" in manifest:
                values["channel"] = manifest["channel"]
        elif step == "deepcad-rt":
            values["output_dir"] = str((run_dir / manifest["results_subfolders"]["deepcad_folder"]).resolve())
        else:
            output_dir = (run_dir / manifest["results_subfolders"]["caiman_folder"]).resolve()
            tiff_dir = values.get("tiff_dir")
            if tiff_dir is None or tiff_dir == values.get("output_dir"):
                tiff_dir = output_dir
            values.update(output_dir=str(output_dir), caiman_temp_dir=str(output_dir / "tmp"),
                          output_mat_path=str(output_dir / "caiman_estimates.mat"),
                          tiff_dir=str(Path(tiff_dir).resolve()))
            if "output_mat_file" in values:
                values["output_mat_file"] = values["output_mat_path"]
        snapshot[section] = values

    write_parameter_snapshot(saved_parameters, snapshot)
    manifest["parameters_file"] = saved_parameters.name
    update_run_status(manifest, run_dir / "manifest.json", "running")

    return saved_parameters


def update_run_status(manifest, saved_manifest, status, *, current_step=None, error_msg=""):
    manifest["status"] = status
    manifest["current_step"] = current_step
    manifest["error_msg"] = error_msg
    ordered_manifest = {key: manifest[key] for key in MANIFEST_KEY_ORDER if key in manifest}
    for key, value in manifest.items():
        if key not in ordered_manifest:
            ordered_manifest[key] = value

    # Replace the complete JSON so readers always see a valid manifest.
    temp_manifest = saved_manifest.with_suffix(".json.tmp")
    try:
        with temp_manifest.open("w", encoding="utf-8") as manifest_file:
            json.dump(ordered_manifest, manifest_file, indent=4, ensure_ascii=False)
            manifest_file.write("\n")
        temp_manifest.replace(saved_manifest)
    finally:
        temp_manifest.unlink(missing_ok=True)


def check_output_directory(path, field):
    # Check the first existing part of the destination.
    for candidate in (path, *path.parents):
        if candidate.exists():
            if not candidate.is_dir():
                raise ValueError(f"{field} is blocked by a file: {candidate}")
            break


def concatenation_inputs(manifest, manifest_path):
    manifest_dir = manifest_path.resolve().parent
    base_dir = require_path(manifest.get("base_dir"), "base_dir", manifest_dir)
    if not base_dir.is_dir():
        raise ValueError(f"base_dir is not a directory: {base_dir}")

    folder_order = manifest.get("folder_order")
    raw_inputs = manifest.get("raw_tiff_inputs")
    if not isinstance(folder_order, list) or not folder_order:
        raise ValueError("folder_order must be a nonempty list.")
    if not isinstance(raw_inputs, dict):
        raise ValueError("raw_tiff_inputs must be a JSON object.")

    sessions = []
    for folder_name in folder_order:
        folder = require_path(folder_name, "folder_order entry", base_dir)
        filenames = raw_inputs.get(folder_name)
        if not isinstance(filenames, list) or not filenames:
            raise ValueError(f"No TIFFs listed for {folder_name!r}.")

        tiff_paths = []
        for filename in filenames:
            tiff_path = require_path(filename, "TIFF filename", folder)
            if not tiff_path.is_file():
                raise ValueError(f"TIFF file not found: {tiff_path}")
            tiff_paths.append(tiff_path)
        sessions.append(tiff_paths)

    return base_dir, sessions


def validate_paths(manifest, manifest_path):
    manifest_dir = manifest_path.resolve().parent
    steps = manifest["steps"]

    results_dir = run_results_directory(manifest, manifest_path)
    check_output_directory(results_dir, "run results directory")

    if "concatenation" in steps:
        base_dir, _ = concatenation_inputs(manifest, manifest_path)
        concat_dir = require_path(
            manifest.get("concatenation_folder"), "concatenation_folder", base_dir
        )
        check_output_directory(concat_dir, "concatenation_folder")

    output_keys = {"deepcad-rt": "deepcad_folder", "caiman": "caiman_folder"}
    for step, output_key in output_keys.items():
        if step not in steps:
            continue

        environments = manifest.get("environments")
        subfolders = manifest.get("results_subfolders")
        if not isinstance(environments, dict) or not isinstance(subfolders, dict):
            raise ValueError(f"{step} needs environments and results_subfolders.")

        executable = require_path(
            environments.get(step), f"environments.{step}", manifest_dir
        )
        if not executable.is_file():
            raise ValueError(f"Python executable for {step} not found: {executable}")

        output_dir = require_path(subfolders.get(output_key), output_key, results_dir)
        check_output_directory(output_dir, output_key)

def plan_concatenation(manifest, manifest_path):
    base_dir, sessions = concatenation_inputs(manifest, manifest_path)
    output_dir = base_dir / manifest["concatenation_folder"]
    jobs = []
    planned_outputs = set()

    for session in sessions:
        groups = {}

        for tiff_path in session:
            match = PART_RE.fullmatch(tiff_path.name)
            if match is None:
                raise ValueError(f"Unrecognized TIFF name: {tiff_path}")

            recording_name = match["base"]
            groups.setdefault(recording_name, []).append(tiff_path)

        for recording_name, tiff_paths in groups.items():
            output_path = output_dir / f"{recording_name}_concat.tif"
            if output_path in planned_outputs:
                raise ValueError(f"Two recordings would write to {output_path}")

            planned_outputs.add(output_path)
            jobs.append((tiff_paths, output_path))

    return output_dir, jobs


def run_concatenation(manifest, manifest_path, *, dry_run=False, check_cancel=None):
    output_dir, jobs = plan_concatenation(manifest, manifest_path)

    if dry_run:
        for tiff_paths, output_path in jobs:
            if output_path.is_file():
                print(f"Would skip existing movie {output_path}")
                continue
            print(f"Would write {output_path} from:")
            for tiff_path in tiff_paths:
                print(f"  {tiff_path}")
        return []

    output_dir.mkdir(parents=True, exist_ok=True)

    completed_movies = []
    for tiff_paths, output_path in jobs:
        if check_cancel is not None:
            check_cancel()
        if output_path.is_file():
            print(f"[skip] Existing movie {output_path}")
        else:
            if output_path.exists():
                raise FileExistsError(f"Movie destination is not a file: {output_path}")
            print(f"[concat] creating {output_path}")
            concat_stack(tiff_paths, output_path, check_cancel=check_cancel)
        completed_movies.append(output_path)

    return completed_movies

def plan_deepcad_outputs(movie_paths, output_dir, settings):
    model_root = require_path(settings.get("pth_dir"), "deepcad.pth_dir", Path.cwd())
    model_name = settings.get("denoise_model")
    model_dir = require_path(model_name, "deepcad.denoise_model", model_root)
    checkpoints = sorted(
        path.name for path in model_dir.glob("*.pth") if path.is_file() and path.suffix == ".pth"
    )
    if not checkpoints:
        raise ValueError(f"No DeepCAD .pth checkpoints found in {model_dir}")
    checkpoint = checkpoints[-1].replace(".pth", "")
    saved_dir = output_dir / checkpoint
    outputs = [saved_dir / f"{movie.name.replace('.tif', '')}_{checkpoint}_output.tif" for movie in movie_paths]
    if os.name == "nt":
        for path in outputs:
            if deepcad_path_too_long(path):
                raise ValueError(f"DeepCAD output path is too long. Choose a shorter results_folder: {path}")
    return outputs


def deepcad_path_too_long(path):
    # Include the extra separator characters used by DeepCAD and room for the terminator.
    return len(str(path).encode("utf-16-le")) // 2 + 3 >= 260


def preview_run(manifest, manifest_path, direct_inputs):
    config_path = parameters_path(manifest, manifest_path)
    settings = load_run_parameters(manifest, config_path)

    run_dir = reserve_run_directory(manifest, manifest_path, validate_only=True).resolve()
    print(f"Planned results folder: {run_dir}")
    print(f"Parameters: {config_path.resolve()}")
    movies_by_step = {}
    for step in PIPELINE_STEPS:
        if step not in manifest["steps"]:
            continue
        print(f"\n{step}")
        if step == "concatenation":
            _, jobs = plan_concatenation(manifest, manifest_path)
            movies_by_step[step] = []
            for parts, output_path in jobs:
                if output_path.exists() and not output_path.is_file():
                    raise ValueError(f"Movie destination is not a file: {output_path}")
                action = "Reuse" if output_path.is_file() else "Write"
                print(f"  {action}: {output_path}")
                for part in parts:
                    print(f"    {part}")
                movies_by_step[step].append(output_path)
            continue

        source = manifest.get("input_from", {}).get(step)
        movie_paths = direct_inputs if source is None else movies_by_step[source]
        print(f"  Input source: {source or 'input_files'}")
        for index, movie in enumerate(movie_paths, start=1):
            print(f"  {index}. {movie}")
        if step == "deepcad-rt":
            output_dir = run_dir / manifest["results_subfolders"]["deepcad_folder"]
            movies_by_step[step] = plan_deepcad_outputs(movie_paths, output_dir, settings["deepcad"])
            for output_path in movies_by_step[step]:
                print(f"  Planned output: {output_path}")
        else:
            output_dir = run_dir / manifest["results_subfolders"]["caiman_folder"]
            print(f"  Planned output: {output_dir / 'caiman_estimates.mat'}")

    print("\nValidation successful.")


def stop_worker(process):
    if os.name == "nt":
        if process.poll() is None:
            try:
                subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=True,
                )
            except (OSError, subprocess.CalledProcessError):
                if process.poll() is None:
                    process.kill()
                print("Could not confirm that all child processes stopped.", file=sys.stderr)
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait()


def run_worker(command, *, check_cancel):
    # Let the runner handle Ctrl+C and stop the worker's entire process tree.
    if os.name == "nt":
        options = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    else:
        options = {"start_new_session": True}

    check_cancel()
    with subprocess.Popen(command, **options) as process:
        try:
            # A bounded wait lets Windows deliver Ctrl+C while the worker is busy.
            while True:
                check_cancel()
                try:
                    return_code = process.wait(timeout=0.25)
                    break
                except subprocess.TimeoutExpired:
                    continue
        except (KeyboardInterrupt, PipelineCancelled):
            stop_worker(process)
            raise

    if return_code:
        raise subprocess.CalledProcessError(return_code, command)


def run_deepcad(manifest, manifest_path, movie_paths, *, parameters_file, check_cancel):
    manifest_dir = manifest_path.resolve().parent
    python_exe = manifest_dir / manifest["environments"]["deepcad-rt"]
    output_dir = (
        run_results_directory(manifest, manifest_path)
        / manifest["results_subfolders"]["deepcad_folder"]
    ).resolve()
    script = Path(__file__).resolve().with_name("deepcad_main.py")

    if not movie_paths:
        raise ValueError("DeepCAD-RT received no concatenated movies.")

    output_dir.mkdir(parents=True, exist_ok=True)
    command = [
        str(python_exe), "-u", str(script),
        "--params", str(parameters_file),
        "--output-dir", str(output_dir),
        "--short-output-path",
        "--inputs", *[str(path) for path in movie_paths],
    ]
    if os.name == "nt":
        with parameters_file.open(encoding="utf-8") as params_file:
            settings = yaml.safe_load(params_file)["deepcad"]
        plan_deepcad_outputs(movie_paths, output_dir, settings)
    with TemporaryDirectory() as temp_dir:
        outputs_json = Path(temp_dir) / "deepcad_outputs.json"
        command.extend(["--outputs-json", str(outputs_json)])
        run_worker(command, check_cancel=check_cancel)
        output_paths = json.loads(outputs_json.read_text(encoding="utf-8"))

    return [Path(path) for path in output_paths]

def run_caiman(manifest, manifest_path, movie_paths, *, parameters_file, check_cancel):
    manifest_dir = manifest_path.resolve().parent
    python_exe = manifest_dir / manifest["environments"]["caiman"]
    output_dir = (
        run_results_directory(manifest, manifest_path)
        / manifest["results_subfolders"]["caiman_folder"]
    )
    script = Path(__file__).resolve().with_name("caiman_main.py")

    output_dir.mkdir(parents=True, exist_ok=True)
    run_worker(
        [
            str(python_exe), "-u", str(script),
            "--params", str(parameters_file),
            "--output-dir", str(output_dir),
            "--inputs", *[str(path) for path in movie_paths],
        ],
        check_cancel=check_cancel,
    )

def main():
    parser = argparse.ArgumentParser(description="Read a pipeline run manifest")
    parser.add_argument("manifest", type=Path, help="Path to the run manifest")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--validate-only", action="store_true", help="Validate inputs and show the run plan without processing")
    modes.add_argument("--cancel", action="store_true", help="Request cancellation using the active run's saved manifest")
    parser.add_argument("--cancel-file", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--auto-concat-folder", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--date-from-env", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument(
        "--acquisition-date",
        type=date.fromisoformat,
        help="Fallback acquisition date (YYYY-MM-DD) when no date is available for the run",
    )
    args = parser.parse_args()

    try:
        if args.cancel:
            request_cancellation(args.manifest)
            return
        manifest = load_manifest(args.manifest)
        validate_manifest(manifest)
        direct_inputs = None
        if "concatenation" not in manifest["steps"]:
            direct_inputs = resolve_input_files(manifest, args.manifest)
            manifest["input_files"] = [str(path) for path in direct_inputs]
        manifest["acquisition_date"] = resolve_acquisition_date(
            manifest, args.manifest, supplied_date=args.acquisition_date, metadata_only=args.date_from_env
        )
        if args.auto_concat_folder and "concatenation" in manifest["steps"]:
            channel = manifest.get("channel")
            if type(channel) is not int or channel < 1:
                raise ValueError("channel must be a positive integer to name the concatenation folder.")
            folder_date = manifest["acquisition_date"].replace("-", "_")
            manifest["concatenation_folder"] = f"{folder_date}_{manifest['mouse_id']}_TSeries-Reaching_Ch{channel}_concat"
        if args.validate_only:
            preview_run(manifest, args.manifest, direct_inputs)
            return
        parameters_file = save_run_configuration(manifest, args.manifest)
    except (OSError, ValueError, yaml.YAMLError) as error:
        parser.error(f"{args.manifest}: {error}")

    print(f"Run ID: {manifest['run_id']}", flush=True)
    saved_manifest = parameters_file.with_name("manifest.json")
    print(f"Run manifest: {saved_manifest}", flush=True)
    print("Press Ctrl+C or use --cancel with the run manifest to cancel.", flush=True)
    cancel_path = saved_manifest.with_name(CANCEL_REQUEST)

    def check_cancel():
        check_cancellation(args.cancel_file)
        check_cancellation(cancel_path)

    movies_by_step = {}
    started_steps = []
    step = None
    try:
        for step in PIPELINE_STEPS:
            if step not in manifest["steps"]:
                continue
            check_cancel()
            update_run_status(manifest, saved_manifest, "running", current_step=step)
            started_steps.append(step)

            if step == "concatenation":
                movies_by_step[step] = run_concatenation(manifest, args.manifest, check_cancel=check_cancel)
                continue

            source = manifest.get("input_from", {}).get(step)
            movie_paths = direct_inputs if source is None else movies_by_step[source]
            if step == "deepcad-rt":
                movies_by_step[step] = run_deepcad(
                    manifest, args.manifest, movie_paths, parameters_file=parameters_file, check_cancel=check_cancel
                )
            else:
                run_caiman(
                    manifest, args.manifest, movie_paths, parameters_file=parameters_file, check_cancel=check_cancel
                )
        check_cancel()
    except (KeyboardInterrupt, PipelineCancelled):
        update_run_status(
            manifest, saved_manifest, "cancelled", current_step=step, error_msg="Run cancelled."
        )
        cancel_path.unlink(missing_ok=True)
        print(f"Run {manifest['run_id']} cancelled.", file=sys.stderr, flush=True)
        raise SystemExit(130) from None
    except Exception as error:
        if isinstance(error, subprocess.CalledProcessError):
            error_msg = f"{step} exited with code {error.returncode}. See terminal output for details."
        else:
            error_msg = str(error) or type(error).__name__
        update_run_status(manifest, saved_manifest, "failed", current_step=step, error_msg=error_msg)
        if isinstance(error, (OSError, ValueError, subprocess.CalledProcessError)):
            parser.error(f"{args.manifest}: {error_msg}")
        raise
    finally:
        if len(started_steps) < len(manifest["steps"]):
            try:
                with parameters_file.open(encoding="utf-8") as saved_file:
                    settings = yaml.safe_load(saved_file)
                snapshot = {PARAMETER_SECTIONS[step]: settings[PARAMETER_SECTIONS[step]] for step in started_steps}
                write_parameter_snapshot(parameters_file, snapshot)
            except (OSError, yaml.YAMLError) as error:
                print(f"Could not update saved parameters: {error}", file=sys.stderr)

    update_run_status(manifest, saved_manifest, "complete")
    print(f"Steps: {' -> '.join(manifest['steps'])}")


if __name__ == "__main__":
    main()
