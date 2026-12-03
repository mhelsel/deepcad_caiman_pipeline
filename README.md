# DeepCad-Caiman Pipeline setup and User Guide

The DeepCad-Caiman Pipeline processes calcium-imaging TIFF movies. Use DeepCAD-RT to denoise movies, CaImAn to analyze them, or both to analyze the denoised movies.

The pipeline was originally documented for Windows. This guide covers setup in Windows Anaconda Prompt and PowerShell, macOS Terminal, and Ubuntu. End-to-end operation on macOS and Ubuntu still needs verification.

Already set up? Jump to how to [open the program](#4-open-the-program).

## 1. Download the code

**Repository URL:** `https://github.com/mhelsel/deepcad_caiman_pipeline.git`

1. Open the repository on GitHub.
2. Select **Code → Download ZIP**, then extract the ZIP to a folder on your computer. If you use Git, you can instead run `git clone https://github.com/mhelsel/deepcad_caiman_pipeline.git` with the URL above.

## 2. Install the dependencies

### Open a shell with Conda

If Anaconda is already installed, open your preferred shell and run `conda --version`. If you still need it, use the installation guide for your operating system.

| System and shell | Installation guide | If Conda activation fails |
| --- | --- | --- |
| Windows Anaconda Prompt | [Windows installation](https://docs.conda.io/projects/conda/en/stable/user-guide/install/windows.html) | Open **Anaconda Prompt** from the Start menu. |
| Windows PowerShell or Windows Terminal with a PowerShell tab | [Windows installation](https://docs.conda.io/projects/conda/en/stable/user-guide/install/windows.html) | Run `conda init powershell` from **Anaconda Prompt**. Reopen PowerShell. |
| macOS Terminal, typically zsh | [macOS installation](https://docs.conda.io/projects/conda/en/stable/user-guide/install/macos.html) | Run `conda init zsh`, then reopen Terminal. |
| Ubuntu Terminal, typically Bash | [Linux installation](https://docs.conda.io/projects/conda/en/stable/user-guide/install/linux.html) | Run `conda init bash`, then reopen Terminal. |

On macOS or Ubuntu, if the shell cannot find `conda`, run the initialization command using the full path to the executable. For an Anaconda installation in your home folder, use `"$HOME/anaconda3/bin/conda" init zsh` on macOS or `"$HOME/anaconda3/bin/conda" init bash` on Ubuntu. See the [Conda shell initialization reference](https://docs.conda.io/projects/conda/en/stable/commands/init.html).

### Set up the analysis environments

DeepCaIDmAn uses separate Conda environments for DeepCAD-RT and CaImAn. If you need to create either environment, follow the [DeepCAD-RT installation guide](https://github.com/cabooster/DeepCAD-RT#environment-configuration) or the [CaImAn installation guide](https://caiman.readthedocs.io/en/latest/Installation.html#section-1a-install-with-conda).

## 3. Point the pipeline to the analysis environments

Run these commands in your Conda-enabled shell to print each analysis environment’s Python executable. Substitute your actual environment names, such as `caiman2`.

```text
conda run -n deepcadrt python -c "import sys; print(sys.executable)"
conda run -n caiman python -c "import sys; print(sys.executable)"
```

On Windows, you can also run `python find_environments.py` from the project folder to list environment directories and then append `\python.exe`. If you are trying CaImAn only, start by resolving the CaImAn path.

In `paths.py`, set `DEEPCAD_PYTHON` and `CAIMAN_PYTHON` to the full executable paths printed for the steps you plan to run. Replace the examples below with your paths.

**Windows** paths point to `python.exe` inside each environment folder. Keep the `r` before each opening quote in this example.

```python
DEEPCAD_PYTHON = r"D:\Anaconda3\envs\deepcadrt\python.exe"
CAIMAN_PYTHON = r"D:\Anaconda3\envs\caiman\python.exe"
```

**macOS or Ubuntu** paths typically end in `bin/python`.

```python
DEEPCAD_PYTHON = "/absolute/path/to/anaconda3/envs/deepcadrt/bin/python"
CAIMAN_PYTHON = "/absolute/path/to/anaconda3/envs/caiman/bin/python"
```

Save `paths.py`. These assignments tell the pipeline which Python to use for each analysis step. The environment you activate in your shell determines which Python opens the GUI.

## 4. Open the program

First, go to the directory that contains the `deepcad_caiman_pipeline` project folder. Replace the example path with your own.

| Shell | Command |
| --- | --- |
| Windows Anaconda Prompt or Command Prompt | `cd /d "C:\path\to"` |
| Windows PowerShell | `Set-Location "C:\path\to"` |
| macOS Terminal or Ubuntu Terminal | `cd "/path/to"` |

```text
conda activate deepcadrt
python -c "import tkinter, yaml; print('GUI imports OK')"
python -m deepcad_caiman_pipeline
```

A window titled **DeepCaIDmAn** should open. Keep the shell open to see startup errors. The application writes output to `results` inside the project folder. If your project folder has a different name, you can launch from inside it with `python __main__.py`.

### Linux font rendering

The GUI uses Clean on Linux when Tk provides it. This also works with legacy X11 builds marked `noxft` in `conda list tk`. For antialiased desktop fonts, you can optionally create a separate GUI environment with the [Xft-enabled Tk 8.6 build](https://anaconda.org/conda-forge/tk/files?version=8.6.13):

```bash
conda create -n deepcad-gui --override-channels -c conda-forge python=3.11 pyyaml 'tk[version=8.6.*,build=xft_*]'
conda activate deepcad-gui
python -m deepcad_caiman_pipeline
```

Run the launch command from the directory that contains the project folder. DeepCAD-RT and CaImAn still run using the executables in `paths.py`.


For multiple movies, CaImAn processes them as sessions in alphabetical path order. Use compatible image dimensions and zero-padded names such as `session_001.tif` and `session_010.tif` when order matters. Allow several times the uncompressed movie size in free disk space for CaImAn temporary files.
