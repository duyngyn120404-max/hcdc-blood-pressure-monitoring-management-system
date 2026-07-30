-- v4: Scope ingestion_state to conversation_id instead of user_id.
--
-- Previously one row per user meant state leaked across conversations.
-- Now one row per conversation — state resets naturally when user starts a new chat.

-- 1. Add conversation_id column (nullable first to avoid breaking existing rows)
ALTER TABLE ingestion_state
    ADD COLUMN IF NOT EXISTS conversation_id uuid REFERENCES conversations(id) ON DELETE CASCADE;

-- 2. Drop old unique constraint on user_id alone
ALTER TABLE ingestion_state DROP CONSTRAINT IF EXISTS ingestion_state_pkey;
ALTER TABLE ingestion_state DROP CONSTRAINT IF EXISTS ingestion_state_user_id_key;

-- 3. Delete orphaned rows that have no conversation (legacy rows)
DELETE FROM ingestion_state WHERE conversation_id IS NULL;

-- 4. Make conversation_id NOT NULL now that orphans are gone
ALTER TABLE ingestion_state ALTER COLUMN conversation_id SET NOT NULL;

-- 5. New primary key on conversation_id (one state per conversation)
ALTER TABLE ingestion_state ADD PRIMARY KEY (conversation_id);

-- 6. user_id no longer drives uniqueness — make it optional
ALTER TABLE ingestion_state ALTER COLUMN user_id DROP NOT NULL;
