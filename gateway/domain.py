"""The same payment business flow in both configurations."""
import re
import secrets
from datetime import datetime, timezone
from .security import Rejected, luhn, mask, seal

CARDS = {'4111111111111111', '5555555555554444', '378282246310005'}
FIELDS = {'amount', 'cardNumber', 'cvv', 'expiryMonth', 'expiryYear'}


def validate(data, secured):
    if not isinstance(data, dict) or not FIELDS.issubset(data):
        raise Rejected(422, 'Missing fields')
    if type(data['amount']) is not int or data['amount'] <= 0:
        raise Rejected(422, 'Invalid amount')
    if not all(isinstance(data[k], str) for k in FIELDS - {'amount'}):
        raise Rejected(422, 'Card fields must be strings')
    if not secured:
        return
    if set(data) != FIELDS or data['amount'] > 100000000:
        raise Rejected(422, 'Unexpected fields or amount too large')
    pan, cvv = data['cardNumber'], data['cvv']
    if not re.fullmatch(r'[0-9]{13,19}', pan) or not luhn(pan):
        raise Rejected(422, 'Invalid card format')
    if not re.fullmatch(r'[0-9]{3,4}', cvv):
        raise Rejected(422, 'Invalid CVV format')
    month, year = data['expiryMonth'], data['expiryYear']
    now = datetime.now(timezone.utc)
    if (not re.fullmatch(r'[0-9]{1,2}', month) or not re.fullmatch(r'[0-9]{4}', year)
            or not 1 <= int(month) <= 12 or (int(year), int(month)) < (now.year, now.month)):
        raise Rejected(422, 'Expired or invalid expiry')


def transaction_id(value):
    if not re.fullmatch(r'[0-9a-f]{32}', value):
        raise Rejected(422, 'Invalid transaction ID')
    return value


def pay(db, actor, data, settings):
    validate(data, settings.secured)
    pan = data['cardNumber']
    if pan not in CARDS:
        raise Rejected(400, 'Mock processor declined card')
    token = 'tok_' + secrets.token_hex(16) if settings.secured else ''
    tx = dict(id=secrets.token_hex(16), merchant=actor, amount=data['amount'],
              status='approved', created=datetime.now(timezone.utc).isoformat(),
              token=token, masked_pan=mask(pan) if settings.secured else '')
    vault = seal(pan, token, settings.kek, settings.kid) if settings.secured else None
    db.add_payment(tx, vault, None if settings.secured else {'pan':pan, 'cvv':data['cvv']})
    return {'transactionId':tx['id'], **{k:tx[k] for k in ['amount','status','token','masked_pan']}}


def lookup(db, actor, identifier, settings, refund=False):
    tx = db.get_transaction(transaction_id(identifier), lock=refund)
    if not tx:
        raise Rejected(404, 'Transaction not found')
    if settings.secured and tx['merchant'] != actor:
        raise Rejected(403, 'Wrong merchant')
    if refund:
        if tx['status'] != 'approved':
            raise Rejected(409, 'Already refunded')
        db.mark_refunded(identifier); tx['status'] = 'refunded'
    if not settings.secured:
        tx.update(db.card_for(identifier))
    return tx
