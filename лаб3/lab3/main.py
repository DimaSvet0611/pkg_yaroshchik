import sys
import numpy as np
import PIL
from ui import MainWindow

if __name__ == '__main__':
    sys.setrecursionlimit(5000)
    app = MainWindow()
    app.mainloop()