-- 008_model_aliases: alias old catalog rows onto a canonical model and optional effort.

ALTER TABLE models ADD COLUMN alias_of_model_id INTEGER REFERENCES models(id);
ALTER TABLE models ADD COLUMN alias_effort TEXT;
CREATE INDEX idx_models_alias_of ON models(alias_of_model_id);