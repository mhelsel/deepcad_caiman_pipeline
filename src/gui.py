import os
import ast
import queue
import threading
import tkinter as tk
from tkinter import filedialog, font as tkfont, messagebox, ttk
from dataclasses import dataclass, field
from .parameters import Parameters
from .process_run import PipelineCancelled, run_pipeline
from .utils import create_folder_structure, save_yaml_config


def _format_sequence_value(value):
    if value is None:
        return ""
    return ", ".join(repr(item) if isinstance(item, str) else str(item) for item in value)


def _parse_sequence_value(text, parameter_type):
    value = ast.literal_eval(text)
    if not isinstance(value, (list, tuple)):
        value = [value]
    sequence_type = list if parameter_type == "list" else tuple
    return sequence_type(value)


@dataclass
class AnalysisTool():
    in_use: tk.BooleanVar
    parameters: list

    checkbutton: tk.Checkbutton = None
    card: tk.Frame = None
    label: list[tk.Label] = field(default_factory=list)
    entry: list[tk.Widget] = field(default_factory=list)

    parameter_canvas: tk.Canvas = None
    parameter_frame: tk.Frame = None
    parameter_window: int = None
    parameter_scrollbar: ttk.Scrollbar = None
    # name: str
    # display_name: str
    # in_use: tk.BooleanVar
    # checkbutton: tk.Checkbutton = field(default=None)
    # card: tk.Frame = field(default=None)
    # label: list[tk.Label] = field(default=None)
    # entry: list[tk.Widget] = field(default=None)
    # parameters: dict = field(default_factory=dict)
    # parameter_canvas: tk.Canvas = field(default=None)
    # parameter_frame: tk.Frame = field(default=None)
    # parameter_window: int = field(default=None)
    # parameter_scrollbar: ttk.Scrollbar = field(default=None)

class Application(tk.Tk):
    BG = "#F2F5F2"
    WHITE = "#FFFFFF"
    INK = "#20312D"
    MUTED = "#65746E"
    GREEN = "#28594D"
    GREEN_DARK = "#1B4339"
    LINE = "#D9E2DC"
    RED = "#A33E35"
    DISABLED_BG = "#E8EDE9"

    def __init__(self):
        super().__init__()
        self.title("DeepCaIDmAn")
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        window_width = min(1000, screen_width - 40)
        window_height = min(850, screen_height - 60)
        self.geometry(
            f"{window_width}x{window_height}+{(screen_width - window_width) // 2}+20"
        )
        self.minsize(min(740, window_width), min(700, window_height))
        self.configure(background=self.BG)
        parameters = Parameters()
        self.file_paths = []
        self.parameter_values = {}
        self.pipeline_running = False
        self.pipeline_failed = False
        self.pipeline_cancelled = False
        self.pipeline_cancel_event = None
        self.pipeline_output_queue = queue.Queue()
        self._states_before_pipeline = {}
        self.analysis_tools = {
            "deepcad": AnalysisTool(
                in_use=tk.BooleanVar(value=True),
                parameters=parameters.get_parameters("deepcad"),
            ),
            "caiman": AnalysisTool(
                in_use=tk.BooleanVar(value=True),
                parameters=parameters.get_parameters("caiman"),
            ),
        }
        self.file_count = tk.StringVar(value="0 files")
        self.status_text = tk.StringVar(value="Add folders to get started")

        self._configure_styles()
        self._build_layout()
        self._update_refit_setting()
        self.analysis_tools["deepcad"].in_use.trace_add(
            "write", lambda *_: self._update_refit_setting()
        )
        for parameter_name in ("pth_dir", "denoise_model"):
            self.parameter_values[parameter_name].trace_add(
                "write", lambda *_: self._update_action_state()
            )
        self._refresh_file_list()

    def _configure_styles(self):
        windowing_system = self.tk.call("tk", "windowingsystem")
        if windowing_system == "win32":
            ui_family, monospace_family = "Segoe UI", "Consolas"
        elif windowing_system == "x11":
            installed = {family.casefold() for family in tkfont.families(self)}
            ui_families = ("Clean", "Noto Sans", "DejaVu Sans", "Liberation Sans", "Helvetica", "Bitstream Charter")
            mono_families = ("DejaVu Sans Mono", "Liberation Mono", "Noto Sans Mono", "Courier 10 Pitch")
            ui_family = next((family for family in ui_families if family.casefold() in installed), "sans-serif")
            monospace_family = next((family for family in mono_families if family.casefold() in installed), "monospace")
        else:
            ui_family = tkfont.Font(root=self, font="TkDefaultFont").actual("family")
            monospace_family = tkfont.Font(root=self, font="TkFixedFont").actual("family")

        body_size = 11 if ui_family == "Bitstream Charter" else 10
        self.body_font = (ui_family, body_size)
        self.title_font = (ui_family, 20, "bold")
        self.card_title_font = (ui_family, 12, "bold")
        self.output_font = (monospace_family, 9)
        browse_font = (ui_family, body_size - 1)

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".", font=self.body_font)
        style.configure("TFrame", background=self.BG)
        style.configure("TLabel", background=self.BG, foreground=self.INK)
        style.configure("Section.TLabel", font=(ui_family, 14, "bold"), foreground=self.INK)
        style.configure("Count.TLabel", foreground=self.MUTED)
        style.configure("Card.TFrame", background=self.WHITE)
        style.configure("CardBody.TLabel", background=self.WHITE, foreground=self.MUTED)
        style.configure("Disabled.CardBody.TLabel", background=self.DISABLED_BG, foreground=self.MUTED)
        style.configure("Card.TEntry", fieldbackground=self.WHITE)
        style.map("Card.TEntry", fieldbackground=[("disabled", self.DISABLED_BG)])
        style.configure("File.TLabel", background=self.WHITE)
        style.configure("Primary.TButton", background=self.GREEN, foreground=self.WHITE, padding=(14, 8), font=(ui_family, body_size, "bold"))
        style.map("Primary.TButton", background=[("active", self.GREEN_DARK), ("disabled", "#AAB9B1")])
        style.configure("Secondary.TButton", background=self.WHITE, foreground=self.INK, padding=(12, 7))
        style.map("Secondary.TButton", background=[("active", "#E8EFEA")])
        style.configure("Browse.TButton", background=self.WHITE, foreground=self.INK, padding=(4, 2), font=browse_font, width=0)
        style.map("Browse.TButton", background=[("active", "#E8EFEA")])
        style.configure("Disabled.Browse.TButton", background=self.DISABLED_BG, foreground=self.MUTED, padding=(4, 2), font=browse_font)
        style.map("Disabled.Browse.TButton", background=[("disabled", self.DISABLED_BG)], foreground=[("disabled", self.MUTED)])
        style.configure("Remove.TButton", background=self.WHITE, foreground=self.RED, padding=(8, 3))
        style.map("Remove.TButton", background=[("active", "#F8EAE8")])

    def _build_layout(self):
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

        # Header area with the app title and short context.
        header = tk.Frame(self, bg=self.GREEN_DARK, padx=26, pady=20)
        header.grid(row=0, column=0, sticky="ew")
        tk.Label(
            header,
            text="DeepCAD + CaImAn",
            bg=self.GREEN_DARK,
            fg=self.WHITE,
            font=self.title_font,
        ).pack(anchor="w")

        content = ttk.Frame(self, padding=(18, 10, 18, 8))
        content.grid(row=1, column=0, sticky="nsew")
        content.columnconfigure(0, weight=1, uniform="pipelines")
        content.columnconfigure(1, weight=1, uniform="pipelines")
        content.rowconfigure(4, weight=1)

        # File section: reserved space for selected files with a scrollable list.
        file_heading = ttk.Frame(content)
        file_heading.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ttk.Label(file_heading, text="Selected folder", style="Section.TLabel").pack(side="left")
        ttk.Label(file_heading, textvariable=self.file_count, style="Count.TLabel").pack(side="left", padx=(10, 0))
        
        self.clear_button = ttk.Button(file_heading, text="Clear list", style="Secondary.TButton", command=self._bulk_remove_files)
        self.clear_button.pack(side="right")
        
        ttk.Button(file_heading, text="Select folder", style="Primary.TButton", command=self._select_tiff).pack(side="right", padx=(0, 8))

        file_panel = tk.Frame(content, bg=self.WHITE, highlightbackground=self.LINE, highlightthickness=1)
        file_panel.grid(row=1, column=0, columnspan=2, sticky="nsew")
        file_panel.rowconfigure(0, weight=1)
        file_panel.columnconfigure(0, weight=1)

        self.file_canvas = tk.Canvas(file_panel, height=64, background=self.WHITE, highlightthickness=0, borderwidth=0)
        self.file_canvas.grid(row=0, column=0, sticky="nsew", padx=(10, 0), pady=6)
        # scrollbar = ttk.Scrollbar(file_panel, orient="vertical", command=self.file_canvas.yview)
        # scrollbar.grid(row=0, column=1, sticky="ns", padx=(0, 8), pady=6)
        # self.file_canvas.configure(yscrollcommand=scrollbar.set)

        self.file_list_frame = tk.Frame(self.file_canvas, bg=self.WHITE)
        self.file_list_frame.columnconfigure(0, weight=1)
        self.file_list_window = self.file_canvas.create_window((0, 0), window=self.file_list_frame, anchor="nw")
        self.file_list_frame.bind("<Configure>", self._update_scroll_region)
        self.file_canvas.bind("<Configure>", self._resize_file_list)

        ttk.Label(content, text="Available Analysis Tools", style="Section.TLabel").grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 6))

        self._build_analysis_tool_card(
            content,
            4,
            0,
            1,
            "deepcad",
            "DeepCAD-RT",
        )
        self._build_analysis_tool_card(
            content,
            4,
            1,
            1,
            "caiman",
            "CaImAn",
        )

        ttk.Label(content, text="Pipeline output", style="Section.TLabel").grid(
            row=5, column=0, columnspan=2, sticky="w", pady=(8, 4)
        )
        output_panel = tk.Frame(content, bg=self.WHITE, highlightbackground=self.LINE, highlightthickness=1)
        output_panel.grid(row=6, column=0, columnspan=2, sticky="nsew")
        output_panel.rowconfigure(0, weight=1)
        output_panel.columnconfigure(0, weight=1)
        self.output_text = tk.Text(
            output_panel,
            height=12,
            width=1,
            wrap="word",
            state="disabled",
            background=self.WHITE,
            foreground=self.INK,
            font=self.output_font,
            borderwidth=0,
            padx=8,
            pady=6,
        )
        self.output_text.grid(row=0, column=0, sticky="nsew")
        output_line_height = tkfont.Font(root=self, font=self.output_font).metrics("linespace")
        content.rowconfigure(6, weight=2, minsize=4 * output_line_height + 14)

        footer = tk.Frame(self, bg=self.WHITE, padx=24, pady=14, highlightbackground=self.LINE, highlightthickness=1)
        footer.grid(row=2, column=0, sticky="ew")
        actions = ttk.Frame(footer, style="Card.TFrame")
        actions.pack(side="right")
        ttk.Label(footer, textvariable=self.status_text, style="CardBody.TLabel").pack(side="left")
        self.start_button = ttk.Button(actions, text="Start", style="Primary.TButton", command=self.start_analysis_tool, state="disabled")
        self.start_button.pack(side="right")
        self.quit_button = ttk.Button(actions, text="Quit", style="Secondary.TButton", command=self.destroy)
        self.quit_button.pack(side="right", padx=(0, 8))
        self.cancel_button = ttk.Button(
            actions,
            text="Cancel Run",
            style="Secondary.TButton",
            command=self._cancel_pipeline,
        )
        self.cancel_button.pack(side="right", padx=(0, 8))
        self.cancel_button.pack_forget()
        # self.add_folders_button = next(
        #     widget for widget in file_heading.winfo_children()
        #     if isinstance(widget, ttk.Button) and widget.cget("text") == "Select folder"
        # )

    def _build_analysis_tool_card(self, parent, row, column, columnspan, analysis_tool, title): #, parameters):
        card = tk.Frame(parent, bg=self.WHITE, highlightbackground=self.LINE, highlightthickness=1, padx=12, pady=8)
        card.grid(
            row=row,
            column=column,
            columnspan=columnspan,
            sticky="nsew",
            padx=(0, 8) if column == 0 else (8, 0),
        )
        card.columnconfigure(1, weight=1)
        card.rowconfigure(1, weight=1)
        self.analysis_tools[analysis_tool].card = card
        checkbutton = tk.Checkbutton(
            card,
            text=title,
            variable=self.analysis_tools[analysis_tool].in_use,
            command=lambda key=analysis_tool: self._toggle_analysis_tool(key),
            bg=self.WHITE,
            fg=self.INK,
            activebackground=self.WHITE,
            activeforeground=self.INK,
            highlightbackground=self.WHITE,
            highlightcolor=self.GREEN,
            selectcolor=self.WHITE,
            font=self.card_title_font,
            anchor="w",
            indicatoron=True,
        )
        self.analysis_tools[analysis_tool].checkbutton = checkbutton
        checkbutton.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 4))
        parameter_panel = tk.Frame(card, bg=self.WHITE)
        parameter_panel.grid(row=1, column=0, columnspan=3, sticky="nsew")
        parameter_panel.columnconfigure(0, weight=1)
        parameter_panel.rowconfigure(0, weight=1)
        parameter_canvas = tk.Canvas(
            parameter_panel,
            height=260,
            background=self.WHITE,
            highlightthickness=0,
            borderwidth=0,
        )
        parameter_canvas.grid(row=0, column=0, sticky="nsew")
        parameter_scrollbar = ttk.Scrollbar(
            parameter_panel,
            orient="vertical",
            command=parameter_canvas.yview,
        )
        parameter_scrollbar.grid(row=0, column=1, sticky="ns")
        parameter_canvas.configure(yscrollcommand=parameter_scrollbar.set)
        parameter_frame = tk.Frame(parameter_canvas, bg=self.WHITE)
        parameter_frame.columnconfigure(1, weight=1)
        parameter_window = parameter_canvas.create_window(
            (0, 0),
            window=parameter_frame,
            anchor="nw",
        )
        self.analysis_tools[analysis_tool].parameter_canvas = parameter_canvas
        self.analysis_tools[analysis_tool].parameter_frame = parameter_frame
        self.analysis_tools[analysis_tool].parameter_window = parameter_window
        self.analysis_tools[analysis_tool].parameter_scrollbar = parameter_scrollbar
        parameter_frame.bind(
            "<Configure>",
            lambda event, key=analysis_tool: self._update_analysis_card_scroll_region(event, key),
        )
        parameter_canvas.bind(
            "<Configure>",
            lambda event, key=analysis_tool: self._resize_analysis_card_contents(event, key),
        )
        parameter_scrollbar.grid_remove()

        parameter_list = self.analysis_tools[analysis_tool].parameters
        for parameter in parameter_list:
            if parameter.name == "pth_dir":
                self.parameter_values[parameter.name] = tk.StringVar(value=parameter.default_val)

        for field_row, parameter in enumerate(parameter_list, start=1):
            if not parameter.display:
                continue
            label_text = (
                f"{parameter.name} (comma-separated)"
                if parameter.type in ("list", "tuple")
                else parameter.name
            )
            parameter_label = ttk.Label(parameter_frame, text=label_text, style="CardBody.TLabel")
            self.analysis_tools[analysis_tool].label.append(parameter_label)
            parameter_label.grid(
                row=field_row,
                column=0,
                sticky="w",
                padx=(0, 10),
                pady=3,
            )
            initial_value = (
                _format_sequence_value(parameter.default_val)
                if parameter.type in ("list", "tuple")
                else parameter.default_val
            )
            value = tk.BooleanVar(value=initial_value) if parameter.type == "bool" else tk.StringVar(value=initial_value)
            self.parameter_values[parameter.name] = value
            if parameter.type == "bool":
                control = tk.Checkbutton(
                    parameter_frame,
                    variable=value,
                    bg=self.WHITE,
                    activebackground=self.WHITE,
                    highlightbackground=self.WHITE,
                    highlightcolor=self.GREEN,
                    selectcolor=self.WHITE,
                )
                control.grid(row=field_row, column=1, columnspan=2, sticky="w", pady=2)
            elif parameter.type in ("path", "model"):
                control = ttk.Entry(parameter_frame, textvariable=value, width=1, style="Card.TEntry", font=self.body_font)
                control.grid(row=field_row, column=1, sticky="ew", pady=3)
                if parameter.name == "denoise_model":
                    root_variable = self.parameter_values["pth_dir"]
                    browse_command = lambda model=value, root=root_variable: self._browse_model_directory(model, root)
                else:
                    browse_command = lambda variable=value: self._browse_directory(variable)
                browse_button = ttk.Button(
                    parameter_frame,
                    text="Browse...",
                    style="Browse.TButton",
                    command=browse_command,
                )
                browse_button.grid(row=field_row, column=2, sticky="w", padx=(6, 8), pady=3)
                self.analysis_tools[analysis_tool].entry.append(browse_button)
            else:
                numeric = parameter.type in ("int", "float")
                control = ttk.Entry(parameter_frame, textvariable=value, width=8 if numeric else 1, style="Card.TEntry", font=self.body_font)
                control.grid(
                    row=field_row,
                    column=1,
                    columnspan=2,
                    sticky="w" if numeric else "ew",
                    padx=(0, 8),
                    pady=2,
                )
            self.analysis_tools[analysis_tool].entry.append(control)

    def _update_analysis_card_scroll_region(self, event, analysis_tool):
        tool = self.analysis_tools[analysis_tool]
        canvas = tool.parameter_canvas
        canvas.configure(scrollregion=canvas.bbox("all"))
        if tool.parameter_frame.winfo_reqheight() > canvas.winfo_height():
            tool.parameter_scrollbar.grid()
        else:
            tool.parameter_scrollbar.grid_remove()

    def _resize_analysis_card_contents(self, event, analysis_tool):
        tool = self.analysis_tools[analysis_tool]
        tool.parameter_canvas.itemconfigure(tool.parameter_window, width=event.width)
        label_width = event.width // 2
        for label in tool.label:
            label.configure(wraplength=label_width)
        self._update_analysis_card_scroll_region(event, analysis_tool)

    def _toggle_analysis_tool(self, analysis_tool):
        tool = self.analysis_tools[analysis_tool]
        enabled = tool.in_use.get()
        background = self.WHITE if enabled else self.DISABLED_BG
        tool.card.configure(bg=background)
        tool.checkbutton.configure(
            bg=background,
            selectcolor=background,
            activebackground=background,
            highlightbackground=background,
        )
        label_style = "CardBody.TLabel" if enabled else "Disabled.CardBody.TLabel"
        for parameter_label in tool.label:
            parameter_label.configure(style=label_style)
        control_state = "normal" if enabled else "disabled"
        tool.parameter_canvas.configure(background=background)
        tool.parameter_canvas.master.configure(background=background)
        tool.parameter_frame.configure(background=background)
        for control in tool.entry:
            if isinstance(control, tk.Checkbutton):
                control.configure(
                    state=control_state,
                    bg=background,
                    activebackground=background,
                    highlightbackground=background,
                    selectcolor=background,
                    disabledforeground=self.MUTED,
                )
            elif isinstance(control, ttk.Button):
                control.configure(
                    state=control_state,
                    style="Browse.TButton" if enabled else "Disabled.Browse.TButton",
                )
            else:
                control.configure(state=control_state)

        self._update_action_state()

    def _update_refit_setting(self):
        # Set the default when DeepCAD changes; users can override the checkbox.
        deepcad_selected = self.analysis_tools["deepcad"].in_use.get()
        self.parameter_values["run_refit"].set(not deepcad_selected)

    def _browse_directory(self, variable):
        current_path = variable.get()
        initial_dir = current_path if os.path.isdir(current_path) else os.getcwd()
        selected_dir = filedialog.askdirectory(initialdir=initial_dir)
        if selected_dir:
            variable.set(selected_dir)

    def _browse_model_directory(self, model_variable, root_variable):
        current_model_path = os.path.join(root_variable.get(), model_variable.get())
        initial_dir = current_model_path if os.path.isdir(current_model_path) else root_variable.get()
        selected_dir = filedialog.askdirectory(initialdir=initial_dir)
        if selected_dir:
            root_variable.set(os.path.dirname(selected_dir))
            model_variable.set(os.path.basename(selected_dir))

    def _selected_analysis_tools(self):
        """Return the analysis_tool names that are currently checked by the user."""
        selected = []
        if self.analysis_tools["deepcad"].in_use.get():
            selected.append("DeepCAD-RT")
        if self.analysis_tools["caiman"].in_use.get():
            selected.append("CaImAn")
        return selected

    def _update_action_state(self):
        if not hasattr(self, "start_button"):
            return
        has_analysis_tool = any(tool.in_use.get() for tool in self.analysis_tools.values())
        pth_dir = self.parameter_values["pth_dir"].get().strip()
        denoise_model = self.parameter_values["denoise_model"].get().strip()
        has_model_folder = bool(
            pth_dir and denoise_model and os.path.isdir(os.path.join(pth_dir, denoise_model))
        )
        needs_model_folder = self.analysis_tools["deepcad"].in_use.get() and not has_model_folder
        can_start = bool(self.file_paths) and has_analysis_tool and not needs_model_folder
        self.start_button.configure(state="normal" if can_start else "disabled")
        if self.pipeline_running:
            self.status_text.set("Pipeline running...")
            self.start_button.configure(state="disabled")
            return
        if not has_analysis_tool:
            self.status_text.set("Select at least one analysis_tool")
        elif not self.file_paths:
            self.status_text.set("Add folders to get started")
        elif needs_model_folder:
            self.status_text.set("Select a DeepCAD model folder using Browse...")
        else:
            self.status_text.set("Folders ready for processing")

    def _select_tiff(self):
        selected_folder = filedialog.askdirectory(
            title="Select a Folder",
            initialdir="/"
        )
        if selected_folder:
            self.file_paths = [selected_folder]
            self._refresh_file_list()

    def _refresh_file_list(self):
        for widget in self.file_list_frame.winfo_children():
            widget.destroy()

        if not self.file_paths:
            ttk.Label(
                self.file_list_frame,
                text="No folder added yet. Select a folder to populate this list", #"No files added yet. Select TIFF files to populate this list.",
                style="CardBody.TLabel",
                padding=18,
            ).grid(row=0, column=0, sticky="w")
        else:
            for row, file_path in enumerate(self.file_paths):
                print(self.file_paths)
                item = tk.Frame(self.file_list_frame, bg=self.WHITE)
                item.grid(row=row, column=0, sticky="ew", pady=2)
                item.columnconfigure(0, weight=1)
                # ttk.Label(item, text=os.path.basename(file_path), style="File.TLabel").grid(row=0, column=0, sticky="w", padx=(8, 12), pady=4)
                ttk.Label(item, text=file_path, width=1, style="File.TLabel").grid(row=0, column=0, sticky="ew", padx=(8, 12), pady=4)
                                
                ttk.Button(
                    item,
                    text="Remove",
                    style="Remove.TButton",
                    command=lambda path=file_path: self._remove_file(path),
                ).grid(row=0, column=1, sticky="e", padx=6, pady=2)

        self.file_count.set(f"{len(self.file_paths)} folder" + ("s" if len(self.file_paths) != 1 else ""))
        self.clear_button.configure(state="normal" if self.file_paths else "disabled")
        self._update_action_state()
        self.file_list_frame.update_idletasks()
        self._update_scroll_region()

    def _update_scroll_region(self, event=None):
        self.file_canvas.configure(scrollregion=self.file_canvas.bbox("all"))

    def _resize_file_list(self, event):
        self.file_canvas.itemconfigure(self.file_list_window, width=event.width)

    def _remove_file(self, file_path):
        if file_path in self.file_paths:
            self.file_paths.remove(file_path)
            self._refresh_file_list()

    def _bulk_remove_files(self):
        self.file_paths.clear()
        self._refresh_file_list()

    def start_analysis_tool(self):
        self._update_action_state()
        if self.start_button.instate(["disabled"]):
            return
        selected = self._selected_analysis_tools()
        
        sess_dir = create_folder_structure()
        
        try:
            parameters = self._get_parameters(sess_dir)
            
        except ValueError as exc:
            messagebox.showerror("Invalid parameter", str(exc))
            return
        # session, sess_dir, path_base = create_folder_structure()
        config_path = save_yaml_config(parameters, sess_dir, "parameters.yaml")

        self._clear_pipeline_output()
        self.pipeline_running = True
        self.pipeline_failed = False
        self.pipeline_cancelled = False
        self.pipeline_cancel_event = threading.Event()
        self.cancel_button.pack(side="right", padx=(0, 8))
        self._set_pipeline_controls_enabled(False)
        self.status_text.set("Pipeline running...")
        threading.Thread(
            target=self._run_pipeline_worker,
            args=(selected, config_path, self.pipeline_cancel_event),
            daemon=True,
        ).start()
        self.after(100, self._drain_pipeline_output)

    def _run_pipeline_worker(self, selected, config_path, cancel_event):
        try:
            run_pipeline(
                selected,
                config_path,
                on_output=lambda line: self.pipeline_output_queue.put(("output", line)),
                cancel_event=cancel_event,
            )
        except PipelineCancelled:
            self.pipeline_output_queue.put(("cancelled", None))
        except Exception as exc:
            self.pipeline_output_queue.put(("error", str(exc)))
        finally:
            self.pipeline_output_queue.put(("done", None))

    def _cancel_pipeline(self):
        if self.pipeline_running and self.pipeline_cancel_event is not None:
            self.pipeline_cancel_event.set()
            self.cancel_button.configure(state="disabled")
            self.status_text.set("Cancelling pipeline...")

    def destroy(self):
        if self.pipeline_running and self.pipeline_cancel_event is not None:
            if messagebox.askyesno("Confirm Exit", "A pipeline is currently running. Do you want to cancel it and exit?"):
                self.pipeline_cancel_event.set()
                self.pipeline_running = False
                super().destroy()
        else:
            super().destroy()


    def _drain_pipeline_output(self):
        finished = False
        while True:
            try:
                message_type, value = self.pipeline_output_queue.get_nowait()
            except queue.Empty:
                break

            if message_type == "output":
                self._append_pipeline_output(value)
            elif message_type == "error":
                self._append_pipeline_output(f"ERROR: {value}")
                self.pipeline_failed = True
            elif message_type == "cancelled":
                self.pipeline_cancelled = True
                self._append_pipeline_output("Pipeline cancelled.")
            elif message_type == "done":
                finished = True

        if finished:
            self.pipeline_running = False
            self.cancel_button.pack_forget()
            self._set_pipeline_controls_enabled(True)
            self._update_action_state()
            if self.pipeline_cancelled:
                self.status_text.set("Pipeline cancelled")
            else:
                self.status_text.set("Pipeline failed" if self.pipeline_failed else "Pipeline finished")
        elif self.pipeline_running:
            self.after(100, self._drain_pipeline_output)

    def _append_pipeline_output(self, text):
        self.output_text.configure(state="normal")
        self.output_text.insert("end", f"{text}\n")
        self.output_text.see("end")
        self.output_text.configure(state="disabled")

    def _clear_pipeline_output(self):
        self.output_text.configure(state="normal")
        self.output_text.delete("1.0", "end")
        self.output_text.configure(state="disabled")

    def _set_pipeline_controls_enabled(self, enabled):
        if not enabled:
            self._states_before_pipeline.clear()
            stack = [self]
            interactive_types = (tk.Button, tk.Checkbutton, tk.Entry, ttk.Button, ttk.Entry)
            while stack:
                parent = stack.pop()
                for widget in parent.winfo_children():
                    stack.append(widget)
                    if widget is self.quit_button or widget is self.cancel_button:
                        continue
                    if isinstance(widget, interactive_types):
                        self._states_before_pipeline[widget] = widget.cget("state")
                        widget.configure(state="disabled")
            return

        for widget, previous_state in self._states_before_pipeline.items():
            if widget.winfo_exists():
                widget.configure(state=previous_state)
        self._states_before_pipeline.clear()
        for tool_name in self.analysis_tools:
            self._toggle_analysis_tool(tool_name)


    def _get_parameters(self, session_dir):
        all_params = {}
        print(self.parameter_values)
        all_params["concatenated_folder"] = self.file_paths
        for tool_name, tool in self.analysis_tools.items():
            if tool.in_use.get():
                params = {}

                for param in tool.parameters:
                    if not param.display:
                        parameter_value = self.parameter_values.get(param.name)
                        raw_value = parameter_value.get() if parameter_value is not None else param.default_val
                    else:
                        raw_value = self.parameter_values[param.name].get()

                    try:
                        if isinstance(raw_value, str):
                            text = raw_value.strip()

                            if text.lower() == "none" or (not text and param.default_val is None):
                                raw_value = None
                            elif param.type in ("list", "tuple"):
                                raw_value = _parse_sequence_value(text, param.type)
                            elif param.type == "int":
                                raw_value = int(text)
                            elif param.type == "float":
                                raw_value = float(text)
                            else:
                                raw_value = text

                        if raw_value is not None and param.type in ("list", "tuple"):
                            expected_type = list if param.type == "list" else tuple
                            if not isinstance(raw_value, expected_type):
                                raise ValueError(f"expected a {param.type}")
                    except (SyntaxError, TypeError, ValueError) as exc:
                        raise ValueError(
                            f"{param.name} must be a valid {param.type} value."
                        ) from exc

                    params[param.name] = raw_value
                if tool_name == "deepcad":
                    results_dir = os.path.join(session_dir, "deepcad_results")  # Create a subdirectory for DeepCAD results
                    if not os.path.exists(results_dir):
                        os.makedirs(results_dir)
                    params["output_dir"] = results_dir  # Update the output_dir parameter for DeepCAD
                elif tool_name == "caiman":
                    results_dir = os.path.join(session_dir, "caiman_results")  # Create a subdirectory for DeepCAD results
                    if not os.path.exists(results_dir):
                        os.makedirs(results_dir)
                        params["output_mat_path"] = os.path.join(results_dir, "caiman_estimates.mat")  # Define the output .mat file path
                        params["caiman_temp_dir"] = os.path.join(results_dir, "temp_files")
                all_params[tool_name] = params
        return all_params
    
