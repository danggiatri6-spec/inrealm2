#include "inrealm_presentation_controller.h"

#include <cmath>

namespace inrealm
{

namespace
{
bool isSecureAssetUri(const std::string& uri)
{
    static const std::string scheme = "https://";
    if (uri.compare(0, scheme.size(), scheme) != 0 ||
        uri.find_first_of(" \\t\\r\\n") != std::string::npos)
    {
        return false;
    }

    const std::size_t authority_start = scheme.size();
    const std::size_t authority_end = uri.find_first_of("/?#", authority_start);
    const std::string authority = uri.substr(
        authority_start,
        authority_end == std::string::npos
            ? std::string::npos
            : authority_end - authority_start);

    return !authority.empty() &&
           authority.find('@') == std::string::npos &&
           authority.find('\\\\') == std::string::npos;
}
} // namespace

InRealmPresentationController::InRealmPresentationController()
    : mState(PresentationState::Disabled)
{
}

bool InRealmPresentationController::beginBindingResolution()
{
    if (mState != PresentationState::Disabled &&
        mState != PresentationState::Failed)
    {
        return false;
    }

    clearPresentation();
    mState = PresentationState::ResolvingBinding;
    return true;
}

bool InRealmPresentationController::beginAuthentication()
{
    if (mState != PresentationState::ResolvingBinding)
    {
        return false;
    }

    mState = PresentationState::Authenticating;
    return true;
}

bool InRealmPresentationController::beginAssetLoading(
    const PresentationDescriptor& descriptor)
{
    if (mState != PresentationState::Authenticating ||
        descriptor.scene_id.empty() ||
        descriptor.region_id.empty() ||
        descriptor.parcel_id.empty() ||
        descriptor.panorama_asset_uri.rfind("https://", 0) != 0 ||
        !descriptor.preserve_live_sl_avatar ||
        !descriptor.preserve_worn_attachments ||
        !std::isfinite(descriptor.panorama_rotation_degrees) ||
        !std::isfinite(descriptor.exposure) ||
        descriptor.exposure <= 0.0f)
    {
        return false;
    }

    mDescriptor = descriptor;
    mState = PresentationState::LoadingAssets;
    return true;
}

bool InRealmPresentationController::activate()
{
    if (mState != PresentationState::LoadingAssets)
    {
        return false;
    }

    mState = PresentationState::Active;
    return true;
}

void InRealmPresentationController::fail()
{
    clearPresentation();
    mState = PresentationState::Failed;
}

void InRealmPresentationController::exit()
{
    if (mState == PresentationState::Disabled)
    {
        return;
    }

    mState = PresentationState::Exiting;
    clearPresentation();
    mState = PresentationState::Disabled;
}

void InRealmPresentationController::onRegionOrParcelChanged(
    const std::string& region_id,
    const std::string& parcel_id)
{
    if (mState == PresentationState::Disabled)
    {
        return;
    }

    if (region_id != mDescriptor.region_id ||
        parcel_id != mDescriptor.parcel_id)
    {
        exit();
    }
}

void InRealmPresentationController::onViewerDisconnect()
{
    exit();
}

PresentationState InRealmPresentationController::state() const
{
    return mState;
}

bool InRealmPresentationController::isActive() const
{
    return mState == PresentationState::Active;
}

const PresentationDescriptor&
InRealmPresentationController::descriptor() const
{
    return mDescriptor;
}

void InRealmPresentationController::clearPresentation()
{
    mDescriptor = PresentationDescriptor{};
}

} // namespace inrealm
