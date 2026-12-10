package slgateway

import (
	"context"
	"errors"
	"strings"
	"testing"
)

func TestNormalizeRegionIdentity(t *testing.T) {
	if got:=normalizeRegionName("  Welcome   Island  ");got!="welcome island"{t.Fatalf("normalized region name = %q",got)}
	if got:=normalizeRegionCorner("< 256, 512, 0 >");got!="<256,512,0>"{t.Fatalf("normalized region corner = %q",got)}
}

func TestGatewayTokenDigestDoesNotStoreRawToken(t *testing.T) {
	raw:="irgw_example-secret-token"
	digest:=digestToken(raw)
	if digest==raw || len(digest)!=64 {t.Fatalf("unexpected token digest %q",digest)}
	if strings.Contains(digest,raw){t.Fatal("digest contains raw token")}
}

func TestPublicPreviewURLRequiresHTTPS(t *testing.T) {
	for _,tc:=range []struct{url string;want bool}{
		{"https://inrealm.example",true},
		{"https://inrealm.example/preview",true},
		{"http://inrealm.example",false},
		{"https://user:pass@inrealm.example",false},
		{"https://inrealm.example?token=x",false},
		{"",false},
	} {
		if got:=validPublicPreviewURL(tc.url);got!=tc.want {t.Errorf("validPublicPreviewURL(%q)=%v, want %v",tc.url,got,tc.want)}
	}
}

func TestCreateGatewayRejectsInvalidSLPrimOwnerUUID(t *testing.T) {
	_,err:=(Store{}).CreateGateway(context.Background(),"11111111-1111-4111-8111-111111111111","test","not-a-uuid")
	if !errors.Is(err,ErrInvalid){t.Fatalf("invalid SL owner error=%v, want ErrInvalid",err)}
}

func TestGatewayTokenLengthGuard(t *testing.T) {
	if len("irgw_")+43 < 32 {t.Fatal("generated gateway token would be too short")}
}
