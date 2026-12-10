package scenedelivery

import (
	"context"
	"crypto/ed25519"
	"errors"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"
	"time"

	"github.com/danggiatri6-spec/inrealm/internal/world"
)

const (
	testWorldID = "11111111-1111-4111-8111-111111111111"
	testPackageID = "22222222-2222-4222-8222-222222222222"
)

func digest(data []byte) string {
	sum := sha256.Sum256(data)
	return hex.EncodeToString(sum[:])
}

type testGrantRegistry struct {
	active bool
	err error
}

func (r *testGrantRegistry) IsSceneDownloadGrantActive(_ context.Context, _ world.SceneDownloadGrantClaims, _ time.Time) (bool, error) {
	return r.active, r.err
}


func setupOrigin(t *testing.T) (*Handler, string, string, string) {
	t.Helper()
	publicKey, privateKey, err := ed25519.GenerateKey(rand.Reader)
	if err != nil { t.Fatal(err) }
	root := t.TempDir()
	version := "1.0.0"
	dir := filepath.Join(root, testWorldID, testPackageID, version)
	if err := os.MkdirAll(filepath.Join(dir, "scene"), 0o700); err != nil { t.Fatal(err) }
	scene := []byte("verified-glb-bytes")
	if err := os.WriteFile(filepath.Join(dir, "scene", "main.glb"), scene, 0o600); err != nil { t.Fatal(err) }
	manifest := map[string]any{
		"schema_version": 1,
		"scene_id": "forest",
		"scene_version": version,
		"scene_file": "scene/main.glb",
		"scene_sha256": digest(scene),
		"coordinate_system": "gltf_y_up",
		"spawn_x": 0.0,
		"spawn_y": 0.0,
		"spawn_z": 0.0,
		"spawn_yaw": 0.0,
		"ground_z": 0.0,
		"license": "CC0-1.0",
		"source": "test fixture",
	}
	manifestBytes, err := json.Marshal(manifest)
	if err != nil { t.Fatal(err) }
	if err := os.WriteFile(filepath.Join(dir, "scene_manifest.json"), manifestBytes, 0o600); err != nil { t.Fatal(err) }
	handler, err := NewHandlerWithRegistry(root, publicKey, &testGrantRegistry{active:true})
	if err != nil { t.Fatal(err) }
	signer, err := world.NewSceneGrantSigner(privateKey)
	if err != nil { t.Fatal(err) }
	claims := world.SceneDownloadGrantClaims{
		Issuer: "inrealm", Audience: "inrealm-scene-origin", Subject: "resident-1",
		WorldID: testWorldID, PackageID: testPackageID, SceneID: "forest", Version: version,
		ManifestSHA256: digest(manifestBytes), Scope: "scene-package:read",
		TokenID: "test-token-id", IssuedAt: time.Now().UTC().Unix(),
		ExpiresAt: time.Now().UTC().Add(4*time.Minute).Unix(),
	}
	token, err := signer.Sign(claims)
	if err != nil { t.Fatal(err) }
	return handler, token, version, dir
}

func request(t *testing.T, handler *Handler, token, target string) *httptest.ResponseRecorder {
	t.Helper()
	mux := http.NewServeMux()
	handler.Register(mux)
	req := httptest.NewRequest(http.MethodGet, target, nil)
	if token != "" { req.Header.Set("Authorization", "Bearer "+token) }
	recorder := httptest.NewRecorder()
	mux.ServeHTTP(recorder, req)
	return recorder
}

func TestOriginServesManifestAndDeclaredAsset(t *testing.T) {
	handler, token, version, _ := setupOrigin(t)
	manifest := request(t, handler, token, "/v1/worlds/"+testWorldID+"/packages/"+testPackageID+"/"+version+"/manifest")
	if manifest.Code != http.StatusOK { t.Fatalf("manifest status = %d, body=%s", manifest.Code, manifest.Body.String()) }
	if manifest.Header().Get("X-Content-Type-Options") != "nosniff" { t.Fatal("manifest response must disable MIME sniffing") }
	asset := request(t, handler, token, "/v1/worlds/"+testWorldID+"/packages/"+testPackageID+"/"+version+"/assets/scene/main.glb")
	if asset.Code != http.StatusOK || asset.Body.String() != "verified-glb-bytes" {
		t.Fatalf("asset response = %d %q", asset.Code, asset.Body.String())
	}
	if asset.Header().Get("X-Content-Type-Options") != "nosniff" { t.Fatal("asset response must disable MIME sniffing") }
}

func TestOriginRejectsMissingOrMismatchedGrant(t *testing.T) {
	handler, token, version, _ := setupOrigin(t)
	missing := request(t, handler, "", "/v1/worlds/"+testWorldID+"/packages/"+testPackageID+"/"+version+"/manifest")
	if missing.Code != http.StatusUnauthorized { t.Fatalf("missing grant status = %d", missing.Code) }
	mismatch := request(t, handler, token, "/v1/worlds/"+testWorldID+"/packages/33333333-3333-4333-8333-333333333333/"+version+"/manifest")
	if mismatch.Code != http.StatusForbidden { t.Fatalf("mismatched package status = %d", mismatch.Code) }
}

func TestOriginRejectsUndeclaredAssetAndTraversal(t *testing.T) {
	handler, token, version, _ := setupOrigin(t)
	undeclared := request(t, handler, token, "/v1/worlds/"+testWorldID+"/packages/"+testPackageID+"/"+version+"/assets/private.txt")
	if undeclared.Code != http.StatusNotFound { t.Fatalf("undeclared asset status = %d", undeclared.Code) }
	traversal := request(t, handler, token, "/v1/worlds/"+testWorldID+"/packages/"+testPackageID+"/"+version+"/assets/..%2F..%2Fsecret")
	if traversal.Code == http.StatusOK { t.Fatal("path traversal unexpectedly succeeded") }
}

func TestOriginRejectsManifestDigestMismatch(t *testing.T) {
	handler, token, version, dir := setupOrigin(t)
	if err := os.WriteFile(filepath.Join(dir, "scene_manifest.json"), []byte("{}"), 0o600); err != nil { t.Fatal(err) }
	recorder := request(t, handler, token, "/v1/worlds/"+testWorldID+"/packages/"+testPackageID+"/"+version+"/manifest")
	if recorder.Code != http.StatusNotFound { t.Fatalf("tampered manifest status = %d", recorder.Code) }
}


func TestOriginRejectsSymlinkEscape(t *testing.T) {
	if os.PathSeparator == '\\' { t.Skip("symlink behavior differs on Windows") }
	handler, token, version, dir := setupOrigin(t)
	outside := filepath.Join(t.TempDir(), "outside.glb")
	if err := os.WriteFile(outside, []byte("outside-secret"), 0o600); err != nil { t.Fatal(err) }
	target := filepath.Join(dir, "scene", "main.glb")
	if err := os.Remove(target); err != nil { t.Fatal(err) }
	if err := os.Symlink(outside, target); err != nil { t.Skipf("symlink unavailable: %v", err) }
	recorder := request(t, handler, token, "/v1/worlds/"+testWorldID+"/packages/"+testPackageID+"/"+version+"/assets/scene/main.glb")
	if recorder.Code == http.StatusOK { t.Fatal("origin served a symlink escaping the package directory") }
}


func TestOriginRejectsAssetDigestMismatch(t *testing.T) {
	handler, token, version, dir := setupOrigin(t)
	if err := os.WriteFile(filepath.Join(dir, "scene", "main.glb"), []byte("tampered-glb"), 0o600); err != nil { t.Fatal(err) }
	recorder := request(t, handler, token, "/v1/worlds/"+testWorldID+"/packages/"+testPackageID+"/"+version+"/assets/scene/main.glb")
	if recorder.Code != http.StatusUnprocessableEntity { t.Fatalf("tampered asset status = %d", recorder.Code) }
}


func TestOriginRejectsHEADRequests(t *testing.T) {
	handler, _, version, _ := setupOrigin(t)
	mux := http.NewServeMux()
	handler.Register(mux)
	req := httptest.NewRequest(http.MethodHead, "/v1/worlds/"+testWorldID+"/packages/"+testPackageID+"/"+version+"/manifest", nil)
	recorder := httptest.NewRecorder()
	mux.ServeHTTP(recorder, req)
	if recorder.Code != http.StatusMethodNotAllowed || recorder.Header().Get("Allow") != http.MethodGet {
		t.Fatalf("HEAD response = %d, Allow=%q", recorder.Code, recorder.Header().Get("Allow"))
	}
}


func TestNewHandlerRejectsSymlinkedStorageRoot(t *testing.T) {
	if os.PathSeparator == '\\' { t.Skip("symlink behavior differs on Windows") }
	publicKey, _, err := ed25519.GenerateKey(rand.Reader)
	if err != nil { t.Fatal(err) }
	realRoot := t.TempDir()
	parent := t.TempDir()
	link := filepath.Join(parent, "scene-root")
	if err := os.Symlink(realRoot, link); err != nil { t.Skipf("symlink unavailable: %v", err) }
	if _, err := NewHandler(link, publicKey); err == nil {
		t.Fatal("symlinked storage root unexpectedly accepted")
	}
}


func TestOriginRejectsRevokedGrantImmediately(t *testing.T) {
	handler, token, version, _ := setupOrigin(t)
	registry := handler.registry.(*testGrantRegistry)
	registry.active = false
	recorder := request(t, handler, token, "/v1/worlds/"+testWorldID+"/packages/"+testPackageID+"/"+version+"/manifest")
	if recorder.Code != http.StatusUnauthorized {
		t.Fatalf("revoked grant status = %d, want 401", recorder.Code)
	}
}

func TestOriginFailsClosedWhenGrantRegistryIsUnavailable(t *testing.T) {
	handler, token, version, _ := setupOrigin(t)
	registry := handler.registry.(*testGrantRegistry)
	registry.err = errors.New("database unavailable")
	recorder := request(t, handler, token, "/v1/worlds/"+testWorldID+"/packages/"+testPackageID+"/"+version+"/manifest")
	if recorder.Code != http.StatusServiceUnavailable {
		t.Fatalf("registry outage status = %d, want 503", recorder.Code)
	}
}

func TestOriginAcceptsManifestV2SpatialAndShaderSettings(t *testing.T) {
	claims := world.SceneDownloadGrantClaims{SceneID: "forest", Version: "1.0.0"}
	manifest := map[string]any{
		"schema_version":    2,
		"scene_id":          "forest",
		"scene_version":     "1.0.0",
		"scene_file":        "scene/main.glb",
		"scene_sha256":      digest([]byte("scene")),
		"coordinate_system": "gltf_y_up",
		"spawn_x":           0.0, "spawn_y": 0.0, "spawn_z": 0.0,
		"spawn_yaw": 0.0, "ground_z": 0.0,
		"license": "CC0-1.0", "source": "test fixture",
		"spatial": map[string]any{
			"coordinate_system": "sl_region_z_up",
			"region_size_m":     []float64{256, 256},
			"region_offset_m":   []float64{0, 0, 0},
			"rotation_degrees":  0.0,
			"water_height_m":    20.0,
		},
		"environment": map[string]any{
			"water":   map[string]any{"wave_amplitude_m": 0.5, "wave_speed_mps": 1.0},
			"weather": map[string]any{"wetness": 0.25, "fog_color": []float64{0.7, 0.8, 0.9}},
		},
	}
	data, err := json.Marshal(manifest)
	if err != nil {
		t.Fatal(err)
	}
	parsed, err := decodeManifest(data, claims)
	if err != nil {
		t.Fatalf("valid v2 manifest rejected: %v", err)
	}
	if parsed.SchemaVersion != 2 || parsed.Spatial == nil || parsed.Spatial.WaterHeightM == nil || *parsed.Spatial.WaterHeightM != 20 {
		t.Fatalf("v2 spatial settings not preserved: %#v", parsed.Spatial)
	}
}

func TestOriginRejectsInvalidManifestV2Wetness(t *testing.T) {
	claims := world.SceneDownloadGrantClaims{SceneID: "forest", Version: "1.0.0"}
	manifest := map[string]any{
		"schema_version": 2,
		"scene_id":       "forest", "scene_version": "1.0.0",
		"scene_file": "scene/main.glb", "scene_sha256": digest([]byte("scene")),
		"coordinate_system": "gltf_y_up",
		"spawn_x":           0.0, "spawn_y": 0.0, "spawn_z": 0.0,
		"spawn_yaw": 0.0, "ground_z": 0.0,
		"license": "CC0-1.0", "source": "test fixture",
		"spatial": map[string]any{
			"coordinate_system": "sl_region_z_up", "region_size_m": []float64{256, 256},
			"region_offset_m": []float64{0, 0, 0}, "rotation_degrees": 0.0, "water_height_m": 20.0,
		},
		"environment": map[string]any{
			"weather": map[string]any{"wetness": 1.1, "fog_color": []float64{0.7, 0.8, 0.9}},
		},
	}
	data, err := json.Marshal(manifest)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := decodeManifest(data, claims); err == nil {
		t.Fatal("invalid v2 wetness unexpectedly accepted")
	}
}

func TestOriginV2RequiresExplicitSpatialWaterHeight(t *testing.T) {
	claims := world.SceneDownloadGrantClaims{SceneID: "forest", Version: "1.0.0"}
	manifest := map[string]any{
		"schema_version": 2, "scene_id": "forest", "scene_version": "1.0.0",
		"scene_file": "scene/main.glb", "scene_sha256": digest([]byte("scene")),
		"coordinate_system": "gltf_y_up",
		"spawn_x":           0.0, "spawn_y": 0.0, "spawn_z": 0.0,
		"spawn_yaw": 0.0, "ground_z": 0.0,
		"license": "CC0-1.0", "source": "test fixture",
		"spatial": map[string]any{
			"coordinate_system": "sl_region_z_up", "region_size_m": []float64{256, 256},
			"region_offset_m": []float64{0, 0, 0}, "rotation_degrees": 0.0,
		},
	}
	data, err := json.Marshal(manifest)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := decodeManifest(data, claims); err == nil {
		t.Fatal("v2 manifest without explicit water_height_m unexpectedly accepted")
	}
}
