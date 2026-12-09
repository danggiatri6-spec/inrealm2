// InRealm2 region gateway (hardened v1 prototype)
// Place in a scripted prim in the target SL region.
// LSL cannot silently open a web page. llLoadURL displays a viewer confirmation dialog.

string API_URL = "https://YOUR-INREALM2-HOST/api/v1/sl/region-presence";
string GATEWAY_TOKEN = "REPLACE_WITH_UNIQUE_REVOCABLE_GATEWAY_TOKEN";
integer POLL_SECONDS = 5;
integer RETRY_COOLDOWN = 30;
integer PROMPT_COOLDOWN = 60;

list gPresent = [];
list gPending = [];
list gNotified = []; // visitors already shown the llLoadURL prompt during this visit
// request_id, avatar_id pairs
list gRequestMap = [];
// avatar_id, last_action_unix, cooldown_seconds triples
list gCooldowns = [];

integer containsKey(list values, key value)
{
    return llListFindList(values, [value]) != -1;
}

integer cooldownExpired(key avatar_id, integer now)
{
    integer index = llListFindList(gCooldowns, [avatar_id]);
    if (index == -1)
    {
        return TRUE;
    }
    integer last_action = llList2Integer(gCooldowns, index + 1);
    integer cooldown = llList2Integer(gCooldowns, index + 2);
    return (now >= last_action + cooldown);
}

integer setCooldown(key avatar_id, integer now, integer seconds)
{
    integer index = llListFindList(gCooldowns, [avatar_id]);
    if (index != -1)
    {
        gCooldowns = llDeleteSubList(gCooldowns, index, index + 2);
    }
    gCooldowns += [avatar_id, now, seconds];
    // Bound memory use in long-lived regions with many transient visitors.
    if (llGetListLength(gCooldowns) > 384)
    {
        gCooldowns = llDeleteSubList(gCooldowns, 0, 2);
    }
    return 0;
}

integer removePending(key avatar_id)
{
    integer index = llListFindList(gPending, [avatar_id]);
    if (index != -1)
    {
        gPending = llDeleteSubList(gPending, index, index);
    }
    return 0;
}

default
{
    state_entry()
    {
        if (llSubStringIndex(API_URL, "https://") != 0)
        {
            llOwnerSay("Configuration error: API_URL must use HTTPS.");
            return;
        }
        if (GATEWAY_TOKEN == "" || GATEWAY_TOKEN == "REPLACE_WITH_UNIQUE_REVOCABLE_GATEWAY_TOKEN")
        {
            llOwnerSay("Configuration error: set a unique revocable gateway token.");
            return;
        }
        llSetTimerEvent((float)POLL_SECONDS);
        llOwnerSay("InRealm2 gateway started for region: " + llGetRegionName());
    }

    on_rez(integer start_param)
    {
        llResetScript();
    }

    changed(integer change)
    {
        if (change & (CHANGED_REGION | CHANGED_OWNER))
        {
            llResetScript();
        }
    }

    timer()
    {
        list agents = llGetAgentList(AGENT_LIST_REGION, []);
        list current = [];
        integer now = llGetUnixTime();
        integer i;
        integer count = llGetListLength(agents);
        list stillNotified = [];
        integer n;

        for (i = 0; i < count; ++i)
        {
            key avatar_id = llList2Key(agents, i);
            current += [avatar_id];

            if (!containsKey(gNotified, avatar_id)
                && !containsKey(gPending, avatar_id)
                && cooldownExpired(avatar_id, now))
            {
                string payload = llList2Json(JSON_OBJECT, [
                    "region_name", llGetRegionName(),
                    "region_corner", (string)llGetRegionCorner(),
                    "gateway_owner_id", (string)llGetOwner(),
                    "avatar_id", (string)avatar_id
                ]);

                key request_id = llHTTPRequest(API_URL, [
                    HTTP_METHOD, "POST",
                    HTTP_MIMETYPE, "application/json",
                    HTTP_CUSTOM_HEADER, "X-InRealm-Gateway", GATEWAY_TOKEN
                ], payload);

                if (request_id != NULL_KEY)
                {
                    gPending += [avatar_id];
                    gRequestMap += [request_id, avatar_id];
                    setCooldown(avatar_id, now, RETRY_COOLDOWN);
                }
                else
                {
                    setCooldown(avatar_id, now, RETRY_COOLDOWN);
                    llOwnerSay("InRealm2 could not start an HTTP request.");
                }
            }
        }

        // Clear prompt state only after a visitor leaves, so a later re-entry may be prompted.
        stillNotified = [];
        for (n = 0; n < llGetListLength(gNotified); ++n)
        {
            key notified_id = llList2Key(gNotified, n);
            if (containsKey(current, notified_id))
            {
                stillNotified += [notified_id];
            }
        }
        gNotified = stillNotified;

        // Preserve current presence. Pending requests are released only by http_response,
        // preventing a late response from racing with a second request after re-entry.
        gPresent = current;
    }

    http_response(key request_id, integer status, list metadata, string body)
    {
        integer request_index = llListFindList(gRequestMap, [request_id]);
        if (request_index == -1)
        {
            return;
        }

        key requested_avatar = llList2Key(gRequestMap, request_index + 1);
        gRequestMap = llDeleteSubList(gRequestMap, request_index, request_index + 1);
        removePending(requested_avatar);

        if (status != 200)
        {
            llOwnerSay("InRealm2 gateway request failed (HTTP " + (string)status + ").");
            return;
        }

        key avatar_id = (key)llJsonGetValue(body, ["avatar_id"]);
        string scene_url = llJsonGetValue(body, ["url"]);

        if (avatar_id == NULL_KEY || avatar_id != requested_avatar
            || scene_url == JSON_INVALID || llStringLength(scene_url) < 9
            || llSubStringIndex(scene_url, "https://") != 0)
        {
            llOwnerSay("InRealm2 returned an invalid visitor response.");
            return;
        }

        if (containsKey(gPresent, avatar_id) && !containsKey(gNotified, avatar_id))
        {
            gNotified += [avatar_id];
            setCooldown(avatar_id, llGetUnixTime(), PROMPT_COOLDOWN);
            llLoadURL(avatar_id, "Open the InRealm Scene preview", scene_url);
        }
    }
}
