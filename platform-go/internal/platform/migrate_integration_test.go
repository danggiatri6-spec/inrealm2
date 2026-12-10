package platform

import (
	"context"
	"os"
	"strings"
	"testing"
	"time"
)

func TestPostgresMigrations(t *testing.T) {
	dsn := os.Getenv("DATABASE_URL")
	if dsn == "" {
		t.Skip("DATABASE_URL is not set; skipping PostgreSQL integration test")
	}

	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	defer cancel()

	db, err := OpenDatabase(ctx, dsn)
	if err != nil {
		t.Fatalf("open test database: %v", err)
	}
	defer db.Close()

	const concurrentRuns = 4
	errs := make(chan error, concurrentRuns)
	for i := 0; i < concurrentRuns; i++ {
		go func() { errs <- Migrate(ctx, db) }()
	}
	for i := 0; i < concurrentRuns; i++ {
		if err := <-errs; err != nil {
			t.Fatalf("concurrent migration run %d failed: %v", i, err)
		}
	}
	if err := Migrate(ctx, db); err != nil {
		t.Fatalf("reapply migrations: %v", err)
	}

	entries, err := migrationFiles.ReadDir("migrations")
	if err != nil {
		t.Fatalf("read embedded migrations: %v", err)
	}
	expectedVersions := make([]string, 0, len(entries))
	for _, entry := range entries {
		if !entry.IsDir() && strings.HasSuffix(entry.Name(), ".sql") {
			expectedVersions = append(expectedVersions, entry.Name())
		}
	}
	for _, version := range expectedVersions {
		var exists bool
		if err := db.QueryRowContext(ctx,
			"SELECT EXISTS (SELECT 1 FROM schema_migrations WHERE version = $1)", version,
		).Scan(&exists); err != nil {
			t.Fatalf("check migration ledger entry %s: %v", version, err)
		}
		if !exists {
			t.Errorf("migration %q was not recorded", version)
		}
	}

	var appliedCount int
	if err := db.QueryRowContext(ctx, "SELECT count(*) FROM schema_migrations").Scan(&appliedCount); err != nil {
		t.Fatalf("count migration ledger entries: %v", err)
	}
	if appliedCount != len(expectedVersions) {
		t.Errorf("migration ledger has %d entries; want %d", appliedCount, len(expectedVersions))
	}

	for _, table := range []string{
		"users", "worlds", "world_memberships", "authorization_grants",
		"device_authorizations", "device_authorization_attempt_limits",
		"world_scene_packages", "sl_gateway_credentials", "sl_region_bindings",
		"sl_handoff_tickets", "sl_gateway_audit_events", "sl_gateway_rate_limits", "schema_migrations",
	} {
		var exists bool
		err := db.QueryRowContext(ctx,
			"SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = current_schema() AND table_name = $1)",
			table,
		).Scan(&exists)
		if err != nil {
			t.Fatalf("check table %s: %v", table, err)
		}
		if !exists {
			t.Errorf("expected table %q to exist after migration", table)
		}
	}

	for _, constraint := range []string{
		"sl_region_binding_owner_gateway_fk",
		"sl_region_binding_world_owner_fk",
		"sl_region_binding_package_world_fk",
		"sl_region_bindings_full_scope_unique",
		"sl_handoff_gateway_owner_fk",
		"sl_handoff_binding_scope_fk",
		"sl_handoff_package_world_fk",
	} {
		var exists bool
		if err := db.QueryRowContext(ctx,
			"SELECT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = $1)",
			constraint,
		).Scan(&exists); err != nil {
			t.Fatalf("check constraint %s: %v", constraint, err)
		}
		if !exists {
			t.Errorf("expected constraint %q to exist after migration", constraint)
		}
	}
	for _, index := range []string{
		"sl_region_bindings_active_region_idx",
		"worlds_id_owner_unique",
		"world_scene_packages_id_world_unique",
	} {
		var exists bool
		if err := db.QueryRowContext(ctx,
			"SELECT EXISTS (SELECT 1 FROM pg_indexes WHERE schemaname = current_schema() AND indexname = $1)",
			index,
		).Scan(&exists); err != nil {
			t.Fatalf("check index %s: %v", index, err)
		}
		if !exists {
			t.Errorf("expected index %q to exist after migration", index)
		}
	}
}
