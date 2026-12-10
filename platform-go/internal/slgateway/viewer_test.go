package slgateway

import (
	"net/http"
	"net/http/httptest"
	"testing"

	"github.com/danggiatri6-spec/inrealm/internal/identity"
)

func TestViewerSceneRequiresInRealmAuthentication(t *testing.T) {
	mux := http.NewServeMux()
	ViewerSceneHandler{}.Register(mux, identity.Authenticator{Resolver: identity.DevHeaderResolver{}})
	req := httptest.NewRequest(http.MethodGet, "/api/v1/viewer/region-scene?region_name=Test&region_corner=%3C256%2C512%2C0%3E", nil)
	rec := httptest.NewRecorder()
	mux.ServeHTTP(rec, req)
	if rec.Code != http.StatusUnauthorized {
		t.Fatalf("unauthenticated Viewer scene request status=%d, want 401", rec.Code)
	}
}

func TestViewerSceneRejectsMissingRegionCoordinates(t *testing.T) {
	handler := ViewerSceneHandler{}
	req := httptest.NewRequest(http.MethodGet, "/api/v1/viewer/region-scene?region_name=Test", nil)
	rec := httptest.NewRecorder()
	handler.regionScene(rec, req)
	if rec.Code != http.StatusBadRequest {
		t.Fatalf("missing region corner status=%d, want 400", rec.Code)
	}
}

func TestViewerSceneRequiresConfiguredHTTPSOriginAndSigner(t *testing.T) {
	handler := ViewerSceneHandler{SceneOriginBaseURL: "http://origin.example"}
	req := httptest.NewRequest(http.MethodGet, "/api/v1/viewer/region-scene?region_name=Test&region_corner=%3C256%2C512%2C0%3E", nil)
	rec := httptest.NewRecorder()
	handler.regionScene(rec, req)
	if rec.Code != http.StatusServiceUnavailable {
		t.Fatalf("unconfigured Viewer scene service status=%d, want 503", rec.Code)
	}
}

func TestViewerManifestURLUsesImmutablePackageRoute(t *testing.T) {
	got := viewerManifestURL("https://origin.example/", "world-id", "package-id", "1.0.0")
	want := "https://origin.example/v1/worlds/world-id/packages/package-id/1.0.0/manifest"
	if got != want {
		t.Fatalf("manifest URL=%q, want %q", got, want)
	}
}

func TestValidSceneOriginURLRequiresHTTPSAndNoCredentialsOrQuery(t *testing.T) {
	for _, raw := range []string{
		"http://origin.example",
		"https://user:pass@origin.example",
		"https://origin.example?token=secret",
		"https://origin.example#fragment",
	} {
		if validSceneOriginURL(raw) {
			t.Fatalf("origin URL %q should be rejected", raw)
		}
	}
	if !validSceneOriginURL("https://origin.example") {
		t.Fatal("valid HTTPS origin URL was rejected")
	}
}
