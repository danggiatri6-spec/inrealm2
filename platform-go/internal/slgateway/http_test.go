package slgateway

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/danggiatri6-spec/inrealm/internal/identity"
)

func TestGatewayManagementRequiresInRealmAuthentication(t *testing.T) {
	mux:=http.NewServeMux()
	Handler{Store:Store{}}.Register(mux,identity.Authenticator{Resolver:identity.DevHeaderResolver{}})
	req:=httptest.NewRequest(http.MethodGet,"/api/v1/gateways",nil)
	rec:=httptest.NewRecorder()
	mux.ServeHTTP(rec,req)
	if rec.Code!=http.StatusUnauthorized{t.Fatalf("unauthenticated request status=%d, want 401",rec.Code)}
}

func TestGatewayManagementRejectsClientSuppliedOwner(t *testing.T) {
	mux:=http.NewServeMux()
	Handler{Store:Store{}}.Register(mux,identity.Authenticator{Resolver:identity.DevHeaderResolver{}})
	req:=httptest.NewRequest(http.MethodPost,"/api/v1/gateways",strings.NewReader(`{"label":"test","owner_user_id":"attacker"}`))
	req.Header.Set("X-InRealm-Dev-User-ID","11111111-1111-4111-8111-111111111111")
	rec:=httptest.NewRecorder()
	mux.ServeHTTP(rec,req)
	if rec.Code!=http.StatusBadRequest{t.Fatalf("unknown owner field status=%d, want 400: %s",rec.Code,rec.Body.String())}
}

func TestRegionPresenceRequiresPublicHTTPSBaseURL(t *testing.T) {
	mux:=http.NewServeMux()
	HandoffHandler{PublicBaseURL:"http://localhost:8080",Store:Store{}}.Register(mux)
	req:=httptest.NewRequest(http.MethodPost,"/api/v1/sl/region-presence",strings.NewReader(`{}`))
	rec:=httptest.NewRecorder()
	mux.ServeHTTP(rec,req)
	if rec.Code!=http.StatusServiceUnavailable{t.Fatalf("HTTP base URL status=%d, want 503",rec.Code)}
}
