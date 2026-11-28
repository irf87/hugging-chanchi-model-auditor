-- 007_audit_seat_count: store how many seats an audit uses.
-- Existing rows keep three, the count every audit had before this column.
-- New audits set the column from `chanchi audit open --seats` (default 1).

ALTER TABLE audits ADD COLUMN seats INTEGER NOT NULL DEFAULT 3;
