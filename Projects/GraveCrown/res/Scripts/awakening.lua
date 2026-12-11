-- The dead king's awakening: the first moment of the game is the cutscene on this entity, the first of three shots cut
-- together (the crane down the nave to the kneeling king, the close shot of his rise, the reveal of the throne and the
-- court over his shoulder with the game's name - see next_shot in build_scene.py). Once: a death and a rest at the
-- bonfire don't show it again (play() plays a cutscene only once)
-- This script acts in it: the king's eyes and runes are dark until he rises, then kindle; the violet fires by the
-- throne flare as the reveal shows them; the court, kneeling to him in the reveal, rises once the game is his
-- After it, short lessons of the fight, a few seconds apart (the deflect, the rally, the wrath, the court), once the
-- king has left the court - walked south down the nave, away from the throne - (not over his first steps by the throne)

local hints = {
    "Raise your guard just before a blow lands to deflect it",
    "Strike back at once to win back the health you lost",
    "V sets your wrath loose when its violet bar is full",
    "G calls the knights of your court to your side",
}
local hintEvery = 6.0
-- The lessons start once the king is this far south of where he woke, towards the gate (or after this long anyway)
local hintsFromMeters = 5.0
local hintsAfterSeconds = 60.0

-- The rise (seconds into the "Awakening Rise" shot: its animation starts at 0.8) and how long his eyes kindle
local riseAt = 0.8
local kindleSeconds = 1.2
local darkGlow = 0.15
-- The violet fires by the throne flare as the throne comes into sight ("Awakening Reveal", this long after it starts)
-- and burn high for a while (seen through the reveal), then settle
local flareAt = 0.3
local flareSeconds = 4.0
local flameRate = 60.0
local flareRate = 220.0
-- The court knelt to him in the reveal: they rise (Stand_Up, then back on guard) once he first moves, or after this long
local knightsRiseAfter = 4.0
local knightsRiseSeconds = 1.3

local since = -1.0
local shown = 0
local player = nil
local start = nil
local fullGlow = 1.6
local riseClock = -1.0
local flareClock = -1.0
local hasFlared = false
local afterPlay = 0.0
local knightsClock = -1.0

local function flames(action)
    for _, name in ipairs({ "Throne Flame Left", "Throne Flame Right" }) do
        local flame = this.world:find(name)
        if flame and flame.particles then action(flame.particles) end
    end
end

local function knights(action)
    for _, knight in ipairs(this.world:findAll("Court Knight")) do
        if knight.animator then action(knight.animator) end
    end
end

function OnStart()
    this.cutscene:play()
    player = this.world:find("Player")
    if player then
        start = player.transform.position
        if player.model then
            fullGlow = player.model.emissiveStrength
            player.model.emissiveStrength = darkGlow
        end
    end
end

local function isPlaying(name)
    local shot = this.world:find(name)
    return shot and shot.cutscene and shot.cutscene.isPlaying
end

-- His eyes: dark until he rises (skipped before it: lit at once)
local function UpdateKindling(deltaTime)
    if riseClock < 0.0 and isPlaying("Awakening Rise") then riseClock = 0.0 end
    if riseClock < 0.0 and not this.world.isCutscenePlaying then riseClock = riseAt + kindleSeconds end
    if riseClock < 0.0 then return end
    riseClock = riseClock + deltaTime
    local kindled = math.min(math.max((riseClock - riseAt) / kindleSeconds, 0.0), 1.0)
    if player and player.model then
        player.model.emissiveStrength = darkGlow + (fullGlow - darkGlow) * kindled * kindled
    end
end

-- The fires: a burst as the throne is revealed, burning high, settling (skipped: no flare)
local function UpdateFlare(deltaTime)
    if flareClock < 0.0 and isPlaying("Awakening Reveal") then flareClock = 0.0 end
    if flareClock < 0.0 and not this.world.isCutscenePlaying then flareClock = flareAt + flareSeconds end
    if flareClock < 0.0 then return end
    flareClock = flareClock + deltaTime
    if flareClock >= flareAt and not hasFlared then
        hasFlared = true
        if this.world.isCutscenePlaying then flames(function(particles) particles:burst(60) end) end
    end
    if hasFlared then
        local settled = math.min(math.max((flareClock - flareAt) / flareSeconds, 0.0), 1.0)
        local rate = flareRate + (flameRate - flareRate) * settled * settled
        flames(function(particles) particles.particlesPerSecond = rate end)
    end
end

-- The court back on its feet once the game is his (only those who knelt: a skip left them standing guard)
local knightsWait = 0.0
local function UpdateKnights(deltaTime)
    if this.world.isCutscenePlaying then return end
    if knightsClock < 0.0 then
        knightsWait = knightsWait + deltaTime
        local moved = player and start and (player.transform.position - start):length() > 0.4
        if not moved and knightsWait < knightsRiseAfter then return end
        knightsClock = 0.0
        knights(function(animator) if animator.animation == "Rest" then animator:play("Stand_Up", false, 0.25) end end)
        return
    end
    local before = knightsClock
    knightsClock = knightsClock + deltaTime
    if before < knightsRiseSeconds and knightsClock >= knightsRiseSeconds then
        knights(function(animator) if animator.animation == "Stand_Up" then animator:play("Stand_Guard", true, 0.4) end end)
    end
end

local knightsDone = false

function OnUpdate(deltaTime)
    if riseClock < riseAt + kindleSeconds then UpdateKindling(deltaTime) end
    if flareClock < flareAt + flareSeconds then UpdateFlare(deltaTime) end
    if not knightsDone then
        UpdateKnights(deltaTime)
        knightsDone = knightsClock > knightsRiseSeconds
    end

    if shown >= #hints or this.world.isCutscenePlaying then return end
    afterPlay = afterPlay + deltaTime
    if since < 0.0 then
        local walked = 0.0
        if player and start then walked = start.z - player.transform.position.z end
        if walked < hintsFromMeters and afterPlay < hintsAfterSeconds then return end
        since = 0.0
    end
    since = since + deltaTime
    if since >= hintEvery * shown + 1.5 then
        shown = shown + 1
        this.world:notify(hints[shown])
    end
end
