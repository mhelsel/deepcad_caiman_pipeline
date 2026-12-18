# DeepCAD-RT and CaImAn Pipeline

The desktop GUI processes calcium imaging TIFFs. It can join split OME-TIFF recordings, denoise movies with DeepCAD-RT, and analyze them with CaImAn. You can run the full pipeline or select just the steps you need. This guide covers GUI setup on Windows, macOS, and Linux.

Already set up? [Open the GUI](#open-the-gui). For scripted runs, see [Command-line use](#command-line-use).

## Download the code

Open the [GitHub repository](https://github.com/mhelsel/deepcad_caiman_pipeline), choose **Code → Download ZIP**, and extract it. If you have Git, you can clone the repository instead.

```text
git clone https://github.com/mhelsel/deepcad_caiman_pipeline.git
cd deepcad_caiman_pipeline
```

Open a terminal in the project folder that contains this README.

## Set up the GUI environment

On Windows, open **Anaconda Prompt**. On macOS or Linux, open **Terminal**. Run `conda --version` to check that Conda is available. [Conda installation guide](https://docs.conda.io/projects/conda/en/stable/user-guide/install/index.html)

If `conda activate` asks you to initialize your shell, run the matching command once and reopen the shell. [Conda shell setup](https://docs.conda.io/projects/conda/en/stable/commands/init.html)

| Shell | Initialization command |
| --- | --- |
| Windows PowerShell | Run `conda init powershell` from Anaconda Prompt. |
| macOS with zsh | `conda init zsh` |
| Linux with Bash | `conda init bash` |

Create the GUI environment once using the same command on all three platforms. It supplies Python and Tk for the interface, plus the packages needed to read settings and concatenate TIFFs. [Conda environment setup](https://docs.conda.io/projects/conda/en/stable/user-guide/tasks/manage-environments.html)

```text
conda create -n deepcad-gui --override-channels -c conda-forge python=3.11 tk numpy tifffile pyyaml
```

## Configure DeepCAD-RT and CaImAn

Set up the analysis tools you plan to use. Concatenation runs in the GUI environment. Each analysis tool runs in its own Python environment, and the GUI starts that environment's Python for you.

- **DeepCAD-RT** needs an NVIDIA GPU with CUDA support, CUDA-enabled PyTorch, and a model folder containing trained `.pth` files. Use your lab's existing environment and checkpoint if available. On macOS, uncheck **DeepCAD** and use the GUI for concatenation or CaImAn. [DeepCAD-RT environment setup](https://github.com/cabooster/DeepCAD-RT#environment-configuration)
- **CaImAn** needs a working CaImAn environment. Follow the installation and data setup instructions for your operating system. [CaImAn installation guide](https://caiman.readthedocs.io/en/latest/Installation.html)

Both analysis environments need PyYAML. To find the executables, run the commands below for the environments you use. Replace `deepcadrt` or `caiman` with the names from `conda env list` if yours differ.

```text
conda run -n deepcadrt python -c "import sys, yaml; print(sys.executable)"
conda run -n caiman python -c "import sys, yaml; print(sys.executable)"
```

In `examples/manifest.json`, replace the corresponding values in `environments` with the printed paths. Use forward slashes in JSON paths. A Windows example is shown below.

```json
"environments": {
    "deepcad-rt": "C:/Users/yourname/miniforge3/envs/deepcadrt/python.exe",
    "caiman": "C:/Users/yourname/miniforge3/envs/caiman/python.exe"
}
```

On macOS and Linux, Conda's Python executable typically ends in `bin/python`. For example, the `caiman` path might be `/Users/yourname/miniforge3/envs/caiman/bin/python` on macOS or `/home/yourname/miniforge3/envs/caiman/bin/python` on Linux.

The example manifest also points to the shared defaults in `configs/parameters.yaml` and to the project's `results` folder. You can set `results_folder` to a different writable location. Relative paths in the manifest are relative to the manifest's directory. The GUI collects the Mouse ID and input TIFFs each run.

## Open the GUI

From the project folder that contains `src` and `examples`, activate the GUI environment and launch the app. Use the same commands on Windows, macOS, and Linux.

```text
conda activate deepcad-gui
python src/gui.py
```

The app opens with `examples/manifest.json`. To load a different manifest, pass its path when you launch. For example, copy `examples/manifest.json` to `examples/lab_manifest.json` and run `python src/gui.py examples/lab_manifest.json`.

## Run a session

1. Enter the **Mouse ID** and choose the steps to run using **Concatenate TIFF parts**, **DeepCAD**, and **CaImAn**.
2. Select inputs using the controls for your workflow.

   - **Split TIFFs.** Leave **Concatenate TIFF parts** checked. Click **Choose Parent Folder** and select the directory containing your session folders, such as `TSeries-Reaching-F-001`. Pick the **channel to run**. The default is 2. All matching sessions are included initially. Use **Exclude Selected**, **Restore Excluded**, **Move Up**, and **Move Down** to set the numbered session order. The selected sessions must have readable `.env` acquisition dates that agree.
   - **Existing TIFFs.** Uncheck **Concatenate TIFF parts**. Use **Add Folder** or **Add TIFFs** and arrange them with **Move Up** and **Move Down**. CaImAn receives the files in that order. If DeepCAD starts from existing inputs, select every TIFF in one folder that contains only those TIFFs. Enter an optional **Acquisition Date** in `YYYY-MM-DD` format. Leaving it blank puts the run under `results/unknown/`.

3. Review the enabled tool settings. For DeepCAD, click **Browse** beside **Model folder** and select the folder that directly contains your `.pth` files. Edits apply to that run and are recorded with its results.
4. Click **Validate** to check the configuration. The terminal shows the planned inputs and output paths. When validation succeeds, click **Run** to start processing. Keep the terminal open to see progress or error details.
5. Click **Cancel Run** to stop an active run. The GUI shows **Cancelling…** while the worker processes stop. Files already written may still be present in the run folder.

Common workflows are all three steps for raw recordings, **Concatenate TIFF parts** alone to assemble movies, or **DeepCAD** and/or **CaImAn** with concatenation off to use existing TIFFs.

## Find your results

By default, each run gets a directory under `results/<acquisition_date>/<mouse_id>/`. The runner assigns `pipeline_run_001`, `pipeline_run_002`, and so on for that date and mouse. The terminal prints the saved manifest path when the run starts.

| File or folder | Contents |
| --- | --- |
| `manifest.json` | Selected inputs and their order, pipeline steps, destinations, run status, and error message if applicable |
| `parameters.yaml` | Settings used by the steps that ran, including edits made in the GUI and the actual output paths |
| `deepcad_results/<checkpoint>/` | DeepCAD-denoised TIFFs |
| `caiman_results/` | `caiman_estimates.mat` and enabled QC plots or other CaImAn exports |

Concatenated movies are saved under the selected parent folder, for example `2026_09_17_N3684_TSeries-Reaching_Ch2_concat/`. The runner reuses matching concatenated movies already present in that folder.

## Troubleshooting

- **The window does not open.** In the GUI environment, run `python -c "import tkinter, yaml, numpy, tifffile; print('GUI imports OK')"`. Also check that `examples/manifest.json` points to an existing `parameters_file`.
- **Validate or Run is disabled.** Enter a Mouse ID, select at least one pipeline step, and add inputs for that workflow. If there are no matching split TIFFs, check the selected parent folder and channel.
- **An environment or checkpoint is missing.** Check that the executable paths in `examples/manifest.json` match the output of `conda run`, and that the DeepCAD **Model folder** contains the `.pth` files directly.
- **Validation reports missing or conflicting acquisition dates.** Check the `.env` files for the included session folders. For existing TIFFs, use the optional date field in the GUI.

## Command-line use

Run the following commands from the project root in Windows PowerShell with the GUI environment active. The command-line runner uses a manifest to select steps and inputs.

### 1. Copy the configuration

Use a Python environment with NumPy, tifffile, and PyYAML to launch `runner.py`. For each enabled analysis step, have its own working Python environment available. DeepCAD-RT also needs a trained `.pth` checkpoint.

Use PowerShell to copy both templates into the project root when setting up a new configuration.

```powershell
Copy-Item .\examples\manifest.json .\run_manifest.json
Copy-Item .\configs\parameters.yaml .\run_parameters.yaml
```

### 2. Edit `run_manifest.json`

- Set `mouse_id`, a starting `run_id` such as `pipeline_run_001`, and `results_folder` to a location where you can write results. A short Windows path such as `C:/results` leaves room for DeepCAD's generated TIFF filenames. The runner assigns the next available ID for the acquisition and mouse.
- Set `parameters_file` to `run_parameters.yaml` for the copies above. Relative paths such as `parameters_file`, `base_dir`, `results_folder`, and executable paths resolve from the directory containing the input manifest. Use `/` in Windows paths inside JSON, as in `C:/imaging/N3684`.
- Set `environments` to the full `python.exe` path for each enabled analysis step. Use the keys `deepcad-rt` and `caiman`.
- For raw recordings, set `base_dir` to the directory containing your session folders. List the folders in `folder_order` and put their exact TIFF filenames in `raw_tiff_inputs`. List each session's parts in acquisition order and choose the intended channel through the TIFF filenames. Concatenation writes one movie per recording, cycle, and channel within each session. Set `concatenation_folder` to the output folder name under `base_dir`.

The example below selects two parts of a single Channel 2 movie and enables all three steps.

```json
{
  "base_dir": "C:/imaging/N3684",
  "concatenation_folder": "Ch2_concat",
  "folder_order": ["TSeries-Reaching-F-001"],
  "raw_tiff_inputs": {
    "TSeries-Reaching-F-001": [
      "TSeries-Reaching-F-001_Cycle00001_Ch2_000001.ome.tif",
      "TSeries-Reaching-F-001_Cycle00001_Ch2_000002.ome.tif"
    ]
  },
  "steps": ["concatenation", "deepcad-rt", "caiman"],
  "input_from": { "deepcad-rt": "concatenation", "caiman": "deepcad-rt" }
}
```

Use these fields to update the example manifest. The table shows which `steps` and `input_from` values go together.

| Workflow | `steps` | `input_from` |
| --- | --- | --- |
| Full pipeline | `["concatenation", "deepcad-rt", "caiman"]` | `{"deepcad-rt": "concatenation", "caiman": "deepcad-rt"}` |
| Concatenate and run DeepCAD | `["concatenation", "deepcad-rt"]` | `{"deepcad-rt": "concatenation"}` |
| Concatenate and run CaImAn | `["concatenation", "caiman"]` | `{"caiman": "concatenation"}` |
| Concatenate only | `["concatenation"]` | `{}` |
| Run DeepCAD on existing TIFFs | `["deepcad-rt"]` | `{}` |
| Run DeepCAD and CaImAn on existing TIFFs | `["deepcad-rt", "caiman"]` | `{"caiman": "deepcad-rt"}` |
| Run CaImAn on existing TIFFs | `["caiman"]` | `{}` |

For runs starting from existing TIFFs, add `input_files` with the full paths or paths relative to the manifest. List movies in the order you want CaImAn to receive them. When DeepCAD starts from existing TIFFs, put all selected movies in one folder containing only those TIFFs.

```json
{
  "input_files": [
    "C:/imaging/N3684/Ch2_concat/session_001.tif",
    "C:/imaging/N3684/Ch2_concat/session_002.tif"
  ]
}
```

For concatenation runs, the runner reads the acquisition date from the selected folders' Prairie `.env` files. If their dates agree, the runner uses that date. Missing, unreadable, or conflicting metadata triggers a terminal prompt unless you supply `--acquisition-date YYYY-MM-DD`. For runs that start from existing TIFFs, set `acquisition_date` in the manifest or supply the flag when that field is blank or absent.

### 3. Edit `run_parameters.yaml`

Start from the full parameter defaults and modify the settings under each enabled tool's section. Keep YAML indentation and use `true`, `false`, and `null` for booleans and empty values.

- Under `deepcad`, set `pth_dir` to the parent directory containing your model folders and `denoise_model` to the model folder name. For example, with `pth_dir: C:/models/pth` and `denoise_model: DeepCad_202512161252`, put the checkpoint in `C:/models/pth/DeepCad_202512161252`. Check `GPU` and `test_datasize`, which caps the number of frames processed per movie.
- Under `caiman`, set `fr` to the acquisition frame rate in Hz, `dxy` to the spatial calibration in µm per pixel, and `decay_time` to the indicator decay time in seconds. Review `run_motion_correction`, `run_refit`, and the QC plot settings for the run. Leave `existing_mmap_path: null` to build a memmap from the selected TIFFs.
- Configure runner input and output folders in the manifest. Even if the YAML contains older `output_dir`, `output_mat_path`, or `caiman_temp_dir` entries, the runner supplies the analysis destinations. For concatenation through the runner, `raw_tiff_inputs` selects the channel and existing concatenated movies are reused.

### 4. Validate, run, and cancel

Use `--validate-only` to preview the movie order, handoffs, and destination folder.

```powershell
python .\src\runner.py .\run_manifest.json --validate-only
```

Once the preview looks right, start the run with the same manifest.

```powershell
python .\src\runner.py .\run_manifest.json
```

Append `--acquisition-date` to supply a date when metadata is unavailable or conflicting.

```powershell
python .\src\runner.py .\run_manifest.json --acquisition-date 2026-09-17
```

The runner writes to `<results_folder>/<acquisition_date>/<mouse_id>/<run_id>/`. Look there for the saved `manifest.json`, the `parameters.yaml` used in the run, and the tool outputs under the names in `results_subfolders`. The saved manifest records the status and current step. CaImAn writes `caiman_estimates.mat` and any enabled QC plots in its results folder.

Press **Ctrl+C** to cancel. You can also open a second PowerShell terminal and pass `--cancel` the **saved run manifest** path printed when the run starts.

```powershell
python .\src\runner.py --cancel "C:/results/2026-09-17/N3684/pipeline_run_001/manifest.json"
```

Use your active run's path in that command. Cancellation preserves files already written, including partial outputs.

### Standalone concatenation

To use the folder-scanning concatenation script directly, pass it a parent folder. It looks for Prairie session folders with matching XML files and groups split OME-TIFFs by cycle and channel. Use `--dry-run` for a preview, then remove the flag to write movies.

```powershell
python .\src\concatenate.py "C:/imaging/N3684" --channel 2 --out-dir session --dry-run
```
