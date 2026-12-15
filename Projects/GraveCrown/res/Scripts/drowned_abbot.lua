-- The Drowned Abbot's own touches (build_scene.drowned_abbot):
-- - his robes darker and a cold rim of drowned light round him, so he reads against the lilac stone (the QA, 2026-12-14:
--   "lilac on lilac");
-- - his censer glows and trails green fire only while he swings it (the QA: "the censer is invisible");
-- - his second phase: as he roars he throws a shockwave of water round him that knocks the king back, and the roar
--   can't be cut short by blows (the QA: the Taunt was a free window of hits)

local roarSeconds = 2.9      -- the Taunt's length: no blow harms him meanwhile
local pushRadius = 4.2       -- meters round him the shockwave reaches
local pushMeters = 3.2       -- how far it throws the king
local pushDamage = 18.0
local restingGlow = 1.6      -- the censer's glow between his blows
local swingGlow = 5.0        -- and in them
local swingRim = nil         -- its rim while he swings it in his second phase (set at the start)

local censer = nil
local trail = nil
local player = nil
local phase = 1
local roarLeft = 0.0

function OnStart()
    this.model.darkness = 0.24
    this.model.rimGlow = vec3(0.16, 0.42, 0.42)
    swingRim = vec3(0.35, 1.0, 0.75)
    censer = this:findChild("Abbot Censer")
    trail = this:findChild("Abbot Censer Trail")
    player = this.world:find("Player")
end

local function Shockwave()
    local here = this.transform.position
    this.world:burst("Shockwave Burst", vec3(here.x, here.y + 0.1, here.z), 220)
    this.world:burst("Abbot Roar Ring", vec3(here.x, here.y + 0.4, here.z), 2)
    this.world:shakeCamera(0.7)
    if not player or player.health.isDead then return end
    local feet = player.transform.position
    local away = vec3(feet.x - here.x, 0.0, feet.z - here.z)
    local distance = away:length()
    if distance > pushRadius then return end
    if distance < 0.01 then away = vec3(0.0, 0.0, 1.0) else away = vec3(away.x / distance, 0.0, away.z / distance) end
    player.health:damage(pushDamage)
    if player.characterActions then player.characterActions:knockBack(away, pushMeters) end
end

function OnUpdate(deltaTime)
    if this.health.isDead then
        if trail then trail.particles.isEmitting = false end
        return
    end

    -- the censer burns while he swings it
    local action = this.characterActions.action
    local swinging = action == "light" or action == "heavy"
    if trail then trail.particles.isEmitting = swinging end
    -- (in his second phase the boss's own glow drives every part of him, the censer's too, after the scripts: the
    -- censer's swing shows then in a drowned-green rim on the bowl - the QA, 2026-12-15: it glowed only in phase one)
    if censer then
        if this.boss.phase == 1 then
            censer.model.emissiveStrength = swinging and swingGlow or restingGlow
            censer.model.rimGlow = vec3(0.0, 0.0, 0.0)
        else
            censer.model.rimGlow = swinging and swingRim or vec3(0.0, 0.0, 0.0)
        end
    end

    -- his second phase starts with the roar and its shockwave
    local now = this.boss.phase
    if now == 2 and phase == 1 then
        roarLeft = roarSeconds
        this.health.isInvulnerable = true
        Shockwave()
    elseif now == 1 and phase == 2 then
        roarLeft = 0.0
        this.health.isInvulnerable = false
    end
    phase = now

    if roarLeft > 0.0 then
        roarLeft = roarLeft - deltaTime
        if roarLeft <= 0.0 then this.health.isInvulnerable = false end
    end
end
