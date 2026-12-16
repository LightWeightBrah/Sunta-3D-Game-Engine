-- The king's sword skills that need more than a blade (on "Crownfall Shockwave", a child of the player;
-- build_scene.add_weapon_forms):
-- - Crownfall (the great sword's leap and slam): its blow hurts through this entity's wide Hitbox - a shockwave round
--   the king that throws foes back - enabled only while the skill plays (the engine still hurts only in the move's hit
--   window); the blade's own hitbox rests meanwhile, so the wave is what lands. As the blade hits the ground the wave
--   bursts out of it and the ground shakes
-- - Grave Whirl (the chain blade's spin): the burning shards glow brighter while it spins, so the whip reads as it
--   sweeps (the chain has no trail: it bends on its springs); from the hard stop on its springs are damped and pulled
--   harder, so the whip is reeled in calmly instead of lashing about into guard (until 0.3 s after the clip)
-- - the Chain Blade at rest (no blow of it playing) hangs its chain from the hilt instead of standing it up along the
--   blade; in every blow it follows the blade as keyed

local crownfall = "Skill_Crownfall"
local whirl = "Skill_GraveWhirl"
local impactSeconds = 1.02     -- the blade meets the ground (0.45 of the 2.3 s clip, keyed_moves.crownfall; the
                               -- move's hit_from is the same frame, so its hit-stop holds the burst. A hair early:
                               -- at 1.03 the sum of the frames could reach it a frame late)
local shardGlow = 5.0          -- the chain's glow while it whirls (2.2 at rest, set by the scene)
local impactAhead = 1.5        -- where the blade meets the ground, meters ahead of the king (centred on him the burst
                               -- hid the slam itself - the review of round 1)

local whirlSeconds = 2.6       -- the whirl's clip (78 frames, keyed_moves.grave_whirl)
local reelFrom = 0.73          -- its progress where the chain hangs after the stop and the reel begins
local reelAfter = 0.3          -- seconds the calm reel lasts after the clip has ended
local reelStiffness = 0.4
local reelDamping = 0.35
local restHang = 0.7           -- the chain at rest: hangs from the hilt
local hangFrom = 0.8           -- the Whirl's progress from which its chain eases into that hang (while the reel is calm)
local hangEase = 1.5           -- per second: the hang comes and goes this fast (not in one frame)

local player = nil
local sword = nil
local chain = nil
local playing = ""
local seconds = 0.0
local hasBurst = false
local swordWasEnabled = true
local restingGlow = 2.2
local springs = nil            -- the chain's own spring settings, restored after the reel
local isReeling = false
local reelLeft = 0.0
local hang = 0.0

function OnStart()
    player = this.world:find("Player")
    sword = this.world:find("Grave Greatsword")
    chain = this.world:find("Grave Chain Blade")
    if chain and chain.model then restingGlow = chain.model.emissiveStrength end
    if chain and chain.animator then
        springs = { stiffness = chain.animator.springStiffness, damping = chain.animator.springDamping }
        hang = chain.animator.springHang
    end
    if this.hitbox then this.hitbox.isEnabled = false end
end

local function Begin(animation)
    playing = animation
    seconds = 0.0
    hasBurst = false
    if animation == crownfall then
        if this.hitbox then this.hitbox.isEnabled = true end
        if sword and sword.hitbox then
            swordWasEnabled = sword.hitbox.isEnabled
            sword.hitbox.isEnabled = false
        end
    elseif animation == whirl and chain and chain.model then
        chain.model.emissiveStrength = shardGlow
    end
end

local function Reel(isOn)
    if not springs or isReeling == isOn then return end
    isReeling = isOn
    chain.animator.springStiffness = isOn and reelStiffness or springs.stiffness
    chain.animator.springDamping = isOn and reelDamping or springs.damping
end

local function Finish()
    if playing == whirl and isReeling then reelLeft = reelAfter end
    if playing == crownfall then
        if this.hitbox then this.hitbox.isEnabled = false end
        if sword and sword.hitbox then sword.hitbox.isEnabled = swordWasEnabled end
    elseif playing == whirl and chain and chain.model then
        chain.model.emissiveStrength = restingGlow
    end
    playing = ""
end

function OnUpdate(deltaTime)
    if not player or not player.characterActions then return end
    local actions = player.characterActions
    local animation = actions.isAttacking and actions.animation or ""
    if animation ~= playing then
        if playing ~= "" then Finish() end
        if animation == crownfall or animation == whirl then Begin(animation) end
    end
    if playing ~= "" then seconds = seconds + deltaTime * actions.attackSpeed end

    if springs then
        -- the calm reel: from the hang after the stop until a moment after the clip
        if playing == whirl and seconds >= reelFrom * whirlSeconds then Reel(true) end
        if playing ~= whirl and isReeling then
            reelLeft = reelLeft - deltaTime
            if reelLeft <= 0.0 or actions.isAttacking then Reel(false) end
        end
        -- the chain hangs while no blow plays, and already from late in the reel on (the reel ends with it hanging
        -- from the hand: left upright it toppled through the foe once the clip was over - the third review)
        local isHangingIntoRest = playing == whirl and seconds >= hangFrom * whirlSeconds
        local wanted = (chain.model.isVisible and (isHangingIntoRest or not actions.isAttacking)) and restHang or 0.0
        if actions.isAttacking and not isHangingIntoRest then hang = 0.0
        elseif hang < wanted then hang = math.min(hang + hangEase * deltaTime, wanted)
        elseif hang > wanted then hang = math.max(hang - hangEase * deltaTime, wanted) end
        if chain.animator.springHang ~= hang then chain.animator.springHang = hang end
    end

    if playing ~= crownfall then return end
    if not hasBurst and seconds >= impactSeconds then
        hasBurst = true
        -- the way he faces (the engine's: yaw 0 looks down -z)
        local here = player.transform.position
        local yaw = math.rad(player.transform.rotation.y)
        local x = here.x - math.sin(yaw) * impactAhead
        local z = here.z - math.cos(yaw) * impactAhead
        this.world:burst("Shockwave Burst", vec3(x, here.y + 0.1, z), 150)
        this.world:burst("Wrath Burst", vec3(x, here.y + 0.2, z), 50)
        this.world:shakeCamera(0.55)
    end
end
