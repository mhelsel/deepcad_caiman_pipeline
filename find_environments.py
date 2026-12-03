import json
import os
import shutil
import subprocess
from pathlib import Path


def find_conda_environments(conda_path=None):
    """Return the environment paths known to the selected Conda installation."""

    conda = (
        conda_path
        or os.environ.get("CONDA_EXE")
        or shutil.which("conda")
    )

    if not conda:
        raise RuntimeError(
            "Conda was not found. Run this from an Anaconda/Miniforge "
            "Prompt, or supply the full path to the Conda executable."
        )

    try:
        result = subprocess.run(
            [str(conda), "env", "list", "--json"],
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Conda took too long to respond.") from exc
    except subprocess.CalledProcessError as exc:
        details = exc.stderr.strip() or exc.stdout.strip()
        raise RuntimeError(f"Conda could not list environments:\n{details}") from exc
    except OSError as exc:
        raise RuntimeError(f"Could not launch Conda: {exc}") from exc

    try:
        data = json.loads(result.stdout)
        paths = data["envs"]

        if not isinstance(paths, list) or not all(
            isinstance(path, str) for path in paths
        ):
            raise ValueError("Invalid environment list")
    except (ValueError, KeyError, TypeError) as exc:
        raise RuntimeError("Conda returned an unexpected response.") from exc

    # Preserve order while removing duplicate paths.
    return list(dict.fromkeys(paths))


if __name__ == "__main__":
    try:
        environments = find_conda_environments()

        if not environments:
            print("No environments were reported.")

        for path in environments:
            environment_path = Path(path)
            python_path = environment_path / ("python.exe" if os.name == "nt" else "bin/python")
            print(f"Name:   {environment_path.name}")
            print(f"Path:   {environment_path}")
            if python_path.is_file():
                print(f"Python: {python_path}\n")
            else:
                print(f"Python: Not found at {python_path}\n")

    except RuntimeError as error:
        print(f"Error: {error}")
