import sys
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
import main

def smoke_test():
    print("Starting PySide6 GUI Smoke Test...")
    app = QApplication(sys.argv)
    
    # Initialize main window
    window = main.MainWindow()
    window.show()
    print("Application UI initialized and shown successfully.")
    
    # Set a timer to close the app after 2 seconds
    timer = QTimer()
    timer.setInterval(2000)
    timer.setSingleShot(True)
    timer.timeout.connect(lambda: (print("Timer triggered. Closing application..."), window.close(), app.quit()))
    timer.start()
    
    # Run event loop
    sys.exit(app.exec())

if __name__ == "__main__":
    smoke_test()
