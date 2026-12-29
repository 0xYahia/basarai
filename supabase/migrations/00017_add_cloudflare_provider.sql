-- Free Cloudflare Workers AI images. Credentials live in the server environment,
-- so provider_keys never holds a 'cloudflare' row.
ALTER TYPE provider_t ADD VALUE IF NOT EXISTS 'cloudflare';

COMMENT ON COLUMN generations.provider IS 'AI provider (openai, gemini or cloudflare)';
