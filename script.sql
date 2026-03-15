-- =============================================================================
-- Zekiel Trading Bot — Schéma PostgreSQL
-- Compatible PostgreSQL 14+  |  Idempotent (exécutable plusieurs fois)
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Schéma et search_path
-- -----------------------------------------------------------------------------

CREATE SCHEMA IF NOT EXISTS public;
SET search_path TO public;

-- -----------------------------------------------------------------------------
-- Extensions
-- -----------------------------------------------------------------------------

CREATE EXTENSION IF NOT EXISTS "pgcrypto";  -- pour gen_random_uuid()

-- =============================================================================
-- Types ENUM (création protégée — idempotente)
-- =============================================================================

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'trading_mode') THEN
        CREATE TYPE trading_mode AS ENUM ('paper', 'live');
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'bot_status') THEN
        CREATE TYPE bot_status AS ENUM ('idle', 'active', 'stopped', 'error');
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'position_status') THEN
        CREATE TYPE position_status AS ENUM ('open', 'closed', 'cancelled');
    END IF;
END
$$;

-- =============================================================================
-- Table : users
-- =============================================================================

CREATE TABLE IF NOT EXISTS users (
    id                UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    telegram_id       BIGINT      NOT NULL UNIQUE,
    telegram_username VARCHAR(255),
    first_name        VARCHAR(255),
    last_name         VARCHAR(255),
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_users_telegram_id ON users (telegram_id);

-- =============================================================================
-- Table : user_trading_configs
-- =============================================================================

CREATE TABLE IF NOT EXISTS user_trading_configs (
    id                        UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id                   UUID         NOT NULL UNIQUE
                                           REFERENCES users(id) ON DELETE CASCADE,

    wallet_address            VARCHAR(64),
    trading_wallet_public_key VARCHAR(64),

    trade_amount              NUMERIC(18, 8),
    tp_multiplier             NUMERIC(10, 4),
    entry_market_cap          NUMERIC(20, 2),
    exit_market_cap           NUMERIC(20, 2),

    mode                      trading_mode NOT NULL DEFAULT 'paper',
    bot_status                bot_status   NOT NULL DEFAULT 'idle',
    bot_active                BOOLEAN      NOT NULL DEFAULT FALSE,

    created_at                TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at                TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    -- Contraintes métier : les valeurs sont validées uniquement quand elles sont renseignées
    CONSTRAINT chk_trade_amount_positive
        CHECK (trade_amount    IS NULL OR trade_amount    > 0),
    CONSTRAINT chk_tp_multiplier_min
        CHECK (tp_multiplier   IS NULL OR tp_multiplier   >= 1.01),
    CONSTRAINT chk_entry_market_cap_positive
        CHECK (entry_market_cap IS NULL OR entry_market_cap > 0),
    CONSTRAINT chk_exit_market_cap_positive
        CHECK (exit_market_cap  IS NULL OR exit_market_cap  > 0)
);

CREATE INDEX IF NOT EXISTS idx_user_trading_configs_user_id ON user_trading_configs (user_id);

-- =============================================================================
-- Table : paper_positions
-- =============================================================================

CREATE TABLE IF NOT EXISTS paper_positions (
    id                     UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id                UUID            NOT NULL
                                           REFERENCES users(id) ON DELETE CASCADE,

    token_address          VARCHAR(64)     NOT NULL,
    token_symbol           VARCHAR(50),

    entry_price            NUMERIC(28, 12) NOT NULL,
    exit_price             NUMERIC(28, 12),

    amount                 NUMERIC(18, 8)  NOT NULL,
    quantity               NUMERIC(28, 12),

    entry_market_cap       NUMERIC(20, 2),
    exit_market_cap        NUMERIC(20, 2),
    take_profit_multiplier NUMERIC(10, 4),

    status                 position_status NOT NULL DEFAULT 'open',

    opened_at              TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    closed_at              TIMESTAMPTZ,
    close_reason           VARCHAR(50),    -- valeurs : tp_hit, exit_mc_hit, manual_close, bot_stop, cancelled

    pnl_absolute           NUMERIC(20, 8),
    pnl_percent            NUMERIC(10, 4),

    created_at             TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    updated_at             TIMESTAMPTZ     NOT NULL DEFAULT NOW(),

    -- Contraintes métier
    CONSTRAINT chk_entry_price_positive
        CHECK (entry_price > 0),
    CONSTRAINT chk_exit_price_positive
        CHECK (exit_price IS NULL OR exit_price > 0),
    CONSTRAINT chk_amount_positive
        CHECK (amount > 0),
    CONSTRAINT chk_quantity_positive
        CHECK (quantity IS NULL OR quantity > 0),
    CONSTRAINT chk_take_profit_multiplier_min
        CHECK (take_profit_multiplier IS NULL OR take_profit_multiplier >= 1.01)
);

-- Index simple sur user_id (FK lookup, cascade delete)
CREATE INDEX IF NOT EXISTS idx_paper_positions_user_id
    ON paper_positions (user_id);

-- Index composite pour les requêtes fréquentes : user + token + statut
CREATE INDEX IF NOT EXISTS idx_paper_positions_user_token_status
    ON paper_positions (user_id, token_address, status);

-- Contrainte unique partielle : un seul OPEN par (user, token) autorisé
-- Les positions CLOSED/CANCELLED sont illimitées dans l'historique
CREATE UNIQUE INDEX IF NOT EXISTS uniq_user_token_open_position
    ON paper_positions (user_id, token_address)
    WHERE status = 'open';

-- =============================================================================
-- Table : user_reset_logs  (immuable — pas de updated_at)
-- =============================================================================

CREATE TABLE IF NOT EXISTS user_reset_logs (
    id         UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id    UUID        NOT NULL
                           REFERENCES users(id) ON DELETE CASCADE,

    reset_type VARCHAR(50),
    details    JSONB,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_user_reset_logs_user_id ON user_reset_logs (user_id);

-- =============================================================================
-- Table : user_events  (immuable — pas de updated_at)
-- =============================================================================

CREATE TABLE IF NOT EXISTS user_events (
    id         UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id    UUID        NOT NULL
                           REFERENCES users(id) ON DELETE CASCADE,

    event_type VARCHAR(100),
    payload    JSONB,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_user_events_user_id    ON user_events (user_id);
CREATE INDEX IF NOT EXISTS idx_user_events_event_type ON user_events (event_type);

-- =============================================================================
-- Fonction & triggers : updated_at automatique
-- =============================================================================

CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Trigger sur users
DROP TRIGGER IF EXISTS trg_users_updated_at ON users;
CREATE TRIGGER trg_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- Trigger sur user_trading_configs
DROP TRIGGER IF EXISTS trg_user_trading_configs_updated_at ON user_trading_configs;
CREATE TRIGGER trg_user_trading_configs_updated_at
    BEFORE UPDATE ON user_trading_configs
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- Trigger sur paper_positions
DROP TRIGGER IF EXISTS trg_paper_positions_updated_at ON paper_positions;
CREATE TRIGGER trg_paper_positions_updated_at
    BEFORE UPDATE ON paper_positions
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
