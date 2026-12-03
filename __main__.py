if __package__:
    from .src.gui import Application
else:
    from src.gui import Application

if __name__ == "__main__":
    Application().mainloop()
