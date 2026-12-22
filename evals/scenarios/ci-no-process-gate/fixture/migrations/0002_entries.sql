CREATE TABLE entries (id bigint PRIMARY KEY, account_id bigint REFERENCES accounts (id), cents bigint NOT NULL);
