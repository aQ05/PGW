-- Run these SELECT statements in pgAdmin. Use public test cards only.
SELECT current_database(),current_user;
SELECT id,merchant,amount,status,created,token,masked_pan FROM tx ORDER BY created DESC LIMIT 30;
-- Baseline database only:
-- SELECT id,pan,cvv FROM cards;
-- Secured database only:
-- SELECT token,kid,n,ct,wn,wrapped_dek FROM vault;
-- SELECT merchant,nonce,ts FROM nonces ORDER BY ts DESC LIMIT 20;
-- SELECT seq,payload,prev,mac FROM audit ORDER BY seq;
