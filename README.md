# DeepCAD-CaImAn Pipeline

The DeepCAD-CaImAn Pipeline processes calcium imaging TIFF movies. You can use DeepCAD-RT to denoise movies, CaImAn to analyze them, or both to analyze the denoised movies.

The pipeline was originally documented for Windows and Linux. macOS shell commands are included for reference.

Already set up? Jump to [Open the program](#4-open-the-program).

## 1. Download the code

Clone the repository:

```bash
git clone https://github.com/mhelsel/deepcad_caiman_pipeline.git
```

You can also open the [GitHub repository](https://github.com/mhelsel/deepcad_caiman_pipeline), select **Code → Download ZIP**, and extract it.

## 2. Set up the GUI environment

### Open a shell with Conda

Run `conda --version` to check that Conda is available. If you need to install Conda or enable it in your shell, use the instructions for your system.

| System and shell | Installation guide | If Conda activation fails |
| --- | --- | --- |
| Windows Anaconda Prompt | [Windows installation](https://docs.conda.io/projects/conda/en/stable/user-guide/install/windows.html) | Open **Anaconda Prompt** from the Start menu. |
| Windows PowerShell | [Windows installation](https://docs.conda.io/projects/conda/en/stable/user-guide/install/windows.html) | Run `conda init powershell` from Anaconda Prompt, then reopen PowerShell. |
| Linux with Bash | [Linux installation](https://docs.conda.io/projects/conda/en/stable/user-guide/install/linux.html) | Run `conda init bash`, then reopen the terminal. |
| macOS with zsh | [macOS installation](https://docs.conda.io/projects/conda/en/stable/user-guide/install/macos.html) | Run `conda init zsh`, then reopen Terminal. |

If Conda is installed on Linux or macOS but your shell cannot find it, run the initialization command using the full path to the Conda executable. For example, with Anaconda installed in your home folder, run `"$HOME/anaconda3/bin/conda" init bash` on Linux or `"$HOME/anaconda3/bin/conda" init zsh` on macOS.

### Create `deepcad-gui`

The GUI has its own environment so its dependencies can be managed independently of DeepCAD-RT and CaImAn.

| Environment | Purpose | When you need it |
| --- | --- | --- |
| `deepcad-gui` | GUI and pipeline controller | Every time you launch the app |
| `deepcadrt` | DeepCAD-RT denoising | When you run DeepCAD-RT |
| `caiman` | CaImAn analysis | When you run CaImAn |

Create the GUI environment once. It includes Python 3.11, Tk for the Tkinter interface, and PyYAML for configuration files.

```text
conda create -n deepcad-gui --override-channels -c conda-forge python=3.11 tk pyyaml
```

On Linux, if you want antialiased GUI fonts, you can use the [Xft-enabled Tk build](https://anaconda.org/conda-forge/tk/files?version=8.6.13). To set it up when creating the environment, use this command in place of the standard one:

```bash
conda create -n deepcad-gui --override-channels -c conda-forge python=3.11 pyyaml 'tk[version=8.6.*,build=xft_*]'
```

## 3. Configure the analysis environments

Reuse any working analysis environments you already have. If you need to create one, follow the [DeepCAD-RT installation guide](https://github.com/cabooster/DeepCAD-RT#environment-configuration) or the [CaImAn installation guide](https://caiman.readthedocs.io/en/latest/Installation.html#section-1a-install-with-conda).

> **Note:** Each analysis environment needs PyYAML to read pipeline settings. It may already be installed as part of the analysis software’s dependencies.

### Find the Python executables

Run the command for each stage you plan to use. If your environments have different names, run `conda env list` and substitute the names from your installation.

```text
conda run -n deepcadrt python -c "import sys; print(sys.executable)"
conda run -n caiman python -c "import sys; print(sys.executable)"
```

### Edit `paths.py`

Open `paths.py` in the project folder. For each stage you plan to use, copy the full path printed by the corresponding command into `DEEPCAD_PYTHON` or `CAIMAN_PYTHON`.

On **Windows**, use the path to `python.exe`. Keep the `r` before the opening quote.

```python
DEEPCAD_PYTHON = r"D:\Anaconda3\envs\deepcadrt\python.exe"
CAIMAN_PYTHON = r"D:\Anaconda3\envs\caiman\python.exe"
```

On **Linux or macOS**, the path typically ends in `bin/python`.

```python
DEEPCAD_PYTHON = "/absolute/path/to/anaconda3/envs/deepcadrt/bin/python"
CAIMAN_PYTHON = "/absolute/path/to/anaconda3/envs/caiman/bin/python"
```

If you want the app to use a default DeepCAD-RT model location, set `DEEPCAD_PTH_DIR` in `paths.py` to the **folder containing your trained `.pth` model files**.

**Windows example:**

```python
DEEPCAD_PTH_DIR = r"D:\models\DeepCad_202512161252"
```

**Linux or macOS example:**

```python
DEEPCAD_PTH_DIR = "/home/yourname/models/DeepCad_202512161252"
```

Replace the example with your actual folder path. This sets the model location initially shown in the GUI; you can choose another folder using **Browse...** next to `denoise_model`.

Save `paths.py` before opening the program.

## 4. Open the program

In your Conda-enabled shell, go to the **parent directory** of the `deepcad_caiman_pipeline` folder. For example, if the project is at `C:\Projects\deepcad_caiman_pipeline`, go to `C:\Projects`.

| Shell | Example command |
| --- | --- |
| Windows Anaconda Prompt or Command Prompt | `cd /d "C:\Projects"` |
| Windows PowerShell | `Set-Location "C:\Projects"` |
| Linux or macOS terminal | `cd "/path/to/projects"` |

Activate the GUI environment and launch the program:

```text
conda activate deepcad-gui
python start_pipeline.py
```

`deepcad-gui` is the only environment you activate to launch the app. When you start a job, the pipeline uses the Python executables configured in `paths.py` for the analysis stages you selected.

If the window does not open, keep the terminal open to read the error. You can check that the active environment can import the GUI dependencies with:
```text
python -c "import tkinter, yaml; print('GUI imports OK')"
```

The application writes output to `results` inside the project folder.
