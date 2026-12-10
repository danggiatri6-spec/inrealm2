#include "inrealm_visibility_policy.h"

namespace inrealm
{

InRealmVisibilityPolicy::InRealmVisibilityPolicy(const VisibilityOptions& options)
    : mOptions(options)
{
}

bool InRealmVisibilityPolicy::shouldRender(
    ViewerObjectKind kind, bool presentation_active) const
{
    if (!presentation_active)
    {
        return true;
    }

    switch (kind)
    {
        case ViewerObjectKind::AvatarBody:
            return mOptions.preserve_avatar_body;
        case ViewerObjectKind::AvatarAttachment:
            return mOptions.preserve_avatar_attachments;
        case ViewerObjectKind::AvatarHud:
            return mOptions.preserve_avatar_hud;
        case ViewerObjectKind::AvatarNameTag:
            return mOptions.preserve_avatar_name_tags;
        case ViewerObjectKind::AvatarShadow:
            return mOptions.preserve_avatar_shadows;
        case ViewerObjectKind::WorldObject:
        case ViewerObjectKind::Terrain:
        case ViewerObjectKind::Water:
        case ViewerObjectKind::Grass:
        case ViewerObjectKind::Tree:
            return !mOptions.hide_sl_world_geometry;
        case ViewerObjectKind::Unknown:
        default:
            // Classification is not proof that an object is world geometry.
            // Preserve unknown content until a concrete Viewer hook can prove
            // it belongs to a world-only partition.
            return true;
    }
}

bool InRealmVisibilityPolicy::shouldPick(
    ViewerObjectKind kind, bool presentation_active) const
{
    if (!presentation_active)
    {
        return true;
    }

    switch (kind)
    {
        case ViewerObjectKind::AvatarBody:
        case ViewerObjectKind::AvatarAttachment:
        case ViewerObjectKind::AvatarHud:
        case ViewerObjectKind::Unknown:
            // Keep unknown interactions intact; only suppress categories
            // positively identified as non-interactive world presentation.
            return true;
        case ViewerObjectKind::AvatarNameTag:
        case ViewerObjectKind::AvatarShadow:
        case ViewerObjectKind::WorldObject:
        case ViewerObjectKind::Terrain:
        case ViewerObjectKind::Water:
        case ViewerObjectKind::Grass:
        case ViewerObjectKind::Tree:
            return false;
    }

    return true;
}

} // namespace inrealm
