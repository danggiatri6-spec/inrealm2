package slgateway

import (
	"context"
	"errors"
	"fmt"
	"os"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"github.com/danggiatri6-spec/inrealm/internal/platform"
)

func TestPostgresGatewayBindingRateLimitAndSingleUseHandoff(t *testing.T) {
	dsn:=os.Getenv("DATABASE_URL")
	if dsn==""{t.Skip("DATABASE_URL is not set; skipping PostgreSQL integration test")}
	ctx,cancel:=context.WithTimeout(context.Background(),30*time.Second)
	defer cancel()
	db,err:=platform.OpenDatabase(ctx,dsn)
	if err!=nil{t.Fatalf("open PostgreSQL: %v",err)}
	defer db.Close()
	if err:=platform.Migrate(ctx,db);err!=nil{t.Fatalf("apply migrations: %v",err)}

	suffix:=fmt.Sprintf("%d",time.Now().UnixNano())
	var userID,otherUserID,worldID,packageID string
	if err:=db.QueryRowContext(ctx,`
		INSERT INTO users(email,display_name) VALUES($1,$2) RETURNING id::text
	`,"slgateway-test-"+suffix+"@example.test","SL Gateway Test").Scan(&userID);err!=nil{t.Fatalf("create test user: %v",err)}
	if err:=db.QueryRowContext(ctx,`INSERT INTO users(email,display_name) VALUES($1,$2) RETURNING id::text`, "slgateway-other-"+suffix+"@example.test", "Other User").Scan(&otherUserID);err!=nil{t.Fatalf("create other test user: %v",err)}
	if err:=db.QueryRowContext(ctx,`
		INSERT INTO worlds(slug,name,description,world_type,visibility,lifecycle_state,owner_user_id)
		VALUES($1,'SL Gateway Test World','', 'resident','private','active',$2)
		RETURNING id::text
	`,"slgateway-test-"+suffix,userID).Scan(&worldID);err!=nil{t.Fatalf("create test world: %v",err)}
	if err:=db.QueryRowContext(ctx,`
		INSERT INTO world_scene_packages(world_id,scene_id,version,name,description,access_policy,manifest_url,manifest_sha256,published_by)
		VALUES($1,$2,'1.0.0','Test Scene','','world_access','',$3,$4)
		RETURNING id::text
	`,worldID,"test_scene_"+suffix,"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",userID).Scan(&packageID);err!=nil{t.Fatalf("create test Scene Package: %v",err)}

	store:=Store{DB:db}
	created,err:=store.CreateGateway(ctx,userID,"integration test","11111111-1111-4111-8111-111111111111")
	if err!=nil{t.Fatalf("create gateway: %v",err)}
	defer func(){
		_,_=db.ExecContext(context.Background(),"DELETE FROM sl_gateway_audit_events WHERE gateway_id=$1",created.ID)
		_,_=db.ExecContext(context.Background(),"DELETE FROM sl_handoff_tickets WHERE gateway_id=$1",created.ID)
		_,_=db.ExecContext(context.Background(),"DELETE FROM sl_region_bindings WHERE gateway_id=$1",created.ID)
		_,_=db.ExecContext(context.Background(),"DELETE FROM sl_gateway_rate_limits WHERE gateway_id=$1",created.ID)
		_,_=db.ExecContext(context.Background(),"DELETE FROM sl_gateway_credentials WHERE id=$1",created.ID)
		_,_=db.ExecContext(context.Background(),"DELETE FROM world_scene_packages WHERE id=$1",packageID)
		_,_=db.ExecContext(context.Background(),"DELETE FROM worlds WHERE id=$1",worldID)
		_,_=db.ExecContext(context.Background(),"DELETE FROM users WHERE id=$1",otherUserID)
		_,_=db.ExecContext(context.Background(),"DELETE FROM users WHERE id=$1",userID)
	}()

	binding,err:=store.CreateBinding(ctx,userID,Binding{
		GatewayID:created.ID,WorldID:worldID,ScenePackageID:packageID,
		RegionName:"Test Region",RegionCorner:"< 256, 512, 0 >",Enabled:true,
	})
	if err!=nil{t.Fatalf("create region binding: %v",err)}
	otherItems,err:=store.ListGateways(ctx,otherUserID)
	if err!=nil{t.Fatalf("list gateways as another user: %v",err)}
	if len(otherItems)!=0{t.Fatalf("another user can see %d gateway(s)",len(otherItems))}
	if err:=store.RevokeGateway(ctx,otherUserID,created.ID);!errors.Is(err,ErrNotFound){t.Fatalf("cross-owner revoke error=%v, want ErrNotFound",err)}
	if _,err:=store.RotateGateway(ctx,otherUserID,created.ID);!errors.Is(err,ErrNotFound){t.Fatalf("cross-owner rotation error=%v, want ErrNotFound",err)}
	resolved,err:=store.ResolveGatewayToken(ctx,created.Token)
	if err!=nil{t.Fatalf("resolve gateway token: %v",err)}
	matched,err:=store.ResolvePresenceBinding(ctx,resolved,PresenceRequest{
		RegionName:" test   region ",RegionCorner:"<256,512,0>",
		GatewayOwnerID:"11111111-1111-4111-8111-111111111111",
		AvatarID:"22222222-2222-4222-8222-222222222222",
	})
	if err!=nil{t.Fatalf("resolve exact region binding: %v",err)}
	if matched.ID!=binding.ID{t.Fatalf("resolved binding %q, want %q",matched.ID,binding.ID)}
	if _,err:=store.ResolvePresenceBinding(ctx,resolved,PresenceRequest{RegionName:"Test Region",RegionCorner:"<256,512,0>",GatewayOwnerID:"99999999-9999-4999-8999-999999999999",AvatarID:"22222222-2222-4222-8222-222222222222"});!errors.Is(err,ErrUnauthenticated){t.Fatalf("mismatched configured SL owner error=%v, want ErrUnauthenticated",err)}
	if _,err:=store.ResolvePresenceBinding(ctx,resolved,PresenceRequest{RegionName:"Unbound Region",RegionCorner:"<999,999,0>",GatewayOwnerID:"11111111-1111-4111-8111-111111111111",AvatarID:"22222222-2222-4222-8222-222222222222"});!errors.Is(err,ErrNotFound){t.Fatalf("unbound region error=%v, want ErrNotFound",err)}
	second,err:=store.CreateBinding(ctx,userID,Binding{GatewayID:created.ID,WorldID:worldID,ScenePackageID:packageID,RegionName:"Second Region",RegionCorner:"<512, 512, 0>",Enabled:true})
	if err!=nil{t.Fatalf("create second region binding: %v",err)}
	secondMatch,err:=store.ResolvePresenceBinding(ctx,resolved,PresenceRequest{RegionName:"Second Region",RegionCorner:"<512,512,0>",GatewayOwnerID:"11111111-1111-4111-8111-111111111111",AvatarID:"22222222-2222-4222-8222-222222222222"})
	if err!=nil{t.Fatalf("resolve second region: %v",err)}
	if secondMatch.ID!=second.ID{t.Fatalf("second region resolved binding %q, want %q",secondMatch.ID,second.ID)}
	viewerMatch,err:=store.ResolveViewerBinding(ctx," test   region ","< 256, 512, 0 >")
	if err!=nil{t.Fatalf("resolve Viewer region binding: %v",err)}
	if viewerMatch.WorldID!=worldID || viewerMatch.ScenePackageID!=packageID{t.Fatalf("Viewer resolved wrong package: %#v",viewerMatch)}
	if err:=store.SetBindingEnabled(ctx,userID,binding.ID,false);err!=nil{t.Fatalf("disable Viewer binding: %v",err)}
	if _,err:=store.ResolveViewerBinding(ctx,"Test Region","<256,512,0>");!errors.Is(err,ErrNotFound){t.Fatalf("disabled Viewer binding error=%v, want ErrNotFound",err)}
	if err:=store.SetBindingEnabled(ctx,userID,binding.ID,true);err!=nil{t.Fatalf("re-enable Viewer binding: %v",err)}
	if _,err:=db.ExecContext(ctx,"UPDATE users SET status='suspended' WHERE id=$1",userID);err!=nil{t.Fatalf("suspend gateway owner: %v",err)}
	if _,err:=store.ResolveGatewayToken(ctx,created.Token);!errors.Is(err,ErrUnauthenticated){t.Fatalf("suspended owner token error=%v, want ErrUnauthenticated",err)}
	if _,err:=db.ExecContext(ctx,"UPDATE users SET status='active' WHERE id=$1",userID);err!=nil{t.Fatalf("reactivate gateway owner: %v",err)}
	if _,err:=store.CreateBinding(ctx,userID,Binding{GatewayID:created.ID,WorldID:worldID,ScenePackageID:packageID,RegionName:"Duplicate Corner",RegionCorner:"< 256, 512, 0 >",Enabled:true});!errors.Is(err,ErrConflict){t.Fatalf("duplicate region-corner error=%v, want ErrConflict",err)}

	for i:=0;i<60;i++{
		ok,err:=store.AllowPresence(ctx,created.ID)
		if err!=nil{t.Fatalf("rate limit request %d: %v",i+1,err)}
		if !ok{t.Fatalf("request %d unexpectedly throttled",i+1)}
	}
	ok,err:=store.AllowPresence(ctx,created.ID)
	if err!=nil{t.Fatalf("rate limit overflow request: %v",err)}
	if ok{t.Fatal("61st request in one minute was not throttled")}

	ticket,err:=store.IssueHandoff(ctx,resolved,binding,"22222222-2222-4222-8222-222222222222",2*time.Minute)
	if err!=nil{t.Fatalf("issue handoff: %v",err)}
	var successes atomic.Int32
	var wg sync.WaitGroup
	for i:=0;i<8;i++{
		wg.Add(1)
		go func(){
			defer wg.Done()
			_,err:=store.RedeemHandoff(ctx,ticket)
			if err==nil{successes.Add(1);return}
			if !errors.Is(err,ErrNotFound){t.Errorf("unexpected redemption error: %v",err)}
		}()
	}
	wg.Wait()
	if got:=successes.Load();got!=1{t.Fatalf("successful concurrent redemptions=%d, want exactly 1",got)}
	if _,err:=store.RedeemHandoff(ctx,ticket);!errors.Is(err,ErrNotFound){t.Fatalf("replayed ticket error=%v, want ErrNotFound",err)}
	pendingTicket,err:=store.IssueHandoff(ctx,resolved,binding,"22222222-2222-4222-8222-222222222222",2*time.Minute)
	if err!=nil{t.Fatalf("issue pending ticket: %v",err)}
	if err:=store.SetBindingEnabled(ctx,userID,binding.ID,false);err!=nil{t.Fatalf("disable region binding: %v",err)}
	if _,err:=store.RedeemHandoff(ctx,pendingTicket);!errors.Is(err,ErrNotFound){t.Fatalf("redeem ticket for disabled binding error=%v, want ErrNotFound",err)}
	if err:=store.SetBindingEnabled(ctx,userID,binding.ID,true);err!=nil{t.Fatalf("re-enable region binding: %v",err)}
	staleTicket,err:=store.IssueHandoff(ctx,resolved,binding,"22222222-2222-4222-8222-222222222222",2*time.Minute)
	if err!=nil{t.Fatalf("issue ticket before credential rotation: %v",err)}
	rotated,err:=store.RotateGateway(ctx,userID,created.ID)
	if err!=nil{t.Fatalf("rotate gateway: %v",err)}
	if _,err:=store.ResolveGatewayToken(ctx,created.Token);!errors.Is(err,ErrUnauthenticated){t.Fatalf("old token after rotation error=%v, want ErrUnauthenticated",err)}
	if _,err:=store.IssueHandoff(ctx,resolved,binding,"22222222-2222-4222-8222-222222222222",2*time.Minute);!errors.Is(err,ErrNotFound){t.Fatalf("stale resolved token issued a handoff after rotation: %v",err)}
	if _,err:=store.RedeemHandoff(ctx,staleTicket);!errors.Is(err,ErrNotFound){t.Fatalf("ticket issued before rotation remained redeemable: %v",err)}
	if _,err:=store.ResolveGatewayToken(ctx,rotated.Token);err!=nil{t.Fatalf("new token after rotation failed: %v",err)}
	if err:=store.RevokeGateway(ctx,userID,created.ID);err!=nil{t.Fatalf("revoke gateway: %v",err)}
	if _,err:=store.ResolveGatewayToken(ctx,rotated.Token);!errors.Is(err,ErrUnauthenticated){t.Fatalf("revoked token error=%v, want ErrUnauthenticated",err)}
}
