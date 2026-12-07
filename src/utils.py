from pathlib import Path
import datetime
import os
import struct

try:
    import yaml
except ImportError as exc:
    raise ImportError(
        "Saving YAML requires PyYAML. Install it with `pip install pyyaml`."
    ) from exc


class ConfigDumper(yaml.SafeDumper):
    pass


class ConfigLoader(yaml.SafeLoader):
    pass


def _represent_tuple(dumper, value):
    return dumper.represent_sequence("!tuple", value)


def _construct_tuple(loader, node):
    return tuple(loader.construct_sequence(node, deep=True))


ConfigDumper.add_representer(tuple, _represent_tuple)
ConfigLoader.add_constructor("!tuple", _construct_tuple)


def save_yaml_config(variables, path_name, file_name):
    config_path = os.path.join(path_name, file_name)
    print(config_path)
    with open(config_path, "w", encoding="utf-8") as yaml_file:
        yaml.dump(variables, yaml_file, Dumper=ConfigDumper, sort_keys=False)
    return config_path

def load_yaml_config(file_path):
    input_path = Path(file_path)
    if not input_path.is_file():
        raise FileNotFoundError(f"YAML configuration file not found: {file_path}")
    
    with input_path.open("r", encoding="utf-8") as yaml_file:
        variables = yaml.load(yaml_file, Loader=ConfigLoader)
    
    return variables

def find_tiff_files(folders, recursive=True):
    """List TIFF paths in the pipeline's default alphabetical order."""
    movie_paths = []
    for folder in folders:
        folder_paths = []
        for root, _, filenames in os.walk(folder):
            for filename in filenames:
                if os.path.splitext(filename)[1].lower() in {".tif", ".tiff"}:
                    folder_paths.append(os.path.abspath(os.path.join(root, filename)))
            if not recursive:
                break
        movie_paths.extend(sorted(folder_paths))
    return movie_paths


def create_folder_structure():
    date_string = datetime.datetime.now().strftime("%Y%m%d")
    base_dir = os.path.join(os.getcwd(), "results", date_string)
    os.makedirs(base_dir, exist_ok=True)

    run_numbers = []

    for name in os.listdir(base_dir):
        folder_path = os.path.join(base_dir, name)

        if not os.path.isdir(folder_path):
            continue
        if not name.startswith("pipeline_run"):
            continue

        number = name.removeprefix("pipeline_run")
        if number.isdecimal():
            run_numbers.append(int(number))

    next_run = max(run_numbers, default=0) + 1
    session_dir = os.path.join(base_dir, f"pipeline_run{next_run:03d}")
    os.makedirs(session_dir, exist_ok=True)

    return session_dir

def inspect_tiff_metadata(file_path):
    """Return the first page's DateTime text, or None if it is missing."""

    with open(file_path, "rb") as file:
        byte_order = file.read(2)
        if byte_order not in (b"II", b"MM"):
            raise ValueError("This is not a TIFF file.")

        endian = "<" if byte_order == b"II" else ">"

        def read_number(format_code):
            size = struct.calcsize(format_code)
            return struct.unpack(endian + format_code, file.read(size))[0]

        version = read_number("H")

        if version == 42:  # Regular TIFF
            offset_format = "I"
            count_format = "H"
            entry_format = endian + "HHI4s"
            inline_size = 4

        elif version == 43:  # BigTIFF
            offset_size = read_number("H")
            reserved = read_number("H")
            if offset_size != 8 or reserved != 0:
                raise ValueError("Unsupported BigTIFF header.")

            offset_format = "Q"
            count_format = "Q"
            entry_format = endian + "HHQ8s"
            inline_size = 8

        else:
            raise ValueError("Unsupported TIFF format.")

        first_page_offset = read_number(offset_format)
        if first_page_offset == 0:
            return None

        file.seek(first_page_offset)
        tag_count = read_number(count_format)

        for _ in range(tag_count):
            entry = file.read(struct.calcsize(entry_format))
            tag_id, data_type, count, value_bytes = struct.unpack(
                entry_format, entry
            )

            # TIFF type 2 stores text.
            if tag_id != 306 or data_type != 2:  # DateTime tag
                continue

            if count <= inline_size:
                text_bytes = value_bytes[:count]
            else:
                next_entry = file.tell()
                text_offset = struct.unpack(
                    endian + offset_format, value_bytes
                )[0]
                file.seek(text_offset)
                text_bytes = file.read(count)
                file.seek(next_entry)

            return (
                text_bytes.rstrip(b"\x00").decode("utf-8", errors="replace")
            ) or None

    return None


