#pragma once

#include <cstdint>
#include <functional>
#include <string>
#include <vector>

namespace inrealm
{

struct PanoramaAssetGrant
{
    std::string api_origin;
    std::string endpoint;
    std::string grant;
    std::string sha256;
    std::string extension;
    std::int64_t expires_at_epoch_seconds = 0;
};

class VerifiedPanoramaAssetCache
{
public:
    using FetchFunction = std::function<bool(
        const std::string& api_origin,
        const std::string& endpoint,
        const std::string& session_bearer,
        const std::string& grant,
        std::vector<unsigned char>& bytes)>;

    using Sha256Function = std::function<std::string(
        const std::vector<unsigned char>& bytes)>;

    // Writes only digest-verified bytes to a content-addressed local path.
    // The configured cache root must be a private Viewer-owned directory.
    bool fetchAndCache(
        const PanoramaAssetGrant& descriptor,
        const std::string& cache_root,
        const std::string& session_bearer,
        std::int64_t now_epoch_seconds,
        const FetchFunction& fetch,
        const Sha256Function& sha256,
        std::string& local_path) const;

private:
    static bool validDescriptor(const PanoramaAssetGrant& descriptor,
                                std::int64_t now_epoch_seconds);
};

} // namespace inrealm
