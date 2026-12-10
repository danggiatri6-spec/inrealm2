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

	"github.com/danggiatri6-spec/inrealm/internal/identity"
	"github.com/danggiatri6-spec/inrealm/internal/world"
)

type ViewerSceneHandler struct {
	Store              Store
	Packages           SceneGrantStore
	Signer             *world.SceneGrantSigner
	SceneOriginBaseURL string
	Now                func() time.Time
}

func (h ViewerSceneHandler) Register(mux *http.ServeMux, auth identity.Authenticator) {
	mux.Handle("GET /api/v1/viewer/region-scene", auth.Middleware(http.HandlerFunc(h.regionScene)))
}

func (h ViewerSceneHandler) now() time.Time {
	if h.Now != nil {
		return h.Now().UTC()
	}
	return time.Now().UTC()
}

func validSceneOriginURL(raw string) bool {
	u, err := url.Parse(strings.TrimSpace(raw))
	return err == nil && u.Scheme == "https" && u.Host != "" && u.User == nil &&
		u.RawQuery == "" && u.Fragment == ""
}

func viewerManifestURL(base, worldID, packageID, version string) string {
	return strings.TrimRight(base, "/") + "/v1/worlds/" + url.PathEscape(worldID) +
		"/packages/" + url.PathEscape(packageID) + "/" + url.PathEscape(version) + "/manifest"
}

func (h ViewerSceneHandler) regionScene(w http.ResponseWriter, r *http.Request) {
	regionName := normalizeRegionName(r.URL.Query().Get("region_name"))
	regionCorner := normalizeRegionCorner(r.URL.Query().Get("region_corner"))
	if regionName == "" || len(regionName) > 128 || regionCorner == "" || len(regionCorner) > 128 {
		writeError(w, http.StatusBadRequest, "invalid_region", "region_name and region_corner are required and must fit 128 characters")
		return
	}
	if h.Signer == nil || h.Packages == nil || !validSceneOriginURL(h.SceneOriginBaseURL) {
		writeError(w, http.StatusServiceUnavailable, "viewer_scene_unavailable", "scene grant signing and HTTPS scene origin must be configured")
		return
	}

	binding, err := h.Store.ResolveViewerBinding(r.Context(), regionName, regionCorner)
	if errors.Is(err, ErrNotFound) {
		w.Header().Set("Cache-Control", "no-store")
		w.WriteHeader(http.StatusNoContent)
		return
	}
	if errors.Is(err, ErrConflict) {
		writeError(w, http.StatusConflict, "ambiguous_region_binding", "more than one active Scene Package is bound to this exact SL region")
		return
	}
	if err != nil {
		writeError(w, http.StatusInternalServerError, "viewer_scene_lookup_failed", "could not resolve the active region Scene Package")
		return
	}

	userID := principalID(r)
	access, err := h.Packages.GetScenePackageAccess(r.Context(), userID, binding.WorldID, binding.ScenePackageID)
	if err != nil {
		if errors.Is(err, world.ErrNotFound) {
			w.Header().Set("Cache-Control", "no-store")
			w.WriteHeader(http.StatusNoContent)
			return
		}
		writeError(w, http.StatusInternalServerError, "viewer_scene_access_failed", "could not evaluate Scene Package access")
		return
	}
	if !access.Allowed {
		w.Header().Set("Cache-Control", "no-store")
		w.WriteHeader(http.StatusNoContent)
		return
	}

	info, err := h.Packages.GetScenePackageDownloadInfo(r.Context(), binding.WorldID, binding.ScenePackageID)
	if err != nil {
		if errors.Is(err, world.ErrNotFound) {
			w.Header().Set("Cache-Control", "no-store")
			w.WriteHeader(http.StatusNoContent)
			return
		}
		writeError(w, http.StatusInternalServerError, "viewer_scene_metadata_failed", "could not load immutable Scene Package metadata")
		return
	}

	now := time.Unix(h.now().Unix(), 0).UTC()
	expires := now.Add(5 * time.Minute)
	if access.ExpiresAt != nil && access.ExpiresAt.Before(expires) {
		expires = time.Unix(access.ExpiresAt.UTC().Unix(), 0).UTC()
	}
	if !expires.After(now) {
		w.Header().Set("Cache-Control", "no-store")
		w.WriteHeader(http.StatusNoContent)
		return
	}

	randomID := make([]byte, 16)
	if _, err := rand.Read(randomID); err != nil {
		writeError(w, http.StatusInternalServerError, "internal_error", "could not create Viewer scene grant")
		return
	}
	claims := world.SceneDownloadGrantClaims{
		Issuer: "inrealm", Audience: "inrealm-scene-origin", Subject: userID,
		WorldID: info.WorldID, PackageID: info.ID, SceneID: info.SceneID,
		Version: info.Version, ManifestSHA256: info.ManifestSHA256,
		Scope: "scene-package:read", TokenID: base64.RawURLEncoding.EncodeToString(randomID),
		IssuedAt: now.Unix(), ExpiresAt: expires.Unix(),
	}
	token, err := h.Signer.Sign(claims)
	if err != nil {
		writeError(w, http.StatusServiceUnavailable, "viewer_scene_unavailable", "Scene Package grant signing failed")
		return
	}
	if err := h.Packages.RecordSceneDownloadGrant(r.Context(), claims); err != nil {
		writeError(w, http.StatusServiceUnavailable, "viewer_scene_unavailable", "Scene Package grant registry is unavailable")
		return
	}

	writeJSON(w, http.StatusOK, map[string]any{
		"scene": map[string]any{
			"world_id":   info.WorldID,
			"package_id": info.ID,
			"scene_id":   info.SceneID,
			"version":    info.Version,
			"manifest": map[string]any{
				"url":    viewerManifestURL(h.SceneOriginBaseURL, info.WorldID, info.ID, info.Version),
				"sha256": info.ManifestSHA256,
			},
		},
		"download_grant": map[string]any{
			"token":      token,
			"token_type": "Bearer",
			"audience":   "inrealm-scene-origin",
			"scope":      "scene-package:read",
			"expires_at": expires,
		},
	})
}

func (s Store) ResolveViewerBinding(ctx context.Context, regionName, regionCorner string) (Binding, error) {
	regionName = normalizeRegionName(regionName)
	regionCorner = normalizeRegionCorner(regionCorner)
	if regionName == "" || regionCorner == "" {
		return Binding{}, ErrNotFound
	}
	rows, err := s.DB.QueryContext(ctx, `
		SELECT DISTINCT b.world_id::text, b.scene_package_id::text,
		       p.scene_id, p.version
		FROM sl_region_bindings b
		JOIN sl_gateway_credentials g ON g.id = b.gateway_id
		  AND g.owner_user_id = b.owner_user_id AND g.revoked_at IS NULL
		JOIN users owner ON owner.id = g.owner_user_id AND owner.status = 'active'
		JOIN worlds w ON w.id = b.world_id AND w.owner_user_id = b.owner_user_id
		  AND w.lifecycle_state = 'active'
		JOIN world_scene_packages p ON p.id = b.scene_package_id
		  AND p.world_id = b.world_id AND p.status = 'published'
		WHERE b.region_name = $1 AND b.region_corner = $2 AND b.enabled = TRUE
		ORDER BY b.world_id::text, b.scene_package_id::text
		LIMIT 2
	`, regionName, regionCorner)
	if err != nil {
		return Binding{}, err
	}
	defer rows.Close()

	var matches []Binding
	for rows.Next() {
		var item Binding
		if err := rows.Scan(&item.WorldID, &item.ScenePackageID, &item.SceneID, &item.PackageVersion); err != nil {
			return Binding{}, err
		}
		matches = append(matches, item)
	}
	if err := rows.Err(); err != nil {
		return Binding{}, err
	}
	if len(matches) == 0 {
		return Binding{}, ErrNotFound
	}
	if len(matches) > 1 {
		return Binding{}, ErrConflict
	}
	return matches[0], nil
}
