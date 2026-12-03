import os

# Grab your Windows username dynamically
username = os.getlogin()

# update default paths as needed

# Update these paths to match your actual Miniconda/Anaconda installation location
DEEPCAD_PYTHON = f"C:\\Users\\{username}\\AppData\\Local\\anaconda3\\envs\\deepcadrt\\python.exe"
CAIMAN_PYTHON = f"C:\\Users\\{username}\\AppData\\Local\\anaconda3\\envs\\caiman2\\python.exe"

# location for the DeepCAD model files (pth) - update this to your actual path
DEEPCAD_PTH_DIR = f"C:\\Users\\{username}\\Desktop\\deepcad-caiman\\deepcad\\pth\\DeepCad_202512161252"
