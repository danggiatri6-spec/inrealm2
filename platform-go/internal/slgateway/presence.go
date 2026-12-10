package slgateway

import (
	"context"
	"crypto/rand"
	"encoding/base64"
	"errors"
	"net/http"
	"net/url"
	"strings"
	"time"

	"github.com/danggiatri6-spec/inrealm/internal/world"
)

type SceneGrantStore interface {
	GetScenePackageDownloadInfo(ctx context.Context, worldID, packageID string) (world.ScenePackageDownloadInfo, error)
	GetScenePackageAccess(ctx context.Context, userID, worldID, packageID string) (world.ScenePackageAccess, error)
	RecordSceneDownloadGrant(ctx context.Context, claims world.SceneDownloadGrantClaims) error
}

type HandoffHandler struct {
	Store Store
	Packages SceneGrantStore
	Signer *world.SceneGrantSigner
	PublicBaseURL string
	Now func() time.Time
}

func (h HandoffHandler) Register(mux *http.ServeMux) {
	mux.HandleFunc("POST /api/v1/sl/region-presence", h.regionPresence)
	mux.HandleFunc("GET /api/v1/preview/{ticket}", h.previewBootstrap)
}

func (h HandoffHandler) now() time.Time {
	if h.Now!=nil{return h.Now().UTC()}
	return time.Now().UTC()
}

func validPublicPreviewURL(base string) bool {
	u,err:=url.Parse(strings.TrimSpace(base))
	return err==nil && u.Scheme=="https" && u.Host!="" && u.User==nil && u.RawQuery=="" && u.Fragment==""
}

func (h HandoffHandler) regionPresence(w http.ResponseWriter,r *http.Request) {
	if !validPublicPreviewURL(h.PublicBaseURL) {
		writeError(w,http.StatusServiceUnavailable,"gateway_unavailable","public HTTPS preview URL is not configured")
		return
	}
	rawToken:=strings.TrimSpace(r.Header.Get("X-InRealm-Gateway"))
	gateway,err:=h.Store.ResolveGatewayToken(r.Context(),rawToken)
	if err!=nil {
		writeError(w,http.StatusUnauthorized,"invalid_gateway","gateway credential is invalid or revoked")
		return
	}
	allowed,err:=h.Store.AllowPresence(r.Context(),gateway.ID)
	if err!=nil {
		writeError(w,http.StatusServiceUnavailable,"rate_limit_unavailable","gateway rate limit could not be checked")
		return
	}
	if !allowed {
		writeError(w,http.StatusTooManyRequests,"rate_limited","gateway presence request limit exceeded")
		return
	}
	var req PresenceRequest
	if err:=decodeBody(w,r,&req);err!=nil {
		writeError(w,http.StatusBadRequest,"invalid_json","request body is invalid")
		return
	}
	if !uuidPattern.MatchString(strings.TrimSpace(req.AvatarID)) {
		writeError(w,http.StatusBadRequest,"invalid_avatar_id","avatar_id must be an SL UUID")
		return
	}
	binding,err:=h.Store.ResolvePresenceBinding(r.Context(),gateway,req)
	if err!=nil {
		if errors.Is(err,ErrUnauthenticated) {
			writeError(w,http.StatusUnauthorized,"gateway_owner_mismatch","configured SL prim owner does not match request")
		} else {
			writeError(w,http.StatusNotFound,"region_not_bound","no active published Scene Package is bound to this exact SL region")
		}
		return
	}
	ticket,err:=h.Store.IssueHandoff(r.Context(),gateway,binding,req.AvatarID,2*time.Minute)
	if err!=nil {
		mapStoreError(w,err)
		return
	}
	previewURL:=strings.TrimRight(h.PublicBaseURL,"/")+"/preview/"+ticket
	writeJSON(w,http.StatusOK,PresenceResult{AvatarID:req.AvatarID,URL:previewURL})
}

func (h HandoffHandler) previewBootstrap(w http.ResponseWriter,r *http.Request) {
	if h.Signer==nil || h.Packages==nil {
		writeError(w,http.StatusServiceUnavailable,"preview_unavailable","scene package download grants are not configured")
		return
	}
	raw:=r.PathValue("ticket")
	handoff,err:=h.Store.RedeemHandoff(r.Context(),raw)
	if err!=nil {
		writeError(w,http.StatusNotFound,"invalid_ticket","preview ticket is invalid, expired, revoked or already redeemed")
		return
	}
	access,err:=h.Packages.GetScenePackageAccess(r.Context(),handoff.OwnerID,handoff.Binding.WorldID,handoff.Binding.ScenePackageID)
	if err!=nil || !access.Allowed {
		writeError(w,http.StatusForbidden,"scene_access_denied","gateway owner no longer has access to this Scene Package")
		return
	}
	info,err:=h.Packages.GetScenePackageDownloadInfo(r.Context(),handoff.Binding.WorldID,handoff.Binding.ScenePackageID)
	if err!=nil || info.ManifestSHA256!=handoff.ManifestSHA256 {
		writeError(w,http.StatusNotFound,"scene_package_unavailable","bound Scene Package is no longer available")
		return
	}
	now:=time.Unix(h.now().Unix(),0).UTC()
	expires:=now.Add(5*time.Minute)
	if access.ExpiresAt!=nil && access.ExpiresAt.Before(expires) {
		expires=time.Unix(access.ExpiresAt.UTC().Unix(),0).UTC()
	}
	if !expires.After(now) {
		writeError(w,http.StatusForbidden,"scene_access_denied","Scene Package access has expired")
		return
	}
	randomID:=make([]byte,16)
	if _,err:=rand.Read(randomID);err!=nil {
		writeError(w,http.StatusInternalServerError,"internal_error","could not create package access grant")
		return
	}
	claims:=world.SceneDownloadGrantClaims{
		Issuer:"inrealm",Audience:"inrealm-scene-origin",Subject:handoff.OwnerID,
		WorldID:handoff.Binding.WorldID,PackageID:handoff.Binding.ScenePackageID,
		SceneID:info.SceneID,Version:info.Version,ManifestSHA256:info.ManifestSHA256,
		Scope:"scene-package:read",TokenID:base64.RawURLEncoding.EncodeToString(randomID),
		IssuedAt:now.Unix(),ExpiresAt:expires.Unix(),
	}
	token,err:=h.Signer.Sign(claims)
	if err!=nil {
		writeError(w,http.StatusServiceUnavailable,"preview_unavailable","scene package grant signing failed")
		return
	}
	if err:=h.Packages.RecordSceneDownloadGrant(r.Context(),claims);err!=nil {
		writeError(w,http.StatusServiceUnavailable,"preview_unavailable","scene package grant registry is unavailable")
		return
	}
	writeJSON(w,http.StatusOK,map[string]any{
		"avatar_id":handoff.AvatarID,
		"scene_id":info.SceneID,
		"package_id":info.ID,
		"world_id":info.WorldID,
		"version":info.Version,
		"manifest_sha256":info.ManifestSHA256,
		"download_grant":map[string]any{
			"token":token,"token_type":"Bearer","audience":"inrealm-scene-origin",
			"scope":"scene-package:read","expires_at":expires,
		},
	})
}
