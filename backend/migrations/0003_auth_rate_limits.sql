-- Shared authentication admission counters. HMAC identifiers, never raw email/IP.
CREATE TABLE IF NOT EXISTS auth_rate_limits(
 bucket_key text PRIMARY KEY,
 attempts integer NOT NULL CHECK(attempts>0),
 expires_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS auth_rate_limits_expiry_idx ON auth_rate_limits(expires_at);
