# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Numeric time entry with an automatically positioned separator."""
from tkinter import ttk

class TimeEntry(ttk.Entry):
    def __init__(self,master,**kwargs):
        super().__init__(master,**kwargs)
        self.configure(validate='key',validatecommand=(self.register(self._allowed),'%P'))
        self.bind('<KeyRelease>',self._format,add='+')
        self.bind('<<Paste>>',lambda event:self.after_idle(self._format),add='+')

    def _allowed(self,value):
        return len(value.replace(':',''))<=4 and value.count(':')<=1 and all(c in '0123456789:' for c in value)

    def _format(self,event=None):
        value=self.get(); digits=value.replace(':','')
        formatted=digits[:2]+(':'+digits[2:] if len(digits)>2 else '')
        if formatted!=value:
            position=self.index('insert'); before=len(value[:position].replace(':',''))
            self.delete(0,'end'); self.insert(0,formatted)
            self.icursor(before+(1 if before>2 else 0))
