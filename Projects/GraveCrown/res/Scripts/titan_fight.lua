-- The Earth Titan of the burning valley (build_scene -> titan_layout.py; AIContext/autonomy/DESIGN_TITAN_CLIMB.md).
-- Not an enemy: it never chases. This script is its whole fight:
--   standing - it stomps when the king is near its feet (a shake, a shove and a little harm close to a foot); its
--              left heel's seal glows gold, the one weak spot a blade reaches from the ground;
--   the ankle seal broken - it staggers, then kneels: the belt chain and the plates of its lower back can be climbed;
--   while the king is on it - every so often it shakes (a rumble first): his grip drains his stamina, with none left he
--              falls;
--   the flank seal broken (from the high plate) - the plateau's lip can be climbed;
--   the neck seal broken (from the plateau) - it braces, shakes no more, its upper back can be climbed to the shrine;
--   thrown off - the king does not die of the fall: he is set down at the valley's floor, a quarter of his health gone.
-- Clips are played by name with fallbacks (the titan has none yet: it stands in its bind pose; its kneel is then a sink
-- into the burning ground that brings the belt chain's foot down to the king).

local CLIPS = {
    idle    = { "Idle", "Stand_Idle" },
    stomp   = { "Stomp", "Attack_Stomp" },
    stagger = { "Stagger", "Hit_Heavy", "Hit" },
    kneel   = { "Kneel", "Kneel_Down" },
    kneeled = { "Kneel_Idle", "Kneeling" },
    shake   = { "Shake", "Shake_Off" },
    brace   = { "Brace", "Brace_Idle" },
}

-- How far it sinks when it has no Kneel clip (meters: the belt chain's lowest hold then hangs at the king's height)
local SINK_WITHOUT_CLIP = 8.8
local SINK_SECONDS = 3.5
local STAGGER_SECONDS = 2.2

local STOMP_EVERY = 7.0
local STOMP_NEAR = 30.0          -- the king this near its middle: it stomps
local STOMP_HURT_WITHIN = 8.0    -- of a foot
local STOMP_DAMAGE = 12.0

local SHAKE_EVERY = 13.0
local SHAKE_WARNING = 1.6        -- the rumble before it
local SHAKE_SECONDS = 2.6

local FALL_SPEED = 9.0           -- falling faster than this (m/s) from the titan: thrown off
local FALL_COST = 0.25           -- of his health

-- Its feet in its own frame (bind pose, meters: titan_layout.BODY)
local FEET = { vec3(-8.3, 0.0, -1.6), vec3(8.0, 0.0, -1.6) }

local player = nil
local seals = {}
local stage = "standing"
local stageTime = 0.0
local base = nil                 -- its position at the start (standing)
local stompTimer = 4.0
local shakeTimer = SHAKE_EVERY
local warned = false
local falling = false
local highest = 0.0

local function Log(text)
    print("TITAN: " .. text)
end

local function Play(which, loops)
    if not this.animator then return false end
    for _, name in ipairs(CLIPS[which]) do
        if this.animator:play(name, loops, 0.4) then
            return true
        end
    end
    return false
end

local function Open(names, isOpen)
    for _, name in ipairs(names) do
        local hold = this.world:find(name)
        if hold then
            this.world:setClimbable(hold, isOpen)
        end
    end
end

-- A point of its own frame in the world (turned by its yaw; bind pose)
local function WorldPoint(offset)
    local yaw = math.rad(this.transform.rotation.y)
    local c, s = math.cos(yaw), math.sin(yaw)
    local p = this.transform.position
    return vec3(p.x + offset.x * c + offset.z * s, p.y + offset.y, p.z - offset.x * s + offset.z * c)
end

local function Flat(a, b)
    local dx, dz = a.x - b.x, a.z - b.z
    return math.sqrt(dx * dx + dz * dz)
end

local function IsOnTitan()
    if this.world:climbHold(player) ~= "" then return true end
    local p = player.transform.position
    return p.y > base.y + 6.0 and Flat(p, this.transform.position) < 24.0
end

local function Hurt(amount)
    local health = player.health
    if not health or health.isDead then return end
    health:damage(math.min(amount, math.max(health.current - 1.0, 0.0)))
end

-- ===== The ground phase =====

local function Stomp()
    Play("stomp", false)
    this.world:shakeCamera(0.45)
    local p = player.transform.position
    for _, foot in ipairs(FEET) do
        local at = WorldPoint(foot)
        this.world:burst("Kicked Dust", at, 60)
        local apart = Flat(p, at)
        if apart < STOMP_HURT_WITHIN and p.y < base.y + 4.0 and player.characterActions then
            local away = vec3(p.x - at.x, 0.0, p.z - at.z)
            if away:length() < 0.01 then away = vec3(0.0, 0.0, 1.0) end
            player.characterActions:knockBack(away:normalized(), 2.5)
            Hurt(STOMP_DAMAGE)
        end
    end
end

-- ===== The seals =====

local function SealBroken(name)
    local seal = seals[name]
    if not seal or seal.done or not seal.entity.health or not seal.entity.health.isDead then
        return false
    end
    seal.done = true
    seal.entity.model.isVisible = false
    if seal.entity.glowSprite then seal.entity.glowSprite.isVisible = false end
    -- (the king is at it when it breaks: the burst where his blade met it)
    local p = player.transform.position
    this.world:burst("Hit Embers", vec3(p.x, p.y + 1.5, p.z), 90)
    this.world:shakeCamera(0.7)
    Log("seal broken " .. name)
    return true
end

local function Kneel()
    stage = "kneeling"
    stageTime = 0.0
    if not Play("kneel", false) then
        Log("no Kneel clip: sinking " .. SINK_WITHOUT_CLIP .. " m")
    end
end

-- ===== Thrown off =====

local function CatchFall()
    local body = player.physicsBody
    if not body then return end
    local p = player.transform.position
    local climbing = this.world:climbHold(player) ~= ""
    if not falling then
        if not climbing and p.y > base.y + 5.0 and body.velocity.y < -FALL_SPEED then
            falling = true
            highest = p.y
            Log("the king is thrown off at height " .. string.format("%.1f", p.y - base.y))
        end
        return
    end
    if climbing then
        falling = false
        return
    end
    -- (landed: on the ground, or on anything, slowed to a stop)
    if body.velocity.y > -0.5 or p.y < base.y - 2.0 then
        falling = false
        local back = this.world:find("Titan Fall Return")
        if back then
            player.transform.position = back.transform.position
            body.velocity = vec3(0.0, 0.0, 0.0)
        end
        if player.health then
            Hurt(player.health.max * FALL_COST)
        end
        this.world:shakeCamera(0.6)
        this.world:hint("Thrown off the titan")
        Log("the king lands; set down at the valley floor")
    end
end

-- ===== Shakes while the king climbs =====

local function UpdateShakes(deltaTime)
    if stage ~= "kneeled" then return end
    if not IsOnTitan() then
        shakeTimer = math.max(shakeTimer, SHAKE_WARNING + 3.0)
        warned = false
        return
    end
    shakeTimer = shakeTimer - deltaTime
    if not warned and shakeTimer <= SHAKE_WARNING then
        warned = true
        this.world:shakeCamera(0.15)
        Log("rumble")
    end
    if shakeTimer <= 0.0 then
        Play("shake", false)
        this.world:shakeClimbers(this, SHAKE_SECONDS)
        this.world:shakeCamera(0.55)
        Log("shake")
        shakeTimer = SHAKE_EVERY
        warned = false
    end
end

function OnStart()
    player = this.world:find("Player")
    base = this.transform.position
    for _, name in ipairs({ "TitanSealAnkle", "TitanSealFlank", "TitanSealNeck" }) do
        local entity = this.world:find(name)
        if entity then seals[name] = { entity = entity, done = false } end
    end
    -- (the climb is shut until the seals open it: the scene starts so too)
    Open({ "TitanBeltChain", "TitanBeltChainMid", "TitanBeltChainHigh", "TitanBackPlateLow", "TitanBackPlateHigh", "TitanPlateauEdge", "TitanShrineClimb", "TitanShrineClimbHigh" }, false)
    Play("idle", true)
    Log("ready")
end

function OnUpdate(deltaTime)
    if not player or not base then return end
    if this.world.isCutscenePlaying then return end
    stageTime = stageTime + deltaTime

    if stage == "standing" then
        stompTimer = stompTimer - deltaTime
        if stompTimer <= 0.0 then
            stompTimer = STOMP_EVERY
            if Flat(player.transform.position, this.transform.position) < STOMP_NEAR then
                Stomp()
            end
        end
        if SealBroken("TitanSealAnkle") then
            stage = "staggering"
            stageTime = 0.0
            if not Play("stagger", false) then
                this.world:shakeCamera(0.9)
            end
            this.world:notify("THE TITAN STAGGERS")
        end
    elseif stage == "staggering" then
        if stageTime >= STAGGER_SECONDS then
            Kneel()
        end
    elseif stage == "kneeling" then
        if this.animator and this.animator.animation ~= "" then
            -- (a Kneel clip plays: held once it is down)
            if stageTime >= SINK_SECONDS then
                Play("kneeled", true)
                stage = "kneeled"
            end
        else
            local t = math.min(stageTime / SINK_SECONDS, 1.0)
            local eased = t * t * (3.0 - 2.0 * t)
            this.transform.position = vec3(base.x, base.y - SINK_WITHOUT_CLIP * eased, base.z)
            if t > 0.0 and t < 1.0 and math.floor(stageTime * 3.0) ~= math.floor((stageTime - deltaTime) * 3.0) then
                this.world:shakeCamera(0.3)
            end
            if t >= 1.0 then
                stage = "kneeled"
            end
        end
        if stage == "kneeled" then
            Open({ "TitanBeltChain", "TitanBeltChainMid", "TitanBeltChainHigh", "TitanBackPlateLow", "TitanBackPlateHigh" }, true)
            this.world:hint("The titan kneels: climb its belt chain [E]")
            Log("kneeled: the chain and the lower plates are open")
            shakeTimer = SHAKE_EVERY
        end
    elseif stage == "kneeled" then
        if SealBroken("TitanSealFlank") then
            Open({ "TitanPlateauEdge" }, true)
            Log("the plateau's lip is open")
        end
        if SealBroken("TitanSealNeck") then
            stage = "braced"
            Play("brace", true)
            Open({ "TitanShrineClimb", "TitanShrineClimbHigh" }, true)
            this.world:notify("THE TITAN BRACES")
            Log("braced: the shrine climb is open")
        end
    end

    UpdateShakes(deltaTime)
    CatchFall()
end
