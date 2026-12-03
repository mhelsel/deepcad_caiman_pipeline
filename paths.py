import os

# Grab your Windows username dynamically
username = os.getlogin()


# Update these paths to match your actual Miniconda/Anaconda installation location
DEEPCAD_PYTHON = f"C:\\Users\\{username}\\AppData\\Local\\anaconda3\\envs\\deepcadrt\\python.exe"
CAIMAN_PYTHON = f"C:\\Users\\{username}\\AppData\\Local\\anaconda3\\envs\\caiman2\\python.exe"
