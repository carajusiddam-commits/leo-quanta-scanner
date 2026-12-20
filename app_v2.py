from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
import inspect
import pandas as pd
import streamlit as st

try:
    from credentials_manager import (
        load_saved_credentials,
        render_credentials_panel,
        apply_proxy_env,
    )
    _HAS_CREDS_MOD = True
except Exception:
    _HAS_CREDS_MOD = False
    load_saved_credentials = None
    render_credentials_panel = None
    apply_proxy_env = None

IST = timezone(timedelta(hours=5, minutes=30))

if _HAS_CREDS_MOD and callable(load_saved_credentials):
    try:
        _boot_creds = load_saved_credentials() or {}
    except Exception:
        _boot_creds = {}
else:
    _boot_creds = {}

if _HAS_CREDS_MOD and callable(apply_proxy_env):
    try:
        apply_proxy_env(_boot_creds.get("proxy_url", ""))
    except Exception:
        pass

from auth_manager import require_login_and_token
from dhan_client import (
    get_dhan_client,
    load_dhan_scrip_master,
