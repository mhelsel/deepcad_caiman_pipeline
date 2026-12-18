"""Main window for the Deepcad Caiman Pipeline desktop app."""

import argparse
from datetime import date
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import yaml

from concatenate import PART_RE


TITLE = "Deepcad Caiman Pipeline"
DEFAULT_MANIFEST = Path(__file__).resolve().parent.parent / "examples" / "manifest.json"
DEFAULT_PARAMETERS = DEFAULT_MANIFEST.parent.parent / "configs" / "parameters.yaml"
SINGLE_IMAGE_PREFIX = "singleimage"
BACKGROUND = "#F2F5F2"
WHITE = "#FFFFFF"
DISABLED_BACKGROUND = "#E8EDE9"
INK = "#20312D"
BORDER = "#D9E2DC"
GREEN = "#28594D"
GREEN_DARK = "#1B4339"
HIDDEN_PARAMETERS = (
    "output_dir", "existing_mmap_path", "caiman_temp_dir", "output_mat_path", "output_mat_file",
    "visualize_images_per_epoch", "display_images", "mc_tiff_sessions", "denoised_tiff_sessions",
    "tiff_dir", "save_hdf5",
)


def add_tool_checkbox(panel, title, selected):
    disabled_controls = []

    def update_panel():
        enabled = selected.get()
        background = WHITE if enabled else DISABLED_BACKGROUND
        panel.configure(background=background)
        checkbox.configure(style="Tool.TCheckbutton" if enabled else "Inactive.Tool.TCheckbutton")

        if enabled:
            for control, previous_state in disabled_controls:
                if previous_state is None:
                    control.state(("!disabled",))
                else:
                    control.configure(state=previous_state)
            disabled_controls.clear()

        controls = list(panel.winfo_children())
        while controls:
            control = controls.pop()
            if control is checkbox:
                continue
            controls.extend(control.winfo_children())
            if isinstance(control, (tk.Frame, tk.Canvas)):
                control.configure(background=background)
            if enabled:
                continue
            if isinstance(control, ttk.Widget):
                if not control.instate(("disabled",)):
                    control.state(("disabled",))
                    disabled_controls.append((control, None))
            elif "state" in control.keys() and control.cget("state") != "disabled":
                disabled_controls.append((control, control.cget("state")))
                control.configure(state="disabled")

    checkbox = ttk.Checkbutton(panel, text=title, variable=selected,
                               style="Tool.TCheckbutton", command=update_panel)
    checkbox.grid(row=0, column=0, sticky="w")
    return update_panel


def load_parameters(path):
    with path.open(encoding="utf-8") as parameters_file:
        settings = yaml.safe_load(parameters_file)
    if not isinstance(settings, dict):
        raise ValueError("The parameters file must contain a mapping.")
    if any(section not in settings for section in ("deepcad", "caiman")):
        with DEFAULT_PARAMETERS.open(encoding="utf-8") as parameters_file:
            defaults = yaml.safe_load(parameters_file)
        for section in ("deepcad", "caiman"):
            settings.setdefault(section, defaults.get(section))
    for section in ("deepcad", "caiman"):
        if not isinstance(settings.get(section), dict):
            raise ValueError(f"The parameters file must contain a {section} section.")
    return settings


def show_tool_parameters(panel, section, settings):
    panel.parameter_values = {}
    panel.columnconfigure(0, weight=1)
    panel.rowconfigure(1, weight=1)
    canvas = tk.Canvas(panel, background=WHITE, height=1, width=1, highlightthickness=0)
    canvas.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
    scrollbar = ttk.Scrollbar(panel, orient="vertical", command=canvas.yview)
    scrollbar.grid(row=1, column=1, sticky="ns", pady=(8, 0))
    canvas.configure(yscrollcommand=scrollbar.set)

    fields = tk.Frame(canvas, background=WHITE)
    fields.columnconfigure(1, weight=1)
    embedded = canvas.create_window(0, 0, window=fields, anchor="nw")
    fields.bind("<Configure>", lambda event: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.bind("<Configure>", lambda event: canvas.itemconfigure(embedded, width=event.width))

    visible_settings = {name: value for name, value in settings[section].items() if name not in HIDDEN_PARAMETERS}
    first_row = 0
    if section == "deepcad":
        model_root = visible_settings.pop("pth_dir", "") or ""
        model_name = visible_settings.pop("denoise_model", "") or ""
        add_deepcad_model_picker(panel, fields, model_root, model_name)
        first_row = 1

    for row, (name, value) in enumerate(visible_settings.items(), start=first_row):
        ttk.Label(fields, text=name, style="Parameter.TLabel").grid(
            row=row, column=0, sticky="w", padx=(0, 8), pady=2
        )
        if isinstance(value, bool):
            variable = tk.BooleanVar(master=fields, value=value)
            ttk.Checkbutton(fields, variable=variable, style="Parameter.TCheckbutton").grid(
                row=row, column=1, sticky="w", pady=2
            )
        elif isinstance(value, list) and all(type(item) in (int, float) for item in value):
            sequence = tk.Frame(fields, background=WHITE)
            sequence.grid(row=row, column=1, sticky="w", pady=2)
            variable = []
            for item in value:
                number_type = tk.IntVar if isinstance(item, int) else tk.DoubleVar
                number = number_type(master=sequence, value=item)
                variable.append(number)
                ttk.Entry(sequence, width=7, textvariable=number).pack(side="left", padx=(0, 4))
        else:
            if isinstance(value, int) or (name == "qc_seed" and value is None):
                variable = tk.IntVar(master=fields, value="" if value is None else value)
            elif isinstance(value, float):
                variable = tk.DoubleVar(master=fields, value=value)
            else:
                if value is None:
                    text = ""
                else:
                    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
                variable = tk.StringVar(master=fields, value=text)
            entry = ttk.Entry(fields, width=12, textvariable=variable)
            entry.grid(row=row, column=1, sticky="ew", pady=2)
            if value is not None and not isinstance(value, (str, int, float)):
                entry.state(("readonly",))
        panel.parameter_values[name] = variable


def collect_parameters(settings, deepcad_box, caiman_box):
    run_settings = settings.copy()
    for section, panel in (("deepcad", deepcad_box), ("caiman", caiman_box)):
        section_settings = settings[section].copy()
        for name, variable in panel.parameter_values.items():
            original = section_settings.get(name)
            try:
                if isinstance(variable, list):
                    value = [read_parameter(panel, item) for item in variable]
                elif original is None and panel.getvar(str(variable)) == "":
                    value = None
                elif original is None or isinstance(original, (str, int, float)):
                    value = read_parameter(panel, variable)
                else:
                    # Read-only fields keep their original YAML values.
                    continue
            except (ValueError, tk.TclError) as error:
                raise ValueError(f"Enter a valid value for {section}.{name}.") from error
            section_settings[name] = value
        run_settings[section] = section_settings
    return run_settings


def read_parameter(panel, variable):
    if isinstance(variable, tk.IntVar):
        # IntVar.get() can truncate decimal text entered in an integer field.
        return int(str(panel.getvar(str(variable))))
    return variable.get()


def prepare_run_manifest(manifest, manifest_path, deepcad_enabled, caiman_enabled,
                         concatenate_enabled, selected_files, *, base_dir=None):
    if not selected_files:
        raise ValueError("Select TIFFs for this run.")

    run_manifest = manifest.copy()
    run_manifest.pop("acquisition_date", None)
    manifest_dir = manifest_path.resolve().parent
    # These paths are relative to the source manifest, which stays in place.
    results_folder = manifest.get("results_folder")
    if isinstance(results_folder, str) and results_folder.strip():
        run_manifest["results_folder"] = str((manifest_dir / results_folder).resolve())
    environments = manifest.get("environments")
    if isinstance(environments, dict):
        run_manifest["environments"] = {
            step: str(manifest_dir / path) if isinstance(path, str) and path.strip() else path
            for step, path in environments.items()
        }
    steps = []
    input_from = {}
    if concatenate_enabled:
        steps.append("concatenation")
        sessions = {}
        channels = set()
        for path in selected_files:
            match = PART_RE.fullmatch(path.name)
            if match is None:
                raise ValueError(f"Expected a split TIFF part: {path.name}")
            channels.add(int(match["ch"]))
            recordings = sessions.setdefault(path.parent, {})
            parts = recordings.setdefault(match["base"], [])
            parts.append((int(match["part"]), path.name))

        if base_dir is None or len(channels) != 1:
            raise ValueError("Choose a parent folder and a single channel for concatenation.")
        raw_inputs = {}
        for folder, recordings in sessions.items():
            try:
                folder_name = str(folder.relative_to(base_dir))
            except ValueError:
                folder_name = str(folder)
            raw_inputs[folder_name] = [name for parts in recordings.values() for _, name in sorted(parts)]
        run_manifest.update(base_dir=str(base_dir), folder_order=list(raw_inputs), raw_tiff_inputs=raw_inputs,
                            channel=next(iter(channels)))
        run_manifest.pop("concatenation_folder", None)
        run_manifest.pop("input_files", None)
    else:
        run_manifest["input_files"] = [str(path) for path in selected_files]
        for key in ("base_dir", "folder_order", "raw_tiff_inputs", "concatenation_folder", "channel"):
            run_manifest.pop(key, None)
    if deepcad_enabled:
        if steps:
            input_from["deepcad-rt"] = steps[-1]
        steps.append("deepcad-rt")
    if caiman_enabled:
        if steps:
            original_sources = manifest.get("input_from", {})
            if not isinstance(original_sources, dict):
                raise ValueError("The run manifest's input_from must be an object.")
            preferred_source = original_sources.get("caiman")
            input_from["caiman"] = preferred_source if preferred_source in steps else steps[-1]
        steps.append("caiman")
    if not steps:
        raise ValueError("Select DeepCAD or CaImAn to run this manifest.")
    run_manifest.update(steps=steps, input_from=input_from, parameters_file="parameters.yaml")
    return run_manifest


def add_input_panel(window, manifest, manifest_path, settings, acquisition_date):
    panel = tk.Frame(window, background=WHITE, padx=12, pady=8,
                     highlightbackground=BORDER, highlightthickness=1)
    panel.grid(row=2, column=0, sticky="ew", padx=24, pady=(8, 0))
    panel.columnconfigure(0, weight=1)

    concatenate_enabled = tk.BooleanVar(master=panel, value="concatenation" in manifest["steps"])
    has_inputs = tk.BooleanVar(master=panel, value=False)
    ttk.Checkbutton(panel, text="Concatenate TIFF parts", variable=concatenate_enabled,
                    style="Tool.TCheckbutton").grid(row=0, column=0, sticky="w")

    manifest_dir = manifest_path.resolve().parent
    existing_files = [(manifest_dir / name).resolve() for name in (manifest.get("input_files") or [])]
    def parts_by_channel(paths):
        parts = {}
        for path in paths:
            match = PART_RE.fullmatch(path.name)
            if match is not None and path.is_file():
                parts.setdefault(int(match["ch"]), []).append(path)
        return parts

    session_files = {}
    parent_folder = None
    if manifest.get("base_dir"):
        base_dir = (manifest_dir / manifest["base_dir"]).resolve()
        raw_tiff_inputs = manifest.get("raw_tiff_inputs") or {}
        for folder in manifest.get("folder_order") or []:
            session = base_dir / folder
            if session.name.casefold().startswith(SINGLE_IMAGE_PREFIX):
                continue
            files = [(session / name).resolve() for name in raw_tiff_inputs.get(folder, [])]
            parts = parts_by_channel(files)
            if not files or sum(len(paths) for paths in parts.values()) != len(files):
                session_files.clear()
                break
            session_files[session] = parts
        if session_files:
            parent_folder = base_dir
    session_order = list(session_files)
    if not all(path.is_file() for path in existing_files):
        existing_files.clear()

    channel_default = manifest.get("channel")
    if channel_default is None:
        channel_default = settings.get("concatenation", {}).get("channel", 2)
    channel = tk.StringVar(master=panel, value=channel_default)

    folder_controls = tk.Frame(panel, background=WHITE)
    folder_controls.columnconfigure(1, weight=1)
    folder_path = tk.StringVar(master=panel)
    input_label = ttk.Label(panel, style="Parameter.TLabel")
    input_label.grid(row=2, column=0, sticky="w", pady=(4, 0))
    file_list = tk.Listbox(panel, height=9, selectmode="extended", exportselection=False)
    file_list.grid(row=3, column=0, sticky="ew")
    scrollbar = ttk.Scrollbar(panel, orient="vertical", command=file_list.yview)
    scrollbar.grid(row=3, column=1, sticky="ns")
    file_list.configure(yscrollcommand=scrollbar.set)

    def channel_to_run():
        try:
            number = int(channel.get())
        except ValueError:
            return None
        return number if number > 0 else None

    def visible_sessions():
        number = channel_to_run()
        return [folder for folder in session_order if number in session_files[folder]]

    def selected_inputs():
        if concatenate_enabled.get():
            number = channel_to_run()
            return parent_folder, [path for folder in visible_sessions() for path in session_files[folder][number]]
        return None, existing_files

    def input_status():
        if has_inputs.get():
            return "Ready to run."
        return "Select Folder"

    def browse_parent():
        nonlocal parent_folder
        selected_channel = channel_to_run()
        if selected_channel is None:
            messagebox.showerror(TITLE, "Enter a positive whole number for the channel.", parent=window)
            return
        options = {"initialdir": str(parent_folder)} if parent_folder is not None else {}
        folder = filedialog.askdirectory(parent=window, title="Choose the parent folder of your sessions",
                                         mustexist=True, **options)
        if not folder:
            return
        try:
            root = Path(folder).resolve()
            found_sessions = {}
            for session in sorted(root.iterdir(), key=lambda path: path.name.casefold()):
                if session.name.casefold().startswith(SINGLE_IMAGE_PREFIX) or not session.is_dir():
                    continue
                parts = parts_by_channel(sorted(session.iterdir()))
                if parts:
                    found_sessions[session] = parts
        except OSError as error:
            messagebox.showerror(TITLE, str(error), parent=window)
            return
        parent_folder = root
        session_files.clear()
        session_files.update(found_sessions)
        session_order[:] = found_sessions
        refresh_files()
        if not visible_sessions():
            messagebox.showinfo(TITLE, f"No session folders contain TIFF parts for channel {selected_channel}.",
                                parent=window)

    def add_files(paths):
        for path in paths:
            if path not in existing_files:
                existing_files.append(path)
        refresh_files()

    def browse_files():
        filenames = filedialog.askopenfilenames(parent=window, title="Select input TIFFs",
                                                filetypes=[("TIFF images", "*.tif *.tiff")])
        add_files([Path(name).resolve() for name in filenames])

    def browse_folder():
        folder = filedialog.askdirectory(parent=window, title="Select a folder containing input TIFFs", mustexist=True)
        if not folder:
            return
        try:
            files = sorted(Path(folder).resolve().iterdir())
            paths = [path for path in files if path.suffix.lower() in (".tif", ".tiff") and path.is_file()]
        except OSError as error:
            messagebox.showerror(TITLE, str(error), parent=window)
            return
        if not paths:
            messagebox.showerror(TITLE, "No matching TIFFs were found in that folder.", parent=window)
            return
        add_files(paths)

    def remove_selected():
        if concatenate_enabled.get():
            sessions = visible_sessions()
            for index in file_list.curselection():
                session_order.remove(sessions[index])
        else:
            for index in reversed(file_list.curselection()):
                del existing_files[index]
        refresh_files()

    def restore_sessions():
        session_order.extend(folder for folder in session_files if folder not in session_order)
        refresh_files()

    def move_input(offset):
        selection = file_list.curselection()
        if len(selection) != 1:
            return
        index = selection[0]
        new_index = index + offset
        if not 0 <= new_index < file_list.size():
            return
        if concatenate_enabled.get():
            sessions = visible_sessions()
            current = session_order.index(sessions[index])
            target = session_order.index(sessions[new_index])
            session_order[current], session_order[target] = session_order[target], session_order[current]
        else:
            existing_files[index], existing_files[new_index] = existing_files[new_index], existing_files[index]
        refresh_files()
        file_list.selection_set(new_index)
        file_list.see(new_index)
        update_input_buttons()

    ttk.Button(folder_controls, text="Choose Parent Folder", command=browse_parent).grid(row=0, column=0)
    ttk.Entry(folder_controls, textvariable=folder_path, state="readonly").grid(row=0, column=1, sticky="ew", padx=6)
    ttk.Label(folder_controls, text="channel to run", style="Parameter.TLabel").grid(row=0, column=2)
    ttk.Entry(folder_controls, width=4, textvariable=channel).grid(row=0, column=3, padx=(4, 0))

    date_controls = tk.Frame(panel, background=WHITE)
    ttk.Label(date_controls, text="Acquisition Date (YYYY-MM-DD, optional)",
              style="Parameter.TLabel").pack(side="left", padx=(0, 8))
    ttk.Entry(date_controls, width=12, textvariable=acquisition_date).pack(side="left")

    input_actions = tk.Frame(panel, background=WHITE)
    input_actions.grid(row=4, column=0, sticky="w", pady=(4, 0))
    file_actions = tk.Frame(input_actions, background=WHITE)
    ttk.Button(file_actions, text="Add Folder", command=browse_folder).pack(side="left")
    ttk.Button(file_actions, text="Add TIFFs", command=browse_files).pack(side="left", padx=4)
    ttk.Button(file_actions, text="Remove Selected", command=remove_selected).pack(side="left")

    session_actions = tk.Frame(input_actions, background=WHITE)
    exclude_button = ttk.Button(session_actions, text="Exclude Selected", command=remove_selected)
    restore_button = ttk.Button(session_actions, text="Restore Excluded", command=restore_sessions)
    exclude_button.pack(side="left", padx=(0, 4))
    restore_button.pack(side="left")
    up_button = ttk.Button(input_actions, text="Move Up", command=lambda: move_input(-1))
    down_button = ttk.Button(input_actions, text="Move Down", command=lambda: move_input(1))
    for button in (up_button, down_button):
        button.pack(side="left", padx=(4, 0))

    def update_input_buttons(*_):
        if file_list.cget("state") == "disabled":
            return
        selection = file_list.curselection()
        exclude_button.configure(state="normal" if selection else "disabled")
        restore_button.configure(state="normal" if len(session_order) < len(session_files) else "disabled")
        up_button.configure(state="normal" if len(selection) == 1 and selection[0] > 0 else "disabled")
        down_button.configure(state="normal" if len(selection) == 1 and selection[0] < file_list.size() - 1 else "disabled")

    def refresh_files(*_):
        file_list.delete(0, "end")
        if concatenate_enabled.get():
            folder_path.set(str(parent_folder) if parent_folder is not None else "")
            date_controls.grid_remove()
            folder_controls.grid(row=1, column=0, sticky="ew", pady=(4, 0))
            session_actions.pack(side="left", before=up_button)
            file_actions.pack_forget()
            input_label.configure(text="Session folders in run order")
            sessions = visible_sessions()
            for position, folder in enumerate(sessions, start=1):
                file_list.insert("end", f"{position}. {folder.name}")
            has_inputs.set(bool(sessions))
        else:
            folder_controls.grid_remove()
            date_controls.grid(row=1, column=0, sticky="w", pady=(4, 0))
            session_actions.pack_forget()
            file_actions.pack(side="left", before=up_button)
            input_label.configure(text="Add TIFFs to process")
            for position, path in enumerate(existing_files, start=1):
                file_list.insert("end", f"{position}. {path}")
            has_inputs.set(bool(existing_files))
        update_input_buttons()

    file_list.bind("<<ListboxSelect>>", update_input_buttons)
    concatenate_enabled.trace_add("write", refresh_files)
    channel.trace_add("write", refresh_files)
    refresh_files()
    return concatenate_enabled, selected_inputs, has_inputs, input_status


def add_deepcad_model_picker(panel, fields, model_root, model_name):
    pth_dir = tk.StringVar(master=fields, value=model_root)
    denoise_model = tk.StringVar(master=fields, value=model_name)
    initial_folder = str(Path(model_root) / model_name) if model_root or model_name else ""
    model_folder = tk.StringVar(master=fields, value=initial_folder)

    def split_model_folder(*_):
        folder = Path(model_folder.get())
        pth_dir.set(str(folder.parent))
        denoise_model.set(folder.name)

    model_folder.trace_add("write", split_model_folder)
    panel.parameter_values.update(pth_dir=pth_dir, denoise_model=denoise_model)

    ttk.Label(fields, text="Model folder", style="Parameter.TLabel").grid(
        row=0, column=0, sticky="w", padx=(0, 8), pady=2
    )
    entry = ttk.Entry(fields, width=12, textvariable=model_folder, state="readonly")
    entry.grid(row=0, column=1, sticky="ew", pady=2)
    ttk.Button(fields, text="Browse…", command=lambda: browse_directory(panel, model_folder)).grid(
        row=0, column=2, padx=(6, 0), pady=2
    )


def browse_directory(panel, variable):
    current = Path(variable.get()).expanduser()
    options = {"initialdir": str(current)} if current.is_dir() else {}
    selected = filedialog.askdirectory(parent=panel, **options)
    if selected:
        variable.set(selected)


def style_checkbox_indicators(window, style):
    def make_indicator(border, fill, mark=None):
        image = tk.PhotoImage(master=window, width=20, height=16)
        image.put(border, to=(0, 1, 14, 15))
        image.put(fill, to=(1, 2, 13, 14))
        if mark:
            for x, y in ((3, 7), (4, 8), (5, 9), (6, 8), (7, 7), (8, 6), (9, 5), (10, 4)):
                image.put(mark, to=(x, y, x + 2, y + 2))
        return image

    unchecked = make_indicator("#83978C", WHITE)
    checked = make_indicator(GREEN, GREEN, WHITE)
    disabled_unchecked = make_indicator("#AAB9B1", DISABLED_BACKGROUND)
    disabled_checked = make_indicator("#AAB9B1", "#AAB9B1", WHITE)
    # Tk needs the images to stay alive for as long as the window uses them.
    window.checkbox_images = (unchecked, checked, disabled_unchecked, disabled_checked)

    style.element_create(
        "Pipeline.Checkmark", "image", unchecked,
        ("disabled", "selected", disabled_checked), ("disabled", disabled_unchecked),
        ("selected", checked), sticky="w",
    )
    style.layout("TCheckbutton", [
        ("Checkbutton.padding", {"sticky": "nswe", "children": [
            ("Checkbutton.focus", {"side": "left", "sticky": "w", "children": [
                ("Pipeline.Checkmark", {"side": "left", "sticky": "w"}),
                ("Checkbutton.label", {"sticky": "nswe"}),
            ]}),
        ]}),
    ])
    style.configure("TCheckbutton", focuscolor="#83978C")


def create_window(manifest_path=DEFAULT_MANIFEST):
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or not isinstance(manifest.get("steps"), list):
        raise ValueError("The run manifest must contain a steps list.")
    parameters_file = manifest.get("parameters_file")
    if not isinstance(parameters_file, str) or not parameters_file.strip():
        raise ValueError("The run manifest must specify a parameters_file.")
    parameters_path = manifest_path.resolve().parent / parameters_file
    settings = load_parameters(parameters_path)

    window = tk.Tk()
    window.title(TITLE)
    window.geometry("960x780")
    window.minsize(540, 480)
    window.configure(background=BACKGROUND)
    window.columnconfigure(0, weight=1)
    window.rowconfigure(3, weight=1)

    style = ttk.Style(window)
    style.theme_use("clam")
    style_checkbox_indicators(window, style)
    style.configure("Tool.TCheckbutton", background=WHITE, foreground=INK,
                    font=("Segoe UI", 11, "bold"))
    style.map("Tool.TCheckbutton", background=[("active", WHITE)])
    style.configure("Inactive.Tool.TCheckbutton", background=DISABLED_BACKGROUND)
    style.map("Inactive.Tool.TCheckbutton", background=[("active", DISABLED_BACKGROUND)])
    style.configure("Parameter.TLabel", background=WHITE, foreground=INK)
    style.map("Parameter.TLabel", background=[("disabled", DISABLED_BACKGROUND)],
              foreground=[("disabled", "#65746E")])
    style.configure("Parameter.TCheckbutton", background=WHITE)
    style.map("Parameter.TCheckbutton", background=[("disabled", DISABLED_BACKGROUND), ("active", WHITE)])
    style.configure("Footer.TButton", font=("Segoe UI", 10), padding=(14, 8))
    style.configure("Run.TButton", font=("Segoe UI", 10, "bold"), padding=(14, 8),
                    background=GREEN, foreground=WHITE)
    style.map("Run.TButton", background=[("disabled", "#AAB9B1"), ("active", GREEN_DARK)])

    header = tk.Frame(window, background=GREEN_DARK, padx=24, pady=16)
    header.grid(row=0, column=0, sticky="ew")
    tk.Label(header, text=TITLE, background=GREEN_DARK, foreground=WHITE,
             font=("Segoe UI", 21, "bold")).pack(anchor="w")

    mouse_id = tk.StringVar(master=window)
    mouse_row = tk.Frame(window, background=BACKGROUND)
    mouse_row.grid(row=1, column=0, sticky="w", padx=24, pady=(12, 0))
    tk.Label(mouse_row, text="Mouse ID", background=BACKGROUND, foreground=INK,
             font=("Segoe UI", 12, "bold")).pack(side="left", padx=(0, 8))
    ttk.Entry(mouse_row, width=18, textvariable=mouse_id, font=("Segoe UI", 12)).pack(side="left", ipady=3)

    acquisition_date = tk.StringVar(master=window)
    concatenate_enabled, selected_inputs, has_inputs, input_status = add_input_panel(
        window, manifest, manifest_path, settings, acquisition_date
    )

    main_panel = tk.Frame(window, background=BACKGROUND, padx=24, pady=18)
    main_panel.grid(row=3, column=0, sticky="nsew")
    main_panel.columnconfigure(0, weight=1, uniform="tools")
    main_panel.columnconfigure(1, weight=1, uniform="tools")
    main_panel.rowconfigure(0, weight=1, minsize=90)

    deepcad_box = tk.Frame(main_panel, background=WHITE, padx=12, pady=8,
                           highlightbackground=BORDER, highlightthickness=1)
    deepcad_box.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
    caiman_box = tk.Frame(main_panel, background=WHITE, padx=12, pady=8,
                          highlightbackground=BORDER, highlightthickness=1)
    caiman_box.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

    window.deepcad_selected = tk.BooleanVar(
        master=window, value="deepcad-rt" in manifest["steps"]
    )
    window.caiman_selected = tk.BooleanVar(
        master=window, value="caiman" in manifest["steps"]
    )
    update_deepcad_panel = add_tool_checkbox(deepcad_box, "DeepCAD", window.deepcad_selected)
    show_tool_parameters(deepcad_box, "deepcad", settings)
    update_deepcad_panel()
    update_caiman_panel = add_tool_checkbox(caiman_box, "CaImAn", window.caiman_selected)
    show_tool_parameters(caiman_box, "caiman", settings)
    update_caiman_panel()

    run_refit = caiman_box.parameter_values.get("run_refit")
    if run_refit is not None:
        def sync_refit(*_):
            run_refit.set(not window.deepcad_selected.get())

        window.deepcad_selected.trace_add("write", sync_refit)

    footer = tk.Frame(window, background=WHITE, padx=18, pady=12,
                      highlightbackground=BORDER, highlightthickness=1)
    footer.grid(row=4, column=0, sticky="ew")
    actions = tk.Frame(footer, background=WHITE)
    actions.pack(side="right")
    status = tk.StringVar(master=window)
    ttk.Label(footer, textvariable=status, style="Parameter.TLabel", wraplength=190,
              justify="left").pack(side="left", padx=(0, 8))

    validate_button = ttk.Button(actions, text="Validate", style="Footer.TButton", state="disabled")
    cancel_button = ttk.Button(actions, text="Cancel Run", style="Footer.TButton", state="disabled")
    run_button = ttk.Button(actions, text="Run", style="Run.TButton", state="disabled")
    validate_button.grid(row=0, column=0, padx=(0, 6))
    cancel_button.grid(row=0, column=1, padx=(0, 6))
    run_button.grid(row=0, column=2)

    activity = None
    cancel_requested = False
    locked_controls = []

    def lock_inputs():
        controls = [child for child in window.winfo_children() if child is not footer]
        while controls:
            control = controls.pop()
            controls.extend(control.winfo_children())
            if isinstance(control, (ttk.Entry, ttk.Checkbutton, ttk.Button, ttk.Scrollbar)):
                if not control.instate(("disabled",)):
                    control.state(("disabled",))
                    locked_controls.append(control)
            elif isinstance(control, tk.Listbox) and control.cget("state") == "normal":
                control.configure(state="disabled")
                locked_controls.append(control)

    def unlock_inputs():
        for control in locked_controls:
            if isinstance(control, ttk.Widget):
                control.state(("!disabled",))
            else:
                control.configure(state="normal")
        locked_controls.clear()

    def update_run_controls(*_):
        has_steps = concatenate_enabled.get() or window.deepcad_selected.get() or window.caiman_selected.get()
        has_mouse_id = bool(mouse_id.get().strip())
        ready = has_inputs.get() and has_steps and has_mouse_id and activity is None
        run_button.configure(state="normal" if ready else "disabled")
        validate_button.configure(state="normal" if ready else "disabled")
        cancel_button.configure(state="normal" if activity == "run" and not cancel_requested else "disabled")
        if activity == "validate":
            status.set("Validating…")
        elif activity == "run":
            status.set("Cancelling…" if cancel_requested else "Running…")
        elif has_inputs.get() and not has_steps:
            status.set("Select a pipeline step.")
        elif has_inputs.get() and not has_mouse_id:
            status.set("Enter a Mouse ID.")
        else:
            status.set(input_status())

    def start_run(*, validate_only=False):
        nonlocal activity
        try:
            concatenate = concatenate_enabled.get()
            base_dir, files = selected_inputs()
            run_settings = collect_parameters(settings, deepcad_box, caiman_box)
            run_manifest = prepare_run_manifest(
                manifest, manifest_path, window.deepcad_selected.get(), window.caiman_selected.get(),
                concatenate, files, base_dir=base_dir,
            )
            run_manifest["mouse_id"] = mouse_id.get().strip()
            if not concatenate:
                entered_date = acquisition_date.get().strip()
                if entered_date:
                    try:
                        if date.fromisoformat(entered_date).isoformat() != entered_date:
                            raise ValueError
                    except ValueError:
                        raise ValueError("Enter a valid acquisition date in YYYY-MM-DD format.") from None
                run_manifest["acquisition_date"] = entered_date or "unknown"
        except ValueError as error:
            status.set("Review the inputs and settings.")
            messagebox.showerror(TITLE, str(error), parent=window)
            return

        staging = TemporaryDirectory(prefix="pipeline-gui-")
        try:
            staged_manifest = Path(staging.name) / "manifest.json"
            cancel_file = staged_manifest.with_name(".cancel-requested")
            validation_errors = staged_manifest.with_name("validation-errors.txt")
            staged_manifest.write_text(json.dumps(run_manifest, indent=4), encoding="utf-8")
            staged_manifest.with_name("parameters.yaml").write_text(
                yaml.safe_dump(run_settings, sort_keys=False), encoding="utf-8"
            )
            runner_path = Path(__file__).resolve().with_name("runner.py")
            python_options = ["-u", "-X", "utf8"] if validate_only else ["-u"]
            command = [sys.executable, *python_options, str(runner_path), str(staged_manifest)]
            if concatenate:
                command.extend(["--date-from-env", "--auto-concat-folder"])
            if validate_only:
                command.append("--validate-only")
                with validation_errors.open("wb") as error_log:
                    process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stderr=error_log)
            else:
                command.extend(["--cancel-file", str(cancel_file)])
                process = subprocess.Popen(command, stdin=subprocess.DEVNULL)
        except (OSError, yaml.YAMLError) as error:
            staging.cleanup()
            status.set("Could not start validation." if validate_only else "Could not start the run.")
            messagebox.showerror(TITLE, str(error), parent=window)
            return

        activity = "validate" if validate_only else "run"
        if not validate_only:
            lock_inputs()
        update_run_controls()
        close_after_run = False

        def cancel_run():
            nonlocal cancel_requested
            if cancel_requested:
                return True
            try:
                cancel_file.touch()
            except OSError as error:
                messagebox.showerror(TITLE, f"Could not request cancellation. {error}", parent=window)
                return False
            cancel_requested = True
            update_run_controls()
            return True

        def close_during_run():
            nonlocal close_after_run
            if validate_only:
                close_after_run = True
                return
            if messagebox.askyesno(TITLE, "Cancel the run and close the window?", parent=window):
                # The run may finish while the confirmation dialog is open.
                if activity == "run":
                    close_after_run = cancel_run()
                else:
                    window.destroy()

        def check_run():
            nonlocal activity, cancel_requested
            exit_code = process.poll()
            if exit_code is None:
                window.after(250, check_run)
                return
            validation_message = "Validation failed."
            if validate_only:
                try:
                    validation_log = validation_errors.read_text(encoding="utf-8", errors="replace").rstrip()
                except OSError:
                    validation_log = ""
                if validation_log:
                    if sys.stderr is not None:
                        print(validation_log, file=sys.stderr)
                    prefix = f"{runner_path.name}: error: {staged_manifest}: "
                    validation_message = validation_log.splitlines()[-1]
                    if validation_message.startswith(prefix):
                        validation_message = validation_message[len(prefix):]
            staging.cleanup()
            window.protocol("WM_DELETE_WINDOW", window.destroy)
            activity = None
            cancel_requested = False
            if close_after_run:
                window.destroy()
                return
            unlock_inputs()
            update_run_controls()
            if validate_only:
                status.set("Validation successful." if exit_code == 0 else "Validation failed.")
                if exit_code != 0:
                    messagebox.showerror(TITLE, validation_message, parent=window)
            elif exit_code == 0:
                status.set("Run complete.")
            elif exit_code == 130:
                status.set("Run cancelled.")
            else:
                status.set("Run failed. See the terminal.")
                messagebox.showerror(TITLE, "The run failed. See the terminal for details.", parent=window)

        cancel_button.configure(command=cancel_run)
        window.protocol("WM_DELETE_WINDOW", close_during_run)
        window.after(250, check_run)

    run_button.configure(command=start_run)
    validate_button.configure(command=lambda: start_run(validate_only=True))
    has_inputs.trace_add("write", update_run_controls)
    mouse_id.trace_add("write", update_run_controls)
    window.deepcad_selected.trace_add("write", update_run_controls)
    window.caiman_selected.trace_add("write", update_run_controls)
    update_run_controls()

    return window


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=TITLE)
    parser.add_argument("manifest", type=Path, nargs="?", default=DEFAULT_MANIFEST,
                        help="Run manifest for inputs and environments (default: examples/manifest.json)")
    args = parser.parse_args()
    try:
        window = create_window(args.manifest)
    except (OSError, ValueError, yaml.YAMLError) as error:
        parser.error(str(error))
    window.mainloop()
