#include "inrealm_presentation_controller.h"

#include <cmath>
#include <algorithm>
#include <cctype>

namespace inrealm
{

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
        descriptor.panorama_local_cache_path.empty() ||
        descriptor.panorama_asset_sha256.size() != 64 ||
        !std::all_of(descriptor.panorama_asset_sha256.begin(), descriptor.panorama_asset_sha256.end(),
                     [](unsigned char ch) { return std::isxdigit(ch) != 0; }) ||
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
