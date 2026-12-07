# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Visible settings actions at minimum window size; tariff order survives reload."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import os,sys,tkinter as tk
from tkinter import ttk
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
with TemporaryDirectory() as temporary:
 os.environ['ACCOSTA_DATA_DIR']=temporary
 import operating_settings as store
 from operating_ui import OperatingDialog
 root=tk.Tk();root.geometry('200x100+0+0');root.update()
 ttk.Style(root).configure('TButton',font=('Segoe UI',14,'bold'),padding=(14,14))
 dialog=OperatingDialog(root,authorized=True);dialog.geometry('850x600');dialog.update()
 tabs=next(w for w in dialog.winfo_children() if isinstance(w,ttk.Notebook))
 def descendants(widget):
  for child in widget.winfo_children():
   yield child
   yield from descendants(child)
 for index,group in [(1,'rates'),(2,'conventions')]:
  tabs.select(index);dialog.update()
  buttons=[w for w in descendants(tabs.winfo_children()[index]) if isinstance(w,ttk.Button)]
  assert len(buttons)==(5 if group=='rates' else 4)
  for button in buttons:
   assert button.winfo_ismapped()
   assert button.winfo_width()>=button.winfo_reqwidth(),button.cget('text')
   assert button.winfo_height()>=button.winfo_reqheight(),button.cget('text')
   assert button.winfo_rooty()+button.winfo_height()<=dialog.winfo_rooty()+dialog.winfo_height()
  with patch.object(dialog,'edit_item') as edit:
   buttons[0].invoke();edit.assert_called_once_with(group)
 tree=dialog.rates_tree;ids=[r['id'] for r in dialog.data['rates']]
 tree.selection_set(ids[0]);dialog.move_rate(-1)
 assert [r['id'] for r in dialog.data['rates']]==ids
 dialog.move_rate(1)
 assert tree.get_children()[:2]==(ids[1],ids[0]) and tree.selection()==(ids[0],)
 tree.selection_set(ids[-1]);dialog.move_rate(1)
 assert tree.get_children()[-1]==ids[-1]
 store.save(dialog.collect())
 assert [r['id'] for r in store.active_rates()]==list(tree.get_children())
 assert store.load()['rates']==dialog.data['rates']
 dialog.local.set(True);dialog.toggle_local();tabs.select(dialog.daily);dialog.update()
 for button in (w for w in descendants(dialog.daily) if isinstance(w,ttk.Button)):
  assert button.winfo_ismapped() and button.winfo_width()>=button.winfo_reqwidth(),button.cget('text')
  assert button.winfo_height()>=button.winfo_reqheight(),button.cget('text')
 dialog.local.set(False);dialog.toggle_local();assert str(dialog.daily) not in tabs.tabs()
 dialog.destroy();root.destroy()
print('OK: visible buttons, add callbacks, reorder boundaries, selection and persisted order')
