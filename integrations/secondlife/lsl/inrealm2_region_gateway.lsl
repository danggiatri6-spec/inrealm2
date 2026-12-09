// InRealm2 region gateway (prototype)
// Place in a scripted prim in the target SL region.
// LSL cannot silently open a web page. llLoadURL displays a viewer confirmation dialog.

string API_URL = "https://YOUR-INREALM2-HOST/api/v1/sl/region-presence";
string GATEWAY_TOKEN = "REPLACE_WITH_UNIQUE_REVOCABLE_GATEWAY_TOKEN";
integer POLL_SECONDS = 5;

list gPresent = [];
list gPending = [];

integer containsKey(list values, key value)
{
    return llListFindList(values, [value]) != -1;
}

default
{
    state_entry()
    {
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
        integer i;
        integer count = llGetListLength(agents);

        for (i = 0; i < count; ++i)
        {
            key avatar_id = llList2Key(agents, i);
            current += [avatar_id];

            if (!containsKey(gPresent, avatar_id) && !containsKey(gPending, avatar_id))
            {
                gPending += [avatar_id];

                string payload = llList2Json(JSON_OBJECT, [
                    "region_name", llGetRegionName(),
                    "region_corner", (string)llGetRegionCorner(),
                    "gateway_owner_id", (string)llGetOwner(),
                    "avatar_id", (string)avatar_id
                ]);

                llHTTPRequest(API_URL, [
                    HTTP_METHOD, "POST",
                    HTTP_MIMETYPE, "application/json",
                    HTTP_CUSTOM_HEADER, "X-InRealm-Gateway", GATEWAY_TOKEN
                ], payload);
            }
        }

        // Keep only visitors still present. A later re-entry can trigger a new request.
        gPresent = current;

        // Pending requests for avatars who have left are discarded.
        list stillPending = [];
        integer p;
        for (p = 0; p < llGetListLength(gPending); ++p)
        {
            key pending_id = llList2Key(gPending, p);
            if (containsKey(current, pending_id))
            {
                stillPending += [pending_id];
            }
        }
        gPending = stillPending;
    }

    http_response(key request_id, integer status, list metadata, string body)
    {
        if (status != 200)
        {
            llOwnerSay("InRealm2 gateway request failed (HTTP " + (string)status + ").");
            return;
        }

        key avatar_id = (key)llJsonGetValue(body, ["avatar_id"]);
        string scene_url = llJsonGetValue(body, ["url"]);

        if (avatar_id == NULL_KEY || scene_url == JSON_INVALID || scene_url == "")
        {
            llOwnerSay("InRealm2 returned an invalid visitor response.");
            return;
        }

        if (containsKey(gPresent, avatar_id))
        {
            llLoadURL(avatar_id, "Open the InRealm Scene preview", scene_url);
        }
    }
}
