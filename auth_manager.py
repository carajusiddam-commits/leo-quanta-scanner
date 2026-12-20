import hashlib
import os
import sqlite3
from datetime import datetime
import requests
import streamlit as st

DB_PATH = "leo_quanta_users.db"


def _init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL,
            dhan_client_id TEXT,
            dhan_access_token TEXT,
            updated_at TEXT
        )
        """
    )
    conn.commit()
    conn.close()


def _hash_password(password: str, salt: str = None) -> str:
    if salt is None:
        salt = os.urandom(16).hex()
    pwd_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), 100_000
    ).hex()
    return f"{salt}${pwd_hash}"


def _verify_password(password: str, stored_value: str) -> bool:
    try:
        salt, _ = stored_value.split("$", 1)
        return _hash_password(password, salt) == stored_value
    except Exception:
        return False


def register_user(username: str, password: str, dhan_client_id: str, dhan_access_token: str) -> tuple[bool, str]:
    _init_db()
    username = username.strip()
    if not username or not password:
        return False, "User ID and Password are required."
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    try:
        c.execute(
            "INSERT INTO users (username, password_hash, dhan_client_id, dhan_access_token, updated_at) VALUES (?, ?, ?, ?, ?)",
            (
                username,
                _hash_password(password),
                dhan_client_id.strip(),
                dhan_access_token.strip(),
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            ),
        )
        conn.commit()
        return True, "Registration successful! You can now log in."
    except sqlite3.IntegrityError:
        return False, "This User ID is already registered. Please log in."
    finally:
        conn.close()


def login_user(username: str, password: str) -> tuple[bool, dict | None]:
    _init_db()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        "SELECT username, password_hash, dhan_client_id, dhan_access_token, updated_at FROM users WHERE username = ?",
        (username.strip(),),
    )
    row = c.fetchone()
    conn.close()
    if row and _verify_password(password, row[1]):
        return True, {
            "username": row[0],
            "dhan_client_id": row[2] or "",
            "dhan_access_token": row[3] or "",
            "updated_at": row[4] or "",
        }
    return False, None


def update_dhan_token(username: str, dhan_client_id: str, dhan_access_token: str):
    _init_db()
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        "UPDATE users SET dhan_client_id = ?, dhan_access_token = ?, updated_at = ? WHERE username = ?",
        (
            dhan_client_id.strip(),
            dhan_access_token.strip(),
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            username.strip(),
        ),
    )
    conn.commit()
    conn.close()


def is_dhan_token_valid(access_token: str) -> bool:
    """Checks DhanHQ v2 /profile endpoint to confirm the 24-hour Access Token is active."""
    if not access_token or not access_token.strip():
        return False
    try:
        r = requests.get(
            "https://api.dhan.co/v2/profile",
            headers={"access-token": access_token.strip()},
            timeout=6,
        )
        return r.status_code == 200
    except Exception:
        return False


def require_login_and_token() -> tuple[str, str, str]:
    """
    Runs before the main app loads.
    Returns (username, dhan_client_id, dhan_access_token) once authenticated with a valid token.
    """
    _init_db()

    if "auth_user" not in st.session_state:
        st.session_state["auth_user"] = None
    if "auth_dhan_id" not in st.session_state:
        st.session_state["auth_dhan_id"] = ""
    if "auth_dhan_token" not in st.session_state:
        st.session_state["auth_dhan_token"] = ""
    if "token_verified" not in st.session_state:
        st.session_state["token_verified"] = False

    # 1. LOGIN / NEW REGISTRATION GATE
    if not st.session_state["auth_user"]:
        st.markdown(
            """
            <div style="text-align:center; padding: 1.5rem 0 0.5rem 0;">
                <h1 style="margin-bottom:0.2rem;">LEO QUANTA ⚡</h1>
                <p style="color:#94A3B8; margin-top:0;">Secure Login — DhanHQ Auto-Trading Bot</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        col_l, col_mid, col_r = st.columns([1, 1.6, 1])
        with col_mid:
            tab_login, tab_reg = st.tabs(["🔐 Login", "📝 New Registration"])

            with tab_login:
                with st.form("login_form"):
                    u_id = st.text_input("User ID")
                    u_pw = st.text_input("Password", type="password")
                    submitted = st.form_submit_button("Login", use_container_width=True, type="primary")
                    if submitted:
                        ok, data = login_user(u_id, u_pw)
                        if ok and data:
                            st.session_state["auth_user"] = data["username"]
                            st.session_state["auth_dhan_id"] = data["dhan_client_id"]
                            st.session_state["auth_dhan_token"] = data["dhan_access_token"]
                            st.session_state["token_verified"] = is_dhan_token_valid(data["dhan_access_token"])
                            st.rerun()
                        else:
                            st.error("Invalid User ID or Password.")

            with tab_reg:
                with st.form("register_form"):
                    r_id = st.text_input("Create User ID")
                    r_pw = st.text_input("Create Password", type="password")
                    r_dhan_id = st.text_input("Dhan Client ID")
                    r_dhan_tok = st.text_input("Dhan Access Token", type="password")
                    reg_btn = st.form_submit_button("Register & Save Credentials", use_container_width=True)
                    if reg_btn:
                        ok, msg = register_user(r_id, r_pw, r_dhan_id, r_dhan_tok)
                        if ok:
                            st.success(msg)
                        else:
                            st.error(msg)
        st.stop()

    # 2. EXPIRED TOKEN CHECK -> PROMPT FOR NEW ACCESS TOKEN
    if not st.session_state["token_verified"]:
        col_l, col_mid, col_r = st.columns([1, 1.6, 1])
        with col_mid:
            st.warning(
                f"Welcome **{st.session_state['auth_user']}**! Your saved Dhan Access Token has **expired** (or is missing). "
                "Dhan tokens expire every 24 hours — please paste a fresh Access Token below to continue."
            )
            with st.form("renew_token_form"):
                new_dhan_id = st.text_input("Dhan Client ID", value=st.session_state["auth_dhan_id"])
                new_dhan_tok = st.text_input("New Dhan Access Token", type="password")
                save_btn = st.form_submit_button("Save & Verify Access Token", use_container_width=True, type="primary")
                if save_btn:
                    if is_dhan_token_valid(new_dhan_tok):
                        update_dhan_token(st.session_state["auth_user"], new_dhan_id, new_dhan_tok)
                        st.session_state["auth_dhan_id"] = new_dhan_id.strip()
                        st.session_state["auth_dhan_token"] = new_dhan_tok.strip()
                        st.session_state["token_verified"] = True
                        st.success("Token verified & saved! Loading dashboard...")
                        st.rerun()
                    else:
                        st.error("Invalid or expired Access Token. Please generate a new token on web.dhan.co.")

            if st.button("Logout", use_container_width=True):
                st.session_state["auth_user"] = None
                st.session_state["token_verified"] = False
                st.rerun()
        st.stop()

    return (
        st.session_state["auth_user"],
        st.session_state["auth_dhan_id"],
        st.session_state["auth_dhan_token"],
    )
