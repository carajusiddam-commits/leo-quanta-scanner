import hashlib
import json
import os
import streamlit as st

CREDENTIALS_FILE = "leo_quanta_credentials.json"
USERS_FILE = "leo_quanta_users.json"

DEFAULT_PROXY_HOST = "ipv6-mumbai.trueip.in"
DEFAULT_PROXY_PORT = "11520"
DEFAULT_PROXY_USER = "u1520_2bb8dc27"
DEFAULT_PROXY_PASS = "J9KGQL8RP2AX5Rks"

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


def _hash_pass(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def load_registered_users() -> dict:
    """
    Returns {user_id: hashed_password} combining defaults, Streamlit secrets,
    session-registered users, and disk-persisted users.
    """
    hashed_users = {uid.strip(): _hash_pass(pwd) for uid, pwd in DEFAULT_USERS.items()}

    try:
        secret_users = st.secrets.get("users", {})
        if isinstance(secret_users, dict):
            for uid, pwd in secret_users.items():
                clean_uid = str(uid).strip()
                if clean_uid and str(pwd):
                    hashed_users[clean_uid] = _hash_pass(str(pwd))
    except Exception:
        pass

    if os.path.exists(USERS_FILE):
        try:
            with open(USERS_FILE, "r", encoding="utf-8") as f:
                disk_users = json.load(f)
                if isinstance(disk_users, dict):
                    for uid, h in disk_users.items():
                        clean_uid = str(uid).strip()
                        if clean_uid and str(h).strip():
                            hashed_users[clean_uid] = str(h).strip()
        except Exception:
            pass

    session_users = st.session_state.get("lq_registered_users", {})
    if isinstance(session_users, dict):
        for uid, h in session_users.items():
            clean_uid = str(uid).strip()
            if clean_uid and str(h).strip():
                hashed_users[clean_uid] = str(h).strip()

    return hashed_users


def register_new_user(user_id: str, password: str, confirm_password: str) -> tuple[bool, str]:
    clean_uid = (user_id or "").strip()
    pwd = password or ""
    cpwd = confirm_password or ""

    if len(clean_uid) < 3:
        return False, "User ID must be at least 3 characters."
    if len(pwd) < 6:
        return False, "Password must be at least 6 characters."
    if pwd != cpwd:
        return False, "Password and Confirm Password do not match."

    users = load_registered_users()
    if clean_uid in users:
        return False, f"User ID '{clean_uid}' already exists. Please sign in or choose another User ID."

    pwd_hash = _hash_pass(pwd)

    session_users = dict(st.session_state.get("lq_registered_users", {}))
    session_users[clean_uid] = pwd_hash
    st.session_state["lq_registered_users"] = session_users

    disk_users = {}
    if os.path.exists(USERS_FILE):
        try:
            with open(USERS_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, dict):
                    disk_users = loaded
        except Exception:
            disk_users = {}

    disk_users[clean_uid] = pwd_hash
    try:
        with open(USERS_FILE, "w", encoding="utf-8") as f:
            json.dump(disk_users, f, indent=2)
    except Exception:
        pass

    return True, f"Account created for '{clean_uid}'. You can now sign in."


def verify_user_login(user_id: str, password: str) -> bool:
    uid = (user_id or "").strip()
    pwd = password or ""
    if not uid or not pwd:
        return False
    users = load_registered_users()
    if uid not in users:
        return False
    return users[uid] == _hash_pass(pwd)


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


def _complete_login(clean_uid: str) -> None:
    preserved_users = st.session_state.get("lq_registered_users", {})
    preserved_theme = st.session_state.get("v2_theme", "Day Mode")

    for k in list(st.session_state.keys()):
        st.session_state.pop(k, None)

    st.session_state["v2_theme"] = preserved_theme
    st.session_state["lq_registered_users"] = preserved_users
    st.session_state["lq_authenticated"] = True
    st.session_state["lq_active_user"] = clean_uid
    st.session_state["auth_user"] = clean_uid
    st.session_state["lq_dhan_proxy_url"] = _default_proxy_url()
    apply_proxy_env(st.session_state["lq_dhan_proxy_url"])
    st.rerun()


def require_user_id_password_login() -> str:
    """
    Shows both Sign In and Create Account (Registration) tabs until a valid
    User ID and Password authenticate.
    """
    if st.session_state.get("lq_authenticated") and st.session_state.get("lq_active_user"):
        return str(st.session_state["lq_active_user"])

    st.markdown("### 🔐 LEO QUANTA — User Access")
    st.caption("Sign in with your User ID and Password, or create a new account below.")

    tab_login, tab_register = st.tabs(["🔑 Login", "📝 Register New User"])

    with tab_login:
        with st.form("lq_user_login_form", clear_on_submit=False):
            in_user = st.text_input("User ID", value="", placeholder="Enter User ID")
            in_pass = st.text_input("Password", value="", type="password", placeholder="Enter Password")
            login_btn = st.form_submit_button("Login", use_container_width=True)

        if login_btn:
            if verify_user_login(in_user, in_pass):
                _complete_login(in_user.strip())
            else:
                st.error("Invalid User ID or Password. If you are new, switch to the 'Register New User' tab.")

    with tab_register:
        with st.form("lq_user_register_form", clear_on_submit=True):
            reg_user = st.text_input("New User ID", value="", placeholder="Choose a User ID (min 3 chars)")
            reg_pass = st.text_input("New Password", value="", type="password", placeholder="Choose a Password (min 6 chars)")
            reg_pass2 = st.text_input("Confirm Password", value="", type="password", placeholder="Re-enter Password")
            reg_btn = st.form_submit_button("Create Account", use_container_width=True)

        if reg_btn:
            ok, msg = register_new_user(reg_user, reg_pass, reg_pass2)
            if ok:
                st.success(msg)
            else:
                st.error(msg)

    st.stop()


def render_user_dhan_panel(active_user: str) -> tuple[str, str, str]:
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
