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
--   the God of Chains slain (in the shrine on its back) - it collapses; the king is set down on the valley floor.
--   braced - a grave (a bonfire) is set on the shrine's slab: a death in the duel starts again before the door. The king
--              on the valley floor while it is braced (risen at the gate, never knelt at that grave) - it kneels again,
--              and braces again once he stands on its plateau (QA B1: braced, there was no way back up).
--   the plateau's cultists - brought up from their waiting place as the king climbs to the plateau's lip; thrown off the
--              titan they die of the fall.
-- Its scenes (titan_layout.add_titan_scenes): the valley's reveal makes it stomp (it goes back to its idle after); in the
-- god's defeat scene it collapses at the cut to the valley ("Titan Collapse"), where the king is set down unseen.
-- Clips are played by name with fallbacks (Tools/titan_clips.py: Idle, Stomp, Sweep, Stagger, Kneel, Kneel_Hold, Shake,
-- Shake_Kneel, Brace, Collapse); without a Kneel clip its kneel is a sink into the burning ground.

local CLIPS = {
    idle     = { "Idle", "Stand_Idle" },
    stomp    = { "Stomp", "Attack_Stomp" },
    sweep    = { "Sweep" },
    stagger  = { "Stagger", "Hit_Heavy", "Hit" },
    kneel    = { "Kneel", "Kneel_Down" },
    kneeled  = { "Kneel_Hold", "Kneel_Idle", "Kneeling" },
    -- (it shakes only kneeling: the standing Shake would lift its hips 7.5 m and every hold with them)
    shake    = { "Shake_Kneel" },
    brace    = { "Brace", "Brace_Idle" },
    collapse = { "Collapse", "Death" },
}
-- (its clips blend slowly: a 45 m body turning from one pose to the next in 0.4 s snapped)
local BLEND_SECONDS = 1.2
-- The clips' timing in one place (Tools/titan_clips.py: the animator re-times them - change these with them)
local KNEEL_SECONDS = 3.33       -- the Kneel clip, then Kneel_Hold
local COLLAPSE_SECONDS = 7.67
local STOMP_LANDS = 2.73         -- s into Stomp: the foot comes down
local SWEEP_FROM, SWEEP_TO, SWEEP_SECONDS = 2.0, 2.64, 4.0   -- Sweep: its right hand passes low across its front
local STAGGER_SECONDS = 2.2      -- Stagger, then Kneel
local SHAKE_SECONDS = 2.6        -- Shake_Kneel

-- The collapse: the shot of the god's defeat scene it falls in, where the king is set down then (facing its body), and
-- how long after the god's death it falls anyway with no scene (skipped, or none)
local COLLAPSE_SHOT = "Titan Collapse"
local COLLAPSE_RETURN = "Titan Collapse Return"
local COLLAPSE_GAZE = "Titan Collapse Gaze"
local COLLAPSE_WITHOUT_SCENE = 4.0
-- The collapse is seen from far down the valley: the haze is thinned for that shot (to this share of the scene's
-- density), so the titan's fall reads in its own colors instead of the violet of the fog, then eased back
local COLLAPSE_FOG_SHARE = 0.45
local FOG_EASE_SECONDS = 1.2
-- Its fire goes out as it falls: the glow of its cracks from the scene's value to this
local COLLAPSED_GLOW = 0.3
-- (s into Collapse its back hits the ground: dust thrown up along its body, in its own frame - it lies along +Z)
local COLLAPSE_LANDS = 3.9
local COLLAPSE_DUST = { vec3(-9.0, 0.5, 18.0), vec3(9.0, 0.5, 18.0), vec3(-9.0, 0.5, 27.0), vec3(9.0, 0.5, 27.0),
                        vec3(0.0, 0.5, 36.0), vec3(-20.0, 0.5, 31.0), vec3(20.0, 0.5, 31.0) }

-- How far it sinks when it has no Kneel clip (meters: the belt chain's lowest hold then hangs at the king's height)
local SINK_WITHOUT_CLIP = 8.8
local SINK_SECONDS = 3.5

local STOMP_EVERY = 7.0
local STOMP_NEAR = 30.0          -- the king this near its middle: it stomps
local STOMP_HURT_WITHIN = 8.0    -- of a foot
local STOMP_DAMAGE = 12.0
-- The sweep of its right hand, low across its front (Sweep: 4 s, the hand passes 2.0-2.64 s)
local SWEEP_REACH = 22.0         -- the king this near its middle, before it (its front: -Z of its own frame)
local SWEEP_DAMAGE = 28.0

-- (the QA: every 13 s with a 1.6 s rumble was unfair - 17 s apart, a 2.5 s tell: the rumble, dust off its back)
local SHAKE_EVERY = 17.0
local SHAKE_WARNING = 2.5        -- the rumble before it

local FALL_SPEED = 9.0           -- falling faster than this (m/s) from the titan: a fall
local FALL_COST = 0.25           -- of his health, thrown off by a shake (set down on the valley floor, alive)
-- A fall of his own (a let-go, a step off a ledge) hurts as a fall does: nothing up to SAFE_DROP, all his health from
-- DEADLY_DROP (meters)
local SAFE_DROP, DEADLY_DROP = 6.0, 14.0
local THROWN_AFTER_SHAKE = 1.2   -- s after a shake ends a fall still counts as thrown

-- Its feet in its own frame (standing, Idle: titan_layout's skinned measure)
local FEET = { vec3(-9.6, 0.0, -3.8), vec3(9.2, 0.0, -4.2) }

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
local hasKneelClip = false
local stompAt = -1.0             -- the stomp's foot lands this many seconds from now (below 0: none coming)
local sweepTime = -1.0           -- seconds into a sweep (below 0: none)
local sweepHit = false
local god = nil
-- The grave on the shrine's slab (titan_layout.add_shrine_grave): under the valley until it braces, and again when it
-- kneels or falls; set this long after the brace begins (its blend: the slab rising into the grave's box)
local GRAVE = "Titan Shrine Grave"
local GRAVE_SPOT = "Titan Shrine Grave Spot"
local GRAVE_HIDDEN_Y = -40.0
local graveAt = -1.0             -- stageTime at which the grave is set (below 0: not to be set)
-- The king on the valley floor this long while it is braced: it kneels again
local REKNEEL_AFTER = 2.0
local REKNEEL_BLEND = 2.5
local onFloorFor = 0.0
local wasDead = false
-- The plateau's cultists: where they are brought (its own frame, kneeling: the plateau's west end, the lip and the neck
-- seal at its east end left clear) and the height under which, thrown off, they die of the fall
local CULTISTS = { { name = "Titan Plateau Cultist", at = vec3(-2.3, 26.3, 8.1) },
                   { name = "Titan Plateau Cultist 2", at = vec3(-2.1, 26.3, 9.7) } }
local CULTIST_FALL_HEIGHT = 18.0
-- The zip: thrown from behind the kneeling titan (titan_layout.ZIP_SPOT) at the belt chain's high length
local ZIP_SPOT = "Titan Zip Spot"
local toldZip = false
local litLipOff = false
local sinceShake = 100.0         -- seconds since the last shake began
local thrown = false             -- this fall: thrown off by a shake
local toldShake = false
local toldFlank = false
local shakeBack = 0.0            -- seconds left of a shake clip before the held kneel comes back
local inScene = false            -- a cutscene played the frame before
local sinceGodSlain = 0.0
local sawDefeatScene = false
local startGlow = nil

local function Log(text)
    print("TITAN: " .. text)
end

local function Play(which, loops)
    if not this.animator then return false end
    for _, name in ipairs(CLIPS[which]) do
        if this.animator:play(name, loops, BLEND_SECONDS) then
            return true
        end
    end
    return false
end

local ALL_HOLDS = { "TitanBeltChain", "TitanBeltChainHigh", "TitanBackPlateLow", "TitanBackPlateHigh",
                    "TitanPlateauEdge", "TitanShrineClimb" }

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
    stompAt = STOMP_LANDS
    -- (the tell, ~1.5 s before the foot lands: the ground shudders, dust lifts off both feet)
    this.world:shakeCamera(0.15)
    for _, foot in ipairs(FEET) do
        this.world:burst("Kicked Dust", WorldPoint(foot), 25)
    end
end

-- The foot comes down: dust at both feet, the king close to one is thrown and hurt
local function StompLands()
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
            player.health:damage(STOMP_DAMAGE)
        end
    end
end

-- Before it: its front, -Z of its own frame turned by its yaw
local function IsInFront(p)
    local yaw = math.rad(this.transform.rotation.y)
    local c, s = math.cos(yaw), math.sin(yaw)
    local o = this.transform.position
    local dx, dz = p.x - o.x, p.z - o.z
    return (dx * s + dz * c) < -2.0
end

local function Sweep()
    Play("sweep", false)
    sweepTime = 0.0
    sweepHit = false
    this.world:shakeCamera(0.2)
end

-- The hand passes low across its front: the king there (on the ground, not rolling through it) is thrown aside
local function UpdateSweep(deltaTime)
    if sweepTime < 0.0 then return end
    sweepTime = sweepTime + deltaTime
    if not sweepHit and sweepTime >= SWEEP_FROM and sweepTime <= SWEEP_TO then
        local p = player.transform.position
        local health = player.health
        if IsInFront(p) and Flat(p, this.transform.position) < SWEEP_REACH and p.y < base.y + 4.0
            and health and not health.isInvulnerable then
            sweepHit = true
            this.world:burst("Kicked Dust", vec3(p.x, p.y + 0.3, p.z), 70)
            this.world:shakeCamera(0.6)
            if player.characterActions then
                local yaw = math.rad(this.transform.rotation.y)
                -- (the right hand sweeps right to left across its front: the king goes with it, to its left)
                player.characterActions:knockBack(vec3(-math.cos(yaw), 0.0, math.sin(yaw)), 4.0)
            end
            player.health:damage(SWEEP_DAMAGE)
            Log("the sweep strikes the king")
        end
    end
    if sweepTime > SWEEP_SECONDS then sweepTime = -1.0 end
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
    hasKneelClip = Play("kneel", false)
    if not hasKneelClip then
        Log("no Kneel clip: sinking " .. SINK_WITHOUT_CLIP .. " m")
    end
end

-- ===== Thrown off =====

local function CatchFall()
    if stage == "collapsing" or stage == "fallen" then return end
    local body = player.physicsBody
    if not body then return end
    local p = player.transform.position
    local climbing = this.world:climbHold(player) ~= ""
    if not falling then
        if not climbing and p.y > base.y + 5.0 and body.velocity.y < -FALL_SPEED then
            falling = true
            -- (the fall is seen at 9 m/s: ~4 m below where it began)
            highest = p.y + FALL_SPEED * FALL_SPEED / 19.6
            thrown = sinceShake < SHAKE_SECONDS + THROWN_AFTER_SHAKE
            Log((thrown and "the king is thrown off" or "the king falls") .. " at height " .. string.format("%.1f", p.y - base.y))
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
        if thrown then
            local back = this.world:find("Titan Fall Return")
            if back then
                player.transform.position = back.transform.position
                body.velocity = vec3(0.0, 0.0, 0.0)
            end
            if player.health then Hurt(player.health.max * FALL_COST) end
            this.world:shakeCamera(0.6)
            this.world:notify("THROWN OFF THE TITAN")
            Log("the king lands; set down at the valley floor")
            return
        end
        local drop = highest - p.y
        local health = player.health
        if drop > SAFE_DROP and health and not health.isDead then
            local part = math.min((drop - SAFE_DROP) / (DEADLY_DROP - SAFE_DROP), 1.0)
            health:damage(health.max * part)
            this.world:shakeCamera(0.3 + 0.5 * part)
            Log("the king lands from " .. string.format("%.1f", drop) .. " m: " .. string.format("%.0f", part * 100) .. "% of his health")
        end
    end
end

-- ===== Shakes while the king climbs =====

local function UpdateShakes(deltaTime)
    if stage ~= "kneeled" then return end
    if shakeBack > 0.0 then
        shakeBack = shakeBack - deltaTime
        if shakeBack <= 0.0 then Play("kneeled", true) end
    end
    if not IsOnTitan() then
        shakeTimer = math.max(shakeTimer, SHAKE_WARNING + 3.0)
        warned = false
        return
    end
    shakeTimer = shakeTimer - deltaTime
    if not warned and shakeTimer <= SHAKE_WARNING then
        warned = true
        this.world:shakeCamera(0.2)
        -- (the tell: dust and grit falling off its back round the king, the ground growling)
        local p = player.transform.position
        this.world:burst("Kicked Dust", vec3(p.x, p.y + 2.5, p.z + 0.6), 50)
        if not toldShake then
            toldShake = true
            this.world:hint("The titan rumbles before it shakes: hold still to keep your grip")
        end
        Log("rumble")
    end
    if warned and shakeTimer > 0.0 and math.floor(shakeTimer * 2.0) ~= math.floor((shakeTimer + deltaTime) * 2.0) then
        this.world:shakeCamera(0.12)
    end
    if shakeTimer <= 0.0 then
        sinceShake = 0.0
        -- (Shake_Kneel shakes its kneeling body, then back to the held kneel)
        Play("shake", false)
        shakeBack = SHAKE_SECONDS
        this.world:shakeClimbers(this, SHAKE_SECONDS)
        this.world:shakeCamera(0.55)
        Log("shake")
        shakeTimer = SHAKE_EVERY
        warned = false
    end
end

-- ===== Braced: the grave on the slab, kneeling again, bracing again =====

local function PlayNow(which, loops, blend)
    if not this.animator then return false end
    for _, name in ipairs(CLIPS[which]) do
        if this.animator:play(name, loops, blend) then return true end
    end
    return false
end

local function HideGrave()
    local grave = this.world:find(GRAVE)
    if grave then
        local p = grave.transform.position
        grave.transform.position = vec3(p.x, GRAVE_HIDDEN_Y, p.z)
    end
    graveAt = -1.0
end

local function SetGrave()
    local grave = this.world:find(GRAVE)
    local spot = this.world:find(GRAVE_SPOT)
    if grave and spot then
        grave.transform.position = spot.transform.position
        grave.transform.rotation = spot.transform.rotation
        Log("the grave is set on the shrine's slab")
    end
    graveAt = -1.0
end

-- It braces: on its fists, its shrine level. Its clip played once and held (looped, its breathing heaved the shrine's
-- floor 0.57 m every 3.3 s - the QA; held, it stands still). 'instant': at once (the king rises on the slab's grave)
local function Brace(instant)
    stage = "braced"
    stageTime = 0.0
    PlayNow("brace", false, instant and 0.0 or BLEND_SECONDS)
    Open({ "TitanShrineClimb" }, true)
    if instant then SetGrave() else graveAt = BLEND_SECONDS + 0.5 end
end

-- Braced, the king back on the valley floor: it kneels again - the chain, the plates and the plateau's lip open
local function KneelAgain()
    stage = "kneeled"
    stageTime = 0.0
    PlayNow("kneeled", true, REKNEEL_BLEND)
    HideGrave()
    Open({ "TitanShrineClimb" }, false)
    Open({ "TitanBeltChain", "TitanBeltChainHigh", "TitanBackPlateLow", "TitanBackPlateHigh" }, true)
    if seals["TitanSealFlank"] and seals["TitanSealFlank"].done then
        Open({ "TitanPlateauEdge" }, true)
        local lip = this.world:find("TitanPlateauEdge")
        if lip and lip.glowSprite then lip.glowSprite.isVisible = true end
        litLipOff = false
    end
    shakeTimer = SHAKE_EVERY
    warned = false
    this.world:notify("THE TITAN KNEELS")
    this.world:hint("The titan kneels again: climb back to its shrine [E]")
    Log("the king is on the valley floor while it is braced: it kneels again")
end

-- The king stands on the rib plateau (kneeling: its top 26 m up, x -3..3, z 7.4..10.4 of its frame)
local function IsOnPlateau()
    if this.world:climbHold(player) ~= "" then return false end
    local p = player.transform.position
    local middle = WorldPoint(vec3(0.0, 26.0, 8.9))
    return p.y > middle.y - 1.0 and p.y < middle.y + 2.5 and Flat(p, middle) < 3.6
end

local function UpdateBraced(deltaTime)
    if stage == "braced" then
        if graveAt >= 0.0 and stageTime >= graveAt then SetGrave() end
        local p = player.transform.position
        local health = player.health
        if health and not health.isDead and this.world:climbHold(player) == "" and p.y < base.y + 4.0
            and Flat(p, this.transform.position) < 45.0 then
            onFloorFor = onFloorFor + deltaTime
            if onFloorFor >= REKNEEL_AFTER then
                onFloorFor = 0.0
                KneelAgain()
            end
        else
            onFloorFor = 0.0
        end
    elseif stage == "kneeled" and seals["TitanSealNeck"] and seals["TitanSealNeck"].done and IsOnPlateau() then
        -- (knelt again, the neck seal long broken: on its plateau it braces again, as when the seal broke)
        Brace(false)
        this.world:notify("THE TITAN BRACES")
        Log("the king is on the plateau again: it braces")
    end
end

-- The king rises after a death: on the slab's grave while it kneels (knelt again since he knelt there) - it braces at
-- once under him; over its fallen body (the grave there before it fell) - set down by it instead
local function Respawned()
    local p = player.transform.position
    if (stage == "kneeled" or stage == "kneeling") and p.y > base.y + 30.0 then
        Brace(true)
        Log("the king rises on the slab's grave: it braces at once")
    elseif (stage == "collapsing" or stage == "fallen") and p.y > base.y + 10.0 then
        local back = this.world:find(COLLAPSE_RETURN)
        if back then
            player.transform.position = back.transform.position
            if player.physicsBody then player.physicsBody.velocity = vec3(0.0, 0.0, 0.0) end
            Log("the king rises where the grave stood: set down by the fallen titan")
        end
    end
end

-- ===== The plateau's cultists =====

local function UpdateCultists()
    local hold = this.world:climbHold(player)
    local onPlateau = IsOnPlateau()
    -- (the lip's glow showed the way up; on the plateau it only washed out the picture - the QA)
    if onPlateau and not litLipOff then
        litLipOff = true
        local lip = this.world:find("TitanPlateauEdge")
        if lip and lip.glowSprite then lip.glowSprite.isVisible = false end
    end
    for _, c in ipairs(CULTISTS) do
        local e = c.entity
        if e and e.isValid and e.enemy and e.health then
            local p = e.transform.position
            -- (sent home by a death or a rest: dormant at its waiting place again, its senses back)
            if c.state ~= "home" and e.enemy.isDormant and Flat(p, c.home) < 4.0 and math.abs(p.y - c.home.y) < 6.0 then
                c.state = "home"
                if c.sight then e.enemy.sightDistance = c.sight end
                if c.hearing then e.enemy.hearingDistance = c.hearing end
            end
            if c.state == "home" then
                -- (as the king hangs on the lip, not in a shake: he sees them above him; awake - a dormant enemy is
                -- unseen - but blind and deaf until he stands on the plateau, so none walks off its edge to him)
                if stage == "kneeled" and hold == "TitanPlateauEdge" and shakeBack <= 0.0 and not e.health.isDead then
                    e.transform.position = WorldPoint(c.at)
                    -- (turned to the lip, north: a character faces -Z turned by its yaw)
                    e.transform.rotation = vec3(0.0, 180.0 + this.transform.rotation.y, 0.0)
                    if e.physicsBody then e.physicsBody.velocity = vec3(0.0, 0.0, 0.0) end
                    c.sight, c.hearing = e.enemy.sightDistance, e.enemy.hearingDistance
                    e.enemy.sightDistance = 0.0
                    e.enemy.hearingDistance = 0.0
                    e.enemy:wake()
                    c.state = "placed"
                    Log("a cultist comes onto the plateau")
                end
            elseif c.state == "placed" then
                if onPlateau then
                    e.enemy.sightDistance = c.sight
                    e.enemy.hearingDistance = c.hearing
                    c.state = "awake"
                end
            end
            if (c.state == "placed" or c.state == "awake") and not e.health.isDead and p.y < base.y + CULTIST_FALL_HEIGHT then
                e.health:damage(e.health.current + 1.0)
                if not e.health.isDead then
                    e.enemy:sleep()
                    e.transform.position = c.home
                end
                c.state = "fallen"
                Log("a cultist falls off the titan")
            end
        end
    end
end

-- ===== The collapse: the God of Chains slain =====

-- The king, on its back, is set down on the valley floor, kneeling there towards its body (the cut of the scene hides it)
local function SetKingDown()
    this.world:letGo(player)
    local back = this.world:find(COLLAPSE_RETURN)
    if not back then return end
    local p = back.transform.position
    player.transform.position = p
    local gaze = this.world:find(COLLAPSE_GAZE)
    if gaze then
        local g = gaze.transform.position
        -- (a character faces -Z turned by its yaw: GameplayMath GetYawToFace)
        player.transform.rotation = vec3(0.0, math.deg(math.atan(-(g.x - p.x), -(g.z - p.z))), 0.0)
    end
    if player.physicsBody then player.physicsBody.velocity = vec3(0.0, 0.0, 0.0) end
    falling = false
end

local function StartCollapse()
    stage = "collapsing"
    stageTime = 0.0
    Open(ALL_HOLDS, false)
    HideGrave()
    SetKingDown()
    -- the chains it was bound with snap: the belt chain falls away in sparks
    local chain = this.world:find("Titan Belt Chain")
    if chain and chain.model then chain.model.isVisible = false end
    for _, offset in ipairs({ vec3(0.0, 14.0, 3.0), vec3(-3.0, 18.0, 4.0), vec3(3.0, 22.0, 3.0) }) do
        this.world:burst("Hit Sparks", WorldPoint(offset), 80)
    end
    if this.model then startGlow = this.model.emissiveStrength end
    Play("collapse", false)
    if not this.world.isCutscenePlaying then this.world:shakeCamera(1.0) end
    Log("the God of Chains is slain: the titan collapses")
end

-- The valley haze during the collapse shot (the "Moonlight" holds the scene's Environment)
local fogMoon = nil
local fogScene = nil
local fogAmount = 0.0
local function UpdateCollapseFog(deltaTime)
    local shot = this.world:find(COLLAPSE_SHOT)
    local wanted = (stage == "collapsing" and shot and shot.cutscene and shot.cutscene.isPlaying) and 1.0 or 0.0
    if wanted == fogAmount then return end
    fogMoon = fogMoon or this.world:find("Moonlight")
    if not fogMoon or not fogMoon.environment then return end
    if fogAmount == 0.0 then fogScene = fogMoon.environment.fogDensity end
    local step = deltaTime / FOG_EASE_SECONDS
    fogAmount = wanted > fogAmount and math.min(fogAmount + step, 1.0) or math.max(fogAmount - step, 0.0)
    local t = fogAmount * fogAmount * (3.0 - 2.0 * fogAmount)
    fogMoon.environment.fogDensity = fogScene + (fogScene * COLLAPSE_FOG_SHARE - fogScene) * t
end

-- Runs under the scenes too: the collapse is acted in the god's defeat scene
local function UpdateCollapse(deltaTime)
    if stage == "braced" then
        if not (god and god.health and god.health.isDead) then return end
        stage = "slain"
        sinceGodSlain = 0.0
        sawDefeatScene = false
        Log("the God of Chains is slain")
        return
    end
    if stage == "slain" then
        sinceGodSlain = sinceGodSlain + deltaTime
        local shot = this.world:find(COLLAPSE_SHOT)
        local playing = this.world.isCutscenePlaying
        sawDefeatScene = sawDefeatScene or playing
        -- (at the cut to the valley; skipped before it - or no scene - at once)
        if (shot and shot.cutscene and shot.cutscene.isPlaying) or (sawDefeatScene and not playing)
            or (not sawDefeatScene and sinceGodSlain > COLLAPSE_WITHOUT_SCENE) then
            StartCollapse()
        end
        return
    end
    if stage ~= "collapsing" then return end
    stageTime = stageTime + deltaTime
    if stageTime >= COLLAPSE_LANDS and stageTime - deltaTime < COLLAPSE_LANDS then
        for _, offset in ipairs(COLLAPSE_DUST) do
            this.world:burst("Kicked Dust", WorldPoint(offset), 120)
        end
    end
    -- its fire goes out as it falls
    if this.model and startGlow then
        local t = math.min(stageTime / COLLAPSE_SECONDS, 1.0)
        this.model.emissiveStrength = startGlow + (COLLAPSED_GLOW - startGlow) * t
    end
    if not this.world.isCutscenePlaying and stageTime < COLLAPSE_SECONDS
        and math.floor(stageTime * 2.0) ~= math.floor((stageTime - deltaTime) * 2.0) then
        this.world:shakeCamera(0.5)
    end
    if stageTime >= COLLAPSE_SECONDS + 0.5 then
        stage = "fallen"
        -- (set down at the start; still up there somehow - set down again)
        local p = player.transform.position
        if p.y > base.y + 2.5 or this.world:climbHold(player) ~= "" then SetKingDown() end
        if not this.world.isCutscenePlaying then this.world:hint("The titan lies still") end
        Log("fallen: the king is on the valley floor")
    end
end

function OnStart()
    player = this.world:find("Player")
    base = this.transform.position
    for _, name in ipairs({ "TitanSealAnkle", "TitanSealFlank", "TitanSealNeck" }) do
        local entity = this.world:find(name)
        if entity then seals[name] = { entity = entity, done = false } end
    end
    god = this.world:find("God of Chains")
    for _, c in ipairs(CULTISTS) do
        c.entity = this.world:find(c.name)
        c.state = "home"
        if c.entity then c.home = c.entity.transform.position end
    end
    -- (the climb is shut until the seals open it: the scene starts so too)
    Open(ALL_HOLDS, false)
    Play("idle", true)
    Log("ready")
end

function OnUpdate(deltaTime)
    if not player or not base then return end
    local dead = player.health ~= nil and player.health.isDead
    if wasDead and not dead then Respawned() end
    wasDead = dead
    UpdateCollapse(deltaTime)
    UpdateCollapseFog(deltaTime)
    if stage == "slain" or stage == "collapsing" or stage == "fallen" then return end
    if this.world.isCutscenePlaying then
        inScene = true
        return
    end
    -- (a scene played a clip on it - the reveal's stomp - and left it on its last frame: back to its idle)
    if inScene then
        inScene = false
        if stage == "standing" then Play("idle", true) end
    end
    stageTime = stageTime + deltaTime
    sinceShake = sinceShake + deltaTime

    if stompAt >= 0.0 then
        stompAt = stompAt - deltaTime
        if stompAt < 0.0 and stage == "standing" then StompLands() end
    end
    UpdateSweep(deltaTime)

    if stage == "standing" then
        stompTimer = stompTimer - deltaTime
        if stompTimer <= 0.0 then
            stompTimer = STOMP_EVERY
            local p = player.transform.position
            local apart = Flat(p, this.transform.position)
            if IsInFront(p) and apart < SWEEP_REACH then
                Sweep()
            elseif apart < STOMP_NEAR then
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
        if hasKneelClip then
            -- (a Kneel clip plays: held once it is down)
            if stageTime >= KNEEL_SECONDS then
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
            Open({ "TitanBeltChain", "TitanBeltChainHigh", "TitanBackPlateLow", "TitanBackPlateHigh" }, true)
            this.world:hint("The titan kneels: climb its belt chain [E]")
            Log("kneeled: the chain and the lower plates are open")
            shakeTimer = SHAKE_EVERY
        end
    elseif stage == "kneeled" then
        -- (the QA: the flank seal's step was unreadable - shown the way once he hangs on the high plate)
        if not toldFlank and this.world:climbHold(player) == "TitanBackPlateHigh" then
            toldFlank = true
            this.world:hint("Shimmy right [D] to the seal and strike it from the hold")
        end
        if SealBroken("TitanSealFlank") then
            Open({ "TitanPlateauEdge" }, true)
            local lip = this.world:find("TitanPlateauEdge")
            if lip and lip.glowSprite then lip.glowSprite.isVisible = true end
            this.world:hint("The ledge above opens: climb [W] and leap up to it [Space]")
            Log("the plateau's lip is open")
        end
        if SealBroken("TitanSealNeck") then
            Brace(false)
            this.world:notify("THE TITAN BRACES")
            Log("braced: the shrine climb is open")
        end
        -- (the zip: shown once, standing where the throw is clear)
        if not toldZip and this.world:climbHold(player) == "" then
            local spot = this.world:find(ZIP_SPOT)
            if spot and Flat(player.transform.position, spot.transform.position) < 4.0 then
                toldZip = true
                this.world:hint("Face the belt chain and throw your chain at it [C]: it pulls you up")
            end
        end
    end

    UpdateBraced(deltaTime)
    UpdateCultists()
    UpdateShakes(deltaTime)
    CatchFall()
end
