# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Accosta ccà contributors
"""No website keys or test configuration are included in the distribution."""
from settings_store import load_connection

_connection=load_connection()
API_URL=_connection['api_url']
API_KEY=_connection['api_key']
REFRESH_INTERVAL=30
