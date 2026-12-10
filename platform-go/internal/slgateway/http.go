package slgateway

import (
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"regexp"
	"strings"

	"github.com/danggiatri6-spec/inrealm/internal/identity"
)

var uuidPattern = regexp.MustCompile(`(?i)^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$`)

type Handler struct { Store Store }

func (h Handler) Register(mux *http.ServeMux, auth identity.Authenticator) {
	mux.Handle("POST /api/v1/gateways", auth.Middleware(http.HandlerFunc(h.createGateway)))
	mux.Handle("GET /api/v1/gateways", auth.Middleware(http.HandlerFunc(h.listGateways)))
	mux.Handle("POST /api/v1/gateways/{gatewayID}/rotate", auth.Middleware(http.HandlerFunc(h.rotateGateway)))
	mux.Handle("POST /api/v1/gateways/{gatewayID}/revoke", auth.Middleware(http.HandlerFunc(h.revokeGateway)))
	mux.Handle("POST /api/v1/bindings", auth.Middleware(http.HandlerFunc(h.createBinding)))
	mux.Handle("GET /api/v1/bindings", auth.Middleware(http.HandlerFunc(h.listBindings)))
	mux.Handle("PATCH /api/v1/bindings/{bindingID}", auth.Middleware(http.HandlerFunc(h.updateBinding)))
}

func decodeBody(w http.ResponseWriter, r *http.Request, dst any) error {
	r.Body = http.MaxBytesReader(w, r.Body, 16*1024)
	decoder := json.NewDecoder(r.Body)
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(dst); err != nil { return err }
	if err := decoder.Decode(&struct{}{}); !errors.Is(err, io.EOF) {
		if err == nil { return errors.New("request body must contain one JSON value") }
		return err
	}
	return nil
}

func writeJSON(w http.ResponseWriter, status int, value any) {
	w.Header().Set("Content-Type","application/json")
	w.Header().Set("Cache-Control","no-store")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(value)
}

func writeError(w http.ResponseWriter,status int,code,message string) {
	writeJSON(w,status,map[string]string{"error":code,"message":message})
}

func principalID(r *http.Request) string {
	p,_:=identity.FromContext(r.Context())
	return p.UserID
}

func mapStoreError(w http.ResponseWriter,err error) {
	switch {
	case errors.Is(err,ErrNotFound): writeError(w,http.StatusNotFound,"not_found","gateway, binding, World or published Scene Package not found")
	case errors.Is(err,ErrForbidden): writeError(w,http.StatusForbidden,"forbidden","operation is not permitted")
	case errors.Is(err,ErrConflict): writeError(w,http.StatusConflict,"region_binding_conflict","an enabled binding already exists for this gateway region")
	case errors.Is(err,ErrInvalid): writeError(w,http.StatusBadRequest,"invalid_input","gateway or region binding input is invalid")
	default: writeError(w,http.StatusInternalServerError,"internal_error","could not complete SL gateway operation")
	}
}

func (h Handler) createGateway(w http.ResponseWriter,r *http.Request) {
	var in struct { Label string `json:"label"`; SLOwnerID string `json:"sl_owner_id"` }
	if err:=decodeBody(w,r,&in);err!=nil{writeError(w,400,"invalid_json","request body is invalid");return}
	out,err:=h.Store.CreateGateway(r.Context(),principalID(r),in.Label,in.SLOwnerID)
	if err!=nil{mapStoreError(w,err);return}
	writeJSON(w,http.StatusCreated,out)
}

func (h Handler) listGateways(w http.ResponseWriter,r *http.Request) {
	items,err:=h.Store.ListGateways(r.Context(),principalID(r))
	if err!=nil{mapStoreError(w,err);return}
	writeJSON(w,http.StatusOK,map[string]any{"items":items})
}

func (h Handler) rotateGateway(w http.ResponseWriter,r *http.Request) {
	id:=r.PathValue("gatewayID")
	if !uuidPattern.MatchString(id){writeError(w,400,"invalid_gateway_id","gatewayID must be a UUID");return}
	out,err:=h.Store.RotateGateway(r.Context(),principalID(r),id)
	if err!=nil{mapStoreError(w,err);return}
	writeJSON(w,http.StatusOK,out)
}

func (h Handler) revokeGateway(w http.ResponseWriter,r *http.Request) {
	id:=r.PathValue("gatewayID")
	if !uuidPattern.MatchString(id){writeError(w,400,"invalid_gateway_id","gatewayID must be a UUID");return}
	if err:=h.Store.RevokeGateway(r.Context(),principalID(r),id);err!=nil{mapStoreError(w,err);return}
	w.WriteHeader(http.StatusNoContent)
}

func (h Handler) createBinding(w http.ResponseWriter,r *http.Request) {
	var in struct {
		GatewayID string `json:"gateway_id"`
		WorldID string `json:"world_id"`
		ScenePackageID string `json:"scene_package_id"`
		RegionName string `json:"region_name"`
		RegionCorner string `json:"region_corner"`
		Enabled *bool `json:"enabled"`
	}
	if err:=decodeBody(w,r,&in);err!=nil{writeError(w,400,"invalid_json","request body is invalid");return}
	if !uuidPattern.MatchString(in.GatewayID)||!uuidPattern.MatchString(in.WorldID)||!uuidPattern.MatchString(in.ScenePackageID) {
		writeError(w,400,"invalid_id","gateway_id, world_id and scene_package_id must be UUIDs");return
	}
	if strings.TrimSpace(in.RegionName)==""||strings.TrimSpace(in.RegionCorner)=="" {
		writeError(w,400,"invalid_region","region_name and region_corner are required");return
	}
	enabled:=true
	if in.Enabled!=nil{enabled=*in.Enabled}
	out,err:=h.Store.CreateBinding(r.Context(),principalID(r),Binding{
		GatewayID:in.GatewayID,WorldID:in.WorldID,ScenePackageID:in.ScenePackageID,
		RegionName:in.RegionName,RegionCorner:in.RegionCorner,Enabled:enabled,
	})
	if err!=nil{mapStoreError(w,err);return}
	writeJSON(w,http.StatusCreated,out)
}

func (h Handler) listBindings(w http.ResponseWriter,r *http.Request) {
	items,err:=h.Store.ListBindings(r.Context(),principalID(r))
	if err!=nil{mapStoreError(w,err);return}
	writeJSON(w,http.StatusOK,map[string]any{"items":items})
}

func (h Handler) updateBinding(w http.ResponseWriter,r *http.Request) {
	id:=r.PathValue("bindingID")
	if !uuidPattern.MatchString(id){writeError(w,400,"invalid_binding_id","bindingID must be a UUID");return}
	var in struct { Enabled *bool `json:"enabled"` }
	if err:=decodeBody(w,r,&in);err!=nil{writeError(w,400,"invalid_json","request body is invalid");return}
	if in.Enabled==nil{writeError(w,400,"missing_enabled","enabled is required");return}
	if err:=h.Store.SetBindingEnabled(r.Context(),principalID(r),id,*in.Enabled);err!=nil{mapStoreError(w,err);return}
	w.WriteHeader(http.StatusNoContent)
}
