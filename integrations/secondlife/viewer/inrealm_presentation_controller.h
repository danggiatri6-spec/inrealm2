#pragma once

#include <string>

namespace inrealm
{

// Presentation state is intentionally independent from Avatar/agent state.
// This class owns only the local environment-rendering lifecycle.
enum class PresentationState
{
    Disabled,
    ResolvingBinding,
    Authenticating,
    LoadingAssets,
    Active,
    Exiting,
    Failed
};

struct PresentationDescriptor
{
    std::string scene_id;
    std::string region_id;
    std::string parcel_id;
    std::string panorama_asset_uri;
    std::string panorama_local_cache_path;
    std::string panorama_asset_sha256;
    std::string binding_revision;
    std::string scene_revision;
    float panorama_rotation_degrees = 0.0f;
    float exposure = 1.0f;
    bool hide_sl_world_objects = true;
    bool preserve_live_sl_avatar = true;
    bool preserve_worn_attachments = true;
};

class InRealmPresentationController
{
public:
    InRealmPresentationController();

    bool beginBindingResolution();
    bool beginAuthentication();
    bool beginAssetLoading(const PresentationDescriptor& descriptor);
    bool activate();

    void fail();
    void exit();
    void onRegionOrParcelChanged(const std::string& region_id,
                                 const std::string& parcel_id);
    void onViewerDisconnect();

    PresentationState state() const;
    bool isActive() const;
    const PresentationDescriptor& descriptor() const;

private:
    void clearPresentation();

    PresentationState mState;
    PresentationDescriptor mDescriptor;
};

} // namespace inrealm
