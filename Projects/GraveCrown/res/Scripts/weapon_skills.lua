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
-- - the Chain Blade's own lashes (Chain_Light_1..3, Chain_Heavy) are reeled in calmly the same way: once the hand has
--   stopped and the whip has cracked, its springs are damped and pulled harder and it eases into the hang, so it
--   neither lashes about nor topples after a blow; the next lash of a combo frees it again at once

local crownfall = "Skill_Crownfall"
local whirl = "Skill_GraveWhirl"
local impactSeconds = 1.02     -- the blade meets the ground (0.45 of the 2.3 s clip, keyed_moves.crownfall; the
                               -- move's hit_from is the same frame, so its hit-stop holds the burst. A hair early:
                               -- at 1.03 the sum of the frames could reach it a frame late)
local shardGlow = 5.0          -- the chain's glow while it whirls (2.2 at rest, set by the scene)
local impactAhead = 1.5        -- where the blade meets the ground, meters ahead of the king (centred on him the burst
                               -- hid the slam itself - the review of round 1)

-- the chain's blows, by the clip's progress:
-- - throw: the hand throws the whip; until a moment before it the chain trails, hanging from the hilt as at rest (the
--   hang eased out by then, never dropped in one frame: it stood the whip up along the blade at every blow's start)
-- - strike..reel: the throw and the crack; the springs pulled harder so the whip comes level with the hilt's line by
--   the contact (what hurts) instead of lagging up at the sky - the review of round 5
--   (pull: a blow's own, harder - the crack comes over the head and lagged up over the foe at 0.6)
-- - reel: the calm reel begins (the hand stopped, the whip cracked); hang: it eases into the hang from here
local calmed = {
    [whirl]          = { seconds = 2.6, throw = 0.10, reel = 0.73, hang = 0.80 },             -- keyed_moves.grave_whirl
    ["Chain_Light_1"] = { seconds = 1.0, throw = 0.32, strike = 0.36, reel = 0.58, hang = 0.70 }, -- chain_sweep
    -- (the backhand's hilt rises in its wind-up: let go early, the chain stood up as a rod through the king's head -
    -- the second review of the chain blows; it hangs until a moment before the throw)
    ["Chain_Light_2"] = { seconds = 1.0, throw = 0.33, strike = 0.36, reel = 0.58, hang = 0.70 }, -- chain_backhand (its hilt now stays low in the wind-up)
    ["Chain_Light_3"] = { seconds = 1.2, throw = 0.34, strike = 0.38, reel = 0.54, hang = 0.56, hangEase = 4.0, pull = 0.85 }, -- chain_crack
    ["Chain_Heavy"]   = { seconds = 1.8, throw = 0.42, strike = 0.44, reel = 0.62, hang = 0.66, hangEase = 4.0 }, -- chain_lash
}
local hangOut = 0.18           -- seconds before the throw over which the trailing hang is eased out
local strikeStiffness = 0.6    -- the springs' pull while the whip is thrown and cracks (0.3 still left the heavy's
                               -- whip pointing at the sky at contact)
local strikeDamping = 0.15
local reelAfter = 0.3          -- seconds the calm reel lasts after the clip has ended
local reelStiffness = 0.4
local reelDamping = 0.35
local restHang = 0.7           -- the chain at rest: hangs from the hilt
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

local isStriking = false

local function Reel(isOn)
    if not springs or isReeling == isOn then return end
    isReeling = isOn
    isStriking = false
    chain.animator.springStiffness = isOn and reelStiffness or springs.stiffness
    chain.animator.springDamping = isOn and reelDamping or springs.damping
end

local function Strike(isOn, pull)
    if not springs or isStriking == isOn then return end
    isStriking = isOn
    chain.animator.springStiffness = isOn and (pull or strikeStiffness) or springs.stiffness
    chain.animator.springDamping = isOn and strikeDamping or springs.damping
end

local function Finish()
    if calmed[playing] and isReeling then reelLeft = reelAfter end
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
        if animation == crownfall or calmed[animation] then Begin(animation) end
    end
    if playing ~= "" then seconds = seconds + deltaTime * actions.attackSpeed end

    if springs then
        -- the calm reel: from the hang after the stop until a moment after the clip
        local blow = calmed[playing]
        local at = blow and seconds / blow.seconds or 0.0
        if blow and at >= blow.reel then Reel(true)
        elseif blow and isReeling then Reel(false)          -- the next lash of a combo: the whip free again
        elseif not blow and isReeling then
            reelLeft = reelLeft - deltaTime
            if reelLeft <= 0.0 or actions.isAttacking then Reel(false) end
        end
        if not isReeling then Strike(blow ~= nil and blow.strike ~= nil and at >= blow.strike, blow and blow.pull) end
        -- the hang: at rest, while the whip trails in a wind-up, and from late in the reel on (the reel ends with it
        -- hanging from the hand: left upright it toppled through the foe - the third review); none while it is thrown
        local trails = blow ~= nil and seconds < blow.throw * blow.seconds - (blow.hangOut or hangOut)
        local thrown = blow ~= nil and not trails and at < blow.hang
        local wanted = restHang
        if not chain.model.isVisible or thrown or (actions.isAttacking and not blow) then wanted = 0.0 end
        local ease = (blow and blow.hangEase) or hangEase
        if thrown then ease = restHang / (blow.hangOut or hangOut) end
        if hang < wanted then hang = math.min(hang + ease * deltaTime, wanted)
        elseif hang > wanted then hang = math.max(hang - ease * deltaTime, wanted) end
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
