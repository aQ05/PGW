"""In-memory test double for the SQL adapter, never a runtime storage option."""
from contextlib import contextmanager
from copy import deepcopy
import threading
from gateway.security import canonical,event_mac


class MemoryStore:
    def __init__(self):
        self.tx={};self.vault={};self.cards={};self.nonces=set();self.audit=[]
        self.lock=threading.RLock()

    @contextmanager
    def session(self):
        with self.lock:
            snapshot=deepcopy((self.tx,self.vault,self.cards,self.nonces,self.audit))
            try:yield self
            except Exception:
                self.tx,self.vault,self.cards,self.nonces,self.audit=snapshot;raise

    def ping(self):pass
    def consume_nonce(self,actor,nonce,timestamp):
        key=(actor,nonce)
        if key in self.nonces:return False
        self.nonces.add(key);return True
    def add_payment(self,tx,vault,card):
        self.tx[tx['id']]=dict(tx)
        if vault:self.vault[vault['token']]=dict(vault)
        if card:self.cards[tx['id']]=dict(card)
    def get_transaction(self,identifier,lock=False):return deepcopy(self.tx.get(identifier))
    def card_for(self,identifier):return dict(self.cards.get(identifier,{}))
    def list_transactions(self,merchant=None):return [dict(t) for t in reversed(list(self.tx.values())) if merchant is None or t['merchant']==merchant][:100]
    def mark_refunded(self,identifier):self.tx[identifier]['status']='refunded'
    def append_audit(self,key,event):
        seq=len(self.audit)+1;previous=self.audit[-1]['mac'] if self.audit else '0'*64
        payload=canonical({'seq':seq,**event});self.audit.append(dict(seq=seq,payload=payload,prev=previous,mac=event_mac(key,previous,payload)))
    def audit_rows(self):return deepcopy(self.audit)
