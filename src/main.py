# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
import tkinter as tk
from reception_app import BookingApp

if __name__ == '__main__':
    root = tk.Tk()
    app = BookingApp(root)
    root.mainloop()
