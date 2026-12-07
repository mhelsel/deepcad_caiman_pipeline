from pathlib import Path
from dataclasses import dataclass
import paths

@dataclass
class Parameter:
    name: str
    default_val: any
    type: str
    display: bool = True


class Parameters:
    def __init__(self):

        if paths.DEEPCAD_PTH_DIR:
            model_path = Path(paths.DEEPCAD_PTH_DIR)
            denoise_model = model_path.name
            pth_dir = str(model_path.parent)
        else:
            denoise_model = ""
            pth_dir = ""

        self.parameters = {
            "deepcad": [
                Parameter("denoise_model", denoise_model, "model"),
                Parameter("pth_dir", pth_dir, "path", False),
                Parameter("test_datasize", 40000, "int"),
                Parameter("GPU", '0', "int"),
                Parameter("patch_xy", 96, "int"),
                Parameter("patch_t", 150, "int"),
                Parameter("overlap_factor", 0.4, "float"),
                Parameter("num_workers", 0, "int"),
                Parameter("visualize_images_per_epoch", False, "bool", False),
                Parameter("save_test_images_per_epoch", True, "bool"),
                Parameter("output_dir", "./deepcad\\results", "path", False),
                Parameter("fmap", 16, "int"),
                Parameter("scale_factor", 1, "float"),
                Parameter("display_images", False, "bool", False),
                # Parameter("files", "deepcad/test_files", "path", False),
            ],
            "caiman": [
                Parameter("run_motion_correction", True, "bool"),
                Parameter("run_refit", False, "bool"),
                Parameter("existing_mmap_path", None, "path", False),
                Parameter("caiman_temp_dir", "./", "path", False),
                Parameter("max_workers", 15, "int"),
                Parameter("mem_fraction", 0.7, "float"),
                Parameter("delete_temp_mmaps", True, "bool"),
                Parameter("fr", 115, "float"),
                Parameter("decay_time", 0.04, "float"),
                Parameter("dxy", (2., 2.), "tuple"),
                Parameter("strides", (48, 48), "tuple"),
                Parameter("overlaps", (24, 24), "tuple"),
                Parameter("max_shifts", (6, 6), "tuple"),
                Parameter("max_deviation_rigid", 3, "int"),
                Parameter("pw_rigid", True, "bool"),
                Parameter("p", 2, "int"),
                Parameter("gnb", 2, "int"),
                Parameter("merge_thr", 0.85, "float"),
                Parameter("bas_nonneg", True, "bool"),
                Parameter("rf", 15, "int"),
                Parameter("stride_cnmf", 10, "int"),
                Parameter("K", 4, "int"),
                Parameter("gSig", (3, 3), "tuple"),
                Parameter("method_init", 'greedy_roi', "str"),
                Parameter("ssub", 1, "int"),
                Parameter("tsub", 1, "int"),
                Parameter("min_SNR", 2.0, "float"),
                Parameter("rval_thr", 0.75, "float"),
                Parameter("rval_lowest", 0.20, "float"),
                Parameter("use_cnn", True, "bool"),
                Parameter("min_cnn_thr", 0.9, "float"),
                Parameter("cnn_lowest", 0.1, "float"),
                Parameter("dff_quantile", 8, "int"),
                Parameter("save_mc_tiff", False, "bool"),
                Parameter("mc_tiff_sessions", None, "list", False),
                Parameter("save_denoised_tiff", False, "bool"),
                Parameter("denoised_tiff_sessions", None, "list"),
                Parameter("denoised_components", 'accepted', "str"),
                Parameter("denoised_include_background", True, "bool"),
                Parameter("tiff_dir", None, "path", False),
                Parameter("plot_qc_traces", True, "bool"),
                Parameter("qc_n_traces", 15, "int"),
                Parameter("qc_zoom_s", 10, "int"),
                Parameter("qc_seed", None, "int", False),
                Parameter("plot_qc_rois", True, "bool"),
                Parameter("save_hdf5", False, "bool", False),
                Parameter("overwrite_existing", False, "bool", False),
                Parameter("output_mat_path", None, "path", False),
            ]
        }

    def get_parameters(self, tool_name):
        return self.parameters.get(tool_name)      
