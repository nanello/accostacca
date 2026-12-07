# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Consistent uppercase vehicle fields, including paste and programmatic input."""
import tkinter as tk
from tkinter import ttk

def uppercase_variable(variable):
    def normalize(*args):
        value=variable.get(); upper=value.upper()
        if value!=upper: variable.set(upper)
    normalize(); variable.trace_add('write',normalize)
    return variable

class UppercaseEntry(ttk.Entry):
    def __init__(self,master,**kwargs):
        variable=kwargs.pop('textvariable',None)
        self.upper_variable=uppercase_variable(variable if variable is not None else tk.StringVar(master))
        super().__init__(master,textvariable=self.upper_variable,**kwargs)
