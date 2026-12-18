
if __name__ == "__main__":
    from multiprocessing import freeze_support
    freeze_support()
    import argparse
    import os
    from pathlib import Path

    parser = argparse.ArgumentParser(description="Run CaImAn on an ordered list of TIFF movies")
    parser.add_argument("--params", type=Path, required=True, help="Path to the pipeline parameters YAML")
    parser.add_argument("--inputs", type=Path, nargs="+", required=True, help="Input TIFFs in session order")
    parser.add_argument("--output-dir", type=Path, required=True, help="CaImAn results directory")
    args = parser.parse_args()

    import yaml

    with args.params.open("r", encoding="utf-8") as params_file:
        variables = yaml.safe_load(params_file)["caiman"]

    movie_paths = [str(path) for path in args.inputs]
    output_dir = args.output_dir.resolve()

    print("Caiman movie paths:", movie_paths)
    print("output_dir:", output_dir)
    # ---- Input: one TIFF per session, concatenated in this order -------------------
    # movie_paths = [
    #     r"C:\Users\helselm\Desktop\deepcad-caiman\results\20261109\session002\deepcad_results\DataFolderIs_concat_test_202611091137_ModelFolderIs_DeepCad_202512161252\E_30_Iter_3576\combined1_E_30_Iter_3576_output.tif"
    #     # r"D:\GrC_NearFar\L6751_denovolate\DeepCAD\TSeries-Reaching-001_Cycle00001_Ch2_concat_E_30_Iter_3576_output.tif",
    #     # r"D:\GrC_NearFar\L6751_denovolate\DeepCAD\TSeries-Reaching-002_Cycle00001_Ch2_concat_E_30_Iter_3576_output.tif",
    #     # r"D:\GrC_NearFar\L6751_denovolate\DeepCAD\TSeries-Reaching-003_Cycle00001_Ch2_concat_E_30_Iter_3576_output.tif",
    #     # r"D:\GrC_NearFar\L6751_denovolate\DeepCAD\TSeries-Reaching-004_Cycle00001_Ch2_concat_E_30_Iter_3576_output.tif",
    #     # r"D:\GrC_NearFar\L6751_denovolate\DeepCAD\TSeries-Reaching-005_Cycle00001_Ch2_concat_E_30_Iter_3576_output.tif",
    # ]

    # movie_path1 = r"G:\Lab Members\Selin\Prairie Data\20260917\N3685\DeepCAD_output\DataFolderIs_DeepCAD_input_202609181127_ModelFolderIs_DeepCad_202512161252\E_30_Iter_3576\TSeries-Reaching-F-001_Cycle00001_Ch2_concat_E_30_Iter_3576_output.tif"
    # movie_path2 = r"G:\Lab Members\Selin\Prairie Data\20260917\N3685\DeepCAD_output\DataFolderIs_DeepCAD_input_202609181127_ModelFolderIs_DeepCad_202512161252\E_30_Iter_3576\TSeries-Reaching-N-002_Cycle00001_Ch2_concat_E_30_Iter_3576_output.tif"
    # movie_path3 = r"G:\Lab Members\Selin\Prairie Data\20260917\N3685\DeepCAD_output\DataFolderIs_DeepCAD_input_202609181127_ModelFolderIs_DeepCad_202512161252\E_30_Iter_3576\TSeries-Reaching-N-003_Cycle00001_Ch2_concat_E_30_Iter_3576_output.tif"
    # movie_path4 = r"G:\Lab Members\Selin\Prairie Data\20260917\N3685\DeepCAD_output\DataFolderIs_DeepCAD_input_202609181127_ModelFolderIs_DeepCad_202512161252\E_30_Iter_3576\TSeries-Reaching-N-004_Cycle00001_Ch2_concat_E_30_Iter_3576_output.tif"
    # movie_path5 = r"G:\Lab Members\Selin\Prairie Data\20260917\N3685\DeepCAD_output\DataFolderIs_DeepCAD_input_202609181127_ModelFolderIs_DeepCad_202512161252\E_30_Iter_3576\TSeries-Reaching-F-005_Cycle00001_Ch2_concat_E_30_Iter_3576_output.tif"

    # movie_paths = [
    #                r" c:\Users\helselm\Desktop\N3684\2025_11_01_N3684_TSeries-Reaching_Ch1_concat\TSeries-Reaching-F-001_Cycle00001_Ch1_concat.tif",
    #                r"c:\Users\helselm\Desktop\N3684\2025_11_01_N3684_TSeries-Reaching_Ch1_concat\TSeries-Reaching-N-004_Cycle00001_Ch1_concat.tif",
    #                r" c:\Users\helselm\Desktop\N3684\2025_11_01_N3684_TSeries-Reaching_Ch1_concat\TSeries-Reaching-N-002_Cycle00001_Ch1_concat.tif",
    #                r" c:\Users\helselm\Desktop\N3684\2025_11_01_N3684_TSeries-Reaching_Ch1_concat\TSeries-Reaching-N-003_Cycle00001_Ch1_concat.tif",
    #                r" c:\Users\helselm\Desktop\N3684\2025_11_01_N3684_TSeries-Reaching_Ch1_concat\TSeries-Reaching-F-005_Cycle00001_Ch1_concat.tif"]
    # movie_paths = [movie_path1, movie_path2, movie_path3, movie_path4, movie_path5]
    #movie_paths = [movie_path1]

    # ---- Output ----------------------------------------------------------------------
    output_mat_path = output_dir / "caiman_estimates.mat"
    overwrite_existing = variables["overwrite_existing"] # True       # False: stop at the start if output_mat_path already exists
    save_hdf5 = variables["save_hdf5"] #False               # also save the full CNMF object (same name, .hdf5) for reloading in Python

    # ---- Pipeline switches -----------------------------------------------------------
    run_motion_correction = variables["run_motion_correction"] #True    # False: memmap the TIFFs as they are (e.g. already registered)
    run_refit = variables["run_refit"] # False: keep the patch-based CNMF result (can be better for DeepCAD-denoised data)
    existing_mmap_path = variables["existing_mmap_path"] #None       # C-order .mmap from an earlier run on the same movies: skips MC + memmapping

    # ---- Resources -------------------------------------------------------------------
    caiman_temp_dir = str(output_dir / "tmp")  # Intermediate memmaps can need about three times the movie size.
    max_workers = variables["max_workers"] #15                # upper bound; each stage uses as many workers as fit in free RAM
    mem_fraction = variables["mem_fraction"] #0.7              # share of currently free RAM that workers may use
    delete_temp_mmaps = variables["delete_temp_mmaps"] #True       # True: delete the .mmap files this run created, after the .mat is saved

    # ---- Dataset ---------------------------------------------------------------------
    fr = variables["fr"] #115                        # imaging rate (frames per second)
    decay_time = variables["decay_time"] #0.04               # length of a typical transient (s)
    dxy = tuple(variables["dxy"])                     # spatial resolution (um per pixel)

    # ---- Motion correction -----------------------------------------------------------
    strides = tuple(variables["strides"])              # new patch for pw-rigid correction every x pixels
    overlaps = tuple(variables["overlaps"])            # overlap between patches
    max_shifts = tuple(variables["max_shifts"])        # maximum rigid shift (pixels)
    max_deviation_rigid = variables["max_deviation_rigid"] #3         # maximum deviation of patch shifts from the rigid shift
    pw_rigid = variables["pw_rigid"] #True                 # piecewise-rigid correction

    # ---- CNMF ------------------------------------------------------------------------
    p = variables["p"] #2                           # order of the autoregressive model
    gnb = variables["gnb"] #2                         # number of global background components
    merge_thr = variables["merge_thr"] #0.85                # merging threshold (max correlation)
    bas_nonneg = variables["bas_nonneg"] #True               # nonnegative baseline
    rf = variables["rf"] #15                         # half-size of patches (patch width = 2*rf + 1)
    stride_cnmf = variables["stride_cnmf"] #10                # patch overlap (overlap = stride_cnmf + 1)
    K = variables["K"] #4                           # components per patch
    gSig = variables["gSig"] #(3, 3)                   # expected half-width of neurons (pixels)
    method_init = variables["method_init"] #'greedy_roi'
    ssub = variables["ssub"] #1                        # spatial subsampling during initialization
    tsub =variables["tsub"] # 1                        # temporal subsampling during initialization only; 2 halves CNMF RAM per worker

    # ---- Component evaluation --------------------------------------------------------
    min_SNR = variables["min_SNR"] #2.0
    rval_thr =variables["rval_thr"] # 0.75
    rval_lowest = variables["rval_lowest"] #0.20
    use_cnn = variables["use_cnn"] #True
    min_cnn_thr = variables["min_cnn_thr"] #0.9
    cnn_lowest = variables["cnn_lowest"] #0.1

    # ---- dF/F --------------------------------------------------------------------------
    dff_quantile = variables["dff_quantile"] #8                # F0 = this percentile of each trace, computed separately for each session

    # ---- Quality control (optional) ----------------------------------------------------
    save_mc_tiff = variables["save_mc_tiff"] #False            # write the motion-corrected movie as float32 BigTIFF, one file per session
    mc_tiff_sessions =variables["mc_tiff_sessions"] # None         # None: all sessions; or session numbers in movie_paths order, from 1 (e.g. [1, 3])
    save_denoised_tiff = variables["save_denoised_tiff"] #False      # write CaImAn's denoised movie (A·C + background b·f) as float32 BigTIFF, one file per session
    denoised_tiff_sessions = variables["denoised_tiff_sessions"] #None   # same format as mc_tiff_sessions
    denoised_components = variables["denoised_components"] #'accepted'    # 'accepted' (idx_components) or 'all'
    denoised_include_background = variables["denoised_include_background"] #True  # False: components only (A·C), no background
    tiff_dir = variables["tiff_dir"] #None                 # folder for all TIFFs; None: same folder as output_mat_path
    plot_qc_traces = variables["plot_qc_traces"] #True           # plot dF/F of a few random accepted components (also saved as .png)
    qc_n_traces = variables["qc_n_traces"] #8                 # number of components to plot
    qc_zoom_s = variables["qc_zoom_s"] #10                  # length (s) of the zoomed-in window that shows individual transients
    qc_seed = variables["qc_seed"] #None                  # integer: plot the same components and window every run
    plot_qc_rois = variables["plot_qc_rois"] #True             # accepted/rejected ROI contours on the mean and correlation images (also saved as .png)


    os.environ["MKL_NUM_THREADS"] = "1"
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["VECLIB_MAXIMUM_THREADS"] = "1"
    os.makedirs(caiman_temp_dir, exist_ok=True)
    os.environ["CAIMAN_TEMP"] = caiman_temp_dir

    import gc
    import logging
    import shutil
    import time
    from contextlib import contextmanager

    import cv2
    import matplotlib
    import numpy as np
    import psutil
    import scipy.io as sio
    import tifffile

    # CaImAn runs in a subprocess and writes its QC plots to PNG files.
    matplotlib.use("Agg")

    try:
        cv2.setNumThreads(0)
    except Exception:
        pass

    import caiman as cm
    from caiman.base.movies import get_file_size
    from caiman.motion_correction import MotionCorrect
    from caiman.source_extraction.cnmf import cnmf, params
    from caiman.source_extraction.cnmf.utilities import detrend_df_f
    from caiman.utils.visualization import get_contours

    # logger = logging.getLogger('caiman')
    # logger.setLevel(logging.WARNING)
    # if not logger.handlers:
    #     handler = logging.StreamHandler()
    #     handler.setFormatter(logging.Formatter('%(relativeCreated)12d [%(filename)s:%(funcName)20s():%(lineno)s] %(message)s'))
    #     logger.addHandler(handler)

    run_start = time.time()
    cluster, n_processes = None, 0

    def free_gb():
        return psutil.virtual_memory().available / 1e9


    def start_pool(gb_per_worker, label, cap=None):
        """(Re)start the worker pool with as many workers as fit in free RAM."""
        global cluster, n_processes
        if cluster is not None:
            cm.stop_server(dview=cluster)
            cluster = None
        gc.collect()
        budget = mem_fraction * free_gb()
        n = max(1, min(int(budget // gb_per_worker), max_workers, cap or max_workers))
        if gb_per_worker > budget:
            print(f"WARNING [{label}]: one worker needs ~{gb_per_worker:.1f} GB but the budget is {budget:.0f} GB; "
                "this stage may run out of memory (close other programs or raise tsub).")
        _, cluster, n_processes = cm.cluster.setup_cluster(backend='multiprocessing', n_processes=n,
                                                        ignore_preexisting=True)
        print(f"[{label}] ~{gb_per_worker:.1f} GB per worker, {budget:.0f} GB budget -> {n_processes} workers")


    @contextmanager
    def stage(label):
        t0 = time.time()
        print(f"--- {label} ...")
        yield
        print(f"--- {label} done in {(time.time() - t0) / 60:.1f} min ({free_gb():.0f} GB RAM free)")


    def write_session_tiffs(label, session_idx, paths, block_of):
        """One float32 BigTIFF per chosen session, written a chunk of frames at a time.

        block_of(c0, c1) returns frames c0..c1 of the whole recording as an (n_px, c1 - c0) array.
        """
        with stage(f"Writing {len(paths)} {label} TIFF(s)"):
            chunk = max(1, int(min(4, 0.1 * mem_fraction * free_gb()) * 1e9 / (8 * n_px)))
            session_bounds = np.cumsum([0] + frames_per_session)
            for k, f in zip(session_idx, paths):
                t0, t1 = int(session_bounds[k]), int(session_bounds[k + 1])

                def frame_iter():
                    for c0 in range(t0, t1, chunk):
                        c1 = min(c0 + chunk, t1)
                        block = np.asarray(block_of(c0, c1), dtype=np.float32)
                        yield from block.T.reshape((c1 - c0,) + dims, order='F')

                tifffile.imwrite(f, frame_iter(), shape=(t1 - t0,) + dims, dtype=np.float32, bigtiff=True,
                                photometric='minisblack', metadata={'axes': 'TYX'})
                print(f"  {f} ({f.stat().st_size / 1e9:.1f} GB)")




    missing = [p_ for p_ in movie_paths if not Path(p_).exists()]
    if missing:
        raise FileNotFoundError(f"Movie(s) not found: {missing}")
    output_mat_path = Path(output_mat_path)
    if not output_mat_path.parent.exists():
        raise FileNotFoundError(f"Output folder does not exist: {output_mat_path.parent}")
    if output_mat_path.exists() and not overwrite_existing:
        raise FileExistsError(f"{output_mat_path} already exists. Pick a new name or set overwrite_existing = True.")
    
    dims, frames = get_file_size(movie_paths)
    dims = tuple(int(d) for d in dims)
    frames_per_session = [int(t) for t in np.atleast_1d(frames)]
    T = sum(frames_per_session)
    n_px = int(np.prod(dims))
    movie_gb = 4 * n_px * T / 1e9                      # float32 movie size
    session_gb = 4 * n_px * max(frames_per_session) / 1e9
    
    print(f"{len(movie_paths)} session(s), frames per session: {frames_per_session}")
    print(f"FOV {dims}, {T} frames total, float32 movie = {movie_gb:.1f} GB")
    print(f"RAM: {psutil.virtual_memory().total / 1e9:.0f} GB total, {free_gb():.0f} GB free")
    
    if existing_mmap_path is None:
        # Motion-corrected (F order), per-session (C order) and joined (C order) memmaps all go to the temp dir
        need_gb = movie_gb * (3 if run_motion_correction else 2)
        disk_gb = shutil.disk_usage(caiman_temp_dir).free / 1e9
        print(f"Intermediate files go to {caiman_temp_dir}: need ~{need_gb:.0f} GB, {disk_gb:.0f} GB free")
        if need_gb > disk_gb:
            raise RuntimeError("Not enough disk space for intermediate memmap files; change caiman_temp_dir.")
        if len(movie_paths) == 1 and 3.5 * movie_gb > mem_fraction * free_gb():
            print("WARNING: a single long file is memory mapped in one piece (~3.5x its size in RAM); "
                  "splitting it into several files avoids this.")
    
    
    def tiff_plan(sessions, suffix, setting):
        """0-based session indices and output paths for one kind of TIFF."""
        n_sessions = len(movie_paths)
        chosen = range(1, n_sessions + 1) if sessions is None else sorted(set(np.atleast_1d(sessions).tolist()))
        bad = [s for s in chosen if not isinstance(s, (int, np.integer)) or not 1 <= s <= n_sessions]
        if bad or not chosen:
            raise ValueError(f"{setting} must be session numbers from 1 to {n_sessions}; got {sessions}")
        idx = [s - 1 for s in chosen]                      # 0-based positions in movie_paths
        return idx, [tiff_dir / f"{Path(movie_paths[k]).stem}{suffix}.tif" for k in idx]
    
    
    mc_tiff_idx, mc_tiff_paths, dn_tiff_idx, dn_tiff_paths = [], [], [], []
    if save_mc_tiff and not run_motion_correction:
        print("save_mc_tiff ignored: run_motion_correction = False, so there is no motion-corrected movie to save.")
        save_mc_tiff = False
    if denoised_components not in ('accepted', 'all'):
        raise ValueError(f"denoised_components must be 'accepted' or 'all'; got {denoised_components!r}")
    if save_mc_tiff or save_denoised_tiff:
        tiff_dir = Path(tiff_dir) if tiff_dir is not None else output_mat_path.parent
        tiff_dir.mkdir(parents=True, exist_ok=True)
        if save_mc_tiff:
            mc_tiff_idx, mc_tiff_paths = tiff_plan(mc_tiff_sessions, '_mc', 'mc_tiff_sessions')
        if save_denoised_tiff:
            dn_tiff_idx, dn_tiff_paths = tiff_plan(denoised_tiff_sessions, '_denoised', 'denoised_tiff_sessions')
        tiff_paths = mc_tiff_paths + dn_tiff_paths
        if len(set(tiff_paths)) < len(tiff_paths):
            raise ValueError("Two input movies have the same file name, so their TIFFs would collide.")
        existing = [str(f) for f in tiff_paths if f.exists()]
        if existing and not overwrite_existing:
            raise FileExistsError(f"TIFF(s) already exist: {existing}. Set overwrite_existing = True or change tiff_dir.")
        tiff_gb = 4 * n_px * sum(frames_per_session[k] for k in mc_tiff_idx + dn_tiff_idx) / 1e9
        tiff_need_gb = tiff_gb
        if existing_mmap_path is None and tiff_dir.anchor.lower() == Path(caiman_temp_dir).anchor.lower():
            tiff_need_gb += need_gb                     # same drive as the intermediate memmaps
        disk_gb = shutil.disk_usage(tiff_dir).free / 1e9
        for label, idx in (("Motion-corrected", mc_tiff_idx), ("Denoised", dn_tiff_idx)):
            if idx:
                print(f"{label} TIFFs of session(s) {[k + 1 for k in idx]}")
        print(f"TIFFs go to {tiff_dir}: {tiff_gb:.0f} GB, {disk_gb:.0f} GB free")
        if tiff_need_gb > disk_gb:
            raise RuntimeError("Not enough disk space for the TIFFs; change tiff_dir.")
    
    
    gSig = np.array(gSig)
    # Pixels per block when multiplying A or C with the movie (~1 GB of float32 per block)
    block_size_temp = int(np.clip(1e9 / (4 * T), 200, 5000))
    
    parameter_dict = {'fnames': movie_paths,
                      'fr': fr,
                      'dxy': dxy,
                      'decay_time': decay_time,
                      'strides': strides,
                      'overlaps': overlaps,
                      'max_shifts': max_shifts,
                      'max_deviation_rigid': max_deviation_rigid,
                      'pw_rigid': pw_rigid,
                      'p': p,
                      'nb': gnb,
                      'rf': rf,
                      'K': K,
                      'gSig': gSig,
                      'gSiz': 2 * gSig + 1,
                      'stride': stride_cnmf,
                      'method_init': method_init,
                      'rolling_sum': True,
                      'only_init': True,
                      'ssub': ssub,
                      'tsub': tsub,
                      'merge_thr': merge_thr,
                      'bas_nonneg': bas_nonneg,
                      'min_SNR': min_SNR,
                      'rval_thr': rval_thr,
                      'rval_lowest': rval_lowest,
                      'use_cnn': use_cnn,
                      'min_cnn_thr': min_cnn_thr,
                      'cnn_lowest': cnn_lowest,
                      'block_size_temp': block_size_temp}
    parameters = params.CNMFParams(params_dict=parameter_dict)
    print("Parameters:", parameter_dict)
    # Rough peak RAM per worker for each stage (GB); 0.5 GB covers the worker's own Python/CaImAn
    frames_per_mc_chunk = max(frames_per_session) / parameters.motion['splits_els']
    gb_mc = 0.5 + 3 * 4 * n_px * frames_per_mc_chunk / 1e9
    gb_memmap = 0.5 + 3.5 * session_gb                    # each worker holds one whole session
    patch_px = (2 * rf + 1) ** 2
    gb_cnmf = 0.5 + max((8 + 24 / tsub) * patch_px * T,   # greedy_roi on one patch
                        3 * 4 * block_size_temp * T) / 1e9  # one block of the movie during updates
    print(f"Estimated GB per worker: motion correction {gb_mc:.1f}, memmap {gb_memmap:.1f}, CNMF {gb_cnmf:.1f}")
    
    
    mc_files, mmap_base = [], f"batch_{Path(movie_paths[0]).stem[:30]}_"
    if existing_mmap_path is not None:
        mmap_path = existing_mmap_path
        print(f"Using existing memmap {mmap_path}")
    else:
        if run_motion_correction:
            with stage("Motion correction"):
                start_pool(gb_mc, "motion correction")
                mot_correct = MotionCorrect(movie_paths, dview=cluster, **parameters.motion)
                mot_correct.motion_correct(save_movie=True)
                mc_files = list(mot_correct.mmap_file)
                border_to_0 = 0 if mot_correct.border_nan == 'copy' else mot_correct.border_to_0
                del mot_correct
            to_memmap = mc_files
        else:
            to_memmap, border_to_0 = list(movie_paths), 0
    
        with stage("Memory mapping (C order)"):
            start_pool(gb_memmap, "memmap", cap=len(to_memmap))
            mmap_path = cm.save_memmap(to_memmap, base_name=mmap_base, order='C',
                                       border_to_0=border_to_0, dview=cluster)
    
    Yr, dims_mm, T_mm = cm.load_memmap(mmap_path)
    if T_mm != T:
        raise ValueError(f"Memmap has {T_mm} frames but the movies have {T}; check existing_mmap_path.")
    dims = tuple(int(d) for d in dims_mm)
    images = np.reshape(Yr.T, [T] + list(dims), order='F')   # memory-mapped, not loaded
    print(f"Memmap: {mmap_path}")
    
    
    if save_mc_tiff:
        # Copy each chunk out of the memmap first, so the file is read in order
        write_session_tiffs("motion-corrected", mc_tiff_idx, mc_tiff_paths, lambda c0, c1: np.array(Yr[:, c0:c1]))
    
    
    with stage("CNMF on patches"):
        start_pool(gb_cnmf, "CNMF")
        cnmf_fit = cnmf.CNMF(n_processes, params=parameters, dview=cluster)
        cnmf_fit.fit(images)
        print(f"Patch fit: {cnmf_fit.estimates.A.shape[1]} components")
    
    if run_refit:
        with stage("Refit on full FOV"):
            results = cnmf_fit.refit(images, dview=cluster)
            del cnmf_fit
            gc.collect()
            print(f"Refit: {results.estimates.A.shape[1]} components")
    else:
        results = cnmf_fit
        print("Refit skipped; using patch-based results")
    est = results.estimates
    
    with stage("Evaluate components"):
        est.evaluate_components(images, results.params, dview=cluster)
    print(f"Accepted: {len(est.idx_components)}, rejected: {len(est.idx_components_bad)}")
    
    
    with stage("dF/F and deconvolution"):
        R = est.R if est.R is not None else est.YrA
        bounds = np.cumsum([0] + frames_per_session)
        F_dff = np.empty(est.C.shape, dtype=np.float64)
        for t0, t1 in zip(bounds[:-1], bounds[1:]):
            F_dff[:, t0:t1] = detrend_df_f(est.A, est.b, est.C[:, t0:t1], est.f[:, t0:t1], R[:, t0:t1],
                                           quantileMin=dff_quantile, frames_window=None,
                                           flag_auto=False, detrend_only=False)
        est.F_dff = F_dff
        del R, F_dff
        est.deconvolve(results.params, dview=cluster, dff_flag=True)
        est.coordinates = get_contours(est.A, dims, thr=0.2, thr_method='max')
    
    # %% [markdown]
    # ## Save
    
    # %%
    fields = ['A', 'C', 'YrA', 'R', 'b', 'f', 'S', 'F_dff', 'S_dff', 'F_dff_dec', 'coordinates',
              'idx_components', 'idx_components_bad', 'g', 'bl', 'neurons_sn', 'SNR_comp', 'r_values', 'cnn_preds']
    estimates_data, skipped, downcast = {}, [], []
    for name in fields:
        value = getattr(est, name, None)
        if value is None:
            skipped.append(name)
            continue
        if isinstance(value, np.ndarray) and value.nbytes >= 2**32:   # .mat v5 limit is 4 GB per variable
            value = value.astype(np.float32)
            downcast.append(name)
        estimates_data[name] = value
    estimates_data.update({'dims': np.array(dims),
                           'fr': fr,
                           'frames_per_session': np.array(frames_per_session),
                           'movie_paths': np.array(movie_paths, dtype=object),
                           'motion_corrected': run_motion_correction,
                           'refit_used': run_refit})
    
    with stage(f"Saving {output_mat_path.name}"):
        sio.savemat(output_mat_path, estimates_data)
        if save_hdf5:
            results.save(str(output_mat_path.with_suffix('.hdf5')))
    if skipped:
        print(f"Not saved (empty): {skipped}")
    if downcast:
        print(f"Saved as single precision to fit the .mat size limit: {downcast}")
    print(f"Saved {output_mat_path} ({output_mat_path.stat().st_size / 1e9:.2f} GB)")
    
    # %% [markdown]
    # ## Quality control: dF/F of random components (optional)
    # 
    # Save the footprints, dF/F traces, and zoomed traces of random components as `<output name>_qc_traces.png`.
    
    # %%
    if plot_qc_traces:
        import matplotlib.pyplot as plt
    
        rng = np.random.default_rng(qc_seed)
        pool = np.asarray(est.idx_components)
        if len(pool) == 0:
            print("No accepted components; plotting random rejected ones instead.")
            pool = np.arange(est.A.shape[1])
        picks = np.sort(rng.choice(pool, size=min(qc_n_traces, len(pool)), replace=False))
    
        t = np.arange(T) / fr
        n_zoom = min(T, int(qc_zoom_s * fr))
        z0 = int(rng.integers(0, T - n_zoom + 1))
        zoom = slice(z0, z0 + n_zoom)
        half = int(4 * max(gSig))                     # half-width of the footprint crop (pixels)
    
        fig, axes = plt.subplots(len(picks), 3, figsize=(16, 1.5 * len(picks) + 1), squeeze=False,
                                 gridspec_kw={'width_ratios': [1, 9, 4]})
        for row, i in zip(axes, picks):
            a = est.A[:, i].toarray().reshape(dims, order='F')
            cy, cx = np.unravel_index(np.argmax(a), dims)
            row[0].imshow(a[max(cy - half, 0):cy + half + 1, max(cx - half, 0):cx + half + 1], cmap='gray')
            row[0].set_xticks([])
            row[0].set_yticks([])
            row[0].set_ylabel(f"#{i}\nSNR {est.SNR_comp[i]:.1f}", rotation=0, ha='right', va='center', fontsize=8)
    
            row[1].plot(t, est.F_dff[i], lw=0.3, color='k')
            for b in bounds[1:-1]:
                row[1].axvline(b / fr, color='r', ls='--', lw=0.6)
            row[1].axvspan(t[zoom][0], t[zoom][-1], color='tab:blue', alpha=0.15, lw=0)
            row[1].set_xlim(0, t[-1])
    
            row[2].plot(t[zoom], est.F_dff[i, zoom], lw=0.6, color='k', label='dF/F')
            if est.F_dff_dec is not None:
                row[2].plot(t[zoom], est.F_dff_dec[i, zoom], lw=0.9, color='tab:orange', label='denoised')
            row[2].set_xlim(t[zoom][0], t[zoom][-1])
            for ax in row[1:]:
                ax.spines[['top', 'right']].set_visible(False)
                if i != picks[-1]:
                    ax.set_xticklabels([])
    
        axes[0][0].set_title("footprint", fontsize=9)
        axes[0][1].set_title("dF/F, whole recording", fontsize=9)
        axes[0][2].set_title(f"zoom {t[zoom][0]:.1f}-{t[zoom][-1]:.1f} s", fontsize=9)
        axes[0][2].legend(fontsize=7, loc='upper right', frameon=False)
        axes[-1][1].set_xlabel("time (s)")
        axes[-1][2].set_xlabel("time (s)")
        fig.tight_layout()
        qc_png = output_mat_path.with_name(output_mat_path.stem + '_qc_traces.png')
        fig.savefig(qc_png, dpi=150)
        plt.close(fig)
        print(f"Components {picks.tolist()}; figure saved to {qc_png}")
    
    if plot_qc_rois:
        import matplotlib.pyplot as plt
    
        def summary_images(chunk):
            """Mean and 8-neighbour local correlation images of the whole movie, reading the memmap once."""
            d1, d2 = dims
            # Each neighbour pair once: right, down, down-right, down-left
            pairs = [((slice(0, d1 - dy), slice(max(0, -dx), d2 - max(0, dx))),
                      (slice(dy, d1), slice(max(0, dx), d2 + min(0, dx))))
                     for dy, dx in [(0, 1), (1, 0), (1, 1), (1, -1)]]
            s, s2, ref = np.zeros(dims), np.zeros(dims), None
            prods = [np.zeros(dims)[a] for a, _ in pairs]
            for c0 in range(0, T, chunk):
                c1 = min(c0 + chunk, T)
                X = np.array(Yr[:, c0:c1]).T.reshape((c1 - c0,) + dims, order='F')
                if ref is None:
                    ref = X.mean(axis=0)              # subtract a per-pixel offset so the sums keep their precision
                X -= ref
                s += X.sum(axis=0, dtype=np.float64)
                s2 += (X * X).sum(axis=0, dtype=np.float64)
                for p, (a, b) in zip(prods, pairs):
                    p += (X[:, a[0], a[1]] * X[:, b[0], b[1]]).sum(axis=0, dtype=np.float64)
            mean = s / T
            sd = np.sqrt(np.maximum(s2 / T - mean ** 2, 0))
            sd[sd == 0] = np.inf
            rho, neighbours = np.zeros(dims), np.zeros(dims)
            for p, (a, b) in zip(prods, pairs):
                r = (p / T - mean[a] * mean[b]) / (sd[a] * sd[b])
                rho[a] += r
                rho[b] += r
                neighbours[a] += 1
                neighbours[b] += 1
            return mean + ref, rho / neighbours
    
        with stage("Mean and correlation images"):
            chunk = max(1, int(min(2, 0.05 * mem_fraction * free_gb()) * 1e9 / (4 * n_px)))
            mean_img, corr_img = summary_images(chunk)
    
        highlight = set(picks.tolist()) if plot_qc_traces else set()
        colors = {'accepted': '#00c8ff', 'rejected': '#ff5050', 'highlight': '#ffd400'}
        aspect = dims[0] / dims[1]
        if dims[1] > 1.5 * dims[0]:                       # wide field of view: stack the panels
            fig, axes = plt.subplots(3, 1, figsize=(12, 36 * aspect + 1.5))
        else:
            fig, axes = plt.subplots(1, 3, figsize=(15, 5 * aspect + 1))
        panels = [(corr_img, "correlation image", 'accepted', est.idx_components),
                  (corr_img, "correlation image", 'rejected', est.idx_components_bad),
                  (mean_img, "mean image", 'accepted', est.idx_components)]
        for ax, (img, img_name, kind, idx) in zip(axes, panels):
            ax.imshow(img, cmap='gray', vmin=np.percentile(img, 1), vmax=np.percentile(img, 99.5))
            for i in idx:
                xy = est.coordinates[i]['coordinates']
                if xy.size == 0:
                    continue
                hi = i in highlight
                ax.plot(xy[:, 0], xy[:, 1], color=colors['highlight' if hi else kind], lw=1.0 if hi else 0.5)
                if hi:
                    y, x = est.coordinates[i]['CoM']
                    ax.text(x + 2 * max(gSig), y, str(i), color=colors['highlight'], fontsize=8, va='center')
            note = "; yellow: in the dF/F figure" if highlight and kind == 'accepted' else ""
            ax.set_title(f"{kind} ({len(idx)}) on {img_name}{note}", fontsize=9)
            ax.set_axis_off()
        fig.tight_layout()
        qc_rois_png = output_mat_path.with_name(output_mat_path.stem + '_qc_rois.png')
        fig.savefig(qc_rois_png, dpi=150)
        plt.close(fig)
        print(f"Figure saved to {qc_rois_png}")
    
    
    if save_denoised_tiff:
        comps = np.asarray(est.idx_components) if denoised_components == 'accepted' else np.arange(est.A.shape[1])
        A_dn, C_dn = est.A[:, comps], est.C[comps]
        use_bg = denoised_include_background and est.b is not None and np.size(est.b) > 0
    
        def denoised_block(c0, c1):
            block = A_dn @ C_dn[:, c0:c1]
            if use_bg:
                block = block + est.b @ est.f[:, c0:c1]
            return block
    
        print(f"Denoised movie: {len(comps)} {denoised_components} components" + (" + background" if use_bg else ""))
        write_session_tiffs("denoised", dn_tiff_idx, dn_tiff_paths, denoised_block)
    
    
    cm.stop_server(dview=cluster)
    cluster = None
    del images, Yr
    gc.collect()
    
    # Intermediate files written by this run (an existing_mmap_path is never touched)
    temp_dir = Path(caiman_temp_dir)
    created = [Path(f) for f in mc_files]
    if existing_mmap_path is None:
        created += [f for f in temp_dir.glob(f"{mmap_base}*.mmap") if f.stat().st_mtime >= run_start]
        batch_index = temp_dir / f"{mmap_base}.npz"
        if batch_index.is_file() and batch_index.stat().st_mtime >= run_start:
            created.append(batch_index)
    created = sorted({f for f in created if f.exists()})
    created_gb = sum(f.stat().st_size for f in created) / 1e9
    
    if delete_temp_mmaps:
        if created:
            for f in created:
                f.unlink()
            print(f"Deleted {len(created)} intermediate files ({created_gb:.1f} GB)")
        if not any(temp_dir.iterdir()):
            try:
                temp_dir.rmdir()
                print(f"Removed empty temporary folder: {temp_dir}")
            except OSError as exc:
                print(f"Could not remove empty temporary folder {temp_dir}: {exc}")
    elif created:
        print(f"Kept {len(created)} intermediate files ({created_gb:.1f} GB):")
        for f in created:
            print("  ", f)
    print(f"Total run time: {(time.time() - run_start) / 60:.1f} min")
    
    
