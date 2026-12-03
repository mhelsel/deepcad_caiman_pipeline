"""
This file will help to demonstrate pipeline for testing microscopy data using the DeepCAD-RT algorithm.
The demo shows how to construct the params and call the relevant functions for testing DeepCAD-RT network.
The demo will automatically download tif file and corresponding model file for demo testing.
See inside for details.

* This demo is also available as a jupyter notebook (see demo_test_pipeline.ipynb) and Colab notebook (see
DeepCAD_RT_demo_colab.ipynb)

More information can be found in the companion paper.
"""
from deepcad.test_collection import testing_class
from deepcad.movie_display import display
from deepcad.utils import get_first_filename,download_demo
import argparse
from src.utils import load_yaml_config

def run_one_folder(all_variables, folder):
    # parser = argparse.ArgumentParser()
    # parser.add_argument("--params")
    # args = parser.parse_args()
    # print("deepcad args: ", args)
    # #open yaml with perimeters
    # all_variables = load_yaml_config("parameters.yaml")
    variables = all_variables["deepcad"]

    # Select file(s) to be processed (download if not present)


    datasets_path = folder #all_variables["concatenated_folder"] #["files"] #r"test_files"  # folder containing tif files for testing
    denoise_model = variables["denoise_model"] #'DeepCad_202512161252'  # A folder name (without full path) containing pth models to be tested

    # First setup some parameters for testing
    test_datasize = variables["test_datasize"] #40000                 # the number of slices to be tested
    GPU = variables["GPU"] #'0'                             # the index of GPU you will use for computation (e.g. '0', '0,1', '0,1,2')
    patch_xy = variables["patch_xy"] #96                         # the width and height of 3D patches (reduced from 128 to avoid cropping artifacts)
    patch_t = variables["patch_t"] #150                         # the time dimension of 3D patches
    overlap_factor = variables["overlap_factor"] #0.4                  # the overlap factor between two adjacent patches (increased for better blending)
    num_workers = variables["num_workers"] #0                       # if you use Windows system, set this to 0.

    #  Setup some parameters for result visualization during testing period (optional)
    visualize_images_per_epoch = variables["visualize_images_per_epoch"] #False  # choose whether to display inference performance after each epoch
    save_test_images_per_epoch = variables["save_test_images_per_epoch"] #False  # choose whether to save inference image after each epoch in pth path

    # Play the demo noise movie (optional)
    # playing the first noise movie using opencv.
    display_images = variables["display_images"] #False
    if display_images:
        display_filename = get_first_filename(datasets_path)
        print('\033[1;31mDisplaying the first raw file -----> \033[0m')
        print(display_filename)
        display_length = 500  # the frames number of the noise movie
        # normalize the image and display
        display(display_filename, display_length=display_length, norm_min_percent=0.5, norm_max_percent=99.8)

    test_dict = {
        # dataset dependent parameters
        'patch_x': patch_xy,
        'patch_y': patch_xy,
        'patch_t': patch_t,
        'overlap_factor':overlap_factor,
        'scale_factor': variables["scale_factor"], # the factor for image intensity scaling
        'test_datasize': test_datasize,
        'datasets_path': datasets_path,
        'pth_dir': variables["pth_dir"],           # pth file root path
        'denoise_model' : denoise_model,
        'output_dir' : variables["output_dir"],    # result file root path
        # network related parameters
        'fmap': variables["fmap"], #16,            # the number of feature maps
        'GPU': GPU,
        'num_workers': num_workers,
        'visualize_images_per_epoch': visualize_images_per_epoch,
        'save_test_images_per_epoch': save_test_images_per_epoch
    }

    tc = testing_class(test_dict)
    tc.run()

def run_deepcad():
    parser = argparse.ArgumentParser()
    parser.add_argument("--params")
    args = parser.parse_args()
    #open yaml with perimeters
    all_variables = load_yaml_config(args.params)
    
    folders = all_variables["concatenated_folder"] #["files"] #r"test_files"  # folder containing tif files for testing
    print(folders)
    for folder in folders:
        run_one_folder(all_variables, folder)


if __name__ == "__main__":
    run_deepcad()
    
