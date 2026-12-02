# DeepCaIDmAn: running the analysis program

This program opens a window for processing calcium-imaging TIFF movies with DeepCAD-RT and CaImAn. You can run DeepCAD denoising, CaImAn analysis, or both in sequence.

These instructions describe the current Windows version. Once your computer is set up, you can use the window without editing code.

## 1. One-time computer setup

Ask the lab member who maintains the analysis software to help with this section. If the program already runs on your computer, go to **Open the program** below.

You need:

- Anaconda or Miniconda.
- A Python environment for DeepCAD, called `deepcadrt` by default, with its dependencies installed.
- A Python environment for CaImAn, called `caiman2` by default, with its dependencies and any required CaImAn model files installed.
- Python 3.9 or newer in the environment used to open the GUI, including Tkinter and PyYAML. Each analysis environment also needs PyYAML to read the saved settings.
- A trained DeepCAD model if you plan to use denoising. The model folder must contain a compatible `.pth` file.
- Enough available memory and disk space for the movies and intermediate files. CaImAn can require several times the uncompressed movie size in temporary disk space.

The repository does not currently include a complete environment installation file. Obtain the working environments from the lab rather than assuming that installing Python alone is sufficient. Have the maintainer check GPU/PyTorch compatibility if you will use GPU acceleration.

### Check the Python paths in `main.py`

The GUI launches the analysis environments using two paths near the top of `main.py`:

```python
DEEPCAD_PYTHON = f"C:\\Users\\{username}\\AppData\\Local\\anaconda3\\envs\\deepcadrt\\python.exe"
CAIMAN_PYTHON = f"C:\\Users\\{username}\\AppData\\Local\\anaconda3\\envs\\caiman2\\python.exe"
```

These defaults only work if Anaconda and the environments are installed in those locations. Activating a different environment before opening the GUI does **not** change these paths.

### Find your environments and update the program's paths

Use `find_environments.py` when setting up a new computer or after moving or recreating an analysis environment. This script lists existing Conda environments; it does not install packages, upgrade environments, or edit `main.py` automatically.

1. Close the GUI if it is open.
2. Open **Anaconda Prompt** and change to the project folder, replacing the example path with your location:

   ```bat
   cd /d "C:\path\to\deepcad-caiman"
   ```

3. Run the environment finder:

   ```bat
   python find_environments.py
   ```

   Each environment is printed with a **Label** and **Path**, for example:

   ```text
   Label: deepcadrt
   Path:  D:\Miniconda3\envs\deepcadrt

   Label: caiman2
   Path:  D:\Miniconda3\envs\caiman2
   ```

4. Find the environments prepared for DeepCAD and CaImAn. Their labels may differ from these examples; ask the maintainer if you are unsure which to use. If either environment is missing, have the maintainer set it up before continuing.
5. Open `main.py` in your editor. Replace the `DEEPCAD_PYTHON` and `CAIMAN_PYTHON` assignments with the corresponding paths from the script, adding `\python.exe` to each. For the example above, the lines would be:

   ```python
   DEEPCAD_PYTHON = r"D:\Miniconda3\envs\deepcadrt\python.exe"
   CAIMAN_PYTHON = r"D:\Miniconda3\envs\caiman2\python.exe"
   ```

   Use your actual paths, keep the quotation marks and the `r` before each opening quotation mark, and confirm that `python.exe` exists inside each environment folder.
6. Save `main.py`, then reopen the program using the steps below. If your GUI environment has a different name, substitute that name for `deepcadrt` in the activation command.

If the script reports **Conda was not found**, open Anaconda Prompt (or the prompt supplied by your Miniforge installation) and try again. For other errors, send the full message to the maintainer.

## 2. Open the program

1. Open **Anaconda Prompt** from the Windows Start menu.
2. Change to the folder containing `gui.py`. Replace the example path below with your project location, keeping the quotation marks:

   ```bat
   cd /d "C:\path\to\deepcad-caiman"
   ```

3. Activate the prepared environment and open the GUI:

   ```bat
   conda activate deepcadrt
   python gui.py
   ```

The window is titled **DeepCaIDmAn** and displays **DeepCAD + CaImAn** at the top. Keep Anaconda Prompt open while using it; startup errors may appear there.

Always launch from the project folder. Relative model paths and the location of the `results` folder depend on the folder from which you launch the program. Use `gui.py` as the entry point; running `main.py` by itself does not open the interface.

## 3. Prepare the input folder

Put the TIFF movies you want to process together in one folder. For a first run, use a small representative dataset.

- For DeepCAD, use TIFF stacks with dimensions ordered as **frames, height, width**. Put the movies directly inside the selected folder and keep unrelated files and subfolders out of it; the current DeepCAD loader does not filter its file list to TIFFs.
- For CaImAn alone, the program finds `.tif` and `.tiff` files in the selected folder **and its subfolders**. Select a folder containing only movies intended for this analysis.
- CaImAn processes the movies together as sessions and sorts their paths alphabetically. Use consistent names such as `session_001.tif`, `session_002.tif`, and `session_010.tif` when order matters. Movies need compatible spatial dimensions.

Selecting another folder replaces the previous selection. The GUI currently selects one input folder at a time.

## 4. Choose the analysis and settings

1. Check the tools you want to use.
2. Click **Select folder** and choose your input folder.
3. Review the parameter values. Scroll within each tool's parameter panel to reach additional settings.

| Selected tools | What happens |
| --- | --- |
| DeepCAD-RT only | Denoises the input movies. |
| CaImAn only | Analyzes the movies in your selected folder. |
| Both | Runs DeepCAD first, then analyzes its output movies with CaImAn. |

Defaults are examples, not settings validated for every experiment. Confirm the following with your lab's analysis protocol:

| Setting | What to check |
| --- | --- |
| DeepCAD `denoise_model` | Use **Browse...** to select the folder containing your trained `.pth` model, rather than an individual file. The default is `deepcad/pth/DeepCad_202512161252`. If several checkpoints are present, the code uses the last filename in sorted order. |
| DeepCAD `test_datasize` | Maximum frames processed per input movie. The default is `40000`; longer movies are truncated to this limit. |
| DeepCAD `GPU` | GPU index, usually `0` for the first GPU. This GUI field currently accepts one integer. |
| DeepCAD `num_workers` | Keep `0` on Windows unless the maintainer advises otherwise. |
| CaImAn `fr` | Your recording's frame rate in frames per second. |
| CaImAn `decay_time` | Expected calcium-transient decay time in seconds. |
| CaImAn `dxy` | Spatial resolution in micrometers per pixel for the two image dimensions. |
| CaImAn `run_motion_correction` | Whether the movies need motion correction. Confirm this if they are already registered. |
| CaImAn `max_workers` and `mem_fraction` | Resource limits. Ask the maintainer for values appropriate to your computer. |

For fields marked **comma-separated**, enter values such as `3, 3` or `48, 48`. Use a decimal point for fractional values, such as `0.4`. Leave `denoised_tiff_sessions` blank to export all sessions when `save_denoised_tiff` is checked; enter `1, 3` to export only sessions 1 and 3. `denoised_components` accepts `accepted` or `all`.

## 5. Start, monitor, and cancel

Click **Start**. Controls are disabled during processing, and messages appear under **Pipeline output**. Processing time depends on movie size, settings, and computer resources.

- **Pipeline finished** means the selected steps returned successfully. Inspect the saved results and quality-control images before using the analysis.
- **Pipeline failed** means a step encountered an error. Read the messages immediately above the failure and save the relevant text for the lab maintainer.
- To stop, click **Cancel Run** and wait for **Pipeline cancelled** before closing the window. Cancelled runs may leave incomplete results and temporary files; keep them separate from completed analyses.

With the current GUI, restart the program after cancelling if **Cancel Run** remains disabled on a later run. Prefer cancelling and waiting over closing the window during processing, so the worker has time to stop the analysis subprocesses.

## 6. Find your results

Each Start attempt creates a numbered folder under `results`, grouped by date. Successful runs have a structure like this; only selected tools have result folders:

```text
deepcad-caiman/
  results/
    YYYYMMDD/
      pipeline_run001/
        parameters.yaml
        deepcad_results/
          ... nested model/movie output folders and denoised TIFFs ...
        caiman_results/
          caiman_estimates.mat
          ... optional QC images and exported TIFFs ...
          temp_files/
```

`parameters.yaml` records the settings used for that run. Keep it with the results. Each new attempt receives a new run number; an empty or partial folder can indicate an invalid, failed, or cancelled attempt.

CaImAn writes its estimates to `caiman_estimates.mat`. With the default quality-control settings, it also saves `caiman_estimates_qc_traces.png` and `caiman_estimates_qc_rois.png` when those plotting stages complete. Motion-corrected and CaImAn-denoised TIFF exports are optional and disabled by default. Temporary memory-map files are deleted after a successful analysis when `delete_temp_mmaps` is checked.

## Troubleshooting

| Problem | What to do |
| --- | --- |
| `conda` is not recognized | Use Anaconda Prompt. If it is unavailable, ask the maintainer to check the Anaconda/Miniconda installation. |
| Python cannot find `gui.py` | Repeat the `cd /d` step using the folder that contains `gui.py`. |
| `No module named yaml` or `Saving YAML requires PyYAML` | Ask the maintainer to install PyYAML in the environment named in the error. The GUI and both analysis steps need it. |
| Another `No module named ...` error | A dependency is missing from the environment running that step. Send the error to the maintainer; installing it in an unrelated environment will not resolve it. |
| `WinError 2` when a step starts | Check the Python executable paths in `main.py`. |
| No model found, an index error while finding a model, or no DeepCAD results | Check that **Browse...** points to a folder containing a compatible `.pth` file. |
| Start stays disabled after checking a tool | With at least one tool checked, select the input folder again. The current GUI does not refresh Start's state on every tool-checkbox change. |
| Invalid parameter | Check the named field for missing numbers, incorrect decimal separators, or incorrectly formatted lists. |
| Memory, GPU-memory, or disk-space error | Save the error and ask the maintainer to review dataset size and resource settings. Avoid repeatedly starting the same failing analysis. |

When asking for help, include the selected tools, the input-folder location, the error text, and the run's `parameters.yaml` if one was created.
