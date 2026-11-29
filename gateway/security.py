"""Cryptography, replay-header validation and a single-process rate limiter."""
import hashlib
import hmac
import json
import os
import re
import threading
import time
from collections import defaultdict, deque
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class Rejected(Exception):
    def __init__(self, code, message):
        self.code, self.message = code, message


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def mask(pan):
    return '*' * (len(pan) - 4) + pan[-4:]


def luhn(pan):
    numbers = [int(c) for c in pan]
    for i in range(len(numbers) - 2, -1, -2):
        numbers[i] *= 2
        if numbers[i] > 9:
            numbers[i] -= 9
    return sum(numbers) % 10 == 0


def seal(pan, token, kek, kid):
    dek = AESGCM.generate_key(bit_length=256)
    nonce, wrapping_nonce = os.urandom(12), os.urandom(12)
    return dict(token=token, kid=kid, n=nonce.hex(),
                ct=AESGCM(dek).encrypt(nonce, pan.encode(), token.encode()).hex(),
                wn=wrapping_nonce.hex(),
                wrapped_dek=AESGCM(kek).encrypt(wrapping_nonce, dek, kid.encode()).hex())


def unseal(row, kek):
    dek = AESGCM(kek).decrypt(bytes.fromhex(row['wn']),
                             bytes.fromhex(row['wrapped_dek']), row['kid'].encode())
    return AESGCM(dek).decrypt(bytes.fromhex(row['n']), bytes.fromhex(row['ct']),
                               row['token'].encode()).decode()


def event_mac(key, previous, payload):
    return hmac.new(key, (previous + payload).encode(), hashlib.sha256).hexdigest()


def verify_chain(rows, key):
    previous, expected, count = '0' * 64, 1, 0
    for row in rows:
        wanted = event_mac(key, previous, row['payload'])
        if (row['seq'] != expected or row['prev'] != previous
                or not hmac.compare_digest(row['mac'], wanted)):
            return {'valid': False, 'tampered_at': row['seq'], 'checked': count}
        previous = row['mac']; expected += 1; count += 1
    return {'valid': True, 'count': count, 'head': previous}


def replay_headers(headers):
    value, nonce = headers.get('x-timestamp', ''), headers.get('x-nonce', '')
    if not re.fullmatch(r'[0-9]{1,12}', value) or abs(time.time() - int(value)) > 300:
        raise Rejected(400, 'Expired timestamp')
    if not re.fullmatch(r'[A-Za-z0-9_-]{16,100}', nonce):
        raise Rejected(400, 'Invalid nonce')
    return nonce, int(value)


class RateLimiter:
    """One worker only. State is intentionally local and is lost on restart."""
    def __init__(self, limit=20, window=60):
        self.limit, self.window = limit, window
        self.events = defaultdict(deque)
        self.lock = threading.Lock()

    def check(self, actor):
        now = time.monotonic()
        with self.lock:
            queue = self.events[actor]
            while queue and queue[0] <= now - self.window:
                queue.popleft()
            if len(queue) >= self.limit:
                raise Rejected(429, 'Rate limit exceeded')
            queue.append(now)
