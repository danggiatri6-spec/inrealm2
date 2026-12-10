package slgateway

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
	"strings"
	"time"
)

type Handoff struct {
	Binding Binding
	OwnerID string
	AvatarID string
	ManifestSHA256 string
}

func (s Store) AllowPresence(ctx context.Context, gatewayID string) (bool,error) {
	var count int
	err:=s.DB.QueryRowContext(ctx,`
		INSERT INTO sl_gateway_rate_limits(gateway_id,window_started_at,request_count,updated_at)
		VALUES($1,now(),1,now())
		ON CONFLICT(gateway_id) DO UPDATE SET
			window_started_at=CASE
				WHEN sl_gateway_rate_limits.window_started_at <= now()-interval '1 minute' THEN now()
				ELSE sl_gateway_rate_limits.window_started_at END,
			request_count=CASE
				WHEN sl_gateway_rate_limits.window_started_at <= now()-interval '1 minute' THEN 1
				ELSE sl_gateway_rate_limits.request_count+1 END,
			updated_at=now()
		RETURNING request_count
	`,gatewayID).Scan(&count)
	if err!=nil{return false,fmt.Errorf("apply SL gateway rate limit: %w",err)}
	return count<=60,nil
}

func (s Store) IssueHandoff(ctx context.Context,gateway ResolvedGateway,b Binding,avatarID string,ttl time.Duration)(string,error) {
	raw,err:=newToken("irtkt_")
	if err!=nil{return "",err}
	if ttl<=0 || ttl>5*time.Minute{return "",ErrInvalid}
	avatarID=strings.TrimSpace(avatarID)
	if avatarID=="" || len(avatarID)>64{return "",ErrInvalid}
	result,err:=s.DB.ExecContext(ctx,`
		INSERT INTO sl_handoff_tickets(
			token_hash,gateway_token_hash,gateway_id,binding_id,owner_user_id,world_id,scene_package_id,
			scene_id,package_version,manifest_sha256,avatar_id,issued_at,expires_at
		)
		SELECT $1,$6,g.id,b.id,g.owner_user_id,w.id,p.id,p.scene_id,p.version,p.manifest_sha256,
		       $4,now(),now()+($5 * interval '1 second')
		FROM sl_gateway_credentials g
		JOIN users u ON u.id=g.owner_user_id AND u.status='active'
		JOIN sl_region_bindings b ON b.gateway_id=g.id AND b.owner_user_id=g.owner_user_id
		JOIN worlds w ON w.id=b.world_id AND w.owner_user_id=g.owner_user_id
		JOIN world_scene_packages p ON p.id=b.scene_package_id AND p.world_id=w.id
		WHERE g.id=$2 AND b.id=$3 AND b.enabled=TRUE AND g.revoked_at IS NULL
		  AND g.token_hash=$6 AND w.lifecycle_state='active' AND p.status='published'
	`,digestToken(raw),gateway.ID,b.ID,avatarID,int64(ttl.Seconds()),gateway.TokenHash)
	if err!=nil{return "",fmt.Errorf("issue SL handoff ticket: %w",err)}
	n,err:=result.RowsAffected();if err!=nil{return "",err};if n!=1{return "",ErrNotFound}
	_,err=s.DB.ExecContext(ctx,`
		INSERT INTO sl_gateway_audit_events(owner_user_id,gateway_id,binding_id,event_type,outcome,avatar_id,region_corner)
		VALUES($1,$2,$3,'handoff_issued','success',$4,$5)
	`,gateway.OwnerID,gateway.ID,b.ID,avatarID,b.RegionCorner)
	if err!=nil{return "",fmt.Errorf("audit SL handoff issuance: %w",err)}
	return raw,nil
}

// RedeemHandoff atomically consumes the ticket and rechecks every mutable
// authorization edge. A concurrent second redemption cannot succeed.
func (s Store) RedeemHandoff(ctx context.Context,raw string)(Handoff,error) {
	if len(raw)<32 || len(raw)>128{return Handoff{},ErrNotFound}
	tx,err:=s.DB.BeginTx(ctx,nil)
	if err!=nil{return Handoff{},fmt.Errorf("begin SL handoff redemption: %w",err)}
	defer tx.Rollback()
	var out Handoff
	err=tx.QueryRowContext(ctx,`
		UPDATE sl_handoff_tickets t SET redeemed_at=now()
		FROM sl_gateway_credentials g
		JOIN users u ON u.id=g.owner_user_id AND u.status='active'
		JOIN sl_region_bindings b ON b.gateway_id=g.id AND b.owner_user_id=g.owner_user_id
		JOIN worlds w ON w.id=b.world_id AND w.owner_user_id=g.owner_user_id
		JOIN world_scene_packages p ON p.id=b.scene_package_id AND p.world_id=w.id
		WHERE t.token_hash=$1 AND t.gateway_id=g.id AND t.binding_id=b.id
		  AND t.gateway_token_hash=g.token_hash
		  AND t.owner_user_id=g.owner_user_id AND t.world_id=w.id AND t.scene_package_id=p.id
		  AND t.scene_id=p.scene_id AND t.package_version=p.version
		  AND t.manifest_sha256=p.manifest_sha256
		  AND t.redeemed_at IS NULL AND t.expires_at>now()
		  AND g.revoked_at IS NULL AND b.enabled=TRUE
		  AND w.lifecycle_state='active' AND p.status='published'
		RETURNING g.owner_user_id::text,g.id::text,b.id::text,b.world_id::text,
		          p.id::text,p.scene_id,p.version,p.manifest_sha256,
		          b.region_name,b.region_corner,b.enabled,t.avatar_id
	`,digestToken(raw)).Scan(&out.OwnerID,&out.Binding.GatewayID,&out.Binding.ID,&out.Binding.WorldID,
		&out.Binding.ScenePackageID,&out.Binding.SceneID,&out.Binding.PackageVersion,&out.ManifestSHA256,
		&out.Binding.RegionName,&out.Binding.RegionCorner,&out.Binding.Enabled,&out.AvatarID)
	if errors.Is(err,sql.ErrNoRows){return Handoff{},ErrNotFound}
	if err!=nil{return Handoff{},fmt.Errorf("consume SL handoff ticket: %w",err)}
	if _,err:=tx.ExecContext(ctx,`
		INSERT INTO sl_gateway_audit_events(owner_user_id,gateway_id,binding_id,event_type,outcome,avatar_id,region_corner)
		SELECT $1,$2,$3,'handoff_redeemed','success',avatar_id,$4
		FROM sl_handoff_tickets WHERE token_hash=$5
	`,out.OwnerID,out.Binding.GatewayID,out.Binding.ID,out.Binding.RegionCorner,digestToken(raw));err!=nil{
		return Handoff{},fmt.Errorf("audit SL handoff redemption: %w",err)
	}
	if err:=tx.Commit();err!=nil{return Handoff{},fmt.Errorf("commit SL handoff redemption: %w",err)}
	return out,nil
}
