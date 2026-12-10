package slgateway

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"database/sql"
	"encoding/base64"
	"encoding/hex"
	"errors"
	"fmt"
	"strings"
	"time"
)

var (
	ErrNotFound = errors.New("SL gateway resource not found")
	ErrForbidden = errors.New("SL gateway operation forbidden")
	ErrConflict = errors.New("SL gateway region binding conflict")
	ErrInvalid = errors.New("invalid SL gateway input")
	ErrUnauthenticated = errors.New("invalid SL gateway token")
)

type Gateway struct {
	ID string `json:"id"`
	Label string `json:"label"`
	SLOwnerID string `json:"sl_owner_id,omitempty"`
	Revoked bool `json:"revoked"`
	CreatedAt time.Time `json:"created_at"`
}

type GatewayCreated struct {
	Gateway
	Token string `json:"token"`
}

type Binding struct {
	ID string `json:"id"`
	GatewayID string `json:"gateway_id"`
	WorldID string `json:"world_id"`
	ScenePackageID string `json:"scene_package_id"`
	SceneID string `json:"scene_id"`
	PackageVersion string `json:"package_version"`
	RegionName string `json:"region_name"`
	RegionCorner string `json:"region_corner"`
	Enabled bool `json:"enabled"`
}

type Store struct { DB *sql.DB }

func newToken(prefix string) (string, error) {
	buf := make([]byte, 32)
	if _, err := rand.Read(buf); err != nil { return "", fmt.Errorf("generate gateway token: %w", err) }
	return prefix + base64.RawURLEncoding.EncodeToString(buf), nil
}

func digestToken(raw string) string {
	sum := sha256.Sum256([]byte(raw))
	return hex.EncodeToString(sum[:])
}

func normalizeRegionName(s string) string { return strings.ToLower(strings.Join(strings.Fields(strings.TrimSpace(s)), " ")) }
func normalizeRegionCorner(s string) string { return strings.Join(strings.Fields(strings.TrimSpace(s)), "") }

func (s Store) CreateGateway(ctx context.Context, ownerID, label, slOwnerID string) (GatewayCreated, error) {
	label, slOwnerID = strings.TrimSpace(label), strings.TrimSpace(slOwnerID)
	if len(label) > 160 || len(slOwnerID) > 64 || (slOwnerID != "" && !uuidPattern.MatchString(slOwnerID)) { return GatewayCreated{}, ErrInvalid }
	raw, err := newToken("irgw_")
	if err != nil { return GatewayCreated{}, err }
	var out GatewayCreated
	err = s.DB.QueryRowContext(ctx, `
		INSERT INTO sl_gateway_credentials(owner_user_id, token_hash, label, sl_owner_id)
		SELECT id, $2, $3, NULLIF($4, '') FROM users
		WHERE id = $1 AND status = 'active'
		RETURNING id::text, label, COALESCE(sl_owner_id,''), revoked_at IS NOT NULL, created_at
	`, ownerID, digestToken(raw), label, slOwnerID).Scan(&out.ID, &out.Label, &out.SLOwnerID, &out.Revoked, &out.CreatedAt)
	if errors.Is(err, sql.ErrNoRows) { return GatewayCreated{}, ErrForbidden }
	if err != nil { return GatewayCreated{}, fmt.Errorf("create SL gateway: %w", err) }
	out.Token = raw
	return out, nil
}

func (s Store) ListGateways(ctx context.Context, ownerID string) ([]Gateway, error) {
	rows, err := s.DB.QueryContext(ctx, `
		SELECT id::text, label, COALESCE(sl_owner_id,''), revoked_at IS NOT NULL, created_at
		FROM sl_gateway_credentials WHERE owner_user_id=$1 ORDER BY created_at DESC
	`, ownerID)
	if err != nil { return nil, fmt.Errorf("list SL gateways: %w", err) }
	defer rows.Close()
	items := make([]Gateway, 0)
	for rows.Next() {
		var item Gateway
		if err := rows.Scan(&item.ID,&item.Label,&item.SLOwnerID,&item.Revoked,&item.CreatedAt); err != nil { return nil, err }
		items = append(items,item)
	}
	return items, rows.Err()
}

func (s Store) RotateGateway(ctx context.Context, ownerID, gatewayID string) (GatewayCreated, error) {
	raw, err := newToken("irgw_")
	if err != nil { return GatewayCreated{}, err }
	var out GatewayCreated
	err = s.DB.QueryRowContext(ctx, `
		UPDATE sl_gateway_credentials
		SET token_hash=$3, revoked_at=NULL, rotated_at=now()
		WHERE id=$1 AND owner_user_id=$2
		RETURNING id::text,label,COALESCE(sl_owner_id,''),revoked_at IS NOT NULL,created_at
	`, gatewayID, ownerID, digestToken(raw)).Scan(&out.ID,&out.Label,&out.SLOwnerID,&out.Revoked,&out.CreatedAt)
	if errors.Is(err,sql.ErrNoRows) { return GatewayCreated{},ErrNotFound }
	if err != nil { return GatewayCreated{},fmt.Errorf("rotate SL gateway: %w",err) }
	out.Token=raw
	return out,nil
}

func (s Store) RevokeGateway(ctx context.Context, ownerID, gatewayID string) error {
	result,err:=s.DB.ExecContext(ctx,`UPDATE sl_gateway_credentials SET revoked_at=COALESCE(revoked_at,now()) WHERE id=$1 AND owner_user_id=$2`,gatewayID,ownerID)
	if err!=nil{return fmt.Errorf("revoke SL gateway: %w",err)}
	n,err:=result.RowsAffected();if err!=nil{return err};if n==0{return ErrNotFound}
	return nil
}

func (s Store) CreateBinding(ctx context.Context, ownerID string, in Binding) (Binding,error) {
	in.RegionName=normalizeRegionName(in.RegionName)
	in.RegionCorner=normalizeRegionCorner(in.RegionCorner)
	if in.RegionName=="" || len(in.RegionName)>128 || in.RegionCorner=="" || len(in.RegionCorner)>128 { return Binding{},ErrInvalid }
	var out Binding
	err:=s.DB.QueryRowContext(ctx,`
		INSERT INTO sl_region_bindings(gateway_id,owner_user_id,world_id,scene_package_id,region_name,region_corner,enabled)
		SELECT g.id,g.owner_user_id,w.id,p.id,$5,$6,$7
		FROM sl_gateway_credentials g
		JOIN worlds w ON w.id=$3 AND w.owner_user_id=g.owner_user_id AND w.lifecycle_state='active'
		JOIN world_scene_packages p ON p.id=$4 AND p.world_id=w.id AND p.status='published'
		WHERE g.id=$1 AND g.owner_user_id=$2 AND g.revoked_at IS NULL
		RETURNING id::text,gateway_id::text,world_id::text,scene_package_id::text,region_name,region_corner,enabled
	`,in.GatewayID,ownerID,in.WorldID,in.ScenePackageID,in.RegionName,in.RegionCorner,in.Enabled).Scan(
		&out.ID,&out.GatewayID,&out.WorldID,&out.ScenePackageID,&out.RegionName,&out.RegionCorner,&out.Enabled)
	if errors.Is(err,sql.ErrNoRows){return Binding{},ErrNotFound}
	if err!=nil {
		if strings.Contains(err.Error(),"23505"){return Binding{},ErrConflict}
		return Binding{},fmt.Errorf("create SL region binding: %w",err)
	}
	err=s.DB.QueryRowContext(ctx,`SELECT scene_id,version FROM world_scene_packages WHERE id=$1`,out.ScenePackageID).Scan(&out.SceneID,&out.PackageVersion)
	if err!=nil{return Binding{},fmt.Errorf("read bound package identity: %w",err)}
	return out,nil
}

func (s Store) ListBindings(ctx context.Context, ownerID string) ([]Binding,error) {
	rows,err:=s.DB.QueryContext(ctx,`
		SELECT b.id::text,b.gateway_id::text,b.world_id::text,b.scene_package_id::text,
		       p.scene_id,p.version,b.region_name,b.region_corner,b.enabled
		FROM sl_region_bindings b
		JOIN world_scene_packages p ON p.id=b.scene_package_id
		WHERE b.owner_user_id=$1 ORDER BY b.created_at DESC
	`,ownerID)
	if err!=nil{return nil,fmt.Errorf("list SL region bindings: %w",err)}
	defer rows.Close()
	items:=make([]Binding,0)
	for rows.Next(){var b Binding;if err:=rows.Scan(&b.ID,&b.GatewayID,&b.WorldID,&b.ScenePackageID,&b.SceneID,&b.PackageVersion,&b.RegionName,&b.RegionCorner,&b.Enabled);err!=nil{return nil,err};items=append(items,b)}
	return items,rows.Err()
}

func (s Store) SetBindingEnabled(ctx context.Context, ownerID,bindingID string,enabled bool) error {
	_,err:=s.DB.ExecContext(ctx,`UPDATE sl_region_bindings SET enabled=$3,updated_at=now() WHERE id=$1 AND owner_user_id=$2`,bindingID,ownerID,enabled)
	if err!=nil { if strings.Contains(err.Error(),"23505"){return ErrConflict};return fmt.Errorf("update SL region binding: %w",err)}
	var exists bool
	if err:=s.DB.QueryRowContext(ctx,`SELECT EXISTS(SELECT 1 FROM sl_region_bindings WHERE id=$1 AND owner_user_id=$2)`,bindingID,ownerID).Scan(&exists);err!=nil{return err}
	if !exists{return ErrNotFound}
	return nil
}

type PresenceRequest struct {
	RegionName string `json:"region_name"`
	RegionCorner string `json:"region_corner"`
	GatewayOwnerID string `json:"gateway_owner_id"`
	AvatarID string `json:"avatar_id"`
}

type PresenceResult struct {
	AvatarID string `json:"avatar_id"`
	URL string `json:"url"`
}

type ResolvedGateway struct { ID, OwnerID, SLOwnerID, TokenHash string }

func (s Store) ResolveGatewayToken(ctx context.Context, raw string) (ResolvedGateway,error) {
	if len(raw)<32 || len(raw)>128{return ResolvedGateway{},ErrUnauthenticated}
	var g ResolvedGateway
	err:=s.DB.QueryRowContext(ctx,`
		SELECT g.id::text,g.owner_user_id::text,COALESCE(g.sl_owner_id,''),g.token_hash
		FROM sl_gateway_credentials g
		JOIN users u ON u.id=g.owner_user_id AND u.status='active'
		WHERE g.token_hash=$1 AND g.revoked_at IS NULL
	`,digestToken(raw)).Scan(&g.ID,&g.OwnerID,&g.SLOwnerID,&g.TokenHash)
	if errors.Is(err,sql.ErrNoRows){return ResolvedGateway{},ErrUnauthenticated}
	if err!=nil{return ResolvedGateway{},fmt.Errorf("resolve SL gateway token: %w",err)}
	return g,nil
}

func (s Store) ResolvePresenceBinding(ctx context.Context, gateway ResolvedGateway, req PresenceRequest) (Binding,error) {
	var b Binding
	regionName,corner:=normalizeRegionName(req.RegionName),normalizeRegionCorner(req.RegionCorner)
	if regionName=="" || corner=="" {return Binding{},ErrNotFound}
	if gateway.SLOwnerID!="" && !strings.EqualFold(gateway.SLOwnerID,strings.TrimSpace(req.GatewayOwnerID)){return Binding{},ErrUnauthenticated}
	err:=s.DB.QueryRowContext(ctx,`
		SELECT b.id::text,b.gateway_id::text,b.world_id::text,b.scene_package_id::text,
		       p.scene_id,p.version,b.region_name,b.region_corner,b.enabled
		FROM sl_region_bindings b
		JOIN sl_gateway_credentials g ON g.id=b.gateway_id AND g.owner_user_id=b.owner_user_id
		JOIN worlds w ON w.id=b.world_id AND w.owner_user_id=b.owner_user_id
		JOIN world_scene_packages p ON p.id=b.scene_package_id AND p.world_id=b.world_id
		WHERE b.gateway_id=$1 AND b.region_name=$2 AND b.region_corner=$3
		  AND b.enabled=TRUE AND g.revoked_at IS NULL AND w.lifecycle_state='active' AND p.status='published'
	`,gateway.ID,regionName,corner).Scan(&b.ID,&b.GatewayID,&b.WorldID,&b.ScenePackageID,&b.SceneID,&b.PackageVersion,&b.RegionName,&b.RegionCorner,&b.Enabled)
	if errors.Is(err,sql.ErrNoRows){return Binding{},ErrNotFound}
	if err!=nil{return Binding{},fmt.Errorf("resolve SL region binding: %w",err)}
	return b,nil
}
