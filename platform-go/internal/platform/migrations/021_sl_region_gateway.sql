-- SL region gateway integration for the Go platform.
-- Credentials and handoff capabilities are separate from InRealm user sessions.
CREATE TABLE IF NOT EXISTS sl_gateway_credentials (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    token_hash TEXT NOT NULL UNIQUE CHECK (token_hash ~ '^[0-9a-f]{64}$'),
    label TEXT NOT NULL DEFAULT '' CHECK (length(label) <= 160),
    -- Optional external SL prim owner UUID. This is metadata, never an InRealm principal.
    sl_owner_id TEXT CHECK (sl_owner_id IS NULL OR length(sl_owner_id) <= 64),
    revoked_at TIMESTAMPTZ,
    rotated_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT sl_gateway_credentials_id_owner_unique UNIQUE (id, owner_user_id)
);
CREATE INDEX IF NOT EXISTS sl_gateway_credentials_owner_idx
    ON sl_gateway_credentials(owner_user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS sl_region_bindings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    gateway_id UUID NOT NULL REFERENCES sl_gateway_credentials(id) ON DELETE RESTRICT,
    owner_user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    world_id UUID NOT NULL REFERENCES worlds(id) ON DELETE RESTRICT,
    scene_package_id UUID NOT NULL REFERENCES world_scene_packages(id) ON DELETE RESTRICT,
    region_name TEXT NOT NULL CHECK (length(region_name) BETWEEN 1 AND 128),
    -- Canonical SL region corner string supplied by LSL (e.g. "<x, y, z>").
    region_corner TEXT NOT NULL CHECK (length(region_corner) BETWEEN 1 AND 128),
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT sl_region_binding_owner_gateway_fk
        FOREIGN KEY (gateway_id, owner_user_id)
        REFERENCES sl_gateway_credentials(id, owner_user_id)
        DEFERRABLE INITIALLY IMMEDIATE,
    CONSTRAINT sl_region_bindings_id_gateway_owner_unique
        UNIQUE (id, gateway_id, owner_user_id),
    CONSTRAINT sl_region_bindings_full_scope_unique
        UNIQUE (id, gateway_id, owner_user_id, world_id, scene_package_id)
);
-- Enforce that a binding's World owner matches the Gateway owner.
CREATE UNIQUE INDEX IF NOT EXISTS worlds_id_owner_unique
    ON worlds(id, owner_user_id);
ALTER TABLE sl_region_bindings
    ADD CONSTRAINT sl_region_binding_world_owner_fk
    FOREIGN KEY (world_id, owner_user_id)
    REFERENCES worlds(id, owner_user_id) ON DELETE RESTRICT;
-- Enforce that a binding's package belongs to its World.
CREATE UNIQUE INDEX IF NOT EXISTS world_scene_packages_id_world_unique
    ON world_scene_packages(id, world_id);
ALTER TABLE sl_region_bindings
    ADD CONSTRAINT sl_region_binding_package_world_fk
    FOREIGN KEY (scene_package_id, world_id)
    REFERENCES world_scene_packages(id, world_id) ON DELETE RESTRICT;
-- A gateway must resolve at most one enabled binding for a given region corner.
CREATE UNIQUE INDEX IF NOT EXISTS sl_region_bindings_active_region_idx
    ON sl_region_bindings(gateway_id, region_corner)
    WHERE enabled = TRUE;
CREATE INDEX IF NOT EXISTS sl_region_bindings_owner_idx
    ON sl_region_bindings(owner_user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS sl_region_bindings_package_idx
    ON sl_region_bindings(world_id, scene_package_id);

CREATE TABLE IF NOT EXISTS sl_handoff_tickets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    token_hash TEXT NOT NULL UNIQUE CHECK (token_hash ~ '^[0-9a-f]{64}
    binding_id UUID NOT NULL,
    owner_user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    world_id UUID NOT NULL REFERENCES worlds(id) ON DELETE RESTRICT,
    scene_package_id UUID NOT NULL,
    scene_id TEXT NOT NULL,
    package_version TEXT NOT NULL,
    manifest_sha256 TEXT NOT NULL CHECK (manifest_sha256 ~ '^[0-9a-f]{64}$'),
    avatar_id TEXT NOT NULL CHECK (length(avatar_id) BETWEEN 1 AND 64),
    issued_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    redeemed_at TIMESTAMPTZ,
    CHECK (expires_at > issued_at),
    CONSTRAINT sl_handoff_gateway_owner_fk
        FOREIGN KEY (gateway_id, owner_user_id)
        REFERENCES sl_gateway_credentials(id, owner_user_id) ON DELETE RESTRICT,
    CONSTRAINT sl_handoff_binding_scope_fk
        FOREIGN KEY (binding_id, gateway_id, owner_user_id, world_id, scene_package_id)
        REFERENCES sl_region_bindings(id, gateway_id, owner_user_id, world_id, scene_package_id) ON DELETE RESTRICT,
    CONSTRAINT sl_handoff_package_world_fk
        FOREIGN KEY (scene_package_id, world_id)
        REFERENCES world_scene_packages(id, world_id) ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS sl_handoff_tickets_expiry_idx
    ON sl_handoff_tickets(expires_at);
CREATE INDEX IF NOT EXISTS sl_handoff_tickets_gateway_idx
    ON sl_handoff_tickets(gateway_id, issued_at DESC);

CREATE TABLE IF NOT EXISTS sl_gateway_audit_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    owner_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    gateway_id UUID REFERENCES sl_gateway_credentials(id) ON DELETE SET NULL,
    binding_id UUID REFERENCES sl_region_bindings(id) ON DELETE SET NULL,
    event_type TEXT NOT NULL CHECK (length(event_type) BETWEEN 1 AND 64),
    outcome TEXT NOT NULL CHECK (outcome IN ('success', 'denied', 'throttled', 'failure')),
    avatar_id TEXT,
    region_corner TEXT,
    request_id TEXT,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS sl_gateway_audit_gateway_time_idx
    ON sl_gateway_audit_events(gateway_id, created_at DESC);
CREATE INDEX IF NOT EXISTS sl_gateway_audit_owner_time_idx
    ON sl_gateway_audit_events(owner_user_id, created_at DESC);
),
    gateway_token_hash TEXT NOT NULL CHECK (gateway_token_hash ~ '^[0-9a-f]{64}
    binding_id UUID NOT NULL,
    owner_user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    world_id UUID NOT NULL REFERENCES worlds(id) ON DELETE RESTRICT,
    scene_package_id UUID NOT NULL,
    scene_id TEXT NOT NULL,
    package_version TEXT NOT NULL,
    manifest_sha256 TEXT NOT NULL CHECK (manifest_sha256 ~ '^[0-9a-f]{64}$'),
    avatar_id TEXT NOT NULL CHECK (length(avatar_id) BETWEEN 1 AND 64),
    issued_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    redeemed_at TIMESTAMPTZ,
    CHECK (expires_at > issued_at),
    CONSTRAINT sl_handoff_gateway_owner_fk
        FOREIGN KEY (gateway_id, owner_user_id)
        REFERENCES sl_gateway_credentials(id, owner_user_id) ON DELETE RESTRICT,
    CONSTRAINT sl_handoff_binding_scope_fk
        FOREIGN KEY (binding_id, gateway_id, owner_user_id, world_id, scene_package_id)
        REFERENCES sl_region_bindings(id, gateway_id, owner_user_id, world_id, scene_package_id) ON DELETE RESTRICT,
    CONSTRAINT sl_handoff_package_world_fk
        FOREIGN KEY (scene_package_id, world_id)
        REFERENCES world_scene_packages(id, world_id) ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS sl_handoff_tickets_expiry_idx
    ON sl_handoff_tickets(expires_at);
CREATE INDEX IF NOT EXISTS sl_handoff_tickets_gateway_idx
    ON sl_handoff_tickets(gateway_id, issued_at DESC);

CREATE TABLE IF NOT EXISTS sl_gateway_audit_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    owner_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    gateway_id UUID REFERENCES sl_gateway_credentials(id) ON DELETE SET NULL,
    binding_id UUID REFERENCES sl_region_bindings(id) ON DELETE SET NULL,
    event_type TEXT NOT NULL CHECK (length(event_type) BETWEEN 1 AND 64),
    outcome TEXT NOT NULL CHECK (outcome IN ('success', 'denied', 'throttled', 'failure')),
    avatar_id TEXT,
    region_corner TEXT,
    request_id TEXT,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS sl_gateway_audit_gateway_time_idx
    ON sl_gateway_audit_events(gateway_id, created_at DESC);
CREATE INDEX IF NOT EXISTS sl_gateway_audit_owner_time_idx
    ON sl_gateway_audit_events(owner_user_id, created_at DESC);
),
    gateway_id UUID NOT NULL,
    binding_id UUID NOT NULL,
    owner_user_id UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    world_id UUID NOT NULL REFERENCES worlds(id) ON DELETE RESTRICT,
    scene_package_id UUID NOT NULL,
    scene_id TEXT NOT NULL,
    package_version TEXT NOT NULL,
    manifest_sha256 TEXT NOT NULL CHECK (manifest_sha256 ~ '^[0-9a-f]{64}$'),
    avatar_id TEXT NOT NULL CHECK (length(avatar_id) BETWEEN 1 AND 64),
    issued_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    redeemed_at TIMESTAMPTZ,
    CHECK (expires_at > issued_at),
    CONSTRAINT sl_handoff_gateway_owner_fk
        FOREIGN KEY (gateway_id, owner_user_id)
        REFERENCES sl_gateway_credentials(id, owner_user_id) ON DELETE RESTRICT,
    CONSTRAINT sl_handoff_binding_scope_fk
        FOREIGN KEY (binding_id, gateway_id, owner_user_id, world_id, scene_package_id)
        REFERENCES sl_region_bindings(id, gateway_id, owner_user_id, world_id, scene_package_id) ON DELETE RESTRICT,
    CONSTRAINT sl_handoff_package_world_fk
        FOREIGN KEY (scene_package_id, world_id)
        REFERENCES world_scene_packages(id, world_id) ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS sl_handoff_tickets_expiry_idx
    ON sl_handoff_tickets(expires_at);
CREATE INDEX IF NOT EXISTS sl_handoff_tickets_gateway_idx
    ON sl_handoff_tickets(gateway_id, issued_at DESC);

CREATE TABLE IF NOT EXISTS sl_gateway_audit_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    owner_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    gateway_id UUID REFERENCES sl_gateway_credentials(id) ON DELETE SET NULL,
    binding_id UUID REFERENCES sl_region_bindings(id) ON DELETE SET NULL,
    event_type TEXT NOT NULL CHECK (length(event_type) BETWEEN 1 AND 64),
    outcome TEXT NOT NULL CHECK (outcome IN ('success', 'denied', 'throttled', 'failure')),
    avatar_id TEXT,
    region_corner TEXT,
    request_id TEXT,
    details JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS sl_gateway_audit_gateway_time_idx
    ON sl_gateway_audit_events(gateway_id, created_at DESC);
CREATE INDEX IF NOT EXISTS sl_gateway_audit_owner_time_idx
    ON sl_gateway_audit_events(owner_user_id, created_at DESC);
