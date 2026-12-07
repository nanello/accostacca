# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""Archive membership stays on this PC and is isolated per API endpoint."""
from pathlib import Path
from app_paths import data_dir
import hashlib
import json
import os

class LocalArchive:
    def __init__(self, endpoint, directory=None):
        scope = hashlib.sha256(endpoint.encode()).hexdigest()[:16]
        self.path = (Path(directory) if directory is not None else data_dir()) / f'archivio-{scope}.json'
        self.codes = set()
        if self.path.exists():
            data = json.loads(self.path.read_text(encoding='utf-8'))
            if not isinstance(data, list) or not all(isinstance(v,str) for v in data):
                raise ValueError('Archivio locale non valido. Ripristina il file da una copia prima di avviare il software.')
            self.codes = set(data)

    def contains(self, code):
        return code in self.codes

    def close(self, code):
        updated = self.codes | {code}
        temporary = self.path.with_suffix('.tmp')
        with temporary.open('w', encoding='utf-8') as stream:
            json.dump(sorted(updated), stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, self.path)
        self.codes = updated
