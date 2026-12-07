# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
from pathlib import Path
import ast
ROOT=Path(__file__).resolve().parents[1]
tree=ast.parse((ROOT/'src/app_paths.py').read_text(encoding='utf-8'))
VERSION=next(ast.literal_eval(node.value) for node in tree.body if isinstance(node,ast.Assign) and any(isinstance(target,ast.Name) and target.id=='VERSION' for target in node.targets))
