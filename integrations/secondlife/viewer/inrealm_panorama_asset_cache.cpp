#include "inrealm_panorama_asset_cache.h"

#include <cstdio>
#include <fstream>
#include <iterator>
#include <cerrno>
#include <atomic>

#if defined(_WIN32)
#include <windows.h>
#endif

#if defined(_WIN32)
#include <direct.h>
#include <sys/stat.h>
#else
#include <sys/stat.h>
#endif

namespace inrealm
{
namespace
{

std::atomic<unsigned long long> gTemporaryFileSequence(0);

const std::size_t MAX_PANORAMA_BYTES = 64u * 1024u * 1024u;

bool isHexDigest(const std::string& value)
{
    if (value.size() != 64) return false;
    for (char ch : value)
    {
        if (!((ch >= '0' && ch <= '9') || (ch >= 'a' && ch <= 'f')))
            return false;
    }
    return true;
}

bool isGrantToken(const std::string& value)
{
    if (value.empty() || value.size() > 256) return false;
    for (char ch : value)
    {
        if (!((ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z') ||
              (ch >= '0' && ch <= '9') || ch == '_' || ch == '-'))
            return false;
    }
    return true;
}

bool makeDirectory(const std::string& path)
{
#if defined(_WIN32)
    if (_mkdir(path.c_str()) == 0) return true;
    struct _stat info;
    return errno == EEXIST && _stat(path.c_str(), &info) == 0 && (info.st_mode & _S_IFDIR) != 0;
#else
    if (mkdir(path.c_str(), 0700) == 0) return true;
    struct stat info;
    return errno == EEXIST && stat(path.c_str(), &info) == 0 && S_ISDIR(info.st_mode);
#endif
}

bool readFile(const std::string& path, std::vector<unsigned char>& bytes)
{
    std::ifstream input(path.c_str(), std::ios::binary);
    if (!input) return false;
    input.seekg(0, std::ios::end);
    const std::streamoff size = input.tellg();
    if (size <= 0 || static_cast<std::uint64_t>(size) > MAX_PANORAMA_BYTES)
    {
        return false;
    }
    input.seekg(0, std::ios::beg);
    bytes.assign(std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>());
    return (input.good() || input.eof()) && bytes.size() <= MAX_PANORAMA_BYTES;
}

} // namespace

bool VerifiedPanoramaAssetCache::validDescriptor(
    const PanoramaAssetGrant& descriptor, std::int64_t now_epoch_seconds)
{
    if (descriptor.api_origin.compare(0, 8, "https://") != 0 ||
        descriptor.api_origin.find_first_of("?#@ ") != std::string::npos ||
        descriptor.api_origin.find('/', 8) != std::string::npos ||
        descriptor.api_origin.size() <= 8 ||
        descriptor.endpoint.compare(0, 24, "/api/v1/delivery/assets/") != 0 ||
        !isGrantToken(descriptor.grant) ||
        !isHexDigest(descriptor.sha256) ||
        (descriptor.extension != ".jpg" && descriptor.extension != ".jpeg" &&
         descriptor.extension != ".png" && descriptor.extension != ".webp") ||
        descriptor.expires_at_epoch_seconds <= now_epoch_seconds ||
        descriptor.expires_at_epoch_seconds - now_epoch_seconds > 300)
    {
        return false;
    }
    const std::string expected_suffix = descriptor.grant;
    return descriptor.endpoint == "/api/v1/delivery/assets/" + expected_suffix;
}

bool VerifiedPanoramaAssetCache::fetchAndCache(
    const PanoramaAssetGrant& descriptor,
    const std::string& cache_root,
    const std::string& session_bearer,
    std::int64_t now_epoch_seconds,
    const FetchFunction& fetch,
    const Sha256Function& sha256,
    std::string& local_path) const
{
    local_path.clear();
    if (cache_root.empty() || session_bearer.empty() || !fetch || !sha256 ||
        !validDescriptor(descriptor, now_epoch_seconds))
    {
        return false;
    }

    const std::string bucket = cache_root + "/" + descriptor.sha256.substr(0, 2);
    if (!makeDirectory(cache_root) || !makeDirectory(bucket))
    {
        return false;
    }

    const std::string final_path = bucket + "/" + descriptor.sha256 + descriptor.extension;
    std::vector<unsigned char> bytes;
    if (readFile(final_path, bytes) && sha256(bytes) == descriptor.sha256)
    {
        local_path = final_path;
        return true;
    }

    bytes.clear();
    if (!fetch(descriptor.api_origin, descriptor.endpoint, session_bearer, descriptor.grant, bytes) ||
        bytes.empty() || bytes.size() > MAX_PANORAMA_BYTES ||
        sha256(bytes) != descriptor.sha256)
    {
        return false;
    }

    const unsigned long long sequence = ++gTemporaryFileSequence;
    const std::string temporary_path = final_path + "." + descriptor.grant +
        "." + std::to_string(sequence) + ".part";
    {
        std::ofstream output(temporary_path.c_str(), std::ios::binary | std::ios::trunc);
        if (!output) return false;
        output.write(reinterpret_cast<const char*>(bytes.data()),
                     static_cast<std::streamsize>(bytes.size()));
        output.flush();
        if (!output.good())
        {
            output.close();
            std::remove(temporary_path.c_str());
            return false;
        }
    }

    std::vector<unsigned char> verify;
    if (!readFile(temporary_path, verify) || sha256(verify) != descriptor.sha256)
    {
        std::remove(temporary_path.c_str());
        return false;
    }

#if defined(_WIN32)
    // Replace the destination in one filesystem operation. Removing the old
    // file first would create a window with no verified cache entry.
    if (!MoveFileExA(temporary_path.c_str(), final_path.c_str(),
                     MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH))
#else
    // POSIX rename replaces an existing destination atomically on the same volume.
    if (std::rename(temporary_path.c_str(), final_path.c_str()) != 0)
#endif
    {
        std::remove(temporary_path.c_str());
        return false;
    }

    local_path = final_path;
    return true;
}

} // namespace inrealm
