REVOKE CREATE ON SCHEMA public FROM PUBLIC;
CREATE TABLE tx(
 id text PRIMARY KEY CHECK(length(id)=32),merchant text NOT NULL,amount bigint NOT NULL CHECK(amount>0),
 status text NOT NULL CHECK(status IN ('approved','refunded')),created timestamptz NOT NULL,
 token text NOT NULL DEFAULT '',masked_pan text NOT NULL DEFAULT ''
);
CREATE INDEX tx_merchant_created ON tx(merchant,created DESC);
