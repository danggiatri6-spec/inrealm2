package platform

import (
	"strings"
	"testing"
)

func TestEmbeddedMigrationsArePresentAndOrdered(t *testing.T) {
	entries, err := migrationFiles.ReadDir("migrations")
	if err != nil {
		t.Fatal(err)
	}
	if len(entries) == 0 {
		t.Fatal("expected at least one embedded migration")
	}
	last := ""
	seen := make(map[string]struct{})
	for _, entry := range entries {
		if entry.IsDir() || !strings.HasSuffix(entry.Name(), ".sql") {
			continue
		}
		if last != "" && entry.Name() < last {
			t.Fatalf("migrations are not ordered: %q before %q", entry.Name(), last)
		}
		last = entry.Name()
		if _, exists := seen[entry.Name()]; exists {
			t.Fatalf("duplicate migration filename %q", entry.Name())
		}
		seen[entry.Name()] = struct{}{}
		content, err := migrationFiles.ReadFile("migrations/" + entry.Name())
		if err != nil {
			t.Fatal(err)
		}
		if len(content) == 0 {
			t.Fatalf("migration %s is empty", entry.Name())
		}
	}
	if last == "" {
		t.Fatal("no SQL migrations found")
	}

	// The ledger keys migrations by their complete filenames, not numeric prefixes.
	for _, name := range []string{
		"008_device_authorization.sql",
		"008_world_scene_packages.sql",
	} {
		if _, exists := seen[name]; !exists {
			t.Errorf("expected independently tracked migration %q", name)
		}
	}
	if len(seen) < 2 {
		t.Fatalf("expected multiple migrations, got %d", len(seen))
	}
}
