import json
import os
from pathlib import Path
import streamlit as st

_CREDS_FILE = Path(".leo_quanta_credentials.json")


def load_saved_credentials() -> dict:
    data = {
        "user_id": st.session_state.get("auth_user", "Trader"),
        "dhan_client_id": st.session_state.get("dhan_client_id", ""),
        "dhan_access_token": st.session_state.get("dhan_access_token", ""),
        "proxy_url": st.session_state.get("lq_proxy_url", ""),
    }
    try:
        secrets = st.secrets
        if "dhan_client_id" in secrets and not data["dhan_client_id"]:
            data["dhan_client_id"] = str(secrets["dhan_client_id"]).strip()
        if "dhan_access_token" in secrets and not data["dhan_access_token"]:
            data["dhan_access_token"] = str(secrets["dhan_access_token"]).strip()
        if "proxy_url" in secrets and not data["proxy_url"]:
            data["proxy_url"] = str(secrets["proxy_url"]).strip()
    except Exception:
        pass

    if _CREDS_FILE.exists():
        try:
            saved = json.loads(_CREDS_FILE.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                for k in ("user_id", "dhan_client_id", "dhan_access_token", "proxy_url"):
                    if saved.get(k) and not data.get(k):
                        data[k] = str(saved[k]).strip()
        except Exception:
            pass

    return data


def apply_proxy_env(proxy_url: str) -> None:
    p = (proxy_url or "").strip()
    if p:
        os.environ["HTTP_PROXY"] = p
        os.environ["HTTPS_PROXY"] = p
        os.environ["http_proxy"] = p
        os.environ["https_proxy"] = p
    else:
        for var in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
            os.environ.pop(var, None)


def render_credentials_panel(expanded_default: bool = True) -> dict:
    current = load_saved_credentials()
    st.session_state.setdefault("lq_cred_user", current.get("user_id") or "Trader")
    st.session_state.setdefault("lq_cred_cid", current.get("dhan_client_id") or "")
    st.session_state.setdefault("lq_cred_tok", current.get("dhan_access_token") or "")
    st.session_state.setdefault("lq_cred_proxy", current.get("proxy_url") or "")

    with st.expander("🔑 DhanHQ & Static IP Credentials", expanded=expanded_default):
        user_id = st.text_input("Trader / User ID", key="lq_cred_user")
        cid = st.text_input("Dhan Client ID", key="lq_cred_cid")
        tok = st.text_input("Dhan Access Token (24h)", type="password", key="lq_cred_tok")
        proxy = st.text_input("Static IP Proxy URL (optional)", placeholder="http://user:pass@ip:port", key="lq_cred_proxy")

        save_disk = st.checkbox("Save non-token settings locally", value=False, key="lq_cred_save_disk")
        if st.button("Save & Apply Credentials", use_container_width=True, key="lq_cred_save_btn"):
            st.session_state["auth_user"] = user_id.strip() or "Trader"
            st.session_state["dhan_client_id"] = cid.strip()
            st.session_state["dhan_access_token"] = tok.strip()
            st.session_state["lq_proxy_url"] = proxy.strip()
            st.session_state["token_verified"] = bool(cid.strip() and tok.strip())
            apply_proxy_env(proxy.strip())
            if save_disk:
                try:
                    _CREDS_FILE.write_text(
                        json.dumps({
                            "user_id": user_id.strip() or "Trader",
                            "dhan_client_id": cid.strip(),
                            "proxy_url": proxy.strip(),
                        }),
                        encoding="utf-8",
                    )
                except Exception:
                    pass
            st.rerun()

    return {
        "user_id": st.session_state.get("lq_cred_user", "").strip() or "Trader",
        "dhan_client_id": st.session_state.get("lq_cred_cid", "").strip(),
        "dhan_access_token": st.session_state.get("lq_cred_tok", "").strip(),
        "proxy_url": st.session_state.get("lq_cred_proxy", "").strip(),
    }
