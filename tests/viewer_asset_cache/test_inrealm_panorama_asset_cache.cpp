#include "inrealm_panorama_asset_cache.h"

#include <cassert>
#include <string>
#include <vector>

using namespace inrealm;

int main()
{
    VerifiedPanoramaAssetCache cache;
    const std::vector<unsigned char> payload = {'p', 'a', 'n', 'o', 'r', 'a', 'm', 'a'};
    const std::string expected_digest(64, 'a');
    int fetch_count = 0;

    PanoramaAssetGrant grant;
    grant.api_origin = "https://inrealm.example";
    grant.endpoint = "/api/v1/delivery/assets/Abcd_123";
    grant.grant = "Abcd_123";
    grant.sha256 = expected_digest;
    grant.extension = ".jpg";
    grant.expires_at_epoch_seconds = 1300;

    VerifiedPanoramaAssetCache::FetchFunction fetch =
        [&](const std::string& origin, const std::string& endpoint,
            const std::string& bearer, const std::string& token,
            std::vector<unsigned char>& bytes) {
            ++fetch_count;
            assert(origin == grant.api_origin);
            assert(endpoint == grant.endpoint);
            assert(bearer == "short-lived-test-session");
            assert(token == grant.grant);
            bytes = payload;
            return true;
        };
    VerifiedPanoramaAssetCache::Sha256Function sha256 =
        [&](const std::vector<unsigned char>& bytes) {
            return bytes == payload ? expected_digest : std::string(64, '0');
        };

    std::string local_path;
    assert(cache.fetchAndCache(grant, "/tmp/inrealm2-panorama-cache-test",
                               "short-lived-test-session", 1000,
                               fetch, sha256, local_path));
    assert(!local_path.empty());
    assert(fetch_count == 1);

    // A valid existing content-addressed file is reused without another network request.
    std::string second_path;
    assert(cache.fetchAndCache(grant, "/tmp/inrealm2-panorama-cache-test",
                               "short-lived-test-session", 1000,
                               fetch, sha256, second_path));
    assert(second_path == local_path);
    assert(fetch_count == 1);

    PanoramaAssetGrant expired = grant;
    expired.expires_at_epoch_seconds = 1000;
    assert(!cache.fetchAndCache(expired, "/tmp/inrealm2-panorama-cache-test",
                                "short-lived-test-session", 1000,
                                fetch, sha256, local_path));
    assert(local_path.empty());

    PanoramaAssetGrant untrusted = grant;
    untrusted.api_origin = "https://inrealm.example/private/path";
    assert(!cache.fetchAndCache(untrusted, "/tmp/inrealm2-panorama-cache-test",
                                "short-lived-test-session", 1000,
                                fetch, sha256, local_path));

    PanoramaAssetGrant wrong_endpoint = grant;
    wrong_endpoint.endpoint = "https://evil.example/file";
    assert(!cache.fetchAndCache(wrong_endpoint, "/tmp/inrealm2-panorama-cache-test",
                                "short-lived-test-session", 1000,
                                fetch, sha256, local_path));

    assert(!cache.fetchAndCache(grant, "/tmp/inrealm2-panorama-cache-test",
                                "", 1000, fetch, sha256, local_path));

    PanoramaAssetGrant wrong_digest = grant;
    wrong_digest.sha256 = std::string(64, 'b');
    assert(!cache.fetchAndCache(wrong_digest, "/tmp/inrealm2-panorama-cache-test",
                                "short-lived-test-session", 1000, fetch, sha256, local_path));

    return 0;
}
