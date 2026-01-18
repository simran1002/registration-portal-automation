#!/usr/bin/env python3
import requests
import json
import time
import hashlib
import base64
import random
from collections import OrderedDict
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
from Crypto.Hash import SHA256, MD5
try:
    import execjs
    HAS_EXECJS = True
except ImportError:
    HAS_EXECJS = False

BASE_URL = "http://51.195.24.179:8000/"

key_str = "testKey"
iv_str = "test_IV"
ENCRYPTION_KEY = key_str.encode('utf-8') + b'\x00' * (16 - len(key_str))
ENCRYPTION_IV = iv_str.encode('utf-8') + b'\x00' * (16 - len(iv_str))
UNIQUE_HASH = hashlib.md5(b"unique_hash").hexdigest()

def random_string(length):
    chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    return ''.join(random.choice(chars) for _ in range(length))

def generate_nonce():
    if HAS_EXECJS:
        try:
            import os
            script_dir = os.path.dirname(os.path.abspath(__file__))
            os.chdir(script_dir)
            ctx = execjs.compile("""
                function generateNonce() {
                    return Math.random().toString(36).substring(2, 18);
                }
            """)
            return ctx.call("generateNonce")
        except:
            pass
    import random
    base36_chars = "0123456789abcdefghijklmnopqrstuvwxyz"
    return ''.join(random.choice(base36_chars) for _ in range(16))

def solve_math(c1_b64, c2_b64, c3_b64):
    c1 = int(base64.b64decode(c1_b64).decode())
    c2 = int(base64.b64decode(c2_b64).decode())
    c3 = int(base64.b64decode(c3_b64).decode())
    result = (c1 * c2 + c3) % 1000
    return result

def solve_sequence(seq_array):
    decoded = [int(base64.b64decode(x).decode()) for x in seq_array]
    result = max(decoded) - min(decoded)
    return result

def solve_hash_chain(initial_hash, iterations):
    current = initial_hash
    for _ in range(iterations):
        current = SHA256.new(current.encode() if isinstance(current, str) else current).hexdigest()
    return current

def encrypt_payload(data, key, iv, session_id=None, encryption_profile="AES-256-GCM-SHA384", browser_driver=None):
    json_str = json.dumps(data, separators=(',', ':'))
    
    if browser_driver:
        try:
            encrypt_script = f"""
            if (typeof _e_p !== 'undefined') {{
                var data = {json.dumps(data)};
                return _e_p(data);
            }} else {{
                return null;
            }}
            """
            result = browser_driver.execute_script(encrypt_script)
            if result:
                print(f"    Using browser encryption (length: {len(result)})")
                return result
        except Exception as e:
            print(f"    Browser encryption failed: {e}")
    
    if HAS_EXECJS:
        try:
            import os
            script_dir = os.path.dirname(os.path.abspath(__file__))
            os.chdir(script_dir)
            
            ctx = execjs.compile("""
                var CryptoJS = require('crypto-js');
                function encrypt(data, keyStr, ivStr, usePadded) {
                    var key, iv;
                    if (usePadded) {
                        var keyPadded = keyStr + String.fromCharCode(0).repeat(16 - keyStr.length);
                        var ivPadded = ivStr + String.fromCharCode(0).repeat(16 - ivStr.length);
                        key = CryptoJS.enc.Utf8.parse(keyPadded);
                        iv = CryptoJS.enc.Utf8.parse(ivPadded);
                    } else {
                        key = CryptoJS.enc.Utf8.parse(keyStr);
                        iv = CryptoJS.enc.Utf8.parse(ivStr);
                    }
                    var encrypted = CryptoJS.AES.encrypt(data, key, {
                        iv: iv,
                        mode: CryptoJS.mode.CBC,
                        padding: CryptoJS.pad.Pkcs7
                    });
                    return encrypted.toString();
                }
            """)
            key_str = "testKey"
            iv_str = "test_IV"
            result = ctx.call("encrypt", json_str, key_str, iv_str, True)
            print(f"    Using CryptoJS encryption (CBC mode) with {key_str}/{iv_str} (length: {len(result)})")
            return result
        except Exception as e:
            print(f"    Warning: ExecJS failed ({type(e).__name__}: {e}), falling back to Python encryption")
    
    cipher = AES.new(key, AES.MODE_CBC, iv)
    padded = pad(json_str.encode('utf-8'), AES.block_size)
    encrypted = cipher.encrypt(padded)
    return base64.b64encode(encrypted).decode('utf-8')

def get_canvas_fingerprint():
    return hashlib.md5(b"canvas_fingerprint").hexdigest()

def get_webgl_info():
    return {
        'vendor': 'Google Inc. (Intel)',
        'renderer': 'ANGLE (Intel, Intel(R) UHD Graphics 620 Direct3D11 vs_5_0 ps_5_0, D3D11)'
    }

def hash_credentials(email, password):
    email_hash = hashlib.sha256(email.encode()).hexdigest()
    password_hash = hashlib.sha256(password.encode()).hexdigest()
    combined = f"{email_hash}:{password_hash}:{UNIQUE_HASH}"
    combined_hash = hashlib.sha256(combined.encode()).hexdigest()
    return {
        'email_hash': email_hash,
        'password_hash': password_hash,
        'combined_hash': combined_hash
    }

def register_user(username, email, password):
    session = requests.Session()
    
    session.headers.update({
        'Accept-Language': 'en-US,en;q=0.9',
        'Accept': 'application/json, text/plain, */*',
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Content-Type': 'application/json',
        'Origin': BASE_URL.rstrip('/'),
        'Referer': BASE_URL
    })
    
    print("[1] Initializing session...")
    session.get(BASE_URL)
    
    print("[2] Fetching encryption config...")
    encryption_profile = "AES-256-GCM-SHA384"
    try:
        config_resp = session.get(f"{BASE_URL}api/v1/config")
        if config_resp.ok:
            config_data = config_resp.json()
            encryption_profile = config_data.get('encryption_prof', encryption_profile)
            sync_rate = config_data.get('sync_rate', 2000)
            print(f"    Encryption profile: {encryption_profile}")
            print(f"    Sync rate: {sync_rate}ms")
    except Exception as e:
        print(f"    Warning: Could not fetch config: {e}")
    
    print("[3] Sending network ping...")
    try:
        session.post(f"{BASE_URL}api/v1/integrity/handshake", 
                    headers={'X-Integrity-Token': random_string(32)})
    except:
        pass
    
    print("[4] Sending network test...")
    try:
        endpoints = [
            "/api/v1/monitoring/heartbeat",
            "/api/v1/log/error_report",
            "/api/v1/debug/info",
            "/api/v1/security/check",
            "/api/v1/compliance/validate",
            "/api/v1/metrics/batch"
        ]
        endpoint = random.choice(endpoints)
        session.post(f"{BASE_URL}{endpoint}?id={random_string(16)}" if random.random() > 0.3 else f"{BASE_URL}{endpoint}",
                    json={'_t': int(time.time() * 1000), 'x': random_string(32)})
    except:
        pass
    
    time.sleep(0.5)
    
    print("[5] Fetching challenge data...")
    challenge_resp = session.get(f"{BASE_URL}api/v1/init")
    if not challenge_resp.ok:
        raise Exception(f"Failed to get challenge: {challenge_resp.status_code} - {challenge_resp.text}")
    
    challenge_data = challenge_resp.json()
    request_token = challenge_data.get('request_token')
    session_id = challenge_data.get('session_id')
    
    print(f"    Request token: {request_token}")
    print(f"    Session ID: {session_id}")
    
    seq_array = challenge_data.get('seq', [])
    seq_proof = 0
    if seq_array:
        print(f"    Sequence array: {seq_array}")
        local_seq_proof = solve_sequence(seq_array)
        print(f"    Local sequence proof: {local_seq_proof}")
    
    print("[6] Solving math challenge...")
    math_proof = solve_math(challenge_data['c1'], challenge_data['c2'], challenge_data['c3'])
    print(f"    Math proof: {math_proof}")
    
    time.sleep(0.5)
    
    print("[7] Sending fingerprint data...")
    webgl_info = get_webgl_info()
    canvas_fp = get_canvas_fingerprint()
    
    next_step = challenge_data.get('next_step', '/api/v1/device_check')
    fingerprint_resp = session.post(f"{BASE_URL}{next_step.lstrip('/')}",
                                    json={
                                        'webgl_vendor': webgl_info['vendor'],
                                        'webgl_renderer': webgl_info['renderer'],
                                        'request_token': request_token,
                                        'math_proof': math_proof,
                                        'canvas_fingerprint': canvas_fp
                                    })
    
    if not fingerprint_resp.ok:
        try:
            error_data = fingerprint_resp.json()
            error_msg = error_data.get('error') or error_data.get('detail') or fingerprint_resp.text
        except:
            error_msg = fingerprint_resp.text
        raise Exception(f"Fingerprint verification failed ({fingerprint_resp.status_code}): {error_msg}")
    
    fingerprint_data = fingerprint_resp.json()
    v_token = fingerprint_data.get('v_token')
    next_step = fingerprint_data.get('next_step', '/api/v1/security_verify')
    print(f"    V-token: {v_token}")
    print(f"    Next step: {next_step}")
    
    print("[8] Sending heartbeat...")
    session.put(f"{BASE_URL}api/v1/session/pulse",
               json={'op': 'ping', 't': int(time.time() * 1000)})
    
    time.sleep(0.5)
    
    print("[9] Setting up browser...")
    browser_driver = None
    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        chrome_options = Options()
        chrome_options.add_argument('--headless')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--no-sandbox')
        browser_driver = webdriver.Chrome(options=chrome_options)
        browser_driver.get(BASE_URL)
        time.sleep(2)
        print("    Browser loaded...")
    except Exception as e:
        print(f"    Browser not available: {e}")
        browser_driver = None
    
    print("[10] Solving sequence challenge...")
    if seq_array:
        if browser_driver:
            try:
                seq_script = f"""
                if (typeof _solve_sequence !== 'undefined') {{
                    var seqArray = {json.dumps(seq_array)};
                    return _solve_sequence(seqArray);
                }} else {{
                    return null;
                }}
                """
                browser_seq_proof = browser_driver.execute_script(seq_script)
                if browser_seq_proof is not None:
                    seq_proof = browser_seq_proof
                    print(f"    Browser sequence proof: {seq_proof}")
            except Exception as e:
                print(f"    Browser sequence solve failed: {e}, using local")
        
        if seq_proof == 0:
            seq_proof = solve_sequence(seq_array)
            print(f"    Local sequence proof: {seq_proof}")
    else:
        print("    Warning: No sequence array found")
    
    print("[11] Encrypting payload...")
    
    nonce = generate_nonce()
    username_hash = hashlib.sha256(username.encode()).hexdigest()
    email_hash = hashlib.sha256(email.encode()).hexdigest()
    print(f"    Username hash: {username_hash[:16]}...")
    print(f"    Email hash: {email_hash[:16]}...")
    
    payload_data = OrderedDict([
        ('timestamp', int(time.time() * 1000)),
        ('user_hash', username_hash),
        ('nonce', nonce),
        ('session', session_id)
    ])
    
    encrypted_payload = encrypt_payload(payload_data, ENCRYPTION_KEY, ENCRYPTION_IV, session_id, encryption_profile, browser_driver)
    
    print(f"    Encrypted payload length: {len(encrypted_payload)}")
    print(f"    Using encryption profile: {encryption_profile}")
    
    print("[12] Sending encrypted payload...")
    payload_resp = session.post(f"{BASE_URL}{next_step.lstrip('/')}",
                               json={
                                   'payload': encrypted_payload,
                                   'seq_proof': seq_proof,
                                   'v_token': v_token
                               })
    
    if not payload_resp.ok:
        try:
            error_data = payload_resp.json()
            error_msg = error_data.get('error') or error_data.get('detail') or str(error_data)
        except:
            error_msg = payload_resp.text[:500]
        print(f"    Response status: {payload_resp.status_code}")
        print(f"    Response body: {error_msg}")
        raise Exception(f"Payload validation failed ({payload_resp.status_code}): {error_msg}")
    
    payload_data = payload_resp.json()
    print(f"    Payload response: {json.dumps(payload_data, indent=2)}")
    next_step = payload_data.get('next_step')
    
    time.sleep(0.5)
    
    print("[13] Solving hash chain...")
    hash_proof = solve_hash_chain(challenge_data.get('hc_s', ''), 
                                  challenge_data.get('hc_i', 0))
    print(f"    Hash proof: {hash_proof}")
    
    print("[14] Sending location data...")
    timezone = 'America/New_York'
    country = 'US'
    currency = 'USD'
    
    if browser_driver:
        try:
            tz_script = """
            try {
                var tz = Intl.DateTimeFormat().resolvedOptions().timeZone;
                return tz;
            } catch(e) {
                return null;
            }
            """
            browser_tz = browser_driver.execute_script(tz_script)
            if browser_tz:
                timezone = browser_tz
                print(f"    Browser timezone: {timezone}")
                
                if 'Asia/Kolkata' in timezone or 'Asia/Calcutta' in timezone:
                    country = 'IN'
                    currency = 'INR'
                elif 'Europe/London' in timezone:
                    country = 'GB'
                    currency = 'GBP'
                else:
                    country = 'US'
                    currency = 'USD'
        except Exception as e:
            print(f"    Could not get browser timezone: {e}")
    
    print(f"    Using: country={country}, timezone={timezone}, currency={currency}")
    
    geo_endpoint = next_step if next_step and 'geo' in next_step else '/api/v1/geo_validate'
    location_resp = session.post(f"{BASE_URL}{geo_endpoint.lstrip('/')}",
                                json={
                                    'country': country,
                                    'timezone': timezone,
                                    'currency': currency,
                                    'hash_proof': hash_proof
                                })
    
    if not location_resp.ok:
        try:
            error_data = location_resp.json()
            error_msg = error_data.get('error') or error_data.get('detail') or str(error_data)
        except:
            error_msg = location_resp.text[:500]
        print(f"    Response status: {location_resp.status_code}")
        print(f"    Response body: {error_msg}")
        raise Exception(f"Location validation failed ({location_resp.status_code}): {error_msg}")
    
    location_data = location_resp.json()
    print(f"    Location response: {json.dumps(location_data, indent=2)}")
    final_token = location_data.get('final_token')
    
    print("[14] Sending completion signal...")
    session.get(f"{BASE_URL}api/v1/complete_reg")
    
    time.sleep(0.5)
    
    print("[15] Submitting registration...")
    if browser_driver:
        try:
            hash_script = f"""
            if (typeof _hash_credentials !== 'undefined') {{
                var email = {json.dumps(email)};
                var password = {json.dumps(password)};
                return _hash_credentials(email, password);
            }} else {{
                return null;
            }}
            """
            browser_hashes = browser_driver.execute_script(hash_script)
            if browser_hashes:
                cred_hashes = browser_hashes
                print(f"    Using browser _hash_credentials function")
            else:
                cred_hashes = hash_credentials(email, password)
        except Exception as e:
            print(f"    Browser hash calculation failed: {e}, using local")
            cred_hashes = hash_credentials(email, password)
    else:
        cred_hashes = hash_credentials(email, password)
    
    print(f"    Email hash: {cred_hashes['email_hash'][:16]}...")
    
    if browser_driver:
        browser_driver.quit()
    
    base_time = int(time.time() * 1000)
    mouse_data = [
        {'x': random.randint(100, 500), 'y': random.randint(100, 500), 't': base_time - (10-i)*50}
        for i in range(10)
    ]
    
    register_endpoint = location_data.get('next_step', '/api/v1/complete_registration')
    final_resp = session.post(f"{BASE_URL}{register_endpoint.lstrip('/')}",
                             json={
                                 'username': username,
                                 'email': email,
                                 'password': password,
                                 'email_hash': cred_hashes['email_hash'],
                                 'password_hash': cred_hashes['password_hash'],
                                 'credential_proof': cred_hashes['combined_hash'],
                                 'final_token': final_token,
                                 'mouse_data': mouse_data
                             })
    
    if not final_resp.ok:
        try:
            error_data = final_resp.json()
            error_msg = error_data.get('error') or error_data.get('detail') or str(error_data)
        except:
            error_msg = final_resp.text[:500]
        print(f"    Response status: {final_resp.status_code}")
        print(f"    Response body: {error_msg}")
        raise Exception(f"Registration failed ({final_resp.status_code}): {error_msg}")
    
    result = final_resp.json()
    
    print("\n" + "=" * 60)
    print("SUCCESS!")
    print("=" * 60)
    print(json.dumps(result, indent=2))
    
    if 'flag' in result:
        print("\n" + "=" * 60)
        print(f"FLAG: {result['flag']}")
        print("=" * 60)
    
    return result

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        username = sys.argv[1]
        email = sys.argv[2] if len(sys.argv) > 2 else f"{username}@example.com"
        password = sys.argv[3] if len(sys.argv) > 3 else random_string(12)
    else:
        username = "simranyadav123"
        email = "simranyadav464@gmail.com"
        password = "@Simran10"
    
    print("=" * 60)
    print("Secure Registration Portal - Automated Registration")
    print("=" * 60)
    print(f"Username: {username}")
    print(f"Email: {email}")
    print(f"Password: {'*' * len(password)}")
    print("=" * 60)
    
    try:
        result = register_user(username, email, password)
        print("\n" + "=" * 60)
        print("SUCCESS!")
        print("=" * 60)
        print(json.dumps(result, indent=2))
        if 'flag' in result:
            print(f"\nFLAG: {result['flag']}")
        if 'message' in result:
            print(f"\n{result['message']}")
    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()
