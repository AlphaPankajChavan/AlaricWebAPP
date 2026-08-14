"""
Filename: mobile_app.py
Owner: Alpha ICT LLP
Author: Rahul Athalye
Created: 2025-03-24
Description: mobile app wifi socket communication thread
"""

import os
import time
import json
import types
import shlex
import signal
import base64
from threading import Thread
from threading import Timer
import socket
import selectors
import subprocess
import requests
import urllib3
import psutil
import numpy as np
from Crypto.Cipher import AES   # pylint: disable=import-error
from Crypto.Util.Padding import pad, unpad  # pylint: disable=import-error
from . import global_var
from . import io_expander as ioexp
from . import motor_control
STATUS = "00"
START = "01"
STOP = "02"
GAME_MODE = "03"
WORK_MODE = "04"
PREVIEW_PRESET = "05"
ALIVE = "06"
SOCK_CLOSE = "07"
OPEN = "08"
CLOSE = "09"
AUDIO_SELECTION = "10"
NOTIFICATION = "11"
CAUTION = "12"
OPENING_SOUND = "13"
CLOSING_SOUND = "14"
FACTORY_RESET = "15"
SOUND_CTRL = "16"
LIGHT_CTRL = "17"
APPLY_PRESET = "18"
PREVIEW_PRESET2 = "19"
FAVOURITE_PRESETS_WORK = "20"
FAVOURITE_PRESETS_GAME = "21"
LAST_PRESET_APPLIED = "22"
VOLUME_CTRL = "23"
MUL_CLI_NOTIFY = "24"
VOICE_CTRL = "25"
DEV_CONFIG = "26"
DEV_TYPE = "27"
CALIBRATE_CAM = "28"
CALIBRATE_SENS = "29"
CALIBRATE_MOT = "30"

SERVER_PORT = 12345
SEND_CMD = 0
SEND_CMD_MULTIPLE_CLIENTS = 0
WIFI_SSID = ""
WIFI_PASS = ""
CLOSE_AP_SOCKET = 0
SAVED_SOCKET = None
SAVED_SOCKET2 = None
LAST_PENDING_REGISTRATION_RETRY_AT = 0

MULTIPLE_CLIENT_URL = "http://0:8000/multipleclient/"
WPA_FILEPATH = "/home/linaro/Alaric_sbc/UserManagement/wpa_supplicant.service.bak"

sel = selectors.DefaultSelector()

ENABLE_ENCRYPTION = 1

REQUESTS_VERIFY = False
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
PENDING_REGISTRATION_FILE = "/home/linaro/pending_device_registration.json"


def _apply_mode_preset_immediately(logger, mode_value):
    """Apply the current game/work preset immediately for mobile mode frames."""
    global_var.MODE = mode_value
    if mode_value == int(GAME_MODE):
        if not (0 < global_var.GPRESET <= 5):
            global_var.GPRESET = 1
        frame_list = global_var.GAME_MODE_PRESETS[global_var.GPRESET - 1][:]
    else:
        if not (0 < global_var.WPRESET <= 5):
            global_var.WPRESET = 1
        frame_list = global_var.WORK_MODE_PRESETS[global_var.WPRESET - 1][:]

    global_var.LIGHTS_ON = 1
    global_var.LAST_PRESET = frame_list[:]
    global_var.PRESET_ID = frame_list[2]
    update_led_data(frame_list)
    global_var.UPDATE = 1
    global_var.SEND_STATUS = 1
    logger.info(
        "Mode preset applied immediately: mode=%s preset_id=%s lights_on=%s",
        global_var.MODE, global_var.PRESET_ID, global_var.LIGHTS_ON
    )


def _redact_headers(headers):
    safe_headers = dict(headers or {})
    auth_value = safe_headers.get("Authorization") or safe_headers.get("authorization")
    if auth_value:
        if auth_value.lower().startswith("bearer "):
            token = auth_value[7:]
            if len(token) > 16:
                safe_headers["Authorization"] = f"Bearer {token[:8]}...{token[-6:]}"
            else:
                safe_headers["Authorization"] = "Bearer ***"
        else:
            safe_headers["Authorization"] = "***"
    return safe_headers


def _redact_payload(payload):
    if not isinstance(payload, dict):
        return payload
    safe_payload = dict(payload)
    for key in ("password", "Password", "U_PWD", "WIFI_PWD", "token", "Token"):
        if key in safe_payload and safe_payload[key]:
            safe_payload[key] = "***"
    return safe_payload


def get_active_wifi_profile(logger=None):
    """Return current active NetworkManager profile on wlan0."""
    rc, out, err = run_cmd_args(
        ["nmcli", "-t", "-f", "GENERAL.CONNECTION", "device", "show", "wlan0"],
        timeout=8, logger=logger
    )
    if rc != 0:
        return ""
    for line in out.splitlines():
        if line.startswith("GENERAL.CONNECTION:"):
            return line.split(":", 1)[1].strip()
    return out.strip()


def log_params_snapshot(logger, context, params_data=None):
    """Log persisted provisioning data without secrets."""
    data = params_data or read_params_file(logger)
    logger.info("%s params snapshot=%s", context, _redact_payload(data))


def log_wifi_snapshot(logger, context, expected_ssid="", include_network=False):
    """Log Wi-Fi runtime state around provisioning and registration."""
    wifi_state = (get_wifi_state() or "").strip()
    ip_addr = (get_ipv4_from_nic("wlan0") or "").strip()
    active_ssid = (get_connected_ssid(logger) or "").strip()
    active_profile = get_active_wifi_profile(logger)
    logger.info(
        "%s wifi snapshot: state=%s ssid=%s expected=%s ip=%s profile=%s runtime_ssid=%s",
        context, wifi_state, active_ssid, (expected_ssid or "").strip(), ip_addr,
        active_profile, WIFI_SSID
    )
    if include_network:
        log_network_diagnostics(logger, global_var.base_url + "/api/Account/Login")


def sync_runtime_wifi_credentials(logger, params_data=None, source="params.json"):
    """Keep runtime Wi-Fi globals aligned with persisted params."""
    global WIFI_SSID
    global WIFI_PASS

    data = params_data or read_params_file(logger)
    WIFI_SSID = (data.get("WIFI_SSID") or "").strip()
    WIFI_PASS = (data.get("WIFI_PWD") or "").strip()
    logger.info(
        "Runtime WiFi credentials synced from %s: ssid=%s password_present=%s",
        source, WIFI_SSID, bool(WIFI_PASS)
    )
    return data


def safe_post_json(url, data=None, json_payload=None, headers=None, timeout=12,
                   verify=REQUESTS_VERIFY, logger=None, retries=8, delay=3,
                   abort_check=None):
    """POST JSON with retries across AP->STA transition instability."""
    last_error = None
    request_headers = dict(headers or {})
    if "Content-type" in request_headers and "Content-Type" not in request_headers:
        request_headers["Content-Type"] = request_headers.pop("Content-type")
    request_headers.setdefault("Content-Type", "application/json")
    request_headers.setdefault("Accept", "text/plain")
    request_headers.setdefault("Connection", "close")

    for attempt in range(1, retries + 1):
        if abort_check and abort_check():
            raise RuntimeError(f"API POST aborted before attempt {attempt}: {url}")
        try:
            if logger:
                logger.info("API POST attempt %s/%s: %s", attempt, retries, url)
                logger.info("API request headers=%s", _redact_headers(request_headers))
                logger.info(
                    "API request payload=%s",
                    _redact_payload(json_payload) if json_payload is not None else data
                )
            request_args = {
                "headers": request_headers,
                "timeout": timeout,
                "verify": verify,
            }
            if json_payload is not None:
                try:
                    response = requests.post(url, json=json_payload, **request_args)
                except requests.exceptions.RequestException:
                    legacy_headers = dict(request_headers)
                    legacy_headers["Content-type"] = legacy_headers.pop(
                        "Content-Type", "application/json"
                    )
                    legacy_args = dict(request_args)
                    legacy_args["headers"] = legacy_headers
                    response = requests.post(
                        url, data=json.dumps(json_payload), **legacy_args
                    )
            else:
                response = requests.post(url, data=data, **request_args)
            if logger:
                logger.info(
                    "API response code=%s headers=%s body=%s",
                    response.status_code, dict(response.headers), response.text[:500]
                )
            return response
        except requests.exceptions.RequestException as error:
            last_error = error
            if logger:
                logger.warning(
                    "API POST failed attempt %s/%s: %s",
                    attempt, retries, error, exc_info=(attempt == retries)
                )
            if abort_check and abort_check():
                raise RuntimeError(
                    f"API POST aborted after attempt {attempt}: {url}"
                ) from error
            time.sleep(delay)

    raise last_error


def save_pending_registration(logger, payload):
    """Persist pending cloud registration without altering Wi-Fi config."""
    try:
        with open(PENDING_REGISTRATION_FILE, "w", encoding="utf-8") as pending_file:
            json.dump(payload, pending_file)
        logger.warning(
            "Saved pending cloud registration to %s payload=%s",
            PENDING_REGISTRATION_FILE, _redact_payload(payload)
        )
    except Exception as error:
        logger.error("Unable to save pending cloud registration: %s", error, exc_info=True)


def parse_api_json(response, logger, api_name):
    """Parse JSON API response with diagnostics."""
    try:
        return response.json()
    except Exception as error:
        logger.error(
            "%s returned non-JSON response: status=%s body=%s error=%s",
            api_name, response.status_code, response.text[:500], error, exc_info=True
        )
        return {}


def log_network_diagnostics(logger, url):
    """Log route/DNS state before cloud API calls after AP->STA switching."""
    try:
        from urllib.parse import urlparse

        parsed_url = urlparse(url)
        host = parsed_url.hostname or ""
        if host:
            try:
                resolved_ips = sorted({
                    item[4][0] for item in socket.getaddrinfo(
                        host, 443 if parsed_url.scheme == "https" else 80
                    )
                })
            except Exception as error:
                resolved_ips = [f"dns_error:{error}"]
            logger.info(
                "API network diagnostics: url=%s host=%s scheme=%s resolved=%s",
                url, host, parsed_url.scheme, resolved_ips
            )
        for cmd in (
            ["ip", "route"],
            ["nmcli", "-t", "-f", "GENERAL.STATE,GENERAL.CONNECTION,IP4.GATEWAY,IP4.DNS", "device", "show", "wlan0"],
            ["cat", "/etc/resolv.conf"],
        ):
            rc, out, err = run_cmd_args(cmd, timeout=8, logger=logger)
            logger.info(
                "API network diagnostics cmd=%s rc=%s out=%s err=%s",
                cmd, rc, out[:500], err[:300]
            )
    except Exception as error:
        logger.warning("Unable to log API network diagnostics: %s", error)


def prefer_wlan0_for_cloud(logger):
    """Prefer wlan0 for outbound cloud calls after AP->STA provisioning."""
    try:
        rc, out, err = run_cmd_args(
            ["nmcli", "-t", "-f", "IP4.GATEWAY", "device", "show", "wlan0"],
            timeout=8, logger=logger
        )
        gateway = ""
        for line in out.splitlines():
            if line.startswith("IP4.GATEWAY:"):
                gateway = line.split(":", 1)[1].strip()
                break
        if not gateway:
            logger.warning("Cannot prefer wlan0 route: no wlan0 gateway found")
            return

        run_cmd_args(
            ["ip", "route", "replace", "default", "via", gateway, "dev", "wlan0", "metric", "50"],
            timeout=8, logger=logger
        )
        rc_route, out_route, err_route = run_cmd_args(
            ["ip", "route", "get", "20.192.170.9"], timeout=8, logger=logger
        )
        logger.info(
            "Cloud route after wlan0 preference: rc=%s out=%s err=%s",
            rc_route, out_route, err_route
        )
    except Exception as error:
        logger.warning("Unable to prefer wlan0 route for cloud calls: %s", error, exc_info=True)


def cloud_login(user_id, user_pass, logger, retries=4, delay=3, timeout=12, abort_check=None):
    """Perform cloud login with full request/response logging."""
    payload = {
        "emailID": user_id,
        "password": user_pass
    }
    headers = {
        "Content-Type": "application/json",
        "Accept": "text/plain"
    }
    login_url = global_var.base_url + "/api/Account/Login"
    logger.info("Login request: url=%s emailID=%s", login_url, user_id)
    log_wifi_snapshot(logger, "cloud_login", include_network=True)
    response = safe_post_json(
        login_url,
        json_payload=payload,
        headers=headers,
        timeout=timeout,
        verify=REQUESTS_VERIFY,
        logger=logger,
        retries=retries,
        delay=delay,
        abort_check=abort_check
    )
    user_data = parse_api_json(response, logger, "Login")
    result = user_data.get("result") or {}
    token = result.get("token", "")
    logger.info(
        "Login response: http=%s responseCode=%s message=%s token_present=%s userAccountID=%s",
        response.status_code, user_data.get("responseCode"),
        user_data.get("userMessage"), bool(token), result.get("userAccountID")
    )
    if token:
        logger.debug("Login token: %s...%s", token[:8], token[-6:])
    if response.status_code == 200 and token:
        return user_data
    return {}


def add_update_device(acc_id, dev_name, dev_macid, dev_type_num, ip_addr, auth_token, logger):
    """Add or update device record and fall back to CreateDevice if needed."""
    payload = {
        "userAccountID": acc_id,
        "deviceName": dev_name,
        "deviceMACID": dev_macid,
        "deviceTypeID": dev_type_num,
        "ipAddress": ip_addr
    }
    headers = {
        "Authorization": f"Bearer {auth_token}",
        "Content-Type": "application/json",
        "Accept": "text/plain"
    }
    logger.info(
        "AddUpdateDevice request: mac=%s ip=%s account=%s deviceTypeID=%s",
        dev_macid, ip_addr, acc_id, dev_type_num
    )
    logger.info("AddUpdateDevice payload=%s", payload)
    logger.info("AddUpdateDevice headers=%s", _redact_headers(headers))
    response = safe_post_json(
        f"{global_var.base_url}/api/Devices/AddUpdateDevice",
        json_payload=payload,
        headers=headers,
        timeout=12,
        verify=REQUESTS_VERIFY,
        logger=logger,
        retries=8,
        delay=3
    )
    body = parse_api_json(response, logger, "AddUpdateDevice")
    logger.info(
        "AddUpdateDevice response: http=%s responseCode=%s message=%s body=%s",
        response.status_code, body.get("responseCode"),
        body.get("userMessage"), response.text[:500]
    )
    if response.status_code == 200 and body.get("responseCode", 200) == 200:
        return True

    logger.warning("AddUpdateDevice did not confirm success; trying CreateDevice fallback")
    create_response = safe_post_json(
        f"{global_var.base_url}/api/Devices/CreateDevice",
        json_payload=payload,
        headers=headers,
        timeout=12,
        verify=REQUESTS_VERIFY,
        logger=logger,
        retries=3,
        delay=2
    )
    create_body = parse_api_json(create_response, logger, "CreateDevice")
    logger.info(
        "CreateDevice response: http=%s responseCode=%s message=%s body=%s",
        create_response.status_code, create_body.get("responseCode"),
        create_body.get("userMessage"), create_response.text[:500]
    )
    return (
        create_response.status_code == 200 and
        create_body.get("responseCode", 200) == 200
    )


def get_device_type_id():
    """Translate device type to cloud-facing id."""
    return "1" if global_var.device_type == "vertix" else "2"


def save_cloud_registration_pending(logger, params_data, dev_macid, ip_addr, reason):
    """Store failed cloud registration for later retry."""
    save_pending_registration(logger, {
        "WIFI_SSID": (params_data or {}).get("WIFI_SSID", ""),
        "ipAddress": ip_addr,
        "deviceMACID": dev_macid,
        "params": params_data or {},
        "reason": reason
    })


def register_device_after_wifi(params_data, dev_macid, ip_addr, logger,
                               login_retries=3, login_timeout=10, login_delay=3,
                               abort_check=None):
    """Best-effort cloud onboarding after local Wi-Fi success."""
    ip_addr = (ip_addr or get_ipv4_from_nic("wlan0") or "").strip()
    if not ip_addr:
        logger.error("Cloud registration skipped: wlan0 has no IP")
        return False, ""

    update_ip_file(logger, ip_addr)
    global_var.WIFI_CONNECTED = 1
    prefer_wlan0_for_cloud(logger)
    params_data = params_data or {}
    log_params_snapshot(logger, "register_device_after_wifi", params_data)

    user_id = params_data.get("U_ID")
    user_pass = params_data.get("U_PWD")
    dev_name = params_data.get("DEV_NAME")
    if not user_id or not user_pass:
        logger.error("Cloud registration skipped: missing user credentials")
        save_cloud_registration_pending(
            logger, params_data, dev_macid, ip_addr, "missing_user_credentials"
        )
        return False, ip_addr

    try:
        logger.info(
            "Registering device after WiFi: mac=%s ip=%s deviceTypeID=%s",
            dev_macid, ip_addr, get_device_type_id()
        )
        user_data = cloud_login(
            user_id, user_pass, logger,
            retries=login_retries, delay=login_delay, timeout=login_timeout,
            abort_check=abort_check
        )
    except Exception as error:
        logger.warning("Cloud login failed after WiFi success: %s", error)
        save_cloud_registration_pending(
            logger, params_data, dev_macid, ip_addr,
            "cloud_login_failed_after_wifi_success"
        )
        return False, ip_addr

    if not user_data:
        logger.warning("Cloud login returned no token after WiFi success")
        save_cloud_registration_pending(
            logger, params_data, dev_macid, ip_addr,
            "cloud_login_no_token_after_wifi_success"
        )
        return False, ip_addr

    try:
        result = user_data["result"]
        if add_update_device(
            result["userAccountID"], dev_name, dev_macid,
            get_device_type_id(), ip_addr, result["token"], logger
        ):
            logger.info("Device inserted/updated in cloud db !")
            if os.path.isfile(PENDING_REGISTRATION_FILE):
                os.remove(PENDING_REGISTRATION_FILE)
                logger.info("Pending cloud registration completed and file removed")
            return True, ip_addr
    except Exception as error:
        logger.warning("AddUpdateDevice failed after WiFi success: %s", error, exc_info=True)

    save_cloud_registration_pending(
        logger, params_data, dev_macid, ip_addr,
        "add_update_device_failed_after_wifi_success"
    )
    return False, ip_addr


def retry_pending_registration_if_due(dev_macid, logger, min_interval=60):
    """Retry saved cloud registration while STA Wi-Fi is already connected."""
    global LAST_PENDING_REGISTRATION_RETRY_AT

    if not os.path.isfile(PENDING_REGISTRATION_FILE):
        return

    now = time.time()
    if now - LAST_PENDING_REGISTRATION_RETRY_AT < min_interval:
        return
    LAST_PENDING_REGISTRATION_RETRY_AT = now

    try:
        with open(PENDING_REGISTRATION_FILE, encoding="utf-8") as pending_file:
            pending_data = json.load(pending_file)
        logger.info(
            "Loaded pending cloud registration payload=%s",
            _redact_payload(pending_data)
        )
        params_data = pending_data.get("params") or read_params_file(logger)
        ip_addr = (get_ipv4_from_nic("wlan0") or pending_data.get("ipAddress") or "").strip()
        logger.info("Retrying pending cloud registration for mac=%s ip=%s", dev_macid, ip_addr)
        cloud_ok, _ = register_device_after_wifi(
            params_data, dev_macid, ip_addr, logger,
            login_retries=2, login_timeout=8, login_delay=2,
            abort_check=lambda: bool(global_var.PAIRING_MODE)
        )
        if cloud_ok:
            os.remove(PENDING_REGISTRATION_FILE)
            logger.info("Pending cloud registration completed and file removed")
    except Exception as error:
        logger.warning("Pending cloud registration retry failed: %s", error, exc_info=True)

SENSOR_VALUES_CLOSE = "1000"
SENSOR_VALUES_SLIT1 = "0100"
SENSOR_VALUES_SLIT2 = "0010"
SENSOR_VALUES_OPEN  = "0001"
SENSOR_VALUES_INACTIVE = "0000"


def encrypt_data(plaintext, key, iv, logger):
    """
    Method to encrypt the given text using key & iv
    Args:
        plaintext: text to be encrypted
        key: key to be used for encryption
        iv: iv to be used for encryption
        logger: logger instance to record errors/debug messages
    Returns: base64-encoded ciphertext if successful, -1 otherwise
    """
    try:
        # Convert key and IV from strings to bytes
        key_bytes = key.encode()
        iv_bytes = iv.encode()

        if len(key_bytes) != 32:
            raise ValueError("Key must be 32 bytes (256 bits).")
        if len(iv_bytes) != 16:
            raise ValueError("IV must be 16 bytes (128 bits).")

        # Create AES cipher in CBC mode
        cipher = AES.new(key_bytes, AES.MODE_CBC, iv_bytes)

        # Encrypt the plaintext with PKCS5 padding (same as PKCS7 for AES block size)
        ciphertext = cipher.encrypt(pad(plaintext.encode(), AES.block_size))

        # Return base64-encoded ciphertext
        return base64.b64encode(ciphertext).decode()
    except Exception as error:
        logger.error(f"Error: {error}", exc_info=True)
        return -1


def decrypt_data(ciphertext, key, iv, logger):
    """
    Method to decrypt the given text using key & iv
    Args:
        ciphertext: ciphertext to be decrypted
        key: key to be used for decryption
        iv: iv to be used for decryption
        logger: logger instance to record errors/debug messages
    Returns: decoded text if successful, -1 otherwise
    """
    try:
        # Convert key, IV, and ciphertext from strings to bytes
        key_bytes = key.encode()
        iv_bytes = iv.encode()
        ciphertext_bytes = base64.b64decode(ciphertext)

        # Ensure key length is 32 bytes (256 bits) and IV is 16 bytes
        if len(key_bytes) != 32:
            raise ValueError("Key must be 32 bytes (256 bits).")
        if len(iv_bytes) != 16:
            raise ValueError("IV must be 16 bytes (128 bits).")

        # Create AES cipher in CBC mode
        cipher = AES.new(key_bytes, AES.MODE_CBC, iv_bytes)

        # Decrypt the ciphertext and unpad using PKCS5 (same as PKCS7 for AES block size)
        plaintext = unpad(cipher.decrypt(ciphertext_bytes), AES.block_size)

        return plaintext.decode()
    except Exception as error:
        logger.error(f"Error: {error}", exc_info=True)
        return -1


def accept_wrapper(sock, logger):
    """
    Method to process incoming wifi socket connections
    Args:
        sock: socket connection to accept
        logger: logger instance to record errors/debug messages
    Returns: nothing
    """
    global sel
    global SAVED_SOCKET
    conn = None
    try:
        logger.debug(f"SAVED_SOCKET: {SAVED_SOCKET}")
        logger.debug(f"SAVED_SOCKET2: {SAVED_SOCKET2}")

        conn, addr = sock.accept()  # Should be ready to read
        print(f"Accepted connection from {addr}")
        logger.info(f"Accepted connection from {addr}")
        conn.setblocking(False)
        data = types.SimpleNamespace(addr=addr, inb=b"", outb=b"")
        events = selectors.EVENT_READ | selectors.EVENT_WRITE
        sel.register(conn, events, data=data)
    except Exception as error:
        print(f"Error: {error}")
        logger.error(f"accept_wrapper error: {error}")
    try:
        if not global_var.AP_MODE:
            key = sel.get_key(conn)
            if not global_var.loged_user:   # no active web app client/connection
                if global_var.ACTIVE_SOCKET_CLIENTS == 1:
                    send_ack_to_mob_app(key, "connection_established", "", logger, omit_ack_val=2)
                else:
                    send_ack_to_mob_app(key, "connection_inprogress", "", logger, omit_ack_val=2)
            elif global_var.loged_user == 1:
                send_ack_to_mob_app(key, "connection_inprogress", "", logger, omit_ack_val=2)
    except Exception as error:
        print(f"Error: {error}")
        logger.error(f"Unable to send status message to {conn}", exc_info=True)


def service_connection(key, mask, logger):
    """
    Method to check socket connections for data received & data to be sent
    Args:
        key: key containing all socket details
        mask: mask to identify READ/WRITE event
        logger: logger instance to record errors/debug messages
    Returns: nothing
    """
    global sel
    global SEND_CMD
    global SEND_CMD_MULTIPLE_CLIENTS
    global WIFI_SSID
    global WIFI_PASS
    global SAVED_SOCKET
    global SAVED_SOCKET2
    global CLOSE_AP_SOCKET

    try:
        sock = key.fileobj
        data = key.data
        enc_key = "Oq7680vQvM0zc8m77m0KFQLy0vQvM0zc"
        enc_iv = "vM0zc8m77m0KFQLy"
        if mask & selectors.EVENT_READ:
            try:
                recv_data = sock.recv(16384)  # Should be ready to read
                print(recv_data)
                logger.debug(recv_data)
            except Exception as error:
                print(f"Error: {error}")
                recv_data = b''
            if recv_data:
                data.outb += recv_data
                recv_data = b''
                # print(data.outb)
                # logger.debug(data.outb)
            else:
                try:
                    logger.debug(f"SAVED_SOCKET: {SAVED_SOCKET}")
                    logger.debug(f"SAVED_SOCKET2: {SAVED_SOCKET2}")
                    logger.debug(f"sock: {sock}")

                    print(f"Auto closing connection to {data.addr}")
                    logger.info(f"Auto closing connection to {data.addr}")
                    send_ack_to_mob_app(key, "connection_closed", "", logger, omit_ack_val=1)
                    sel.unregister(sock)
                    sock.close()
                except Exception as error:
                    print(f"Error: {error}")
                    logger.error(f"service_connection error: {error}", exc_info=False)
                    sel.unregister(sock)
                    sock.close()
        if mask & selectors.EVENT_WRITE:
            if (
                global_var.ACTIVE_SOCKET_CLIENTS > 2 and sock == SAVED_SOCKET and
                SEND_CMD and not global_var.AP_MODE
            ):
                print("send 24 cmd")
                try:
                    send_ack_to_mob_app(key, MUL_CLI_NOTIFY, "", logger, omit_ack_val=1)
                except Exception as error:
                    print(f"Unable to send MUL_CLI_NOTIFY cmd: {error}")
                    logger.error(f"Unable to send MUL_CLI_NOTIFY cmd: {error}")
                SEND_CMD = 0
            elif (
                global_var.ACTIVE_SOCKET_CLIENTS >= 1 and
                global_var.loged_user == 2 and
                SEND_CMD_MULTIPLE_CLIENTS
            ):
                print("send 24 cmd")
                try:
                    send_ack_to_mob_app(key, MUL_CLI_NOTIFY, "", logger, omit_ack_val=1)
                except Exception as error:
                    print(f"Unable to send MUL_CLI_NOTIFY cmd: {error}")
                    logger.error(f"Unable to send MUL_CLI_NOTIFY cmd: {error}")
                SEND_CMD_MULTIPLE_CLIENTS = 0
            if data.outb:
                dt_enc = data.outb.decode().rstrip()
                # print(dt_enc)
                # logger.debug(dt_enc)
                if ENABLE_ENCRYPTION:
                    dt = decrypt_data(dt_enc, enc_key, enc_iv, logger)
                    print(dt)
                    logger.debug(dt)
                else:
                    dt = dt_enc

                if '#' in dt:
                    # print(f"Echoing {data.outb!r} to {data.addr}")
                    # logger.debug(f"Echoing {data.outb!r} to {data.addr}")
                    data.outb = b''
                    start_loc = dt.find('*')
                    end_loc = dt.find('#')
                    frame_only = dt[start_loc+2:end_loc-1]

                    if frame_only:
                        if len(frame_only) > 1:
                            frame_list = frame_only.split(',')
                        else:
                            frame_list = frame_only[:]
                        # print(f"frame_list: {frame_list}")
                        # logger.debug(f"frame list: {frame_list}")

                        if frame_list[0] == SOCK_CLOSE:
                            if len(frame_list) == 1:
                                print(f"Force closing connection to {data.addr}")
                                logger.info(f"Force closing connection to {data.addr}")
                                sel.unregister(sock)
                                sock.close()
                                if global_var.AP_MODE:
                                    CLOSE_AP_SOCKET = 1

                        elif frame_list[0] == START:
                            if len(frame_list) == 1:
                                global_var.POWER_ON = 1
                                send_ack_to_mob_app(key, START, "OK", logger)
                                print("mob POWER ON")
                                logger.info("POWER ON")
                            else:
                                send_ack_to_mob_app(key, START, "ER", logger)
                                print("mob START FRAME ERROR")
                                logger.error("START FRAME ERROR")

                        elif frame_list[0] == STOP:
                            if len(frame_list) == 1:
                                global_var.POWER_ON = 0
                                send_ack_to_mob_app(key, STOP, "OK", logger)
                                print("mob POWER OFF")
                                logger.info("POWER OFF")
                            else:
                                send_ack_to_mob_app(key, STOP, "ER", logger)
                                print("mob STOP FRAME ERROR")
                                logger.error("STOP FRAME ERROR")

                        elif frame_list[0] == GAME_MODE:
                            if len(frame_list) == 1:
                                _apply_mode_preset_immediately(logger, int(GAME_MODE))
                                send_ack_to_mob_app(key, GAME_MODE, "OK", logger)
                                status_frame = get_status_frame()
                                logger.info(f"status_frame after GAME_MODE: {status_frame}")
                                send_ack_to_mob_app(
                                    key, status_frame, "", logger, omit_ack_val=1
                                )
                                print("mob GAME MODE")
                                logger.info("GAME MODE")
                            else:
                                send_ack_to_mob_app(key, GAME_MODE, "ER", logger)
                                print("GAME_MODE FRAME ERROR")
                                logger.error("GAME_MODE FRAME ERROR")

                        elif frame_list[0] == WORK_MODE:
                            if len(frame_list) == 1:
                                _apply_mode_preset_immediately(logger, int(WORK_MODE))
                                send_ack_to_mob_app(key, WORK_MODE, "OK", logger)
                                status_frame = get_status_frame()
                                logger.info(f"status_frame after WORK_MODE: {status_frame}")
                                send_ack_to_mob_app(
                                    key, status_frame, "", logger, omit_ack_val=1
                                )
                                print("mob WORK MODE")
                                logger.info("WORK MODE")
                            else:
                                send_ack_to_mob_app(key, WORK_MODE, "ER", logger)
                                print("WORK_MODE FRAME ERROR")
                                logger.error("WORK_MODE FRAME ERROR")

                        elif frame_list[0] == OPEN:
                            if len(frame_list) == 1:
                                print(f"global_var.dev_state {global_var.DEV_STATE}")
                                # no action during opening/closing cycle
                                if global_var.DEV_STATE != global_var.STATE_CLOSING and \
                                   global_var.DEV_STATE != global_var.STATE_OPENING:
                                    # door already opened ?
                                    sensors_values = motor_control.get_sensors(logger)
                                    logger.debug(f"sensor values: {sensors_values}")
                                    if sensors_values == SENSOR_VALUES_CLOSE:
                                        global_var.DEV_STATE = global_var.STATE_OPENING
                                    elif sensors_values == SENSOR_VALUES_OPEN:
                                        print("Already in open state !!")
                                    elif sensors_values in (SENSOR_VALUES_SLIT1,
                                    SENSOR_VALUES_SLIT2, SENSOR_VALUES_INACTIVE):
                                        global_var.DEV_STATE = global_var.STATE_OPENING
                                    else:
                                        print("Motion feedback sensor fault !!")
                                send_ack_to_mob_app(key, OPEN, "OK", logger)
                                status_frame = get_status_frame()
                                logger.info(f"status_frame after OPEN: {status_frame}")
                                send_ack_to_mob_app(
                                    key, status_frame, "", logger, omit_ack_val=1
                                )
                                print("mob OPEN")
                                logger.info("OPEN")
                                global_var.SEND_STATUS = 1
                            else:
                                send_ack_to_mob_app(key, OPEN, "ER", logger)
                                print("mob OPEN FRAME ERROR")
                                logger.error("OPEN FRAME ERROR")

                        elif frame_list[0] == CLOSE:
                            if len(frame_list) == 1:
                                print(f"global_var.dev_state {global_var.DEV_STATE}")
                                # no action during opening/closing cycle
                                if global_var.DEV_STATE != global_var.STATE_CLOSING and \
                                   global_var.DEV_STATE != global_var.STATE_OPENING:
                                    # door already closed ?
                                    sensors_values = motor_control.get_sensors(logger)
                                    logger.debug(f"sensor values: {sensors_values}")
                                    if sensors_values == SENSOR_VALUES_OPEN:
                                        global_var.DEV_STATE = global_var.STATE_CLOSING
                                    elif sensors_values == SENSOR_VALUES_CLOSE:
                                        print("Already in close state !!")
                                    elif sensors_values in (SENSOR_VALUES_SLIT1,
                                    SENSOR_VALUES_SLIT2, SENSOR_VALUES_INACTIVE):
                                        global_var.DEV_STATE = global_var.STATE_CLOSING
                                    else:
                                        print("Motion feedback sensor fault !!")
                                send_ack_to_mob_app(key, CLOSE, "OK", logger)
                                status_frame = get_status_frame()
                                logger.info(f"status_frame after CLOSE: {status_frame}")
                                send_ack_to_mob_app(
                                    key, status_frame, "", logger, omit_ack_val=1
                                )
                                print("mob CLOSE")
                                logger.info("CLOSE")
                                global_var.SEND_STATUS = 1
                            else:
                                send_ack_to_mob_app(key, CLOSE, "ER", logger)
                                print("CLOSE FRAME ERROR")
                                logger.error("CLOSE FRAME ERROR")

                        elif frame_list[0] == PREVIEW_PRESET:
                            # powered on & open state
                            if global_var.POWER_ON and global_var.DEV_STATE == 1:
                                if len(frame_list) == 11:
                                    if frame_list[1] == "01":
                                        leds = 99
                                        strip_id = 1
                                    elif frame_list[1] == "02":
                                        leds = 30
                                        strip_id = 2
                                    elif frame_list[1] == "03":
                                        leds = 99
                                        strip_id = 3
                                    elif frame_list[1] == "04":
                                        leds = 99
                                        strip_id = 4
                                    elif frame_list[1] == "05":
                                        leds = 30
                                        strip_id = 5
                                    elif frame_list[1] == "06":
                                        leds = 99
                                        strip_id = 6
                                    elif frame_list[1] == "07":
                                        leds = 30
                                        strip_id = 7
                                    elif frame_list[1] == "08":
                                        leds = 30
                                        strip_id = 8
                                    elif frame_list[1] == "09":
                                        leds = 30
                                        strip_id = 9
                                    elif frame_list[1] == "10":
                                        leds = 30
                                        strip_id = 10
                                    else:
                                        leds = 99
                                        strip_id = 1

                                    preset_data = frame_list[2:]
                                    led_frame_str = get_gradient_list(preset_data, leds, strip_id)
                                    # print(led_frame_str)
                                    # print(len(led_frame_str))
                                    reset_led_data()

                                    # fill particular strip pattern
                                    if frame_list[1] == "01":
                                        global_var.LED_PATTERN1 = led_frame_str
                                    elif frame_list[1] == "02":
                                        global_var.LED_PATTERN2 = led_frame_str
                                    elif frame_list[1] == "03":
                                        global_var.LED_PATTERN3 = led_frame_str
                                    elif frame_list[1] == "04":
                                        global_var.LED_PATTERN4 = led_frame_str
                                    elif frame_list[1] == "05":
                                        global_var.LED_PATTERN5 = led_frame_str
                                    elif frame_list[1] == "06":
                                        global_var.LED_PATTERN6 = led_frame_str
                                    elif frame_list[1] == "07":
                                        global_var.LED_PATTERN7 = led_frame_str
                                    elif frame_list[1] == "08":
                                        global_var.LED_PATTERN8 = led_frame_str
                                    elif frame_list[1] == "09":
                                        global_var.LED_PATTERN9 = led_frame_str
                                    elif frame_list[1] == "10":
                                        global_var.LED_PATTERN10 = led_frame_str
                                    else:
                                        global_var.LED_PATTERN1 = led_frame_str

                                    global_var.UPDATE = 1
                                    send_ack_to_mob_app(key, PREVIEW_PRESET, "OK", logger)
                                else:
                                    send_ack_to_mob_app(key, PREVIEW_PRESET, "ER", logger)
                                    print("PREVIEW_PRESET FRAME ERROR")
                                    logger.error("PREVIEW_PRESET FRAME ERROR")
                            else:
                                send_ack_to_mob_app(key, PREVIEW_PRESET, "ER", logger)
                                print("MACHINE OFF")
                                logger.error("MACHINE OFF")

                        elif frame_list[0] == STATUS:
                            status_frame = get_status_frame()
                            print(status_frame)
                            logger.info(f"status_frame: {status_frame}")
                            # send_ack_to_mob_app(key, status_frame[:-3], status_frame[-2:], logger)
                            send_ack_to_mob_app(key, status_frame, "", logger, omit_ack_val=1)

                        # elif frame_list[0] == ALIVE:
                        #     send_ack_to_mob_app(key, ALIVE, "OK", logger)
                        #     global_var.stop_timer = 1

                        elif frame_list[0] == AUDIO_SELECTION:
                            if len(frame_list) > 1:
                                if frame_list[1] == "03":
                                    global_var.AUDIO_SELECT = ""
                                    ioexp.disable_audio()
                                else:
                                    if frame_list[1] == "01":
                                        global_var.AUDIO_SELECT = "INTERNAL"
                                    elif frame_list[1] == "02":
                                        global_var.AUDIO_SELECT = "EXTERNAL"
                                    elif frame_list[1] == "00":
                                        global_var.AUDIO_SELECT = "BOTH"
                                    print(global_var.AUDIO_SELECT)
                                    ioexp.enable_bluetooth_audio(global_var.AUDIO_SELECT)
                                send_ack_to_mob_app(key, AUDIO_SELECTION, "OK", logger)
                            else:
                                send_ack_to_mob_app(key, AUDIO_SELECTION, "ER", logger)
                                print("AUDIO_SELECT FRAME ERROR")
                                logger.error("AUDIO_SELECT FRAME ERROR")

                        elif frame_list[0] == NOTIFICATION:
                            if len(frame_list) > 1:
                                send_ack_to_mob_app(key, NOTIFICATION, "OK", logger)
                            else:
                                send_ack_to_mob_app(key, NOTIFICATION, "ER", logger)
                                print("NOTIFICATION FRAME ERROR")
                                logger.error("NOTIFICATION FRAME ERROR")

                        elif frame_list[0] == CAUTION:
                            if len(frame_list) > 1:
                                if frame_list[1] == "01":
                                    print("CAUTION ON")
                                    motor_control.stop_playback(logger)
                                    global_var.PLAY_AUDIO = "CAUTION"
                                else:
                                    print("CAUTION OFF")
                                    motor_control.stop_playback(logger)
                                send_ack_to_mob_app(key, CAUTION, "OK", logger)
                            else:
                                send_ack_to_mob_app(key, CAUTION, "ER", logger)
                                print("CAUTION FRAME ERROR")
                                logger.error("CAUTION FRAME ERROR")

                        elif frame_list[0] == OPENING_SOUND:
                            if len(frame_list) > 1:
                                motor_control.stop_playback(logger)
                                global_var.PLAY_AUDIO = "OPENING"
                                send_ack_to_mob_app(key, OPENING_SOUND, "OK", logger)
                            else:
                                send_ack_to_mob_app(key, OPENING_SOUND, "ER", logger)
                                print("OPENING_SOUND FRAME ERROR")
                                logger.error("OPENING_SOUND FRAME ERROR")

                        elif frame_list[0] == CLOSING_SOUND:
                            if len(frame_list) > 1:
                                motor_control.stop_playback(logger)
                                global_var.PLAY_AUDIO = "CLOSING"
                                send_ack_to_mob_app(key, CLOSING_SOUND, "OK", logger)
                            else:
                                send_ack_to_mob_app(key, CLOSING_SOUND, "ER", logger)
                                print("CLOSING_SOUND FRAME ERROR")
                                logger.error("CLOSING_SOUND FRAME ERROR")

                        elif frame_list[0] == FACTORY_RESET:
                            if len(frame_list) == 1:
                                send_ack_to_mob_app(key, FACTORY_RESET, "OK", logger)
                                sel.unregister(sock)
                                sock.close()
                                WIFI_SSID = ""
                                WIFI_PASS = ""
                                # delete stored credentials
                                if os.path.isfile("/home/linaro/params.json"):
                                    os.remove("/home/linaro/params.json")
                                resp = exec_cmd("rm -rf /etc/NetworkManager/system-connections/*")
                                print(resp)
                                time.sleep(1)
                                # disconnect Wi-Fi
                                resp = exec_cmd("nmcli device disconnect wlan0")
                                print(resp)
                                time.sleep(1)
                                # delete all stored wireless profiles
                                profiles = exec_cmd("nmcli -t -f TYPE,UUID,NAME con", full_op=1)
                                try:
                                    for profile in profiles:
                                        if "wireless" in profile:
                                            uuid = profile.split(":")[1]
                                            exec_cmd(f"nmcli c delete {uuid}")
                                            logger.debug(f"deleted - {profile}")
                                except Exception as err:
                                    logger.error(f"error: {err}", exc_info=True)
                            else:
                                send_ack_to_mob_app(key, FACTORY_RESET, "ER", logger)
                                print("FACTORY_RESET FRAME ERROR")
                                logger.error("FACTORY_RESET FRAME ERROR")

                        elif frame_list[0] == SOUND_CTRL:
                            if len(frame_list) > 1:
                                if frame_list[1] == "01":
                                    global_var.SOUND_ENABLE = 1
                                elif frame_list[1] == "00":
                                    global_var.SOUND_ENABLE = 0
                                send_ack_to_mob_app(key, SOUND_CTRL, "OK", logger)
                            else:
                                send_ack_to_mob_app(key, SOUND_CTRL, "ER", logger)
                                print("SOUND_CTRL FRAME ERROR")
                                logger.error("SOUND_CTRL FRAME ERROR")

                        elif frame_list[0] == LIGHT_CTRL:
                            if len(frame_list) > 1:
                                if frame_list[1] == "01":
                                    print("mob lights on")
                                    global_var.LIGHTS_ON = 1
                                    print(f"global_var.LIGHTS_ON {global_var.LIGHTS_ON}")
                                elif frame_list[1] == "00":
                                    print("mob lights off")
                                    # reset_led_data()
                                    # global_var.update = 1
                                    global_var.LIGHTS_ON = 0
                                    print(f"global_var.LIGHTS_ON {global_var.LIGHTS_ON}")
                                send_ack_to_mob_app(key, LIGHT_CTRL, "OK", logger)
                            else:
                                send_ack_to_mob_app(key, LIGHT_CTRL, "ER", logger)
                                print("LIGHT_CTRL FRAME ERROR")
                                logger.error("LIGHT_CTRL FRAME ERROR")

                        elif frame_list[0] == APPLY_PRESET:
                            if len(frame_list) >= 133:
                                logger.debug("apply preset")
                                try:
                                    global_var.PRESET_ID = frame_list[2]
                                    global_var.LAST_PRESET = frame_list[:]
                                    print(f"LAST_PRESET {global_var.LAST_PRESET}")
                                    logger.debug(
                                        f"LAST_PRESET {global_var.LAST_PRESET}"
                                    )
                                    if frame_list[1] == "01":
                                        global_var.MODE = 3
                                        find_game_preset_id()
                                        print("last mode - game")
                                        logger.debug("last mode - game")
                                    else:
                                        global_var.MODE = 4
                                        find_work_preset_id()
                                        print("last mode - work")
                                        logger.debug("last mode - work")

                                    # wait until previous led update is finished
                                    # while global_var.update == 1:
                                    #     time.sleep(0.01)
                                    global_var.LIGHTS_ON = 1
                                    update_led_data(frame_list)
                                    global_var.UPDATE = 1
                                    send_ack_to_mob_app(key, APPLY_PRESET, "OK", logger)
                                    status_frame = get_status_frame()
                                    logger.info(f"status_frame after APPLY_PRESET: {status_frame}")
                                    send_ack_to_mob_app(
                                        key, status_frame, "", logger, omit_ack_val=1
                                    )
                                except Exception as error:
                                    send_ack_to_mob_app(key, APPLY_PRESET, "ER", logger)
                                    print(f"APPLY_PRESET ERROR: {error}")
                                    logger.error(f"APPLY_PRESET ERROR: {error}", exc_info=True)
                            else:
                                send_ack_to_mob_app(key, APPLY_PRESET, "ER", logger)
                                print("APPLY_PRESET FRAME LENGTH ERROR")
                                logger.error("APPLY_PRESET FRAME LENGTH ERROR", exc_info=True)

                        elif frame_list[0] == PREVIEW_PRESET2:
                            if len(frame_list) >= 133:
                                try:
                                    if (
                                        frame_list[131][1:2] in ('1', '2', '3', '4', '5') and
                                        frame_list[131][3:4] in ('1', '2', '3', '4', '5') and
                                        frame_list[131][5:6] in ('1', '2', '3', '4', '5')
                                    ):
                                        global_var.LED_EFFECT = (frame_list[131][1:2][:] +
                                                                 frame_list[131][3:4][:])
                                        global_var.LED_DIRECTION = "0" + frame_list[131][5:6][:]
                                    else:
                                        global_var.LED_EFFECT = "11"        # static
                                        global_var.LED_DIRECTION = "01"
                                    global_var.LIGHTS_ON = 1
                                    update_led_data(frame_list)
                                    global_var.UPDATE = 1
                                    send_ack_to_mob_app(key, PREVIEW_PRESET2, "OK", logger)
                                except Exception as error:
                                    send_ack_to_mob_app(key, PREVIEW_PRESET2, "ER", logger)
                                    print(f"PREVIEW_PRESET2 ERROR: {error}")
                                    logger.error(f"PREVIEW_PRESET2 ERROR: {error}", exc_info=True)
                            else:
                                send_ack_to_mob_app(key, PREVIEW_PRESET2, "ER", logger)
                                print("PREVIEW_PRESET2 FRAME LENGTH ERROR")
                                logger.error("PREVIEW_PRESET2 FRAME LENGTH ERROR", exc_info=True)

                        elif frame_list[0] == FAVOURITE_PRESETS_WORK:
                            if len(frame_list) == 656:
                                # frame data: *,20,<work preset 1>, ... ,<work preset 5>,#
                                try:
                                    global_var.WORK_MODE_PRESETS[0][3:] = frame_list[1:131]
                                    global_var.WORK_MODE_PRESETS[1][3:] = frame_list[131:261]
                                    global_var.WORK_MODE_PRESETS[2][3:] = frame_list[261:391]
                                    global_var.WORK_MODE_PRESETS[3][3:] = frame_list[391:521]
                                    global_var.WORK_MODE_PRESETS[4][3:] = frame_list[521:651]
                                    # preset ids for above presets
                                    global_var.WORK_MODE_PRESETS[0][2]  = frame_list[651]
                                    global_var.WORK_MODE_PRESETS[1][2]  = frame_list[652]
                                    global_var.WORK_MODE_PRESETS[2][2]  = frame_list[653]
                                    global_var.WORK_MODE_PRESETS[3][2]  = frame_list[654]
                                    global_var.WORK_MODE_PRESETS[4][2]  = frame_list[655]
                                    print(global_var.WORK_MODE_PRESETS)
                                    send_ack_to_mob_app(key, FAVOURITE_PRESETS_WORK, "OK", logger)
                                except Exception as error:
                                    send_ack_to_mob_app(key, FAVOURITE_PRESETS_WORK, "ER", logger)
                                    print(f"FAVOURITE_PRESETS_WORK FRAME ERROR: {error}")
                            else:
                                send_ack_to_mob_app(key, FAVOURITE_PRESETS_WORK, "ER", logger)
                                print("FAVOURITE_PRESETS_WORK FRAME LENGTH ERROR")
                                logger.error(
                                    "FAVOURITE_PRESETS_WORK FRAME LENGTH ERROR", exc_info=True
                                )

                        elif frame_list[0] == FAVOURITE_PRESETS_GAME:
                            if len(frame_list) == 656:
                                # frame data: *,21,<game preset1>, ... ,<game preset5>,#
                                try:
                                    global_var.GAME_MODE_PRESETS[0][3:] = frame_list[1:131]
                                    global_var.GAME_MODE_PRESETS[1][3:] = frame_list[131:261]
                                    global_var.GAME_MODE_PRESETS[2][3:] = frame_list[261:391]
                                    global_var.GAME_MODE_PRESETS[3][3:] = frame_list[391:521]
                                    global_var.GAME_MODE_PRESETS[4][3:] = frame_list[521:651]
                                    # preset ids for above presets
                                    global_var.GAME_MODE_PRESETS[0][2]  = frame_list[651]
                                    global_var.GAME_MODE_PRESETS[1][2]  = frame_list[652]
                                    global_var.GAME_MODE_PRESETS[2][2]  = frame_list[653]
                                    global_var.GAME_MODE_PRESETS[3][2]  = frame_list[654]
                                    global_var.GAME_MODE_PRESETS[4][2]  = frame_list[655]
                                    print(global_var.GAME_MODE_PRESETS)
                                    send_ack_to_mob_app(key, FAVOURITE_PRESETS_GAME, "OK", logger)
                                except Exception as error:
                                    send_ack_to_mob_app(key, FAVOURITE_PRESETS_GAME, "ER", logger)
                                    print(f"FAVOURITE_PRESETS_GAME FRAME ERROR: {error}")
                            else:
                                send_ack_to_mob_app(key, FAVOURITE_PRESETS_GAME, "ER", logger)
                                print("FAVOURITE_PRESETS_GAME FRAME LENGTH ERROR")
                                logger.error(
                                    "FAVOURITE_PRESETS_GAME FRAME LENGTH ERROR", exc_info=True
                                )

                        elif frame_list[0] == LAST_PRESET_APPLIED:
                            if len(frame_list) == 133:
                                try:
                                    global_var.PRESET_ID = frame_list[2]
                                    global_var.LAST_PRESET = frame_list[:]
                                    print(f"global_var.LAST_PRESET {global_var.LAST_PRESET}")
                                    if frame_list[1] == "01":
                                        global_var.MODE = 3
                                        find_game_preset_id()
                                        print("last mode - game")
                                        logger.debug("last mode - game")
                                    else:
                                        global_var.MODE = 4
                                        find_work_preset_id()
                                        print("last mode - work")
                                        logger.debug("last mode - work")
                                    send_ack_to_mob_app(key, LAST_PRESET_APPLIED, "OK", logger)
                                    status_frame = get_status_frame()
                                    logger.info(
                                        f"status_frame after LAST_PRESET_APPLIED: {status_frame}"
                                    )
                                    send_ack_to_mob_app(
                                        key, status_frame, "", logger, omit_ack_val=1
                                    )
                                    global_var.SEND_STATUS = 1
                                except Exception as error:
                                    send_ack_to_mob_app(key, LAST_PRESET_APPLIED, "ER", logger)
                                    print(f"LAST_PRESET_APPLIED FRAME ERROR: {error}")
                            else:
                                send_ack_to_mob_app(key, LAST_PRESET_APPLIED, "ER", logger)

                        # Audio volume control
                        elif frame_list[0] == VOLUME_CTRL:
                            if len(frame_list) == 2:
                                if frame_list[1] in ("01", "02", "03"):
                                    try:
                                        if frame_list[1] == "01":
                                            os.system("amixer set 'Master',0 50%")  # low
                                        elif frame_list[1] == "02":
                                            os.system("amixer set 'Master',0 70%")  # medium
                                        elif frame_list[1] == "03":
                                            os.system("amixer set 'Master',0 95%")  # high
                                        send_ack_to_mob_app(key, VOLUME_CTRL, "OK", logger)
                                    except Exception as error:
                                        send_ack_to_mob_app(key, VOLUME_CTRL, "ER", logger)
                                        print(f"VOLUME_CTRL FRAME ERROR: {error}")
                                else:
                                    send_ack_to_mob_app(key, VOLUME_CTRL, "ER", logger)
                            else:
                                send_ack_to_mob_app(key, VOLUME_CTRL, "ER", logger)

                        # Multiple clients notify
                        elif frame_list[0] == MUL_CLI_NOTIFY:
                            if len(frame_list) == 2:
                                try:
                                    # for two mobile app clients
                                    # yes
                                    if (
                                        frame_list[1] == "01" and
                                        global_var.ACTIVE_SOCKET_CLIENTS > 2
                                    ):
                                        # saved_socket.send("connection_closed".encode())
                                        key = sel.get_key(SAVED_SOCKET)
                                        send_ack_to_mob_app(key, "connection_closed",
                                                            "", logger, omit_ack_val=2)
                                        sel.unregister(SAVED_SOCKET)
                                        SAVED_SOCKET.close()
                                        # saved_socket2.send("connection_reestablished".encode())
                                        key = sel.get_key(SAVED_SOCKET2)
                                        send_ack_to_mob_app(key, "connection_reestablished",
                                                            "", logger, omit_ack_val=2)
                                        SEND_CMD = 0
                                    # no
                                    elif (
                                        frame_list[1] == "02" and
                                        global_var.ACTIVE_SOCKET_CLIENTS > 2
                                    ):
                                        # saved_socket2.send("connection_denied".encode())
                                        key = sel.get_key(SAVED_SOCKET2)
                                        send_ack_to_mob_app(key, "connection_denied",
                                                            "", logger, omit_ack_val=2)
                                        sel.unregister(SAVED_SOCKET2)
                                        SAVED_SOCKET2.close()
                                        SEND_CMD = 0

                                    # for one mob app & then web app client
                                    # yes
                                    if (
                                        frame_list[1] == "01" and
                                        global_var.ACTIVE_SOCKET_CLIENTS >= 1 and
                                        global_var.loged_user == 2
                                    ):
                                        # saved_socket.send("connection_closed".encode())
                                        key = sel.get_key(SAVED_SOCKET)
                                        send_ack_to_mob_app(key, "connection_closed",
                                                            "", logger, omit_ack_val=2)
                                        sel.unregister(SAVED_SOCKET)
                                        SAVED_SOCKET.close()
                                        response = get_multicli_api_response(
                                            {"request_mob":False, "response_web":"allow"}
                                        )
                                        print(response)
                                        logger.debug(response)
                                    # no
                                    elif (
                                        frame_list[1] == "02" and
                                        global_var.ACTIVE_SOCKET_CLIENTS >= 1 and
                                        global_var.loged_user == 2
                                    ):
                                        response = get_multicli_api_response(
                                            {"request_mob":False, "response_web":"deny"}
                                        )
                                        print(response)
                                        logger.debug(response)
                                except Exception as error:
                                    send_ack_to_mob_app(key, MUL_CLI_NOTIFY, "ER", logger)
                                    print(f"MUL_CLI_NOTIFY FRAME ERROR: {error}")
                            else:
                                send_ack_to_mob_app(key, MUL_CLI_NOTIFY, "ER", logger)

                        # CONFIG mode data exchange
                        elif frame_list[0] == DEV_CONFIG:
                            if len(frame_list) == 6:
                                try:
                                    # cmd_code, wifi_ssid_enc, wifi_pwd_enc, user_login_id,
                                    # user_login_pwd_enc, device_name
                                    try:
                                        dec_wifi_ssid = ''.join(
                                            chr(int(item)) for item in frame_list[1].split(" ")
                                        )
                                    except Exception as error:
                                        dec_wifi_ssid = ""
                                        print(f"DEV_CONFIG FRAME ERROR: {error}")
                                    try:
                                        dec_wifi_pwd = ''.join(
                                            chr(int(item)) for item in frame_list[2].split(" ")
                                        )
                                    except Exception as error:
                                        dec_wifi_pwd = ""
                                        print(f"DEV_CONFIG FRAME ERROR: {error}")
                                    try:
                                        dec_user_pwd = ''.join(
                                            chr(int(item)) for item in frame_list[4].split(" ")
                                        )
                                    except Exception as error:
                                        dec_user_pwd = ""
                                        print(f"DEV_CONFIG FRAME ERROR: {error}")

                                    dec_wifi_ssid = dec_wifi_ssid.strip()
                                    dec_wifi_pwd = dec_wifi_pwd.strip()
                                    user_id = frame_list[3].strip()
                                    dec_user_pwd = dec_user_pwd.strip()
                                    dev_name = frame_list[5].strip()

                                    print(f"wifi_ssid: {dec_wifi_ssid} wifi_pwd: {dec_wifi_pwd}")
                                    print(f"user_pass: {dec_user_pwd}")

                                    jdata = {
                                        "WIFI_SSID": dec_wifi_ssid,
                                        "WIFI_PWD": dec_wifi_pwd,
                                        "U_ID": user_id,
                                        "U_PWD": dec_user_pwd,
                                        "DEV_NAME" : dev_name
                                    }
                                    with open(
                                        '/home/linaro/params.json', 'w', encoding='utf-8'
                                    ) as jfile:
                                        json.dump(jdata, jfile)
                                    WIFI_SSID = dec_wifi_ssid
                                    WIFI_PASS = dec_wifi_pwd
                                    global_var.WIFI_CONNECTED = 0
                                    log_params_snapshot(
                                        logger, "DEV_CONFIG saved", jdata
                                    )
                                    logger.info(
                                        "New WiFi credentials saved for SSID=%s password_present=%s",
                                        WIFI_SSID, bool(WIFI_PASS)
                                    )
                                    send_ack_to_mob_app(key, DEV_CONFIG, "OK", logger)
                                except Exception as error:
                                    send_ack_to_mob_app(key, DEV_CONFIG, "ER", logger)
                                    print(f"DEV_CONFIG FRAME ERROR: {error}")
                            else:
                                send_ack_to_mob_app(key, DEV_CONFIG, "ER", logger)

                        # CONFIG mode dev type exchange
                        elif frame_list[0] == DEV_TYPE:
                            if global_var.device_type == "vertix":
                                send_ack_to_mob_app(key, DEV_TYPE, "01", logger)
                            else:
                                send_ack_to_mob_app(key, DEV_TYPE, "02", logger)

                        # Camera calibration - capture background image
                        elif frame_list[0] == CALIBRATE_CAM:
                            if len(frame_list) == 1:
                                if not global_var.camera_error:
                                    apply_white_for_camera(logger)
                                    global_var.UPDATE = 1
                                    # go for camera calibration
                                    global_var.calibrate_camera = 1
                                    # send ack to mobile app
                                    send_ack_to_mob_app(key, CALIBRATE_CAM, "OK", logger)
                                    timeout = 0
                                    while global_var.calibrate_camera == 1:
                                        time.sleep(0.1)
                                        timeout += 1
                                        if timeout > 30:
                                            global_var.calibrate_camera = 0
                                            send_ack_to_mob_app(key, CALIBRATE_CAM, "02", logger)
                                            break
                                        if global_var.camera_error:
                                            global_var.calibrate_camera = 0
                                            send_ack_to_mob_app(key, CALIBRATE_CAM, "02", logger)
                                            break
                                    if global_var.calibrate_camera == 0:
                                        send_ack_to_mob_app(key, CALIBRATE_CAM, "01", logger)
                                    frame_list = get_frame_list(logger)
                                    update_led_data(frame_list)
                                    global_var.UPDATE = 1
                                else:
                                    send_ack_to_mob_app(key, CALIBRATE_CAM, "ER", logger)
                            else:
                                send_ack_to_mob_app(key, CALIBRATE_CAM, "ER", logger)

                        # Obstacle detection sensors calibration
                        elif frame_list[0] == CALIBRATE_SENS:
                            if len(frame_list) == 1:
                                global_var.SEND_SENSOR_CALIBRATION_CMD = 1
                                send_ack_to_mob_app(key, CALIBRATE_SENS, "OK", logger)
                                timeout = 0
                                while global_var.SEND_SENSOR_CALIBRATION_CMD == 1:
                                    time.sleep(0.1)
                                    timeout += 1
                                    if timeout > 50:
                                        global_var.SEND_SENSOR_CALIBRATION_CMD = 0
                                        send_ack_to_mob_app(key, CALIBRATE_SENS, "02", logger)
                                        break
                                if global_var.SEND_SENSOR_CALIBRATION_CMD == 0:
                                    send_ack_to_mob_app(key, CALIBRATE_SENS, "01", logger)
                            else:
                                send_ack_to_mob_app(key, CALIBRATE_SENS, "ER", logger)

                        # Motion calibration - measure sensor timeouts
                        elif frame_list[0] == CALIBRATE_MOT:
                            if len(frame_list) == 1:
                                global_var.CALIBRATE_MOTION = 1
                                send_ack_to_mob_app(key, CALIBRATE_MOT, "OK", logger)
                                timeout = 0
                                while global_var.CALIBRATE_MOTION == 1:
                                    time.sleep(0.1)
                                    timeout += 1
                                    if timeout > 600:
                                        global_var.CALIBRATE_MOTION = 0
                                        send_ack_to_mob_app(key, CALIBRATE_MOT, "02", logger)
                                        break
                                if global_var.CALIBRATE_MOTION == 0:
                                    send_ack_to_mob_app(key, CALIBRATE_MOT, "01", logger)
                            else:
                                send_ack_to_mob_app(key, CALIBRATE_MOT, "ER", logger)

    except Exception as error:
        recv_data = b''
        data.outb = b''
        logger.error(f"service_connection error: {error}", exc_info=True)


class RepeatedTimer:
    """
    class to instantiate a repeated timer to execute a periodic task
    """
    def __init__(self, interval, function, *args, **kwargs):
        self._timer = None
        self.interval = interval
        self.function = function
        self.args = args
        self.kwargs = kwargs
        self.is_running = False
        print("instantiated")

    def _run(self):
        """
        set timer
        """
        print("run")
        self.is_running = False
        self.stop()
        self.function(*self.args, **self.kwargs)

    def start(self):
        """
        start timer
        """
        if not self.is_running:
            self._timer = Timer(self.interval, self._run)
            self._timer.start()
            self.is_running = True
            print("start")

    def stop(self):
        """
        stop timer
        """
        self._timer.cancel()
        self.is_running = False
        print("stop")


def find_game_preset_id():
    """
    finds GPRESET variable value from unique PRESET_ID
    """
    if global_var.PRESET_ID == global_var.GAME_MODE_PRESETS[0][2]:
        global_var.GPRESET = 1
    elif global_var.PRESET_ID == global_var.GAME_MODE_PRESETS[1][2]:
        global_var.GPRESET = 2
    elif global_var.PRESET_ID == global_var.GAME_MODE_PRESETS[2][2]:
        global_var.GPRESET = 3
    elif global_var.PRESET_ID == global_var.GAME_MODE_PRESETS[3][2]:
        global_var.GPRESET = 4
    elif global_var.PRESET_ID == global_var.GAME_MODE_PRESETS[4][2]:
        global_var.GPRESET = 5


def find_work_preset_id():
    """
    finds WPRESET variable value from unique PRESET_ID
    """
    if global_var.PRESET_ID == global_var.WORK_MODE_PRESETS[0][2]:
        global_var.WPRESET = 1
    elif global_var.PRESET_ID == global_var.WORK_MODE_PRESETS[1][2]:
        global_var.WPRESET = 2
    elif global_var.PRESET_ID == global_var.WORK_MODE_PRESETS[2][2]:
        global_var.WPRESET = 3
    elif global_var.PRESET_ID == global_var.WORK_MODE_PRESETS[3][2]:
        global_var.WPRESET = 4
    elif global_var.PRESET_ID == global_var.WORK_MODE_PRESETS[4][2]:
        global_var.WPRESET = 5


def get_status_frame():
    """
    Method to generate status frame for mobile app
    Returns: status frame (string)
    """
    status_frame = "00,"
    if global_var.POWER_ON:
        status_frame += "01,"
    else:
        status_frame += "02,"
    if global_var.MODE == int(GAME_MODE):
        status_frame += "01,"
    elif global_var.MODE == int(WORK_MODE):
        status_frame += "02,"
    else:
        status_frame += "00,"
    status_frame += f"{global_var.DISABLE_KEYPAD:02d},"
    status_frame += f"{global_var.DEV_STATE:02d},"
    if global_var.MODE == int(GAME_MODE):
        status_frame += f"{global_var.GPRESET:02d},"
    elif global_var.MODE == int(WORK_MODE):
        status_frame += f"{global_var.WPRESET:02d},"
    else:
        status_frame += "00,"
    if global_var.AUDIO_SELECT == "INTERNAL":
        status_frame += "01,"
    elif global_var.AUDIO_SELECT == "EXTERNAL":
        status_frame += "02,"
    elif global_var.AUDIO_SELECT == "BOTH":
        status_frame += "00,"
    else:
        status_frame += "03,"
    status_frame += str(global_var.PRESET_ID)
    return status_frame


def send_ack_to_mob_app(key, cmd_code, ack_val, logger, omit_ack_val=0):
    """
    Method to send acknowledgement to mobile app in encrypted format
    Args:
        key: key containing all socket information
        cmd_code: command code to send ack for
        ack_val: ack value to send
        logger: logger instance to record errors/debug messages
        omit_ack_val: if 2 then send only cmd_code, if 1 then send
        cmd_code with * & #, otherwise send cmd_code & ack_val with * & #
    Returns: nothing
    """
    try:
        if omit_ack_val == 2:
            ack_resp = f"{cmd_code}"
        elif omit_ack_val == 1:
            ack_resp = f"*,{cmd_code},#"
        else:
            ack_resp = f"*,{cmd_code},{ack_val},#"
        if ENABLE_ENCRYPTION:
            enc_key = "Oq7680vQvM0zc8m77m0KFQLy0vQvM0zc"
            enc_iv = "vM0zc8m77m0KFQLy"
            ack_resp = encrypt_data(ack_resp, enc_key, enc_iv, logger)
        sock = key.fileobj
        sent = sock.send(ack_resp.encode())
        key.data.outb = key.data.outb[sent:]
    except Exception as error:
        logger.debug(f"Key: {key}")
        logger.error(f"Unable to send ack to mobile app: {error}", exc_info=True)


def get_gradient_list(frame_list, leds, strip_id, brightness=255):
    """
    Method to calculate gradient data for given number of led count
    & led strip id with specified brightness value
    Args:
        frame_list: gradient WRGB color data list
        leds: number of leds in the strip
        strip_id: led strip id (1 to 10)
        brightness: led color brightness value (50,100,150,200,255)
    Returns: string - *<strip_id><gradient_data>#
    """
    color1 = (
        int(int(frame_list[0])*brightness/255.0),
        int(int(frame_list[1])*brightness/255.0),
        int(int(frame_list[2])*brightness/255.0)
    )
    color2 = (
        int(int(frame_list[3])*brightness/255.0),
        int(int(frame_list[4])*brightness/255.0),
        int(int(frame_list[5])*brightness/255.0)
    )
    color3 = (
        int(int(frame_list[6])*brightness/255.0),
        int(int(frame_list[7])*brightness/255.0),
        int(int(frame_list[8])*brightness/255.0)
    )

    # only add white when work mode color is white
    w = 0
    if global_var.MODE == int(WORK_MODE) and global_var.SEND_OBSTACLE_RESPONSE == 0:
        w = 255

    if strip_id == 1:
        print(w, color1,color2,color3)

    # Specify the number of intermediary colors you want
    num_intermediary_colors = int((leds-1)/2)

    # Generate a gradient of colors
    gradient = []

    if (leds%2) == 0:
        for i in range(num_intermediary_colors + 1):
            r = int(np.interp(i, [0, num_intermediary_colors], [color1[0], color2[0]]))
            g = int(np.interp(i, [0, num_intermediary_colors], [color1[1], color2[1]]))
            b = int(np.interp(i, [0, num_intermediary_colors], [color1[2], color2[2]]))
            gradient.append(w)
            gradient.append(r)
            gradient.append(g)
            gradient.append(b)
    else:
        for i in range(num_intermediary_colors):
            r = int(np.interp(i, [0, num_intermediary_colors], [color1[0], color2[0]]))
            g = int(np.interp(i, [0, num_intermediary_colors], [color1[1], color2[1]]))
            b = int(np.interp(i, [0, num_intermediary_colors], [color1[2], color2[2]]))
            gradient.append(w)
            gradient.append(r)
            gradient.append(g)
            gradient.append(b)

    for i in range(num_intermediary_colors):
        r = int(np.interp(i, [0, num_intermediary_colors], [color2[0], color3[0]]))
        g = int(np.interp(i, [0, num_intermediary_colors], [color2[1], color3[1]]))
        b = int(np.interp(i, [0, num_intermediary_colors], [color2[2], color3[2]]))
        gradient.append(w)
        gradient.append(r)
        gradient.append(g)
        gradient.append(b)

    # Add the final color
    gradient.append(w)
    gradient.append(color3[0])
    gradient.append(color3[1])
    gradient.append(color3[2])

    # led_frame_str = f"*{strip_id:02d}" # strip n
    # for i in range(0, len(gradient)):
    #     led_frame_str = led_frame_str + format(int(gradient[i]),'03d')
    # led_frame_str = led_frame_str + "#"

    formatted_values = ''.join(f"{int(val):03d}" for val in gradient)
    led_frame_str = f"*{strip_id:02d}{formatted_values}#"

    return led_frame_str


def update_led_data(frame_list, bypass=""):
    """
    Method to update all led strip data buffers with appropriate gradient WRGB color data
    Args:
        frame_list: gradient WRGB color data list
        bypass: to bypass device state checking
    Returns:
    """
    # if machine is open, then only enable internal strips
    if global_var.DEV_STATE == global_var.STATE_OPEN or bypass== "yes":
        #-------------------------- Internal strips --------------------------#
        # colors_rgb = [frame_list[4], frame_list[5], frame_list[6],
        #               frame_list[7], frame_list[8], frame_list[9],
        #               frame_list[10], frame_list[11], frame_list[12]]
        colors_rgb = [frame_list[10], frame_list[11], frame_list[12],
                      frame_list[7], frame_list[8], frame_list[9],
                      frame_list[4], frame_list[5], frame_list[6]]
        print(colors_rgb)
        br_val = int(((int(frame_list[13])+1)/5.0)*255)
        print(br_val)
        global_var.LED_PATTERN1 = get_gradient_list(colors_rgb, 22, 1, br_val)
        colors_rgb = [frame_list[17], frame_list[18], frame_list[19],
                      frame_list[20], frame_list[21], frame_list[22],
                      frame_list[23], frame_list[24], frame_list[25]]
        print(colors_rgb)
        br_val = int(((int(frame_list[26])+1)/5.0)*255)
        print(br_val)
        global_var.LED_PATTERN2 = get_gradient_list(colors_rgb, 8, 2, br_val)
        colors_rgb = [frame_list[30], frame_list[31], frame_list[32],
                      frame_list[33], frame_list[34], frame_list[35],
                      frame_list[36], frame_list[37], frame_list[38]]
        print(colors_rgb)
        br_val = int(((int(frame_list[39])+1)/5.0)*255)
        print(br_val)
        global_var.LED_PATTERN3 = get_gradient_list(colors_rgb, 22, 3, br_val)
        # colors_rgb = [frame_list[69], frame_list[70], frame_list[71],
        #               frame_list[72], frame_list[73], frame_list[74],
        #               frame_list[75], frame_list[76], frame_list[77]]
        colors_rgb = [frame_list[75], frame_list[76], frame_list[77],
                      frame_list[72], frame_list[73], frame_list[74],
                      frame_list[69], frame_list[70], frame_list[71]]
        print(colors_rgb)
        br_val = int(((int(frame_list[78])+1)/5.0)*255)
        print(br_val)
        global_var.LED_PATTERN6 = get_gradient_list(colors_rgb, 22, 6, br_val)
        colors_rgb = [frame_list[82], frame_list[83], frame_list[84],
                      frame_list[85], frame_list[86], frame_list[87],
                      frame_list[88], frame_list[89], frame_list[90]]
        print(colors_rgb)
        br_val = int(((int(frame_list[91])+1)/5.0)*255)
        print(br_val)
        global_var.LED_PATTERN7 = get_gradient_list(colors_rgb, 8, 7, br_val)
        colors_rgb = [frame_list[95], frame_list[96], frame_list[97],
                      frame_list[98], frame_list[99], frame_list[100],
                      frame_list[101], frame_list[102], frame_list[103]]
        print(colors_rgb)
        br_val = int(((int(frame_list[104])+1)/5.0)*255)
        print(br_val)
        global_var.LED_PATTERN8 = get_gradient_list(colors_rgb, 22, 8, br_val)
        #------------------------ Internal strips end ------------------------#

    #-------------------------- External strips --------------------------#
    colors_rgb = [frame_list[43], frame_list[44], frame_list[45],
                  frame_list[46], frame_list[47], frame_list[48],
                  frame_list[49], frame_list[50], frame_list[51]]
    print(colors_rgb)
    br_val = int(((int(frame_list[52])+1)/5.0)*255)
    print(br_val)
    global_var.LED_PATTERN4 = get_gradient_list(colors_rgb, 7, 4, br_val)
    colors_rgb = [frame_list[56], frame_list[57], frame_list[58],
                  frame_list[59], frame_list[60], frame_list[61],
                  frame_list[62], frame_list[63], frame_list[64]]
    print(colors_rgb)
    br_val = int(((int(frame_list[65])+1)/5.0)*255)
    print(br_val)
    global_var.LED_PATTERN5 = get_gradient_list(colors_rgb, 7, 5, br_val)
    colors_rgb = [frame_list[108], frame_list[109], frame_list[110],
                  frame_list[111], frame_list[112], frame_list[113],
                  frame_list[114], frame_list[115], frame_list[116]]
    print(colors_rgb)
    br_val = int(((int(frame_list[117])+1)/5.0)*255)
    print(br_val)
    global_var.LED_PATTERN9 = get_gradient_list(colors_rgb, 7, 9, br_val)
    colors_rgb = [frame_list[121], frame_list[122], frame_list[123],
                  frame_list[124], frame_list[125], frame_list[126],
                  frame_list[127], frame_list[128], frame_list[129]]
    print(colors_rgb)
    br_val = int(((int(frame_list[130])+1)/5.0)*255)
    print(br_val)
    global_var.LED_PATTERN10 = get_gradient_list(colors_rgb, 7, 10, br_val)
    #------------------------ External strips end ------------------------#


def reset_led_data():
    """
    Method to set all led data buffers with WRGB for each led equal to zero
    Returns: nothing
    """
    per_led_bytes = 12
    global_var.LED_PATTERN1 = "*01" + "0" * (22 * per_led_bytes) + "#"
    global_var.LED_PATTERN2 = "*02" + "0" * (8 * per_led_bytes) + "#"
    global_var.LED_PATTERN3 = "*03" + "0" * (22 * per_led_bytes) + "#"
    global_var.LED_PATTERN4 = "*04" + "0" * (7 * per_led_bytes) + "#"
    global_var.LED_PATTERN5 = "*05" + "0" * (7 * per_led_bytes) + "#"
    global_var.LED_PATTERN6 = "*06" + "0" * (22 * per_led_bytes) + "#"
    global_var.LED_PATTERN7 = "*07" + "0" * (8 * per_led_bytes) + "#"
    global_var.LED_PATTERN8 = "*08" + "0" * (22 * per_led_bytes) + "#"
    global_var.LED_PATTERN9 = "*09" + "0" * (7 * per_led_bytes) + "#"
    global_var.LED_PATTERN10 = "*10" + "0" * (7 * per_led_bytes) + "#"


def apply_white_for_camera(logger):
    """
    Method to apply white color to all internal led strips for camera calibration
    Args:
        logger: logger instance to record errors/debug messages
    Returns: nothing
    """
    colors_rgb = [255,201,100,255,201,100,255,201,100]
    global_var.LED_PATTERN1 = get_gradient_list(colors_rgb, 22, 1, 255)
    global_var.LED_PATTERN2 = get_gradient_list(colors_rgb, 8, 2, 255)
    global_var.LED_PATTERN3 = get_gradient_list(colors_rgb, 22, 3, 255)
    global_var.LED_PATTERN6 = get_gradient_list(colors_rgb, 22, 6, 255)
    global_var.LED_PATTERN7 = get_gradient_list(colors_rgb, 8, 7, 255)
    global_var.LED_PATTERN8 = get_gradient_list(colors_rgb, 22, 8, 255)
    print("applied white color for camera calibration/detection")
    logger.debug("applied white color for camera calibration/detection")


def get_frame_list(logger):
    """
    Method to find PRESET list & value of GPRESET/WPRESET from preset id
    Args:
        logger: logger instance to record errors/debug messages
    Returns: GAME/WORK mode default preset or LAST PRESET RGB data for all strips
    """
    frame_list = []
    try:
        if int(global_var.PRESET_ID) == global_var.GAME_MODE_PRESETS[0][2]:
            frame_list = global_var.GAME_MODE_PRESETS[0][:]
            global_var.GPRESET = 1
        elif int(global_var.PRESET_ID) == global_var.GAME_MODE_PRESETS[1][2]:
            frame_list = global_var.GAME_MODE_PRESETS[1][:]
            global_var.GPRESET = 2
        elif int(global_var.PRESET_ID) == global_var.GAME_MODE_PRESETS[2][2]:
            frame_list = global_var.GAME_MODE_PRESETS[2][:]
            global_var.GPRESET = 3
        elif int(global_var.PRESET_ID) == global_var.GAME_MODE_PRESETS[3][2]:
            frame_list = global_var.GAME_MODE_PRESETS[3][:]
            global_var.GPRESET = 4
        elif int(global_var.PRESET_ID) == global_var.GAME_MODE_PRESETS[4][2]:
            frame_list = global_var.GAME_MODE_PRESETS[4][:]
            global_var.GPRESET = 5
        elif int(global_var.PRESET_ID) == global_var.WORK_MODE_PRESETS[0][2]:
            frame_list = global_var.WORK_MODE_PRESETS[0][:]
            global_var.WPRESET = 1
        elif int(global_var.PRESET_ID) == global_var.WORK_MODE_PRESETS[1][2]:
            frame_list = global_var.WORK_MODE_PRESETS[1][:]
            global_var.WPRESET = 2
        elif int(global_var.PRESET_ID) == global_var.WORK_MODE_PRESETS[2][2]:
            frame_list = global_var.WORK_MODE_PRESETS[2][:]
            global_var.WPRESET = 3
        elif int(global_var.PRESET_ID) == global_var.WORK_MODE_PRESETS[3][2]:
            frame_list = global_var.WORK_MODE_PRESETS[3][:]
            global_var.WPRESET = 4
        elif int(global_var.PRESET_ID) == global_var.WORK_MODE_PRESETS[4][2]:
            frame_list = global_var.WORK_MODE_PRESETS[4][:]
            global_var.WPRESET = 5
        else:
            frame_list = global_var.LAST_PRESET[:]  # not favorite preset
    except Exception as err:
        print(f"Error: {err}")
        logger.error(f"Error: {err}", exc_info=True)
    return frame_list


def update_ip_file(logger, ip_addr):
    """
    Method to store device ip address in "dev_ip.json" file
    Args:
        logger: logger instance to record errors/debug messages
        ip_addr: current ip address to store in "dev_ip.json" file
    Returns: nothing
    """
    logger.info("Updating device ip file...")
    with open("/home/linaro/dev_ip.json", "w", encoding="utf-8") as ip_file:
        json.dump({"ip-address":ip_addr}, ip_file)


def read_params_file(logger):
    """
    Method to read stored user parameters from json file
    Args:
        logger: logger instance to record errors/debug messages
    Returns: dictionary of user parameters {U_ID:--, U_PWD:--, }
    """
    data = {}
    # first check if Wi-Fi details are present in params.json
    if os.path.isfile("/home/linaro/params.json"):
        logger.info("Reading Wifi configuration file...")
        try:
            with open("/home/linaro/params.json", encoding="utf-8") as c_file:
                data = json.load(c_file)
            logger.info("Read params snapshot=%s", _redact_payload(data))
        except Exception as error:
            print(f"Error: {error}")
    return data


def check_ap_conn_timeout(logger):
    """
    Method to check if AP connection timed out during incoming connection waiting
    Args:
        logger:  logger instance to record errors/debug messages
    Returns: nothing
    """
    global CLOSE_AP_SOCKET
    CLOSE_AP_SOCKET = 1
    logger.info("exit access point mode")


# def check_conn_alive(conn):
#     """
#     method to check mobile socket status
#     """
#     global_var.timer_active = 0
#     if global_var.time_cnt < 3:
#         print(global_var.time_cnt+1)
#         global_var.time_cnt += 1


def get_ipv4_from_nic(interface):
    """
    Method to read ip address for given interface
    Args:
        interface: name of interface (e.g. wlan0)
    Returns: ip address for given interface if successful
    """
    try:
        interface_addresses = psutil.net_if_addrs().get(interface)
        if not interface_addresses:
            return ""

        for interface_address in interface_addresses:
            if interface_address.family == socket.AF_INET:
                return interface_address.address

    except Exception as e:
        print(f"Error while getting IP address for {interface}: {e}")

    return ""


def get_device_macid():
    """
    Method to get device mac address for Wi-Fi interface
    Returns: Wi-Fi mac address
    """
    with open("/sys/class/net/wlan0/address", encoding="utf-8") as wfile:
        return wfile.read().strip()


def get_wifi_state():
    """
    Method to read Wi-Fi operating state
    Returns: Wi-Fi operating state (up/down/dormant)
    """
    try:
        with open('/sys/class/net/wlan0/operstate', encoding='utf-8') as wfile:
            wifi_string = wfile.read()
        wifi_string = wifi_string.strip()
    except Exception as error:
        print(f"Error: {error}")
        wifi_string = "error reading wifi state"
    return wifi_string


def run_cmd_args(args, timeout=30, logger=None):
    """Run command safely without shell escaping issues."""
    try:
        proc = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
            check=False
        )
        if logger:
            logger.debug(
                "CMD=%s RC=%s OUT=%s ERR=%s",
                args, proc.returncode, proc.stdout.strip(), proc.stderr.strip()
            )
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except Exception as error:
        if logger:
            logger.error(f"Command failed {args}: {error}", exc_info=True)
        print(f"Command failed {args}: {error}")
        return 999, "", str(error)


def delete_saved_wifi_profiles(logger=None):
    """Delete only Wi-Fi profiles after a new association attempt is possible."""
    rc, out, err = run_cmd_args(
        ["nmcli", "-t", "-f", "TYPE,UUID,NAME", "connection", "show"],
        logger=logger
    )
    for line in out.splitlines():
        parts = line.split(":", 2)
        if len(parts) < 2:
            continue
        con_type, uuid = parts[0], parts[1]
        if con_type in ("802-11-wireless", "wifi", "wireless"):
            run_cmd_args(["nmcli", "connection", "delete", "uuid", uuid], logger=logger)
    run_cmd_args(["nmcli", "connection", "reload"], logger=logger)


def get_connected_ssid(logger=None):
    """Return currently connected SSID on wlan0."""
    rc, out, err = run_cmd_args(["iwgetid", "wlan0", "-r"], timeout=10, logger=logger)
    return out.strip()


def wait_for_wifi_ip(expected_ssid="", retries=20, delay=2, logger=None):
    """Wait until wlan0 has an IPv4 address and matches the expected SSID."""
    expected_ssid = (expected_ssid or "").strip()

    for idx in range(retries):
        ip_addr = (get_ipv4_from_nic("wlan0") or "").strip()
        active_ssid = (get_connected_ssid(logger) or "").strip()
        wifi_state = (get_wifi_state() or "").strip()
        active_profile = get_active_wifi_profile(logger)

        if logger:
            logger.info(
                "WiFi wait %s/%s: state=%s ssid=%s expected=%s ip=%s profile=%s",
                idx + 1, retries, wifi_state, active_ssid, expected_ssid,
                ip_addr, active_profile
            )

        if ip_addr and (not expected_ssid or active_ssid == expected_ssid):
            return True, ip_addr

        if ip_addr and expected_ssid and not active_ssid and wifi_state in ("up", "dormant"):
            if logger:
                logger.warning(
                    "SSID read is blank but wlan0 has IP=%s and state=%s; accepting WiFi as connected",
                    ip_addr, wifi_state
                )
            return True, ip_addr

        time.sleep(delay)

    return False, ""


def connect_wifi(wifi_ssid_ip, wifi_pass_ip, logger=None):
    """
    Cleanly connect wlan0 using fresh credentials without deleting a good profile first.
    """
    wifi_ssid_ip = (wifi_ssid_ip or "").strip()
    wifi_pass_ip = (wifi_pass_ip or "").strip()
    if global_var.AP_MODE:
        if logger:
            logger.info("AP mode active; skipping WiFi STA connect")
        return False
    if not wifi_ssid_ip:
        if logger:
            logger.error("connect_wifi called with empty SSID")
        return False

    already_ok, already_ip = wait_for_wifi_ip(
        wifi_ssid_ip, retries=1, delay=1, logger=logger
    )
    if already_ok:
        if logger:
            logger.info(
                "Already connected to requested WiFi SSID=%s ip=%s; skipping reconnect/profile delete",
                wifi_ssid_ip, already_ip
            )
        return True

    try:
        if logger:
            logger.info("Connecting WiFi using fresh credentials for SSID=%s", wifi_ssid_ip)

        run_cmd_args(["nmcli", "radio", "wifi", "on"], timeout=15, logger=logger)
        run_cmd_args(
            ["nmcli", "device", "set", "wlan0", "managed", "yes"],
            timeout=15, logger=logger
        )
        time.sleep(2)

        rc_up, out_up, err_up = run_cmd_args(
            ["nmcli", "connection", "up", wifi_ssid_ip], timeout=35, logger=logger
        )
        ok, ip_addr = wait_for_wifi_ip(wifi_ssid_ip, retries=8, delay=2, logger=logger)
        if ok:
            if logger:
                logger.info(
                    "WiFi connected successfully via existing profile: ssid=%s ip=%s",
                    wifi_ssid_ip, ip_addr
                )
            return True

        rc_rescan, _, err_rescan = run_cmd_args(
            ["nmcli", "device", "wifi", "rescan", "ifname", "wlan0"],
            timeout=20, logger=logger
        )
        if rc_rescan != 0:
            rc_rescan, _, err_rescan = run_cmd_args(
                ["nmcli", "device", "wifi", "rescan"], timeout=20, logger=logger
            )
        time.sleep(2)

        if rc_rescan != 0:
            if logger:
                logger.error(
                    "WiFi scan unavailable; preserving saved profiles. rc_up=%s err_up=%s rescan_err=%s",
                    rc_up, err_up, err_rescan
                )
            return False

        run_cmd_args(["nmcli", "device", "disconnect", "wlan0"], timeout=15, logger=logger)
        delete_saved_wifi_profiles(logger)
        run_cmd_args(["nmcli", "connection", "reload"], timeout=15, logger=logger)

        cmd = ["nmcli", "device", "wifi", "connect", wifi_ssid_ip, "ifname", "wlan0"]
        if wifi_pass_ip:
            cmd.extend(["password", wifi_pass_ip])
        rc, out, err = run_cmd_args(cmd, timeout=45, logger=logger)

        ok, ip_addr = wait_for_wifi_ip(wifi_ssid_ip, retries=20, delay=2, logger=logger)
        if ok:
            if logger:
                logger.info("WiFi connected successfully: ssid=%s ip=%s", wifi_ssid_ip, ip_addr)
            return True

        if logger:
            logger.error("WiFi connect failed: rc=%s out=%s err=%s", rc, out, err)
        return False
    except Exception as error:
        if logger:
            logger.error(f"Error connecting WiFi: {error}", exc_info=True)
        print(f"Error connecting WiFi: {error}")
        return False


def kill_process(name):
    """
    Method to kill a process by using its name
    Args:
        name: name of the process to kill
    Returns: nothing
    """
    try:
        # iterating through each instance of the process
        for line in os.popen("ps ax | grep " + name + " | grep -v grep"):
            fields = line.split()
            # extracting Process ID from the output
            pid = fields[0]
            # terminating process
            os.kill(int(pid), signal.SIGKILL)
        print("Process Successfully terminated")

    except Exception as error:
        print(f"Error Encountered while running script: {error}")


def get_process_status(process_name):
    """
    Method that returns pid of process named "process_name"
    Args:
        process_name: name of the process to find pid for
    Returns: process id (pid)
    """
    response = exec_cmd(f"pidof {process_name}")
    return response


def exec_cmd(cmd, full_op=0):
    """
    Method to execute a given cmd as a subprocess & return the output
    Args:
        cmd: command to be executed
        full_op: whether full output of command is needed (1:yes, 0:no)
    Returns: list containing all stdout lines as a separate element if full_op == 1,
    only first element if full_op == 0
    """
    try:
        cmd_split = shlex.split(cmd)
        with subprocess.Popen(cmd_split, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
            stdout, stderr = proc.communicate() # pylint: disable=unused-variable
        if not full_op:
            output = stdout.decode("UTF-8").split("\n")
            return output[0]
        output = stdout.decode("UTF-8").split("\n")
        return output
    except Exception as error:
        print(f"exec_cmd: {error}")
        return "error"


def get_multicli_api_response(data_to_send):
    """
    Method to send multiple client notification to web app
    Args:
        data_to_send: {"request_mob":True, "response_web":False} dictionary containing details
        such as mobile app is trying to connect & web app user response to it (accept/deny)
    Returns: http request response
    """
    response = {}
    headers = {'Content-type':'application/json', 'Accept':'text/plain'}
    resp = requests.post(
        MULTIPLE_CLIENT_URL, data=json.dumps(data_to_send), headers=headers, timeout=5
    )
    print(resp.text)
    if resp.status_code == 200:
        response = json.loads(resp.text)
        print(response)
    return response


class MobileApp(Thread):
    """ MobileApp thread """
    def __init__(self, logger):
        super().__init__()
        self.logger = logger
        self.soc = None
        self.soc_created = None

    def run(self):
        global CLOSE_AP_SOCKET
        global WIFI_SSID
        global WIFI_PASS
        global SEND_CMD
        global SEND_CMD_MULTIPLE_CLIENTS
        global SAVED_SOCKET
        global SAVED_SOCKET2

        logger = self.logger
        old_active_socket_clients = 0
        last_wifi_reconnect_attempt = 0

        logger.info("MobileApp thread started")
        if global_var.LAST_PRESET:
            logger.info(
                "Startup loaded preset preserved: mode=%s preset_id=%s frame_len=%s",
                global_var.MODE,
                global_var.LAST_PRESET[2] if len(global_var.LAST_PRESET) > 2 else "",
                len(global_var.LAST_PRESET)
            )
        else:
            global_var.LAST_PRESET = global_var.GAME_MODE_PRESETS[0][:]
            global_var.MODE = global_var.MODE or 3
            global_var.PRESET_ID = global_var.LAST_PRESET[2]
            logger.warning(
                "Fallback reason=no_saved_preset_on_mobile_thread_start defaulting_to_game preset_id=%s",
                global_var.PRESET_ID
            )

        self.soc = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.soc_created = 1

        # override to use same port always
        # (eliminate [Errno 98] Address already in use)
        self.soc.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        resp = exec_cmd("ifconfig wlan0 up")
        print(resp)

        # store current ip address to dev_ip.json
        if not os.path.isfile("/home/linaro/dev_ip.json"):
            ip_addr = get_ipv4_from_nic('wlan0')
            if ip_addr:
                old_ip_addr = ip_addr[:]
            else:
                old_ip_addr = ""
            logger.info("Updating device ip file...")
            with open("/home/linaro/dev_ip.json", "w", encoding="utf-8") as ip_file:
                json.dump({"ip-address":ip_addr}, ip_file)
        else:
            # read old ip address
            logger.info("Reading device ip file...")
            with open("/home/linaro/dev_ip.json", encoding="utf-8") as ip_file:
                jdata = json.load(ip_file)
                old_ip_addr = jdata["ip-address"]
                print(f"old-ip-address: {old_ip_addr}")
                logger.info(f"old-ip-address: {old_ip_addr}")

        params_data = sync_runtime_wifi_credentials(
            logger, read_params_file(logger), "startup params.json"
        )

        # check if wpa_supplicant is running or not
        pstatus = get_process_status("wpa_supplicant")
        if not pstatus:
            if(os.path.isfile(
                "/lib/systemd/system/wpa_supplicant.service") is False
            ):
                resp = exec_cmd(f"cp {WPA_FILEPATH}  \
                    /lib/systemd/system/wpa_supplicant.service")
                print(resp)
            resp = exec_cmd("systemctl start wpa_supplicant")
            print(resp)
            resp = exec_cmd("systemctl restart NetworkManager")
            print(resp)

        dev_macid = get_device_macid()

        while 1:
            try:
                # read Wi-Fi operating state
                wifi_string = get_wifi_state()
                # logger.debug(f"wifi_string: {wifi_string}")
                print(f"wifi state - {wifi_string}")

                # Wi-Fi in running state or pairing requested
                if global_var.PAIRING_MODE or wifi_string in ("up", "dormant"):
                    # logger.debug(f"wifi state - {wifi_string}")
                    print(f"wifi state - {wifi_string}")
                    if global_var.PAIRING_MODE:
                        print("entering configuration mode...")
                        logger.debug("entering configuration mode...")
                        motor_control.stop_playback(logger)
                        global_var.PLAY_AUDIO = "CONFIG_MODE_ENTRY"
                        # close current sockets
                        try:
                            events = sel.select(timeout=0)
                            for key, mask in events:
                                sock = key.fileobj
                                logger.debug(sel.get_key(sock))
                                sel.unregister(sock)
                                sock.close()
                        except Exception as error:
                            logger.error(f"Unable to close any sockets: {error}")
                            print(f"Unable to close any sockets: {error}")

                        # update AP ssid name in hostapd.conf
                        # only if not already done
                        try:
                            dev_macid_split = dev_macid.split(":")
                            if len(dev_macid_split) == 6:
                                # upd last 4 bytes in AP mode ssid "vertix_xxxx"
                                if os.path.isfile("/etc/hostapd.conf"):
                                    print("Reading hostapd.conf file...")
                                    logger.info("Reading hostapd.conf file...")
                                    with open("/etc/hostapd.conf", encoding="utf-8") as h_file:
                                        data = h_file.read()
                                    start = data.find("ssid") + 5
                                    end = data[start:].find("\n")
                                    mac4 = f"{dev_macid_split[-2]}{dev_macid_split[-1]}"
                                    # update ssid only if mismatch occurs
                                    if data[start:start+end] != f"vertix_{mac4}":
                                        final_str = f"{data[:start]}vertix_{mac4}{data[start+end:]}"
                                        print(f"AP ssid: {final_str}")
                                        logger.info(f"AP ssid: {final_str}")
                                        with open(
                                            "/etc/hostapd.conf", 'w', encoding="utf-8"
                                        ) as h_file:
                                            h_file.write(final_str)
                                        logger.info("Updated hostapd.conf file !")
                        except Exception as error:
                            print(f"Error: {error}")
                            logger.error("Unable to get device mac id !")

                        # switch to AP mode
                        resp = exec_cmd("nmcli device disconnect wlan0")
                        print(resp)
                        time.sleep(1)
                        logger.info(
                            "Preserving existing NetworkManager profiles during AP mode entry"
                        )
                        resp = exec_cmd("rm /lib/systemd/system/wpa_supplicant.service")
                        print(resp)
                        kill_process("wpa_supplicant")
                        resp = exec_cmd("systemctl daemon-reload")
                        print(resp)
                        time.sleep(1)
                        kill_process("hostapd")
                        resp = exec_cmd("/usr/sbin/hostapd /etc/hostapd.conf -B")
                        print(resp)
                        time.sleep(0.5)
                        resp = exec_cmd("ifconfig wlan0 192.168.0.2")
                        print(resp)
                        time.sleep(0.5)
                        kill_process("udhcp")
                        resp = exec_cmd("touch /var/lib/misc/udhcpd.leases")
                        print(resp)
                        resp = exec_cmd("udhcpd /etc/udhcpd.conf")
                        print(resp)
                        global_var.AP_MODE = 1

                        try:
                            logger.debug(sel.get_key(self.soc))
                            print(sel.get_key(self.soc))
                            sel.unregister(self.soc)
                            self.soc.close()
                        except Exception as error:
                            print(f"Error: {error}")
                            print("no active socket to close")

                        try:
                            self.soc = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                            # override to use same port always
                            # (eliminate [Errno 98] Address already in use)
                            self.soc.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

                            server_addr = get_ipv4_from_nic('wlan0')
                            while 1:
                                try:
                                    self.soc.bind((server_addr, SERVER_PORT))
                                    break
                                except Exception as error:
                                    print(f"Error: {error}")
                                    logger.debug("trying again")
                                    time.sleep(5)
                            logger.info(f"Socket binded to {SERVER_PORT} successfully !")
                            print(f"Socket binded to {SERVER_PORT} successfully !")
                            self.soc.listen(1)
                            logger.info(f"Listening on {(server_addr, SERVER_PORT)}")
                            print(f"Listening on {(server_addr, SERVER_PORT)}")
                            self.soc.setblocking(False)
                        except Exception as error:
                            logger.error(f"AP mode error: {error}", exc_info=True)
                            print(f"AP mode error: {error}")

                        try:
                            sel.register(self.soc, selectors.EVENT_READ, data=None)
                            logger.debug(sel.get_key(self.soc))
                            print(sel.get_key(self.soc))
                        except Exception as error:
                            print(f"Error: {error}")
                            logger.info(f"socket {self.soc} already registered !")
                            print(f"socket {self.soc} already registered !")

                        # wait here until timeout of 60 sec for incoming connection
                        rt_instance1 = RepeatedTimer(60, check_ap_conn_timeout, logger)
                        ap_timer_active = 0
                        while 1:
                            try:
                                events = sel.select(timeout=0) #None
                                for key, mask in events:
                                    if key.data is None:
                                        # if not active_client_present:
                                        accept_wrapper(key.fileobj, logger)
                                    else:
                                        service_connection(key, mask, logger)
                                # check active connections
                                connected_devices = exec_cmd("iw dev wlan0 station dump")
                                # print(f"connected_devices: {connected_devices}")
                                if connected_devices:
                                    if ap_timer_active == 1:
                                        rt_instance1.stop()     # atleast one client
                                        ap_timer_active = 0
                                else:
                                    if ap_timer_active == 0:
                                        rt_instance1.start()    # zero clients
                                        ap_timer_active = 1
                                if CLOSE_AP_SOCKET:
                                    sel.unregister(self.soc)
                                    self.soc.close()
                                    self.soc = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                                    # override to use same port always
                                    # (eliminate [Errno 98] Address already in use)
                                    self.soc.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                                    CLOSE_AP_SOCKET = 0
                                    rt_instance1.stop()
                                    ap_timer_active = 0
                                    break
                                time.sleep(0.5)
                            except Exception as error:
                                print(f"Error: {error}")
                                logger.error(f"AP mode servicing error: {error}", exc_info=True)

                        # input("hit key to end AP mode")
                        logger.info("Switching to Client mode")
                        print("Switching to Client mode")

                        params_data = sync_runtime_wifi_credentials(
                            logger, read_params_file(logger), "params.json before STA connect"
                        )
                        log_params_snapshot(logger, "AP->STA before connect", params_data)

                        # switch to client mode
                        kill_process("hostapd")
                        kill_process("udhcp")
                        resp = exec_cmd(
                            f"cp {WPA_FILEPATH} /lib/systemd/system/wpa_supplicant.service"
                        )
                        print(resp)
                        resp = exec_cmd("systemctl daemon-reload")
                        print(resp)
                        time.sleep(1)
                        resp = exec_cmd("systemctl start wpa_supplicant")
                        print(resp)
                        resp = exec_cmd("systemctl restart NetworkManager")
                        print(resp)

                        time.sleep(5)

                        global_var.PAIRING_MODE = 0
                        global_var.AP_MODE = 0
                        log_wifi_snapshot(
                            logger, "AP->STA after NetworkManager restart", WIFI_SSID
                        )

                        if WIFI_SSID and WIFI_PASS:
                            connect_wifi(WIFI_SSID, WIFI_PASS, logger)
                            time.sleep(3)
                            wifi_conn, ip_addr = wait_for_wifi_ip(
                                WIFI_SSID, retries=15, delay=2, logger=logger
                            )
                            log_wifi_snapshot(logger, "AP->STA post connect", WIFI_SSID)
                            if wifi_conn:
                                global_var.WIFI_CONNECTED = 1
                                cloud_ok, registered_ip = register_device_after_wifi(
                                    params_data, dev_macid, ip_addr, logger,
                                    login_retries=3, login_timeout=10, login_delay=3
                                )
                                if registered_ip:
                                    old_ip_addr = registered_ip[:]
                                if not cloud_ok:
                                    logger.warning(
                                        "WiFi provisioning succeeded locally; cloud registration pending"
                                    )
                                    print(
                                        "WiFi provisioning succeeded locally; "
                                        "cloud registration pending"
                                    )
                            else:
                                global_var.WIFI_CONNECTED = 0
                                logger.error("Device registration skipped: WiFi did not get valid IP")
                                print("Device registration skipped: WiFi did not get valid IP")

                            try:
                                logger.debug(sel.get_key(self.soc))
                                print(sel.get_key(self.soc))
                                sel.unregister(self.soc)
                                self.soc.close()
                            except Exception as error:
                                logger.debug(f"no active socket to close: {error}")
                                print(f"no active socket to close: {error}")

                            self.soc = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                            # override to use same port always
                            # (eliminate [Errno 98] Address already in use)
                            self.soc.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                        else:
                            logger.error("Unable to find wifi credentials")
                            print("Unable to find wifi credentials")
                    else:
                        global_var.AP_MODE = 0

                        # read Wi-Fi operating state
                        wifi_string = get_wifi_state()
                        if wifi_string in ("up", "dormant"):
                            # check if Wi-Fi has internet access
                            if get_ipv4_from_nic('wlan0'):
                                global_var.WIFI_CONNECTED = 1
                                retry_pending_registration_if_due(dev_macid, logger)
                            else:
                                global_var.WIFI_CONNECTED = 0
                            # store current ip address to dev_ip.json
                            if os.path.isfile("/home/linaro/dev_ip.json"):
                                ip_addr = get_ipv4_from_nic('wlan0')
                                if old_ip_addr != ip_addr:
                                    data = sync_runtime_wifi_credentials(
                                        logger, read_params_file(logger), "ip change params.json"
                                    )
                                    if global_var.PAIRING_MODE:
                                        logger.info(
                                            "Pairing mode requested; skipping background cloud IP update"
                                        )
                                    else:
                                        cloud_ok, updated_ip = register_device_after_wifi(
                                            data, dev_macid, ip_addr, logger,
                                            login_retries=2, login_timeout=8, login_delay=2,
                                            abort_check=lambda: bool(global_var.PAIRING_MODE)
                                        )
                                        if updated_ip:
                                            old_ip_addr = updated_ip[:]
                                        if cloud_ok:
                                            logger.info("Device new ip addr updated in cloud db !")
                                        else:
                                            logger.warning(
                                                "Background cloud IP update pending; local WiFi remains connected"
                                            )
                        else:
                            global_var.WIFI_CONNECTED = 0

                        # Wi-Fi in client mode
                        if global_var.WIFI_CONNECTED:
                            if not self.soc_created:
                                try:
                                    self.soc = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                                    self.soc_created = 1
                                    # override to use same port always
                                    # (eliminate [Errno 98] Address already in use)
                                    self.soc.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                                except Exception as error:
                                    logger.error(f"Unable to create socket: {error}")
                                    print(f"Unable to create socket: {error}")

                            server_addr = get_ipv4_from_nic('wlan0')
                            socket_binded = 0
                            while 1:
                                if not server_addr:
                                    break
                                if not self.soc_created:
                                    break
                                try:
                                    self.soc.bind((server_addr, SERVER_PORT))
                                    socket_binded = 1
                                    break
                                except Exception as error:
                                    print(f"Error: {error}")
                                    self.soc.close()
                                    self.soc_created = 0
                                    logger.debug(f"trying again with {server_addr}:{SERVER_PORT}")
                                    # time.sleep(5)

                            if socket_binded:
                                logger.info(
                                    f"Socket binded to {server_addr}:{SERVER_PORT} successfully !"
                                )
                                print(
                                    f"Socket binded to {server_addr}:{SERVER_PORT} successfully !"
                                )
                                self.soc.listen(2)
                                logger.info(f"Listening on {(server_addr, SERVER_PORT)}")
                                print(f"Listening on {(server_addr, SERVER_PORT)}")
                                self.soc.setblocking(False)

                                time.sleep(2)

                                try:
                                    sel.register(self.soc, selectors.EVENT_READ, data=None)
                                except Exception as error:
                                    print(f"Error: {error}")
                                    logger.info(f"socket {self.soc} already registered !")
                                    print(f"socket {self.soc} already registered !")

                                try:
                                    logger.debug(sel.get_key(self.soc))
                                    print(sel.get_key(self.soc))
                                except Exception as error:
                                    print(f"Error: {error}")
                                    logger.info(f"socket {self.soc} absent !")
                                    print(f"socket {self.soc} absent !")

                                wait_cntr = 0
                                accept_mob_client = 0
                                while 1:
                                    try:
                                        events = sel.select(timeout=0) #None
                                        sock_mapping = dict(sel.get_map())
                                        sock_keys = list(sock_mapping.keys())
                                        global_var.ACTIVE_SOCKET_CLIENTS = len(sock_keys)
                                        if (
                                            old_active_socket_clients !=
                                            global_var.ACTIVE_SOCKET_CLIENTS
                                        ):
                                            print(
                                                f"active socket clients : "
                                                f"{global_var.ACTIVE_SOCKET_CLIENTS - 1}"
                                            )
                                            try:
                                                SAVED_SOCKET = sel.get_key(sock_keys[1]).fileobj
                                                print(f"saved_socket: {SAVED_SOCKET}")
                                                logger.debug(f"SAVED_SOCKET: {SAVED_SOCKET}")
                                                SEND_CMD_MULTIPLE_CLIENTS = 1
                                            except Exception as error:
                                                print(f"Error: {error}")
                                                SAVED_SOCKET = None
                                            try:
                                                SAVED_SOCKET2 = sel.get_key(sock_keys[2]).fileobj
                                                print(f"saved_socket2: {SAVED_SOCKET2}")
                                                logger.debug(f"SAVED_SOCKET2: {SAVED_SOCKET2}")
                                                SEND_CMD = 1
                                            except Exception as error:
                                                print(f"Error: {error}")
                                                SAVED_SOCKET2 = None
                                            old_active_socket_clients = len(sock_keys)

                                        # notify web app - another client requesting access
                                        try:
                                            if global_var.loged_user:
                                                if global_var.ACTIVE_SOCKET_CLIENTS > 1:
                                                    accept_mob_client = 1
                                                    if not wait_cntr:
                                                        response = get_multicli_api_response(
                                                            {"request_mob":True,
                                                             "response_web":False}
                                                        )
                                                        if response["response_mob"] == "deny":
                                                            # saved_socket.send(
                                                            # "connection_denied".encode()
                                                            # )
                                                            key = sel.get_key(SAVED_SOCKET)
                                                            send_ack_to_mob_app(
                                                                key, "connection_denied",
                                                                "", logger, omit_ack_val=2
                                                            )
                                                            sel.unregister(SAVED_SOCKET)
                                                            SAVED_SOCKET.close()
                                                            response = get_multicli_api_response(
                                                                {"request_mob":False,
                                                                 "response_web":False}
                                                            )
                                                        wait_cntr = 50
                                                    else:
                                                        wait_cntr-=1
                                            else:
                                                SEND_CMD_MULTIPLE_CLIENTS = 1
                                                if accept_mob_client:
                                                    response = get_multicli_api_response(
                                                        {"request_mob":True, "response_web":False}
                                                    )
                                                    if response["response_mob"] == "allow":
                                                        # saved_socket.send(
                                                        # "connection_reestablished".encode()
                                                        # )
                                                        key = sel.get_key(SAVED_SOCKET)
                                                        send_ack_to_mob_app(
                                                            key, "connection_reestablished",
                                                            "", logger, omit_ack_val=2
                                                        )
                                                        response = get_multicli_api_response(
                                                            {"request_mob":False,
                                                             "response_web":False}
                                                        )
                                                    accept_mob_client = 0
                                        except Exception as error:
                                            print(f"Error: {error}")
                                            logger.error(f"Error: {error}", exc_info=True)

                                        for key, mask in events:
                                            # incoming socket request
                                            if key.data is None:
                                                # web app user active
                                                if global_var.loged_user == 1:
                                                    if global_var.ACTIVE_SOCKET_CLIENTS <= 1:
                                                        accept_wrapper(key.fileobj, logger)
                                                # web app user inactive
                                                else:
                                                    # web app user not in waiting
                                                    if global_var.loged_user != 2:
                                                        # no more than 2 clients
                                                        if global_var.ACTIVE_SOCKET_CLIENTS < 3:
                                                            accept_wrapper(key.fileobj, logger)

                                            # serve active socket connections
                                            else:
                                                # sock = key.fileobj

                                                if global_var.SEND_STATUS:
                                                    status_frame = get_status_frame()
                                                    print(status_frame)
                                                    logger.info(f"status_frame: {status_frame}")
                                                    try:
                                                        send_ack_to_mob_app(
                                                            key, status_frame, "",
                                                            logger, omit_ack_val=1
                                                        )
                                                    except Exception as error:
                                                        print(
                                                            f"unable to send status frame: {error}"
                                                        )
                                                    global_var.SEND_STATUS = 0

                                                wifi_string = get_wifi_state()
                                                if wifi_string in ("down", "dormant"):
                                                    if self.soc_created == 1:
                                                        print(
                                                            f"Closing connection {key.data.addr}"
                                                        )
                                                        logger.info(
                                                            f"Closing connection {key.data.addr}"
                                                        )
                                                        sel.unregister(self.soc)
                                                        self.soc.close()
                                                        self.soc_created = 0
                                                    break

                                                service_connection(key, mask, logger)

                                                # send obstacle detected feedback to mobile app
                                                if global_var.SEND_OBSTACLE_RESPONSE == 1:
                                                    try:
                                                        send_ack_to_mob_app(
                                                            key, OPEN, "ER", logger
                                                        )
                                                    except Exception as error:
                                                        print(f"Error: {error}")
                                                        logger.error(
                                                            f"Unable to inform mobile app: "
                                                            f"{error}"
                                                        )
                                                    while (
                                                        global_var.SEND_OBSTACLE_RESPONSE != 0
                                                    ):
                                                        time.sleep(0.1)

                                                elif global_var.SEND_OBSTACLE_RESPONSE == 2:
                                                    try:
                                                        send_ack_to_mob_app(
                                                            key, CLOSE, "ER", logger
                                                        )
                                                    except Exception as error:
                                                        print(f"Error: {error}")
                                                        logger.error(
                                                            f"Unable to inform mobile app: "
                                                            f"{error}"
                                                        )
                                                    while (
                                                        global_var.SEND_OBSTACLE_RESPONSE != 0
                                                    ):
                                                        time.sleep(0.1)

                                        if global_var.PAIRING_MODE:
                                            break

                                        wifi_string = get_wifi_state()
                                        if wifi_string in ("down", "dormant"):
                                            break

                                        time.sleep(0.1)

                                    except Exception as error:
                                        print(f"Error: {error}")
                                        logger.error(f"MobileApp error: {error}", exc_info=True)
                        else:
                            if global_var.PAIRING_MODE:
                                logger.info(
                                    "Pairing mode requested while WiFi is not connected; skipping STA reconnect"
                                )
                                time.sleep(0.2)
                                continue
                            if WIFI_SSID and WIFI_PASS:
                                already_ok, already_ip = wait_for_wifi_ip(
                                    WIFI_SSID, retries=1, delay=1, logger=logger
                                )
                                if already_ok:
                                    global_var.WIFI_CONNECTED = 1
                                    logger.info(
                                        "Already connected to saved WiFi SSID=%s ip=%s; no reconnect needed",
                                        WIFI_SSID, already_ip
                                    )
                                else:
                                    now = time.time()
                                    if now - last_wifi_reconnect_attempt >= 20:
                                        logger.info("Connecting wifi using given creds")
                                        connect_wifi(WIFI_SSID, WIFI_PASS, logger)
                                        last_wifi_reconnect_attempt = now
                                    else:
                                        logger.debug("Skipping wifi reconnect; cooldown active")
                            else:
                                print("wifi creds absent")
                            time.sleep(2)
                else:
                    logger.info("Wifi is down")
                    logger.info("Bringing Wifi up")
                    resp = exec_cmd("ifconfig wlan0 up")
                    time.sleep(1)

            except Exception as error:
                logger.error(f"Error {error}", exc_info=True)

        logger.info("Socket closed !!")
        sel.close()
