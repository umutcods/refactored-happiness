import sys
from src.gui.app_gui import GameConfigApp

def main():
    try:
        # Create and launch the CustomTkinter App
        app = GameConfigApp()
        
        # Capture close event to prompt about unsaved changes
        app.protocol("WM_DELETE_WINDOW", app.on_closing)
        
        # Start main loop
        app.mainloop()
    except Exception as e:
        import traceback
        print(f"Fatal error starting application: {e}", file=sys.stderr)
        traceback.print_exc()
        
        # Display graphical warning on Windows
        try:
            import tkinter as tk
            from tkinter import messagebox
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(
                "Startup Error", 
                f"An error occurred while launching the application:\n\n{e}\n\n"
                "Please check that all dependencies are installed."
            )
        except Exception:
            pass

if __name__ == "__main__":
    main()
