import hashlib
import json
import os
import streamlit as st

CREDENTIALS_FILE = "leo_quanta_credentials.json"

DEFAULT_PROXY_HOST = "ipv6-mumbai.trueip.in"
DEFAULT_PROXY_PORT = "11520"
DEFAULT_PROXY_USER = "u1520_2bb8dc27"
DEFAULT_PROXY_PASS = "J9KGQL8RP2AX5Rks"

# Configure allowed users here: {"user_id": "password"}
# You can also override/add users in Streamlit Secrets under [users]
DEFAULT_USERS = {
    "admin": "LeoQuanta@2026",
    "siddam": "Raju@2026",
}


def _default_proxy_url() -> str:
    return f"http://{DEFAULT_PROXY_USER}:{DEFAULT_PROXY_PASS}@{DEFAULT_PROXY_HOST}:{DEFAULT_PROXY_PORT}"


def apply_proxy_env(proxy_url: str) -> None:
    p = (proxy_url or "").strip()
    if p:
        os.environ["HTTP_PROXY"] = p
        os.environ["HTTPS_PROXY"] = p
        os.environ["http_proxy"] = p
        os.environ["https_proxy"] = p


def get_allowed_users() -> dict:
    users = dict(DEFAULT_USERS)
    try:
        secret_users = st.secrets.get("users", {})
        if isinstance(secret_users, dict):
            for uid, pwd in secret_users.items():
                if str(uid).strip() and str(pwd):
                    users[str(uid).strip()] = str(pwd)
    except Exception:
        pass
    return users


def _hash_pass(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def verify_user_login(user_id: str, password: str) -> bool:
    uid = (user_id or "").strip()
    pwd = password or ""
    if not uid or not pwd:
        return False
    users = get_allowed_users()
    if uid not in users:
        return False
    return _hash_pass(users[uid]) == _hash_pass(pwd)


def clear_all_session_and_disk_credentials() -> None:
    keys_to_clear = [
        "lq_authenticated",
        "lq_active_user",
        "lq_dhan_client_id",
        "lq_dhan_access_token",
        "lq_dhan_proxy_url",
        "auth_user",
        "dhan_client_id",
        "dhan_access_token",
        "token_verified",
        "lq_cred_user_id",
        "lq_cred_dhan_client_id",
        "lq_cred_dhan_access_token",
        "lq_cred_proxy_url",
        "paper_orders",
        "real_orders",
    ]
    for k in keys_to_clear:
        st.session_state.pop(k, None)

    if os.path.exists(CREDENTIALS_FILE):
        try:
            os.remove(CREDENTIALS_FILE)
        except Exception:
            pass


def require_user_id_password_login() -> str:
    """
    Blocks access until a valid User ID and Password are entered.
    Does NOT pre-fill any existing user's credentials for new visitors.
    """
    if st.session_state.get("lq_authenticated") and st.session_state.get("lq_active_user"):
        return str(st.session_state["lq_active_user"])

    st.markdown("### 🔐 LEO QUANTA — User Login")
    st.caption("Enter your User ID and Password to access your account capital and Dhan connection.")

    with st.form("lq_user_login_form", clear_on_submit=False):
        in_user = st.text_input("User ID", value="", placeholder="Enter User ID")
        in_pass = st.text_input("Password", value="", type="password", placeholder="Enter Password")
        login_btn = st.form_submit_button("Login", use_container_width=True)

    if login_btn:
        if verify_user_login(in_user, in_pass):
            clean_uid = in_user.strip()
            # Start fresh session without carrying over prior session data
            for k in list(st.session_state.keys()):
                if k not in ("v2_theme",):
                    st.session_state.pop(k, None)

            st.session_state["lq_authenticated"] = True
            st.session_state["lq_active_user"] = clean_uid
            st.session_state["auth_user"] = clean_uid
            st.session_state["lq_dhan_proxy_url"] = _default_proxy_url()
            apply_proxy_env(st.session_state["lq_dhan_proxy_url"])
            st.rerun()
        else:
            st.error("Invalid User ID or Password.")

    st.stop()


def render_user_dhan_panel(active_user: str) -> tuple[str, str, str]:
    """
    After User ID + Password login, lets the logged-in user enter/update
    only their Dhan Client ID and Access Token (plus proxy), and returns
    (dhan_client_id, dhan_access_token, proxy_url).
    """
    default_proxy = str(
        st.session_state.get("lq_dhan_proxy_url")
        or st.secrets.get("DHAN_PROXY_URL", "")
        or _default_proxy_url()
    ).strip()
    apply_proxy_env(default_proxy)

    cur_client_id = str(st.session_state.get("lq_dhan_client_id", "") or "")
    cur_token = str(st.session_state.get("lq_dhan_access_token", "") or "")

    with st.expander("🔗 Dhan Connection & Credentials", expanded=not bool(cur_client_id and cur_token)):
        with st.form(f"lq_dhan_form_{active_user}", clear_on_submit=False):
            c_id = st.text_input("Dhan Client ID", value=cur_client_id, placeholder="Enter Dhan Client ID")
            c_tok = st.text_input(
                "Dhan Access Token",
                value=cur_token,
                type="password",
                placeholder="Enter 24-hour Dhan Access Token",
            )
            c_pxy = st.text_input("TrueIP Proxy URL", value=default_proxy)
            save_btn = st.form_submit_button("Save Dhan Details", use_container_width=True)

        if save_btn:
            st.session_state["lq_dhan_client_id"] = c_id.strip()
            st.session_state["lq_dhan_access_token"] = c_tok.strip()
            st.session_state["lq_dhan_proxy_url"] = c_pxy.strip()
            st.session_state["dhan_client_id"] = c_id.strip()
            st.session_state["dhan_access_token"] = c_tok.strip()
            st.session_state["token_verified"] = bool(c_id.strip() and c_tok.strip())
            apply_proxy_env(st.session_state["lq_dhan_proxy_url"])
            st.success("Saved for current session.")
            st.rerun()

    return (
        str(st.session_state.get("lq_dhan_client_id", "") or ""),
        str(st.session_state.get("lq_dhan_access_token", "") or ""),
        str(st.session_state.get("lq_dhan_proxy_url", "") or default_proxy),
    )
