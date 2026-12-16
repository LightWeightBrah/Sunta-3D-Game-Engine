-- The sunken monastery's own light (build_scene.add_monastery, "Monastery Mood"): while the king is inside its rooms
-- the moon's light and the world's haze blend over ~1.5 s to the cold blue-green of deep water - darker shadows, a
-- teal haze, a lower exposure - so its few strong lights (the moon through the fallen vault, the altar, the censers,
-- the candles) carry it; as he leaves they blend back to what the scene had. (The QA, 2026-12-14: "flat bright lilac,
-- not sunken or flooded"; the crypt is violet, the plains ash-violet)

-- Its rooms in its own frame (terrain_map.MONASTERY_*: u north along the portal, v west into it from the portal's
-- line at (-20, -20)): the nave and the hall, the bell chapel, the reliquary
local door = vec3(-20.0, 0.0, -20.0)
local rooms = { { -8.0, 8.0, 0.4, 36.0 }, { 8.0, 16.0, 4.0, 12.0 }, { -16.0, -8.0, 12.0, 20.0 } }

local inside = {
    ambient = vec3(0.12, 0.16, 0.18),     -- what the shadows keep (the plains': 0.28, 0.25, 0.29)
    color = vec3(0.5, 0.72, 0.8),         -- the moon through the fallen vault and the broken roof
    fogColor = vec3(0.03, 0.09, 0.1),
    fogDensity = 0.032,
    exposure = 1.25,
}
local blendSeconds = 1.5

local moon = nil
local player = nil
local outside = nil
local amount = 0.0

local function Mix(a, b, t)
    return vec3(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t, a.z + (b.z - a.z) * t)
end

local function IsInside(position)
    local u = position.z - door.z
    local v = door.x - position.x
    for _, room in ipairs(rooms) do
        if u >= room[1] and u <= room[2] and v >= room[3] and v <= room[4] then
            return true
        end
    end
    return false
end

function OnStart()
    moon = this.world:find("Moonlight")
    player = this.world:find("Player")
end

function OnUpdate(deltaTime)
    if not moon or not player then return end
    local wanted = IsInside(player.transform.position) and 1.0 or 0.0
    if wanted == amount then return end
    -- (what the scene had, read the first time it is changed: the bonfires and cutscenes may set it before)
    if not outside then
        outside = { ambient = moon.light.ambient, color = moon.light.color, fogColor = moon.environment.fogColor,
                    fogDensity = moon.environment.fogDensity, exposure = moon.environment.exposure }
    end
    local step = deltaTime / blendSeconds
    amount = wanted > amount and math.min(amount + step, 1.0) or math.max(amount - step, 0.0)
    local t = amount * amount * (3.0 - 2.0 * amount)
    moon.light.ambient = Mix(outside.ambient, inside.ambient, t)
    moon.light.color = Mix(outside.color, inside.color, t)
    moon.environment.fogColor = Mix(outside.fogColor, inside.fogColor, t)
    moon.environment.fogDensity = outside.fogDensity + (inside.fogDensity - outside.fogDensity) * t
    moon.environment.exposure = outside.exposure + (inside.exposure - outside.exposure) * t
end
