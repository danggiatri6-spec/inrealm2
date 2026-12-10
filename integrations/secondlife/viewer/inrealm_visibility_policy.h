#pragma once

namespace inrealm
{

enum class ViewerObjectKind
{
    AvatarBody,
    AvatarAttachment,
    AvatarHud,
    AvatarNameTag,
    AvatarShadow,
    WorldObject,
    Terrain,
    Water,
    Grass,
    Tree,
    Unknown
};

struct VisibilityOptions
{
    bool hide_sl_world_geometry = true;
    bool preserve_avatar_body = true;
    bool preserve_avatar_attachments = true;
    bool preserve_avatar_hud = true;
    bool preserve_avatar_name_tags = true;
    bool preserve_avatar_shadows = true;
};

class InRealmVisibilityPolicy
{
public:
    explicit InRealmVisibilityPolicy(const VisibilityOptions& options = VisibilityOptions());

    // Local presentation filtering only. It never changes simulator objects,
    // permissions, collision, physics or region state.
    bool shouldRender(ViewerObjectKind kind, bool presentation_active) const;
    bool shouldPick(ViewerObjectKind kind, bool presentation_active) const;

private:
    VisibilityOptions mOptions;
};

} // namespace inrealm
