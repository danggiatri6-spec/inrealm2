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
            // Fail closed while presentation is active: unclassified SL world
            // geometry must not leak into the private panorama presentation.
            return false;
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
            return true;
        case ViewerObjectKind::AvatarNameTag:
        case ViewerObjectKind::AvatarShadow:
        case ViewerObjectKind::WorldObject:
        case ViewerObjectKind::Terrain:
        case ViewerObjectKind::Water:
        case ViewerObjectKind::Grass:
        case ViewerObjectKind::Tree:
        case ViewerObjectKind::Unknown:
        default:
            return false;
    }
}

} // namespace inrealm
